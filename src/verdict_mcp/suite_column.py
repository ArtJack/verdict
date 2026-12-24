"""Tests counted one line at a time, or as a share: `Passed: 8` over `Failed: 2`, and `18/20 tests passed`.

A script that runs a project's tests and counts them itself often ends like this, and so do hurl, tap-spec, Octave
and pytest-sugar. No line of it says enough alone: `Failed: 2` may be what the code under test logged of some
links. Behind an exit code that was lost such a suite was recorded as `suite: pass` with nothing said (2026-12-24).
So lines that hold one count each are read together, by the rules a single line is read by (`suite_doubt.py`).
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

try:
    from .suite_doubt import _A_TEST, in_other_words, tallies_a_failure
    from .tally import _COUNTED, _SAID, _TESTS, is_tally
except ImportError:  # executed as a bare script
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from suite_doubt import _A_TEST, in_other_words, tallies_a_failure
    from tally import _COUNTED, _SAID, _TESTS, is_tally

# One count and nothing else, whatever is drawn around it: `Tests failed: 2`, `✗ 1 failed`, `| FAIL | 2 |`.
_ALONE = re.compile(rf"[^\w\n]*(?:([a-z]+(?: [a-z]+){{0,3}})[ \t:=|.│–—-]+(\d+)(?: {_A_TEST})?"
                    r"|(\d+)[ \t]+([a-z]+(?:\(s\))?(?: [a-z]+){0,3}))(?:/\d+)?(?: *\(\d+(?:\.\d+)?%\))?\W*")
_HOW_THEY_ENDED = _COUNTED - _TESTS - {"total", "of"}
# A share of the tests, before the word that says they passed or after it.
_OF = r"(\d+) ?(?:/|of|out of) ?(\d+)"
_PASSED = r"(?:pass(?:ed|ing)?|ok|succeeded|successful)"
_SHARE = re.compile(rf"\b{_OF}(?: (?:test )?{_A_TEST}\)?)?(?: (?:have|has|were|are))? {_PASSED}\b"
                    rf"|\b{_PASSED}[ \t]*:?[ \t]+{_OF}\b(?: {_A_TEST}\b)?")
_NOT_RUN = re.compile(r"skip|ignor|pending|todo|disabled|excluded|filtered|deselected|not run")


def _counted_alone(line: str) -> str | None:
    """The count a line holds and nothing else, `Tests failed: 2` as `2 failed`: "" where it is not one of tests,
    None for any other line."""
    if not re.search(r"\w", line):
        return ""
    if not (m := _ALONE.fullmatch(line.lower())):
        return None
    n, *words = in_other_words(f"{m[2] or m[3]} {m[1] or m[4]}").split()
    if not set(words) <= _SAID or not set(words) & _COUNTED:
        return ""
    ended = (word for word in words if word in _HOW_THEY_ENDED)
    return f"{n} {next(ended, 'tests' if set(words) & _TESTS else 'total')}"


def _in_a_column(lines: list[str | None]) -> str:
    """The last run of lines that hold one count each and say together that tests failed."""
    last, run = "", []
    for line in [*lines, None]:
        count = None if line is None else _counted_alone(line)
        if count:
            run.append((count, line))
        elif count is None:
            counts = [count for count, _ in run]
            if len({count.split()[1] for count in counts}) > 1 and tallies_a_failure(", ".join(counts)):
                last = ", ".join(line.strip() for _, line in run)
            run = []
    return last


def _in_a_share(lines: list[str | None]) -> str:
    """The last line that says how many of the tests passed, when that is not all of them and it does not say that
    some were left out. Before it a runner may have counted up: `1/20 tests passed`, `2/20 tests passed`."""
    for line in filter(None, reversed(lines)):
        words = line.lower()
        if m := _SHARE.search(words):
            some, every = (int(n) for n in m.groups() if n)
            if is_tally(f"{words[:m.start()]}{some} passed, {every - some} failed, {every} tests{words[m.end():]}"):
                return line if some < every and not _NOT_RUN.search(words) else ""
    return ""


def failures_between_lines(lines: list[str | None]) -> str:
    """What these lines say together of tests that failed, or "". None stands for a line that somebody has read."""
    return _in_a_column(lines) or _in_a_share(lines)
