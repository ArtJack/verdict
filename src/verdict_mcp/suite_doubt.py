"""Which line may count tests that failed, though no runner known here sets it so (`suite_closes.py`).

`health check: 1 passed, 2 failed` is the last word of a suite in words of its own, or what the code under test
logged of some links, and nobody can tell which. Read as red it failed green suites, and read as nothing it let a
red one pass (2026-12-23). So it does neither: it takes the unqualified `pass`, and the gate says which line it
is and how to settle it (`exit_unsure`).

Such a line tallies tests (`tally.py`) in one of the ways a tally is written, `2 failed`, `Failed: 2` or `failed 2
of 9 tests`, and what failed in it is no zero; or it is what a build tool, a script or a runner says of failed
tests without a number. The line of a test that passed is neither, whatever its title says.
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

try:
    from .tally import is_tally
except ImportError:  # executed as a bare script
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from tally import is_tally

_HINT = re.compile(r"(?i)fail|error|broke|crash|interrupted|invalid|undefined|ambiguous|\bko\b")
_OF_A_PASS = re.compile(r"\s*(?:[✓✔√]|ok \d|PASS\b(?!: *\d+\b)|--- PASS|\[ +OK +\]|\* test |# )"
                        r"|.*(?: PASSED\b|\.\.\. ok\b)")
# `Failed: 2` and `failures=2`, but not the `web: 2` of `web: 2 failed, 9 passed`; `2 of 9 tests failed`; and
# `failed 2 tests`.
_NAMED_FIRST = re.compile(r"\b([a-z]+)[ \t]*[:=][ \t]*(\d+)(?![\w.])(?![ \t]+[a-z]+\b(?![ \t]*[:=]))")
_A_TEST = r"(?:tests?|specs?|scenarios?|examples?|cases?|checks?)"
_SHARE = re.compile(rf"\b(\d+)(?:/| of | out of )(\d+) {_A_TEST} failed\b")
_FAILED_FIRST = re.compile(rf"\bfail(?:ed|ing|ures?)[ \t]*:?[ \t]+(\d+)(?: of \d+)? {_A_TEST}\b")
_IN_OTHER_WORDS = tuple((re.compile(rf"(?:(?<=\d )|(?<=\d tests ))(?:{words})\b"), one) for words, one in (
    (r"(?:test )?cases?|checks?|test(?:\(s\)| methods?| functions?| files?)", "tests"),
    (r"pass|passes|passing|ok|success|success(?:es|ful|ful tests)|succeeded", "passed"),
    (r"fail|fails|failing|ko|broken|crashed|errored|invalid|undefined|ambiguous|unsuccessful", "failed"),
    (r"run|ran|tried|executed|completed?|done", "total")))
_FAILED = re.compile(rf"(?<![\w.])[1-9]\d*[ \t]+(?:(?:{_A_TEST}|suites?)[ \t]+)?"
                     r"(?:failed|failures?|errors?|interrupted)\b(?! as expected)")
_SAYS_SO = re.compile(
    r"\s*(?:npm (?:ERR!|error) +Test failed\b|\[?ELIFECYCLE\]? +Test failed\b"
    r"|g?make(?:\[\d+\])?: \*\*\* \[(?:[^\]]*[ /:._-])?(?:(?:tests?|specs?)(?:[._/-][^\]]*)?|check)\] Error \d"
    r"|FAILURES!+\s*$|FAILED \((?:failures|errors)=[1-9]|FAILED \S+\.py::\S"
    r"|ERROR \S*test\S*\.py(?:::\S+)?(?: - .*)?$|FAIL +\S+\.(?:[cm]?[jt]sx?|vue|svelte)\b"
    r"|(?:\[\w+\] |> )?There (?:are|were) (?:test failures|failing tests)\b|Overall result: Failed\b"
    r"|error: (?i:test(?: run)? failed)\b|(?i:\W*(?:some |the )?tests?(?: run| suite)? (?:ha(?:s|ve) )?failed\W*$))"
    r"|FAIL(?:ED|URE)?\W*$")


def may_count_failures(forms: list[str]) -> bool:
    """`forms`: the line as it is, and as it is without each name before it."""
    if not _HINT.search(forms[0]) or any(map(_OF_A_PASS.match, forms)):
        return False
    return any(map(_SAYS_SO.match, forms)) or "::" not in forms[0] and any(
        _tallies_a_failure(form.lower()) for form in forms)


def _tallies_a_failure(line: str) -> bool:
    line = _NAMED_FIRST.sub(r"\2 \1", line)
    line = _FAILED_FIRST.sub(r"\1 failed tests", _SHARE.sub(r"\1 failed, \2 tests", line))
    for others, one in _IN_OTHER_WORDS:
        line = others.sub(one, line)
    return bool(_FAILED.search(line)) and is_tally(line)
