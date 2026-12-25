"""The command shapes the harness runs without a person: one interpreter call, never a shell.

Split out of replay.py as a pure move: every block below is byte-identical to what it was there,
and replay.py imports back what its callers use. It stands alone so that the finding hook, which
runs on the interpreter floor with none of the harness loaded, can tell a tester whether the
repro it just wrote is one the harness will run.
"""
from __future__ import annotations

import os
import re
import shlex
import sys
from pathlib import Path

try:
    from . import node_shape
except ImportError:  # executed as a bare script, by the finding hook
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import node_shape


# What the harness runs without a person: an interpreter on a script in the QA root or the
# fresh tree, a `-c` string, or pytest, and Node the same way (`node_shape.py`) — argv, never a
# shell. `verdict-facts` and
# `verdict-finalize` run a command the tester wrote, outside the Bash guard that watches the
# tester's own commands, so a pipeline, a redirection or an arbitrary program is not theirs
# to run; `verdict-replay`, typed by a person who can read it first (`--show`), runs anything.
_ENV_ASSIGN = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*=")
_INTERPRETER = re.compile(r"^(?:python(?:\d+(?:\.\d+)?)?|pypy\d*(?:\.\d+)?|pytest)$")
_MODULES = ("pytest", "unittest", "doctest")
_REFUSED_ENV = ("LD_", "DYLD_")
_SHELL_OPERATORS = (";", "&", "|", "<", ">", "`", "$(", "\n")


def _outside_quotes(command: str) -> str:
    """The command with every quoted span blanked — what a shell would read as operators."""
    out, quote, i = [], None, 0
    while i < len(command):
        c = command[i]
        if quote:
            if c == "\\" and quote == '"' and i + 1 < len(command):
                out.append("  ")
                i += 2
                continue
            if c == quote:
                quote = None
            out.append(" ")
        elif c in "'\"":
            quote = c
            out.append(" ")
        elif c == "\\" and os.name != "nt" and i + 1 < len(command):
            out.append("  ")
            i += 2
            continue
        else:
            out.append(c)
        i += 1
    return "".join(out)


def _split(command: str, windows: bool | None = None) -> list[str]:
    if not (os.name == "nt" if windows is None else windows):
        return shlex.split(command)
    words = shlex.shlex(command, posix=True)           # quotes hold inside a word too: `--test-name-pattern='a b'`
    words.whitespace_split, words.commenters, words.escape = True, "", ""      # a Windows path's backslashes stay
    return list(words)


def unattended_argv(command: str, scratch: Path, qa_root: Path, cwd: Path):
    """(argv, env, problem): the command as argv when its shape is one the harness runs
    unattended, else (None, {}, why)."""
    bare = _outside_quotes(command)
    for op in _SHELL_OPERATORS:
        if op in bare:
            shown = "a newline" if op == "\n" else f"`{op}`"
            return None, {}, f"the command uses {shown}, a shell operator"
    if "\0" in command:
        return None, {}, "the command holds a NUL character, which no program can be given"
    try:
        words = _split(command)
    except ValueError as exc:
        return None, {}, f"the command cannot be split into words ({exc})"
    env: dict = {}
    if len(words) > 1 and Path(words[0]).name == "env" and not words[1].startswith("-"):
        # `env A=1 python x.py` says what `A=1 python x.py` says; a tester writes it that way often
        # (2026-10-18: a proven Major's repro went unreplayed over the word). `env -i` is not that.
        words = words[1:]
    while words and _ENV_ASSIGN.match(words[0]):
        name, _, value = words.pop(0).partition("=")
        if name.startswith(_REFUSED_ENV):
            return None, {}, f"the command sets {name}"
        env[name] = value
    if not words:
        return None, {}, "the command names no program"
    prog = Path(words[0]).name.lower()
    prog = prog[:-4] if prog.endswith(".exe") else prog
    if node_shape.is_node(node_shape.named(words[0])):
        words, problem = node_shape.unattended(words, cwd, (qa_root, scratch))
        return words, {} if problem else env, problem
    if not _INTERPRETER.match(prog):
        return None, {}, f"`{Path(words[0]).name}` is not python, pytest or node"
    if prog == "pytest":
        return words, env, ""
    words = _listening(words)
    kind, value = _program(words)
    if kind is None:
        return None, {}, "python with no script, `-c` or `-m` reads its program from stdin"
    if kind == "-c":
        return words, env, ""
    if kind == "-m":
        if value not in _MODULES:
            return None, {}, f"`-m {value}` is not one of {', '.join(_MODULES)}"
        return words, env, ""
    script = Path(value)
    script = (script if script.is_absolute() else Path(cwd) / script).resolve()
    roots = [Path(qa_root).resolve(), Path(scratch).resolve()]
    if not any(script == r or r in script.parents for r in roots):
        return None, {}, f"the script {value} is outside the QA root and the fresh checkout"
    return words, env, ""


def _program(words: list[str]) -> tuple[str | None, str]:
    """What python runs, read the way CPython reads its options: ("-c", code), ("-m", module),
    ("script", path), or (None, "") for stdin.

    Options were matched as whole words, so `-mpip`, one word, was a flag to step over, and
    the word after it was taken for the script: `python -mpip install x` ran pip unattended
    past the module list that refuses `-m pip`. CPython reads a word of short options letter
    by letter, and `c`, `m`, `W` and `X` take the rest of the word, or the next one, as their
    value: `-Impip` is `-I -m pip`, `-Wignore` is one option."""
    i = 1
    while i < len(words):
        word = words[i]
        if word == "-" or not word.startswith("-"):
            return (None, "") if word == "-" else ("script", word)
        if word == "--check-hash-based-pycs":
            i += 2
            continue
        for j in range(1, len(word) if not word.startswith("--") else 0):
            if word[j] in "cmWX":
                value = word[j + 1:]
                if not value:
                    i += 1
                    value = words[i] if i < len(words) else ""
                if word[j] in "cm":
                    return f"-{word[j]}", value
                break
        i += 1
    return None, ""


