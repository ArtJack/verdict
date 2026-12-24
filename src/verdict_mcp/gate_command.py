"""A gate's command, read as the shell reads it: which runners it starts itself, so that its exit code is
theirs, and whether it tries the same tests again.

Split out of exit_zero.py as a pure move.
"""
from __future__ import annotations

import os
import re
import sys
from itertools import zip_longest
from pathlib import Path

try:
    from .repro_shape import _ENV_ASSIGN, _outside_quotes, _program, _split
    from .suite_summary import _GO
except ImportError:  # executed as a bare script
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from repro_shape import _ENV_ASSIGN, _outside_quotes, _program, _split
    from suite_summary import _GO

# The shell a command may hold and still be read as steps: `&&`, `||`, `;` and a redirection.
_JOIN = re.compile(r"&&|\|\||;")
_REDIRECTED = re.compile(r"\d*>{1,2}\s*(?:&\d|[^\s;&|()<>`]+)")
_MORE_SHELL = re.compile(r"[&|`()<>\n]|(?:^|\s)#")
_QUIET = ("cd", "echo", "export", "mkdir", "rm", "set")                  # steps that run no test
# The runners a step can start itself, by the dialect each prints, what may stand before one, and the
# options there that take the next word.
_NAMED = {"pytest": "pytest", "py.test": "pytest", "jest": "jest", "vitest": "vitest", "rspec": "rspec",
          "phpunit": "phpunit"}
_TOLD = {"cargo": "cargo", "dotnet": "dotnet", "go": _GO}                               # `cargo test`
_THROUGH = tuple(map(str.split, (
    "uv run", "poetry run", "pipenv run", "pdm run", "hatch run", "coverage run -m", "bundle exec", "npm exec --",
    "npm exec", "npx", "pnpm exec", "pnpm", "yarn run", "yarn", "bunx")))
_TAKES_A_WORD = ("--with", "--group", "--only-group", "--extra", "--python", "--package", "--project",
                 "--directory", "--env-file", "-p", "--import", "--require", "-r", "--loader")
# What two tries of the same tests may differ in: how the run looks or is spread, a run of only the tests
# that failed, one that stops at a failure. Any other word may pick other tests.
_LOOKS = re.compile(r"-[qvs]+|-r\w+|-n\w+|-i|--(?:ff|failed-first|runInBand|verbose|silent|no-cov|cov-append|"
                    r"no-build|no-header|(?:tb|color|durations)=\w+)")
_ONLY_FAILED = re.compile(r"--lf|--last-failed|--onlyFailures|--only-failures|-f")
_STOPS_EARLY = re.compile(r"-[qvs]*x[qvs]*|-b|--(?:exitfirst|maxfail=\d+|bail(?:=\d+)?|stop-on-\w+)|--?fail-?fast")
# What a gate says between two tries of its command.
_NEXT_TRY = "verdict: that try did not end 0 and the command goes on to the next"


def _cut(command: str, joins) -> list[str]:
    """What stands before, between and after the `joins`."""
    edges = [0, *(edge for m in joins for edge in m.span()), len(command)]
    return [command[a:b].strip() for a, b in zip(edges[::2], edges[1::2])]


def _steps(command: str) -> list[tuple[str, list[str]]]:
    """`a && b || c` as [("", a), ("&&", b), ("||", c)], each in words without its redirections; [] for a
    line with more of the shell in it: a pipe, `&`, a group, a second line."""
    bare = _outside_quotes(command)                    # as long as the command: a place in it is one in both
    for m in _REDIRECTED.finditer(bare):
        bare, command = (s[:m.start()] + " " * len(m.group(0)) + s[m.end():] for s in (bare, command))
    if _MORE_SHELL.search(_JOIN.sub("  ", bare)):
        return []
    joins = list(_JOIN.finditer(bare))
    try:
        return [(join, _split(step)) for join, step in zip(["", *(m.group(0) for m in joins)], _cut(command, joins))]
    except ValueError:                                 # a quote nobody closed
        return []


