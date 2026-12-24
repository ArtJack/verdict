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
    from .gate_tools import _own_words, _runner, _runs_no_test
    from .repro_shape import _ENV_ASSIGN, _outside_quotes, _split
    from .script_line import builds, shell_line
    from .second_try import second_try
    from .suite_closes import BUILD_TOOL
except ImportError:  # executed as a bare script
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from gate_tools import _own_words, _runner, _runs_no_test
    from repro_shape import _ENV_ASSIGN, _outside_quotes, _split
    from script_line import builds, shell_line
    from second_try import second_try
    from suite_closes import BUILD_TOOL

# The shell a command may hold and still be read as steps: `&&`, `||`, `;`, a redirection, and a group of steps
# with no pipe and no `||` in it.
_JOIN = re.compile(r"&&|\|\||;")
_GROUP = re.compile(r"(?:^|(?<=&&)|(?<=\|\|)|(?<=[;(]))\s*(\([^()|`\n]*\))")
_REDIRECTED = re.compile(r"\d*>{1,2}\s*(?:&\d|[^\s;&|()<>`]+)")
_MORE_SHELL = re.compile(r"[&|`()<>\n]|(?:^|\s)#")
_COMMENT = re.compile(r"(?<![^\s;])(?<!\\\s)#")
_SETS = ("env", "cross-env", "time")                   # what sets the environment of the step after it
_UNKNOWN = ["?"]                                       # a step nobody can see into
_NOTHING = ["true"]                                    # one that is known to run no test
_GIVES_UP = re.compile(r"false|exit(?: (?:[1-9]\d?|\$\?))?")
# What a gate says between two tries of its command. A shell that traces its commands (`set -x`) says it twice.
_NEXT_TRY = "verdict: that try did not end 0 and the command goes on to the next"
_ITS_WORD = re.compile(rf"(?<!echo ){re.escape(_NEXT_TRY)}")


def _cut(command: str, joins) -> list[str]:
    """What stands before, between and after the `joins`."""
    edges = [0, *(edge for m in joins for edge in m.span()), len(command)]
    return [command[a:b].strip() for a, b in zip(edges[::2], edges[1::2])]


def _to_its_end(command: str) -> str:
    """A command without the comment and the `;` it closes with, which are none of its steps. A second line may
    follow a comment, and `cmd` knows neither."""
    if os.name == "nt" or "\n" in command.strip():
        return command
    bare = _outside_quotes(command)
    said = command[:next((m.start() for m in _COMMENT.finditer(command) if bare[m.start()] == "#"), None)].rstrip()
    closes = bare[:len(said)]
    return said[:-1].rstrip() if closes.endswith(";") and not closes.endswith(";;") else said


def _steps(command: str) -> list[tuple[str, list[str]]]:
    """`a && b || c` as [("", a), ("&&", b), ("||", c)], each in words without its redirections; [] for a
    line with more of the shell in it: a pipe, `&`, a second line. `(cd web && a)` is what `sh -c` would be given."""
    command = _to_its_end(command)
    bare = _outside_quotes(command)                    # as long as the command: a place in it is one in both
    while m := _GROUP.search(bare):
        bare = f"{bare[:m.start(1)]}{'_' * len(m[1])}{bare[m.end():]}"
    for m in _REDIRECTED.finditer(bare):
        bare, command = (s[:m.start()] + " " * len(m.group(0)) + s[m.end():] for s in (bare, command))
    if _MORE_SHELL.search(_JOIN.sub("  ", bare)):
        return []
    joins = list(_JOIN.finditer(bare))
    try:
        return [(join, ["sh", "-c", step[1:-1]] if step.startswith("(") else _split(step))
                for join, step in zip(["", *(m.group(0) for m in joins)], _cut(command, joins))]
    except ValueError:                                 # a quote nobody closed
        return []


def _without_exits(steps: list[tuple[str, list[str]]]) -> list[tuple[str, list[str]]]:
    """The steps without each `|| exit 1`: the command ends 0 only when the step before it did, and what stands after
    a `;` there runs only then."""
    out, left = [], False
    for join, words in steps:
        said = " ".join(words)
        if join == "||" and _GIVES_UP.fullmatch(said):
            left = said != "false"
            continue
        out.append(("&&" if left and join == ";" else join, words))
        left = False
    return out


