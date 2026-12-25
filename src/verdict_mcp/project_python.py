"""The Python a proof runs on: the project's own.

A proof runs on a fresh checkout, which holds what git holds, and that is no virtualenv. On four of five
well-known projects the first proofs could not start (2026-12-24): `{repo}/.venv/bin/python` was no file there,
and a bare `python` was the one on PATH, with none of the project's packages.

So the tools come from the checkout the tree was taken from: a program of its environment that a command names,
and the environment itself, first on PATH, for a command that names none. Nothing is copied or linked into the
tree. The code under test still comes from the tree (`replay.GUARD`), and so does what the project builds: a
`dist/` of last week is no tool, and is not lent.
"""
from __future__ import annotations

import os
import re
import shutil
import sys
from itertools import dropwhile
from pathlib import Path

try:
    from . import gate_python
    from .gate_command import _walked
    from .profile import gates_from, load as load_profile
    from .repro_shape import _ENV_ASSIGN, quoted
    from .script_line import shell_line, tool_name
except ImportError:  # executed as a bare script
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import gate_python
    from gate_command import _walked
    from profile import gates_from, load as load_profile
    from repro_shape import _ENV_ASSIGN, quoted
    from script_line import shell_line, tool_name

USUAL = (".venv", "venv", "env")                       # what a project calls its environment
ELSEWHERE = ("poetry", "pipenv", "hatch")              # who keeps it out of the project
_BIN, _PYTHON = ("Scripts", "python.exe") if os.name == "nt" else ("bin", "python")
# What may stand before the program of a command: `env`, and the variables it sets.
_BEFORE = re.compile(r"\s*(?:(?:/usr/bin/)?env\s+)?(?:[A-Za-z_]\w*=(?:'[^']*'|\"[^\"]*\"|[^\s'\"])*\s+)*")
_PATH_TO_PROGRAM = re.compile(r"[^\s'\"`;&|<>()$*?#]*[\\/][^\s'\"`;&|<>()$*?#]*(?=\s|$)")


def _runs(python: Path) -> bool:
    """Whether a file is a program here. The link an uninstalled Python left behind is none."""
    return os.path.isfile(python) and os.access(python, os.X_OK)


def environment_of(path: Path, top: Path) -> Path | None:
    """The environment, inside the checkout at `top`, that a path lies in."""
    return next((folder for folder in Path(path).parents
                 if Path(top) in folder.parents and _runs(folder / _BIN / _PYTHON)), None)


def lender(rest: str, tree: Path, original: Path) -> Path:
    """The checkout `{repo}` means before `rest`: the fresh one, or the one it was taken from when only that one has
    the file and it lies in an environment. `os.path.exists` here and below, because `Path.exists` raises over a word
    that is too long to be a file name."""
    inside = rest.lstrip("/\\")
    there = Path(original) / inside
    lent = inside and not os.path.exists(Path(tree) / inside) and os.path.exists(there) \
        and environment_of(there, original)
    return Path(original) if lent else Path(tree)


def with_lent_tools(command: str, cwd: Path, start: Path, top: Path) -> str:
    """The command with its program written in full when it is one of the project's environment, named from the
    folder it runs in: `.venv/bin/python x.py`. `start` is that folder in the original checkout. The first program
    alone: after a `cd`, nobody here knows what a relative path means."""
    said = _PATH_TO_PROGRAM.match(command, _BEFORE.match(command).end())
    if not said or os.path.isabs(said[0]) or os.path.exists(Path(cwd) / said[0]):
        return command
    there = Path(os.path.normpath(Path(start) / said[0]))
    if not os.path.exists(there) or not environment_of(there, top):
        return command
    return command[:said.start()] + quoted(str(there)) + command[said.end():]


def _steps_of(line: str, at: Path, deep: int = 3) -> list[tuple[list[str], Path]]:
    """What a gate starts, from its program on, each with the folder it runs in: `cd api && CI=1 .venv/bin/pytest`."""
    out = []
    for _, words, folder in _walked(line, at):
        words = list(dropwhile(lambda word: _ENV_ASSIGN.match(word) or word == "env", words))
        handed = shell_line(words, folder) if words and folder and deep else None
        out += _steps_of(*handed, deep - 1) if handed else [(words, folder)] if words and folder else []
    return out