def _past_options(words: list[str], wanted) -> list[str]:
    """The words from the first place `wanted` accepts, when only options stand before it, else []."""
    while words and not wanted(words):
        if not words[0].startswith("-"):
            return []
        words = words[2 if words[0] in _TAKES_A_WORD else 1:]
    return words


def _names_runner(words: list[str]) -> str:
    name = Path(words[0]).name.lower().split(".exe")[0]
    if name in _TOLD:
        return _TOLD[name] if words[1:2] == ["test"] else ""
    if name in ("node", "tsx"):
        return "node" if _past_options(words[1:], lambda rest: rest[0] == "--test") else ""
    kind, module = _program(words) if name.startswith(("python", "pypy")) else ("", "")
    return module if kind == "-m" and module in ("pytest", "unittest") else _NAMED.get(name, "")


def _runner(words: list[str]) -> str:
    """The dialect of the runner a step starts itself, so that its exit code is the runner's, or ""."""
    while words and (_ENV_ASSIGN.match(words[0]) or words[0] == "env"):
        words = words[1:]
    for through in _THROUGH:
        if words[:len(through)] == through:
            words = words[len(through):]
            if through[0] == "pnpm" and words[:1] and words[0].startswith("-"):
                return ""                              # `pnpm -r --no-bail`: many packages, one exit code
            words = _past_options(words, _names_runner)
    return _names_runner(words) if words else ""


def _runs_no_test(words: list[str]) -> bool:
    return bool(words) and (words[0] in _QUIET or (
        words[0] in ("source", ".") and Path(words[-1]).name.startswith("activate")))


def _same_tests(first: list[str], again: list[str]) -> bool:
    """Whether a second try leaves out no test of the first. After a run that stopped at a failure, one
    of what failed does."""
    def kept(words: list[str]) -> list[str]:
        rest = iter(words)
        return [w for w in rest if not any(p.fullmatch(w) for p in (_LOOKS, _ONLY_FAILED, _STOPS_EARLY))
                and not (w == "-n" and next(rest, ""))]                      # `-n 4`
    return first == again or (kept(first) == kept(again) and not (
        any(map(_STOPS_EARLY.fullmatch, first)) and any(map(_ONLY_FAILED.fullmatch, again))))


def _worth(command: str) -> tuple[set, str]:
    """The runners whose own word a 0 from this command is, none when nobody can tell, and what its `||`
    does: "again" when every step starts the same tests, "failed" when one starts only those that had
    failed, "" when it is something else."""
    steps = _steps(command)
    while len(steps) > 1 and _runs_no_test(steps[0][1]) and steps[1][0] != "||":
        steps = steps[1:]
    joins = {join for join, _ in steps[1:]}
    if not steps or ";" in joins:
        return set(), ""
    if "||" not in joins:
        runners = {_runner(words) for _, words in steps if len(steps) == 1 or not _runs_no_test(words)}
        return (set() if "" in runners else runners), ""
    (_, first), *others = steps
    runner = _runner(first)
    if joins != {"||"} or not all(_same_tests(first, words) if runner else words == first for _, words in others):
        return set(), ""
    narrow = runner and any(_ONLY_FAILED.fullmatch(word) for _, words in others for word in words)
    return {runner} - {""}, "failed" if narrow else "again"


def marked(command: str) -> str:
    """The command as a gate runs it. Before each try after the first it says so, on both streams."""
    if not _worth(command)[1]:
        return command
    first, *others = _cut(command, re.finditer(r"\|\|", _outside_quotes(command)))
    start, then, end = ("(", "& ", ")") if os.name == "nt" else ("{ ", "; ", "; }")
    says = [f">&2 echo {_NEXT_TRY}", f"echo {_NEXT_TRY}"]
    return " || ".join([first, *(start + then.join([*says, step]) + end for step in others)])


def tries(command: str, stdout: str, stderr: str) -> list[str]:
    """What each try of a `marked` command printed, or the whole of any other's output."""
    if not _worth(command)[1]:
        return [stdout + stderr]
    return [out + err for out, err in zip_longest(stdout.split(_NEXT_TRY), stderr.split(_NEXT_TRY), fillvalue="")]