def _walked(line: str, at: Path | None) -> list[tuple[str, list[str], Path | None]]:
    """The steps of a line from the first that may run a test, each with the folder it runs in, None where nobody
    knows it. A `;` hides nothing of a `cd` or an install."""
    steps = []
    for join, words in _without_exits(_steps(line)):
        steps.append((join, words, at))
        if at and words[:1] == ["cd"]:
            at = at / words[1] if len(words) == 2 else None
    while len(steps) > 1 and _runs_no_test(steps[0][1]) and steps[1][0] != "||":
        steps = steps[1:]
    return steps


def _opened(words: list[str], folder: Path | None, deep: int = 5) -> list[list[str]]:
    """A step as the steps it comes to: a package's script is a chain of its own (`script_line.py`)."""
    before = list(takewhile(lambda word: _ENV_ASSIGN.match(word) or word in _SETS, words))
    handed = shell_line(words[len(before):], folder) if deep and folder else None
    if handed is None:
        return [words]
    if builds(words[len(before):], folder):
        return [_NOTHING]
    steps = _walked(*handed)
    if not steps or {join for join, *_ in steps[1:]} - {"&&"}:
        return [_UNKNOWN]
    return [each for _, step, at in steps for each in _opened([*before, *step], at, deep - 1)]


def _tries_again(first: list[list[str]], again: list[list[str]]) -> str:
    """What a chain is to the one before it, step for step: "again", "failed" or "", as `second_try` says."""
    each = [second_try(a, b, runner, _own_words(a)) if (runner := _runner(a)) else "again" if a == b else ""
            for a, b in zip(first, again)] if len(first) == len(again) else [""]
    return "" if "" in each else "failed" if "failed" in each else "again"


def _runners(steps: list[list[str]]) -> set:
    """The runners a chain starts, or none when one of its steps is something else that may run tests."""
    found = {_runner(words) for words in steps if len(steps) == 1 or not _runs_no_test(words)}
    return set() if "" in found else found


def worth(command: str, folder=None) -> tuple[set, str]:
    """The runners whose own word a 0 from this command is, none when nobody can tell, and what its `||`
    does: "again" when every step starts the same tests, "failed" when one starts only those that had
    failed, "" when it is something else. The scripts it names are read in `folder`, where it runs."""
    steps = [(join, words, _opened(words, at))
             for join, words, at in _walked(command, Path(folder) if folder else None)]
    joins = {join for join, *_ in steps[1:]}
    if not steps or ";" in joins:
        return set(), ""
    if "||" not in joins:
        return _runners([words for *_, opened in steps for words in opened]), ""
    (_, said, first), *others = steps
    runners = _runners(first)
    each = [_tries_again(first, opened) if runners else "again" if words == said else "" for _, words, opened in others]
    if joins != {"||"} or "" in each:
        return set(), ""
    return runners, "failed" if "failed" in each else "again"


def ends_on_its_word(command: str, folder=None) -> bool:
    """Whether a 0 from this command is the last word of a runner it names, and nothing its output says counts."""
    runners, _ = worth(command, folder)
    return bool(runners) and BUILD_TOOL not in runners


def each_try(command: str, again: str) -> list[str]:
    """The tries of a command that `worth` says tries `again`, or the whole of any other."""
    if not again:
        return [command]
    command = _to_its_end(command)
    return _cut(command, re.finditer(r"\|\|", _outside_quotes(command)))


def marked(command: str, again: str) -> str:
    """The command as a gate runs it. Before each try after the first it says so, on both streams."""
    first, *others = each_try(command, again)
    start, then, end = ("(", "& ", ")") if os.name == "nt" else ("{ ", "; ", "; }")
    says = [f">&2 echo {_NEXT_TRY}", f"echo {_NEXT_TRY}"]
    return " || ".join([first, *(start + then.join([*says, step]) + end for step in others)])


def tries(again: str, stdout: str, stderr: str) -> list[str]:
    """What each try of a `marked` command printed, or the whole of any other's output."""
    if not again:
        return [stdout + stderr]
    return [out + err for out, err in zip_longest(_ITS_WORD.split(stdout), _ITS_WORD.split(stderr), fillvalue="")]