def _named_by(words: list[str], folder: Path) -> Path | None:
    """The Python a step names by its path: `envs/test/bin/python`, or the one beside `.venv/bin/pytest`."""
    for word in words:
        name = tool_name(word)
        if re.search(r"[\\/]", word) and (gate_python._PYTHON_NAME.match(name) or name in gate_python._PY_TOOLS):
            named = word if gate_python._PYTHON_NAME.match(name) else gate_python._python_beside(word)
            python = Path(os.path.normpath(folder / named))
            return python if _runs(python) else None
    return None


def own_python(start: Path, repo: Path, qa_root: Path, top: Path | None = None) -> Path | None:
    """The Python of the project's own environment for a proof that runs in `start`, a folder of its checkout, or None:
    the one on PATH is all there is then. An environment beside a package, below the project's own folder, is that
    package's. Then the one the profile's commands name, the suite's first, and then a folder with a usual name.
    Who keeps it elsewhere is asked last: the answer can take half a minute."""
    repo, top = Path(repo), Path(top or repo)
    folders = [folder for folder in (Path(start), *Path(start).parents) if folder == top or top in folder.parents]
    beside = [(folder, python) for folder in folders for name in USUAL
              if _runs(python := folder / name / _BIN / _PYTHON)]
    if beside and repo in beside[0][0].parents:
        return beside[0][1]
    config = load_profile(qa_root)[0]
    gates = sorted(gates_from(config), key=lambda gate: gate[0] != "suite")
    steps = [step for line in (*(command for _, command in gates), str(config.get("test_one_cmd") or ""))
             for step in _steps_of(line, repo)]
    if named := next((python for step in steps if (python := _named_by(*step))), None):
        return named
    if beside:
        return beside[0][1]
    for words, folder in steps:
        if tool_name(words[0]) in ELSEWHERE and words[1:2] == ["run"]:
            python = gate_python.runner_python(words[0], folder)
            return Path(python) if python and _runs(Path(python)) else None
    return None


def lend(command: str, cwd: Path, repo: Path, tops, qa_root: Path) -> tuple[str, Path | None]:
    """A proof's command with the tool it names by a relative path written in full, and the project's own Python for
    the ones it does not name. `tops`: the original repository's top and the fresh tree's."""
    whole, fresh = Path(tops[0]), Path(tops[1]).resolve()
    here = Path(cwd).resolve()
    start = whole / here.relative_to(fresh) if fresh in (here, *here.parents) else Path(repo)
    return with_lent_tools(command, cwd, start, whole), own_python(start, repo, qa_root, whole)


def active(python: Path, path: str) -> dict:
    """The variables of a shell in which an environment is active, over the caller's PATH."""
    folder = python.parent.parent
    return {"PATH": os.pathsep.join([str(python.parent), *([path] if path else [])]),
            **({"VIRTUAL_ENV": str(folder)} if (folder / "pyvenv.cfg").is_file() else {})}


def found(argv: list[str], python: Path, path: str) -> list[str]:
    """The argv with a bare program found where a shell with the environment active finds it. Windows would look
    beside Verdict's own interpreter first."""
    if os.path.dirname(argv[0]):
        return argv
    own = str(python) if tool_name(argv[0]) in ("python", "python3") else shutil.which(argv[0], path=path)
    return [own or argv[0], *argv[1:]]


def ran_on(program: str, python: Path | None, top: Path) -> Path | None:
    """The interpreter of the project's environment that a program is of, or None when it is of none."""
    beside = Path(program).parent / _PYTHON
    return beside if beside == python or environment_of(Path(program), top) else None


def shown(python: Path, repo: Path) -> str:
    """An interpreter as a record names it: from the project, or from the home folder, whose name is nobody's
    business where a record is public."""
    for folder, mark in ((Path(repo), ""), (Path.home(), "~/")):
        if folder in Path(python).parents:
            return mark + Path(python).relative_to(folder).as_posix()
    return str(python)
