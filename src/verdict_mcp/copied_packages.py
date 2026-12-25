"""Packages of the project's own repository that its environment holds as a copy.

`uv` and Poetry install a path dependency (`core = { path = "libs/core" }`) as a copy unless the project says
`editable`. The copy is from the day it was installed, and a proof that imports `core` runs that one: a commit with
the defect mended still showed it. The installer writes down where a copy came from (`direct_url.json`), so the
folder it came from is looked up in the fresh tree, and stands before the environment on the path.

Where the code is in no usual place of that folder, or the commit has no such folder, nobody can say that the copy is
the commit's. A proof that imports it shows nothing, and the check says why; one that never does has nothing to do with
it. The import leaves a mark beside the guard: an error alone is caught, by the proof or by pytest, and reads as a defect.
"""
from __future__ import annotations

import json
import os
from pathlib import Path, PurePosixPath
from urllib.parse import urlsplit
from urllib.request import url2pathname

#: Where the code of a package may stand in its folder. Its build file could say, in a dozen dialects.
_BASES = ("src", ".", "lib", "python")


MARK = "copied"
REFUSES = """

class _Copies:
    # written by verdict-replay: a package that is not the commit's is not what runs
    names = %r

    def find_spec(self, name, path=None, target=None):
        if name not in self.names:
            return None
        found = (f.find_spec(name, path, target) for f in _sys.meta_path if f is not self and hasattr(f, "find_spec"))
        spec = next((one for one in found if one), None)
        if spec and spec.origin and spec.origin.startswith(_sys.prefix + _os.sep):
            with open(_os.path.join(_os.path.dirname(__file__), %r), "a", encoding="utf-8") as mark:
                mark.write(name + "\\n")
            raise ImportError("the installed copy of `%%s` is not the commit's" %% name)
        return spec

_sys.meta_path.insert(0, _Copies())
"""


def refuse(guard: Path, names: list[str]) -> None:
    """Have the guard in the folder `guard` stop a proof that imports one of the copies `names`, and leave a mark."""
    (guard / MARK).unlink(missing_ok=True)                       # of the run before this one
    if names:
        with (guard / "sitecustomize.py").open("a", encoding="utf-8") as text:
            text.write(REFUSES % (tuple(names), MARK))


def stopped_at(guard: Path) -> str:
    """Why a proof shows nothing that asked for a copy which is not the commit's, or ""."""
    try:
        name = (guard / MARK).read_text(encoding="utf-8").partition("\n")[0]
    except OSError:
        return ""
    return (f"`{name}` is installed in the project's environment as a copy, and its code is in no usual place of the "
            "fresh tree: the copy is not the commit's")


def _from(info: Path, whole: Path) -> Path | None:
    """The folder of the checkout at `whole` that an installed package is a copy of, from its top."""
    try:
        said = json.loads((info / "direct_url.json").read_text(encoding="utf-8"))
        url = urlsplit(said["url"])
        if url.scheme != "file" or (said.get("dir_info") or {}).get("editable"):
            return None
        return Path(os.path.realpath(url2pathname(url.path))).relative_to(os.path.realpath(whole))
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        return None


def _imports(info: Path) -> set[str]:
    """The names a package is imported by, each the first that is its own below a namespace it may share with others
    (`acme.new`). None for one of scripts or of stubs alone; its own name when it kept no list of its files."""
    try:
        lines = (info / "RECORD").read_text(encoding="utf-8").splitlines()
    except (OSError, ValueError):
        return {info.name.partition("-")[0]}
    files = {PurePosixPath(name) for line in lines if (name := line.split(",")[0]).endswith(".py")}
    names = set()
    for parts in (file.with_suffix("").parts for file in files):
        own = next((n for n in range(1, len(parts)) if PurePosixPath(*parts[:n], "__init__.py") in files), len(parts))
        names |= {".".join(parts[:own])} if all(part.isidentifier() for part in parts[:own]) else set()
    return names


def found(python: Path | None, whole: Path, fresh: Path) -> tuple[list[Path], list[str]]:
    """(the folders of the tree at `fresh` that hold the code of such copies, the names of those whose code is in no
    usual place there), for the environment of `python`."""
    places, lost = [], []
    env = Path(python).parent.parent if python else None
    for site in (*env.glob("lib/python*/site-packages"), *env.glob("Lib/site-packages")) if env else ():
        for said in sorted(site.glob("*.dist-info/direct_url.json")):
            folder = _from(said.parent, whole)
            for own in sorted(_imports(said.parent)) if folder is not None else ():
                at = own.replace(".", "/")
                here = next((base for name in _BASES if ((base := Path(fresh) / folder / name) / at).is_dir()
                             or (base / f"{at}.py").is_file()), None)
                if here is None:
                    lost.append(own)
                elif here not in places:
                    places.append(here)
    return places, lost
