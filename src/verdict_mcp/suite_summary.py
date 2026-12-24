"""What a command's output says of its tests: the closes its runners set there (`suite_closes.py`).

A tool that runs many packages prints each one's lines behind its name, `api-1  | 1 failed in 0.12s`, and mixes
them with another's. So the output is read as it is, and then each name's own lines with the name taken off,
twice over: turbo in a container sets two names.
"""
from __future__ import annotations

import re
import sys
from bisect import bisect_right
from itertools import accumulate, chain
from pathlib import Path

try:
    from .facts_suite import _ANSI, _PARTS
    from .suite_closes import (BUILD, BUILD_TOOL, ENDED_RED, ENDED_WELL, GO, NOT_LOADED, ONE_CLASS, OUTSIDE,
                               RED_RUN, TAP, UNDECIDED, UNEXPECTED, closes)
    from .suite_column import failures_between_lines
    from .suite_doubt import may_count_failures
    from .tally import is_tally
except ImportError:  # executed as a bare script
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from facts_suite import _ANSI, _PARTS
    from suite_closes import (BUILD, BUILD_TOOL, ENDED_RED, ENDED_WELL, GO, NOT_LOADED, ONE_CLASS, OUTSIDE,
                              RED_RUN, TAP, UNDECIDED, UNEXPECTED, closes)
    from suite_column import failures_between_lines
    from suite_doubt import may_count_failures
    from tally import is_tally

# A name before a line, and the one space after it: the line may begin with more of its own. The first two are a
# tool's; the others stand before a line of anybody's log as well, so there one line does not make a name.
_LABEL = re.compile(r"(?:\d\d:\d\d:\d\d )?([\w@./:-]+ +\|)(?: |$)"         # `api-1  | `: docker compose, foreman, moon
                    r"|(#\d+) [\d.]+ "                                     # `#12 3.456 `: docker build
                    r"|(\[[^\]\n]+\]:?) "                                  # `[api] `: concurrently, npm-run-all, yarn
                    r"|([\w@./-]+(?::[\w.:-]+| [\w.:-]+)?): ")             # `api:test: `, `web test: `, `@shop/api: `
_A_TOOL_S = (1, 2)
_DEEP = 2
_LONGEST = 500                                                             # no runner closes with a longer line
_RED = re.compile(r"(?i)fail|error")
_TESTS = ("failed", "errors")
# What stands beside the failed tests of a red run. Where it is a test file with failed tests in it, the tests
# say it already.
_BESIDE = (NOT_LOADED, OUTSIDE, UNEXPECTED, RED_RUN)
_WRONG = (*_TESTS, *_BESIDE)
# Whose lines say how the tests of these lines ended, where they stand in one output.
_SAID_BY = {GO: "gotestsum", TAP: "node", ONE_CLASS: "surefire"}
# Whose runs a tool's own last word is about, and how many of them it says there were. Tox starts any runner.
_ANY = "any runner"
_SPEAKS_FOR = {BUILD: "gradle", "xcodebuild": "swift", "gotestsum": "gotestsum", "dotnet": "dotnet", "tox": _ANY}
_TIMES = re.compile(r"(\d+) (?:runs|attempts)\b")


def _bad(row: dict) -> int:
    return sum(row.get(k, 0) for k in _WRONG)


def _ran(row: dict) -> int:
    return row.get("collected", sum(row.get(k, 0) for k in _PARTS)) - row.get("skipped", 0) + row.get("subtests", 0)


def _each_name(lines: list[str]) -> list[list[tuple[int, str]]]:
    """The lines with their numbers, as they are and then under each name before them without it."""
    level, out = {(): list(enumerate(lines))}, []
    for _ in range(_DEEP + 1):
        out += level.values()
        inside: dict = {}
        for names, own in level.items():
            for n, line in own:
                if m := _LABEL.match(line):
                    inside.setdefault((*names, (m.lastindex, m[m.lastindex])), []).append((n, line[m.end():]))
        level = {names: own for names, own in inside.items() if len(own) > 1 or names[-1][0] in _A_TOOL_S}
    return out


