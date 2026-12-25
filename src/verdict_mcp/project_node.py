"""The packages a JavaScript proof runs with: the project's own.

A proof runs on a fresh checkout, which holds what git holds, and that is no `node_modules`. Node looks for a package
in the folders above the code that asks for it, so the packages have to stand in the tree: a folder of its own beside
each `package.json`, with one link for each package that the project's checkout has there. It is gone when the proof
has run.

One link to the whole folder would do less than it seems. A workspace links its own packages into `node_modules`, and
through such a link the proof runs the checkout's code and not the tree's; and a runner keeps its caches there, in the
checkout then. So a package of the repository is linked to where it stands in the tree, and caches stay behind. What
the project builds is no package: a `dist/` of last week is not lent.

A package installed from elsewhere that itself asks for one of the repository's still finds the checkout's: a plugin
for the very tool under test may.
"""
from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
from contextlib import contextmanager
from pathlib import Path
from typing import NamedTuple

try:
    from .gitenv import git_env
    from .node_shape import NOT_INSTALLED, TOOLS, named, uses_packages, without_install
except ImportError:  # executed as a bare script
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from gitenv import git_env
    from node_shape import NOT_INSTALLED, TOOLS, named, uses_packages, without_install

FOLDER = "node_modules"
LEFT_OUT = (".vite", ".vite-temp", ".vitest", ".vitest-cache", ".cache")       # what a runner keeps there
# A package by its name, which a file asked for: `Cannot find package 'x' imported from /a/b.mjs`.
_IMPORTED = re.compile(r"Cannot find package '([^']+)' imported from (.+?)\s*$")
_INSTALLS = re.compile(r"\b(?:npm|pnpm|yarn|bun)\s+(?:ci|clean-install|install|i|add)\b|\byarn\s*(?=$|[;&|])")


class Packages(NamedTuple):
    """What a proof runs with: its command, the install step left out of it, the folders laid in the tree, and why
    there are none (`problem`) or why it is not run by itself (`refusal`)."""
    command: str
    left_out: str = ""
    laid: tuple = ()
    problem: str = ""
    refusal: str = ""


def _folders(fresh: Path) -> list[Path]:
    """The folders of a checkout that hold a package.json, from its top."""
    found = subprocess.run(["git", "-C", str(fresh), "ls-files", "-z", "--cached", "--others", "--exclude-standard",
                            "--", "package.json", "*/package.json"], capture_output=True, env=git_env())
    folders = {Path(os.fsdecode(name)).parent for name in found.stdout.split(b"\0") if name}
    return sorted(folder for folder in folders if FOLDER not in folder.parts)


def _home_of(source: Path, folder: Path) -> Path:
    """The top of the checkout whose packages these are: another one, where `node_modules` is a link to its."""
    real, inside = Path(os.path.realpath(source)), (*folder.parts, FOLDER)
    return real.parents[len(inside) - 1] if real.parts[-len(inside):] == inside else real.parent


def _links(source: Path, place: Path, home: Path, fresh: Path, inner: bool = False) -> None:
    place.mkdir()
    for entry in os.scandir(source):
        if entry.name in LEFT_OUT:
            continue
        if not inner and (entry.name == ".bin" or entry.name.startswith("@")) and entry.is_dir():
            _links(Path(entry.path), place / entry.name, home, fresh, inner=True)
            continue
        real = Path(os.path.realpath(entry.path))
        if home in (real, *real.parents) and FOLDER not in real.relative_to(home).parts:
            real = fresh / real.relative_to(home)          # the repository's own: as the tree has it, or not at all
        if real.exists():
            os.symlink(real, place / entry.name, target_is_directory=real.is_dir())


def lay(whole: Path, fresh: Path) -> tuple[tuple, str]:
    """(the folders of packages laid in the tree at `fresh`, "") from the checkout at `whole`, or ((), why not)."""
    laid = []
    try:
        for folder in _folders(fresh):
            source, place = Path(whole) / folder / FOLDER, Path(fresh) / folder / FOLDER
            if source.is_dir() and not os.path.lexists(place):
                laid.append(place)
                _links(source, place, _home_of(source, folder), Path(fresh))
    except OSError as exc:
        _take_away(laid)
        return (), f"the project's packages could not be linked into the fresh checkout ({exc.strerror or exc})"
    return tuple(laid), ""