def _listening(words: list[str]) -> list[str]:
    """Python's words without `-I` and `-E`. Under those it reads no variable, and the variables are what makes it run
    the fresh tree and not the checkout that is installed in its environment. The harness sets them all."""
    out, i = words[:1], 1
    while i < len(words) and words[i].startswith("-") and words[i] != "-":
        word = words[i]
        if word.startswith("--"):
            out += words[i:i + 2] if word == "--check-hash-based-pycs" else [word]
            i += 2 if word == "--check-hash-based-pycs" else 1
            continue
        at = next((j for j in range(1, len(word)) if word[j] in "cmWX"), len(word))
        kept = "-" + word[1:at].replace("I", "").replace("E", "") + word[at:]
        out += [kept] if kept != "-" else []
        i += 1
        if at == len(word) - 1:                        # its value is the next word
            out += words[i:i + 1]
            i += 1
        if at < len(word) and word[at] in "cm":
            break
    return out + words[i:]


# An empty directory of the repro's own, filled in when the repro runs: what `d=$(mktemp -d) &&
# …` gave a repro, without the shell the harness does not run unattended. An asked run on a
# PDF (2026-11-17) wrote two of its three repros around `mktemp -d`, and neither ran.
TMP = "{tmp}"
_PLACE = re.compile(r"\{(repo|qa_root|tmp)\}")
_REST = re.compile(r"[^\s`;&|<>():,]*")                  # what follows a place in its word, quotes and all
_WORD = re.compile(r"(?:\"[^\"]*\"|'[^']*'|[^\s'\"])+")


def quoted(path: str, windows: bool | None = None) -> str:
    """A path as one word of a command."""
    if os.name == "nt" if windows is None else windows:
        return f'"{path}"' if re.search(r"[\s&()^;,']", path) else path
    return shlex.quote(path)


def fill(command: str, place, windows: bool | None = None) -> str:
    """The command with `{repo}`, `{qa_root}` and `{tmp}` filled in: `place(name, rest)` is the path of one, where
    `rest` is what follows it in its word. The path is quoted where it stands in no quotes already, so a space in
    it ends no word: no repro of a project under `My Work/` had ever run (2026-12-24)."""
    windows = os.name == "nt" if windows is None else windows

    def path(m) -> str:
        return str(place(m[1], re.sub("['\"]", "", _REST.match(m.string, m.end())[0])))

    def word(m) -> str:                                # `cmd` starts a program with quotes around its whole word alone
        said = _PLACE.sub(path, m[0])
        return said if said == m[0] or re.search("['\"]", m[0]) else quoted(said, windows)

    if windows:
        return _WORD.sub(word, command)
    bare = _outside_quotes(command)
    return _PLACE.sub(lambda m: quoted(path(m), windows) if bare[m.start()] == "{" else path(m), command)


_SHAPES = ("one interpreter call: `python -c \"…\"`, `python` on a script in the QA root or "
           "the checkout, or `pytest`; for JavaScript `node -e \"…\"`, `node` on a script, `node --test`, "
           "or the project's own vitest, jest, mocha or tsx; with no shell, so no `&&`, `;`, `|`, `>` or `$(…)`. "
           "The environment and the `node_modules` installed in the project's checkout are there: a repro "
           "installs nothing")


def shape_note(finding, qa_root, repo=None) -> str:
    """What a tester reads as it writes `finding` when the harness will not replay its repro
    unattended, or "" when it will, or there is no repro to judge.

    `verdict-facts` and `verdict-finalize` replay a repro only in the shapes above, and said
    so only in the replay record, after the run: the tester learnt it once nothing could be
    rewritten. With no checkout known, a script's location is not judged."""
    repro = finding.get("repro") if isinstance(finding, dict) else None
    if not (isinstance(repro, dict) and isinstance(repro.get("command"), str)
            and repro["command"].strip()):
        return ""
    qa_root = Path(qa_root)
    tree = Path(repo) if repo else qa_root
    places = {"repo": tree, "qa_root": qa_root, "tmp": qa_root / "tmp"}
    command = fill(repro["command"], lambda name, rest: places[name])
    where = str(repro.get("cwd") or "repo")
    cwd = qa_root if where == "qa_root" else (tree if where == "repo" else tree / where)
    command, install = node_shape.without_install(command)
    argv, _, why = unattended_argv(command, tree, qa_root, cwd)
    if install and argv and repo and not any((folder / "node_modules").is_dir() for folder in (cwd, tree)):
        argv, why = None, node_shape.NOT_INSTALLED
    if argv is not None or (not repo and why.startswith("the script")):
        return ""
    return (f"{finding.get('id') or 'this finding'}'s repro will not be replayed unattended "
            f"({why}). The harness replays a repro by itself only as {_SHAPES}. `{{repo}}`, "
            f"`{{qa_root}}` and `{TMP}`, an empty directory of the repro's own, are filled in. "
            "Rewrite it in that shape if the defect allows. If not, leave it: a person running "
            "`verdict-replay` still runs it as written.")