def _of_one(found: list[tuple[str, str, dict]]) -> list[tuple[str, str, dict]]:
    """What one output's closes come to: `go test` and TAP say what failed line by line, and nothing at the end."""
    rows, failed, own = [], 0, {name for name, _, _ in found}
    planned = any(name == TAP and "collected" in row for name, _, row in found)
    for name, said, row in found:
        if _SAID_BY.get(name) in own:
            continue
        if name == GO and said.startswith("---"):      # its package's own line comes after it
            failed += 1
            continue
        if name == GO:                                 # a package that is red and names no test did not build
            row, failed = ({"failed": failed} if failed and row.get("errors") else row), 0
        if name == TAP and "collected" in row:
            row = {what: sum(each.get(what, 0) for of, _, each in found if of == TAP) for what in ("passed", "failed")}
        elif name == TAP:                              # one result: the plan's line has it, or nobody can tell
            if planned or not row.get("failed"):
                continue
            row = {UNDECIDED: 1}
        if any(row.get(k) for k in _TESTS):
            row = {what: n for what, n in row.items() if what not in _BESIDE}
        rows.append((name, said, row))
    return _spoken_for([*rows, (GO, "--- FAIL", {"failed": failed})] if failed else rows)


def _spoken_for(rows: list[tuple[str, str, dict]]) -> list[tuple[str, str, dict]]:
    """The rows, with nothing decided in the red ones a tool ended well over: it ran the tests that failed again
    itself, or it was told to go on, and it does not say which."""
    out, over = [], dict.fromkeys(_SPEAKS_FOR.values(), 0)
    for name, said, row in reversed(rows):
        if row.get(ENDED_WELL) or row.get(ENDED_RED):
            runs = int(m[1]) if (m := _TIMES.search(said)) else len(rows)
            over[_SPEAKS_FOR[name]] = 0 if row.get(ENDED_RED) else runs - (name == "gotestsum")
            row = {what: n for what, n in row.items() if what not in (ENDED_WELL, ENDED_RED)}
        elif whose := next((of for of in (name, _ANY) if over.get(of)), ""):
            over[whose] -= 1
            row = {UNDECIDED: bad} if (bad := _bad(row)) else row
        if name != BUILD:                              # which says nothing of tests
            out.append((name, said, row))
    return out[::-1]


def _closes(output: str, named: bool) -> tuple[list[tuple[str, str, dict]], list[list[str | None]]]:
    """(the closes in this output, each read once, its lines with None for one of a close): as it is when its runner
    is `named`, else under each name before its lines too."""
    lines = [line if len(line) <= _LONGEST else "" for line in _ANSI.sub("", output or "").splitlines()]
    rows, taken, each_name = [], set(), [list(enumerate(lines))] if named else _each_name(lines)
    for own in each_name:
        begins, found = [0, *accumulate(len(line) + 1 for _, line in own)], []
        for at, name, said, row in closes("\n".join(line for _, line in own)):
            first = bisect_right(begins, at) - 1
            numbers = {n for n, _ in own[first:first + said.count("\n") + 1]}
            if not numbers & taken:
                taken |= numbers
                found.append((name, said, row))
        rows += _of_one(found)
    return rows, [[None if n in taken else line for n, line in own] for own in each_name]


def said_of_tests(output: str, runners=()) -> tuple[list[tuple[str, dict]], str]:
    """(the runner and the counts of each close in this output, the last words that may count failed tests as well).
    Where the command names its `runners`, only theirs, and no other line is a word against them. Whose tests a build
    tool started nobody knows, and there no line is a word against it but a runner's."""
    named = bool(runners) and BUILD_TOOL not in runners
    rows, each_name = _closes(output, named)
    if named:
        return [(name, row) for name, _, row in rows if name in runners], ""
    undecided = (said for _, said, row in reversed(rows) if row.get(UNDECIDED))
    alone, together = filter(_doubt, filter(None, reversed(each_name[0]))), map(failures_between_lines, each_name)
    said = undecided if runners else chain(alone, together, undecided)
    return [(name, row) for name, _, row in rows], next(filter(None, said), "")


def _doubt(line: str) -> bool:
    """Whether a line, or what stands behind a name in it, may count tests that failed: in words of its own, or
    in a runner's, behind a name that no second line has."""
    forms = [line]
    while len(forms) <= _DEEP and (m := _LABEL.match(forms[-1])):
        forms.append(forms[-1][m.end():])
    return may_count_failures(forms) or bool(len(forms) > 1 and _RED.search(line)) and any(
        _bad(row) for form in forms[1:] for *_, row in closes(form))


def ran_tests(output: str) -> bool:
    """Whether a command that printed this ran tests, whoever counted them."""
    return bool(_closes(output, False)[0]) or any(map(is_tally, _ANSI.sub("", output or "").splitlines()))
