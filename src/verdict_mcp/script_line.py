"""The line of shell a step hands on: the text of a package's script, or what `sh -c` is given.

`npm test` ends as the script it starts ends, and that script is a line of shell in a package.json beside it. With
the line in hand the step is read like any other: a project whose script is `vitest run` starts Vitest itself, and
a line its tests log is no word against Vitest's own exit code.

Only what is certain is read: one package in one folder, with options known here. For a run of every workspace, an
option nobody here knows, or a script that is not there the answer is None, and nobody can see into the step.
"""
from __future__ import annotations

import json
import re
import shlex
from pathlib import Path

# The words after which each manager takes the name of a script, and the ones that are `run test` by themselves.
_MANAGERS = {"npm": (("run", "run-script"), ("test", "t", "tst")), "pnpm": (("run", "run-script"), ("test", "t")),
             "yarn": (("run",), ()), "bun": (("run",), ())}
_BY_NAME = ("yarn", "pnpm")                            # `yarn lint` is `yarn run lint`
_QUIETLY = ("-s", "--silent", "-q", "--quiet", "--if-present")
_ELSEWHERE = ("--prefix", "-C", "--dir", "--cwd")      # the folder of the package is the next word
_WORKSPACE = ("-w", "--workspace")                     # and of npm's: its folder, or its name, which is not read
# A script that builds or checks, by its name, and the words of one that may run tests all the same.
_BUILDS = re.compile(r"(?:pre|post)?(?:build|bundle|clean|codegen|compile|fmt|format|generate|lint|prepare|type-?check|"
                     r"types)(?:[:_.-].*)?")
_MAY_TEST = re.compile(r"(?i)test|spec|jest|mocha|\bava\b|cypress|playwright|karma|jasmine|e2e")
_SHELLS = ("sh", "bash", "dash", "zsh")


def tool_name(word: str) -> str:
    """The program a word names, without its folder: `node_modules/.bin/jest`, `npx.cmd`."""
    return re.sub(r"\.(?:exe|cmd|bat)$", "", Path(word).name.lower())


def shell_line(words: list[str], folder: Path) -> tuple[str, Path] | None:
    """The line a step hands on and the folder it runs in, or None when it hands on none that can be read."""
    tool = tool_name(words[0]) if words else ""
    if tool in _SHELLS:
        given = _given(words[1:])
        return (given, folder) if given else None
    if tool == "node" and words[1:2] == ["--run"] and len(words) > 2:
        return _script(folder, words[2], words[4:], around=False) if words[3:4] in ([], ["--"]) else None
    asked = _script_of(tool, words[1:], folder) if tool in _MANAGERS else None
    return _script(*asked) if asked else None


def builds(words: list[str], folder: Path) -> bool:
    """Whether a step is a package's script that builds or checks: what it starts nobody may know, and it is no test."""
    tool = tool_name(words[0]) if words else ""
    asked = _script_of(tool, words[1:], folder) if tool in _MANAGERS else None
    line = _script(*asked) if asked and _BUILDS.fullmatch(asked[1]) else None
    return bool(line) and not _MAY_TEST.search(f"{asked[1]} {line[0]}")


def _given(words: list[str]) -> str:
    """What `bash -euo pipefail -c '…'` runs."""
    while words and re.fullmatch(r"-[a-z]+", words[0]):
        option, *words = words
        if "c" in option:
            return words[0] if len(words) == 1 else ""
        words = words[1:] if option.endswith("o") else words
    return ""


def _script_of(tool: str, rest: list[str], folder: Path) -> tuple[Path, str, list[str]] | None:
    """The package's folder, the name of its script and the words after it, of what a manager is told."""
    verbs, tests = _MANAGERS[tool]
    asked, name, args = False, "", []
    while rest:
        word, *rest = rest
        option, _, value = word.partition("=")
        if name and tool != "npm":                     # every word after the name is the script's
            args, rest = [word, *rest], []
        elif name and word == "--":
            args, rest = [*args, *rest], []
        elif option in _ELSEWHERE or tool == "npm" and option in _WORKSPACE:
            if not value and not rest:
                return None
            folder = folder / (value or rest.pop(0))
        elif word in _QUIETLY:
            continue
        elif word.startswith("-"):
            return None
        elif name:
            args.append(word)
        elif word in verbs and not asked:
            asked = True
        elif asked or tool in _BY_NAME and word not in tests:
            name = word
        elif word in tests:
            name = "test"
        else:
            return None
    return (folder, name, args) if name and "--" not in args else None


def _script(folder: Path, name: str, args: list[str], around: bool = True) -> tuple[str, Path] | None:
    """The script `name` of the package in `folder` with these words after it, and the `pre` and `post` ones the
    managers run `around` it."""
    try:
        scripts = json.loads((folder / "package.json").read_text(encoding="utf-8"))["scripts"]
        own = scripts[name]
        before, after = (scripts.get(when + name) if around else None for when in ("pre", "post"))
    except (OSError, ValueError, KeyError, TypeError, AttributeError):
        return None
    if not isinstance(own, str) or not own.strip() or not all(isinstance(line or "", str) for line in (before, after)):
        return None
    return " && ".join(line for line in (before, f"{own} {shlex.join(args)}".strip(), after) if line), folder