def _take_away(laid) -> None:
    for folder in laid:
        shutil.rmtree(folder, ignore_errors=True)          # which takes a link and never what it leads to


@contextmanager
def packages(command: str, whole: Path, fresh: Path, alone: bool):
    """The proof's command, with the project's packages in the tree while it runs. `alone`: the harness runs it by
    itself, and leaves out the install that stands before it. A person's command that installs its own gets none."""
    rest, install = without_install(command) if alone else (command, "")
    laid, problem = (), ""
    if uses_packages(command) and (alone or not _INSTALLS.search(command)):
        laid, problem = lay(whole, fresh)
    try:
        if install and not laid and not (Path(fresh) / FOLDER).is_dir():
            yield Packages(command, problem=problem, refusal=problem or NOT_INSTALLED)
        else:
            yield Packages(rest, install, laid, problem)
    finally:
        _take_away(laid)


def why_not_loaded(node: Packages, failure: str = "", qa_root=None) -> str:
    """What a tester can do about a file or a package that a proof could not load: `failure` is Node's word on it."""
    if node.problem:
        return node.problem
    if not node.laid:
        return f"the project's checkout has no {FOLDER}, so the proof ran with no packages"
    asked = _IMPORTED.search(failure)
    if asked and qa_root and Path(os.path.realpath(qa_root)) in Path(os.path.realpath(asked[2])).parents:
        return (f"Node looks for a package in the folders above the script that asks, and {FOLDER} stands in the "
                f"checkout, not in the QA root: in the script, `createRequire(<the checkout> + '/package.json')` of "
                f"`node:module` gives a `require` that finds `{asked[1]}`")
    return ("the packages installed in the project's checkout are there, and a file that git does not hold is not, "
            "such as one the project builds: ask the source instead")


def shown(laid, fresh: Path) -> str:
    """The folders of packages as a record names them."""
    names = [folder.relative_to(fresh).as_posix() for folder in laid]
    return names[0] + (f" and {len(names) - 1} more" if names[1:] else "") if names else ""


def _above(cwd: Path, project: Path, top: Path) -> list[Path]:
    """The folders in which a tool may be installed: from where the proof runs up to the top of the checkout, or from
    the project when it runs somewhere else."""
    top = Path(top).resolve()
    for start in (Path(cwd).resolve(), Path(project).resolve()):
        if start == top or top in start.parents:
            return [folder for folder in (start, *start.parents) if folder == top or top in folder.parents]
    return []


def _script_of(folder: Path, tool: str) -> Path | None:
    """The script that a package starts by its own name."""
    package = folder / FOLDER / tool
    try:
        said = json.loads((package / "package.json").read_text(encoding="utf-8"))["bin"]
        script = package / os.path.normpath(said if isinstance(said, str) else said[tool])
    except (OSError, ValueError, KeyError, TypeError):
        return None
    return script if script.is_file() else None


def started(argv: list, cwd: Path, project: Path, top: Path) -> tuple[list | None, str]:
    """(the argv, "") with a tool that the project installs written as Node on its script, or (None, why). What
    `node_modules/.bin` holds is a link, a shell script or a `.cmd`, as who installed it and the system would have."""
    tool = named(argv[0])
    if tool not in TOOLS or os.path.dirname(argv[0]) and FOLDER not in Path(argv[0]).parts:
        return argv, ""
    for folder in _above(cwd, project, top):
        if script := _script_of(folder, tool):
            return ["node", str(script), *argv[1:]], ""
        if os.name != "nt" and (own := folder / FOLDER / ".bin" / tool).is_file():
            return [str(own), *argv[1:]], ""
    return None, (f"`{tool}` is not installed in the project: no {FOLDER} from the folder it runs in up to the top of "
                  "the repository has it, and the harness fetches nothing")


def on_path(cwd: Path, project: Path, top: Path, path: str) -> str:
    """The PATH on which a shell finds the project's tools, as `npm run` sets it."""
    own = [str(place) for folder in _above(cwd, project, top) if (place := folder / FOLDER / ".bin").is_dir()]
    return os.pathsep.join([*own, *([path] if path else [])])
