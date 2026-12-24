"""A gate's command, read as the shell reads it: which runners it starts itself, so that its exit code is
theirs, and whether it tries the same tests again.
"""
from __future__ import annotations

import os
import re
import sys
from itertools import takewhile, zip_longest
from pathlib import Path

try:
    from .gate_tools import _runner, _runs_no_test
    from .repro_shape import _ENV_ASSIGN, _outside_quotes, _split
    from .script_line import shell_line
    from .second_try import _ONLY_FAILED, _same_tests
except ImportError:  # executed as a bare script
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from gate_tools import _runner, _runs_no_test
    from repro_shape import _ENV_ASSIGN, _outside_quotes, _split
    from script_line import shell_line
    from second_try import _ONLY_FAILED, _same_tests

# The shell a command may hold and still be read as steps: `&&`, `||`, `;` and a redirection.
_JOIN = re.compile(r"&&|\|\||;")
_REDIRECTED = re.compile(r"\d*>{1,2}\s*(?:&\d|[^\s;&|()<>`]+)")
_MORE_SHELL = re.compile(r"[&|`()<>\n]|(?:^|\s)#")
_SETS = ("env", "cross-env", "time")                   # what sets the environment of the step after it
_UNKNOWN = ["?"]                                       # a step nobody can see into
# What a gate says between two tries of its command. A shell that traces its commands (`set -x`) says it twice.
_NEXT_TRY = "verdict: that try did not end 0 and the command goes on to the next"
_ITS_WORD = re.compile(rf"(?<!echo ){re.escape(_NEXT_TRY)}")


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


def _opened(words: list[str], folder: Path, deep: int = 5) -> list[list[str]]:
    """A step as the steps it comes to: a package's script is a chain of its own (`script_line.py`)."""
    before = list(takewhile(lambda word: _ENV_ASSIGN.match(word) or word in _SETS, words))
    handed = shell_line(words[len(before):], folder) if deep else None
    if handed is None:
        return [words]
    steps = _steps(handed[0])
    if not steps or {join for join, _ in steps[1:]} - {"&&"}:
        return [_UNKNOWN]
    return [each for _, step in steps for each in _opened([*before, *step], handed[1], deep - 1)]


def _tries_again(first: list[list[str]], again: list[list[str]]) -> bool:
    """Whether a chain is another one's second try: step for step, its runners on the same tests."""
    return len(first) == len(again) and all(
        _same_tests(a, b) if _runner(a) else a == b for a, b in zip(first, again))


def _runners(steps: list[list[str]]) -> set:
    """The runners a chain starts, or none when one of its steps is something else that may run tests."""
    found = {_runner(words) for words in steps if len(steps) == 1 or not _runs_no_test(words)}
    return set() if "" in found else found


def worth(command: str, folder=None) -> tuple[set, str]:
    """The runners whose own word a 0 from this command is, none when nobody can tell, and what its `||`
    does: "again" when every step starts the same tests, "failed" when one starts only those that had
    failed, "" when it is something else. The scripts it names are read in `folder`, where it runs."""
    steps, at = [], Path(folder) if folder else None
    for join, words in _steps(command):
        if at and words[:1] == ["cd"]:
            at = at / words[1] if len(words) == 2 else None
        steps.append((join, words, _opened(words, at) if at else [words]))
    while len(steps) > 1 and _runs_no_test(steps[0][1]) and steps[1][0] != "||":
        steps = steps[1:]
    joins = {join for join, *_ in steps[1:]}
    if not steps or ";" in joins:
        return set(), ""
    if "||" not in joins:
        return _runners([words for *_, opened in steps for words in opened]), ""
    (_, said, first), *others = steps
    runners = _runners(first)
    if joins != {"||"} or not all(_tries_again(first, opened) if runners else words == said
                                  for _, words, opened in others):
        return set(), ""
    narrow = runners and any(_ONLY_FAILED.fullmatch(word) for *_, opened in others for words in opened
                             if _runner(words) for word in words)
    return runners, "failed" if narrow else "again"


def marked(command: str, again: str) -> str:
    """The command as a gate runs it. Before each try after the first it says so, on both streams."""
    if not again:
        return command
    first, *others = _cut(command, re.finditer(r"\|\|", _outside_quotes(command)))
    start, then, end = ("(", "& ", ")") if os.name == "nt" else ("{ ", "; ", "; }")
    says = [f">&2 echo {_NEXT_TRY}", f"echo {_NEXT_TRY}"]
    return " || ".join([first, *(start + then.join([*says, step]) + end for step in others)])


def tries(again: str, stdout: str, stderr: str) -> list[str]:
    """What each try of a `marked` command printed, or the whole of any other's output."""
    if not again:
        return [stdout + stderr]
    return [out + err for out, err in zip_longest(_ITS_WORD.split(stdout), _ITS_WORD.split(stderr), fillvalue="")]
