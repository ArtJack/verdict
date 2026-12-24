"""The summaries in a command's output, each read as strictly as its runner sets it: a log can say
"3 failed", and so can the title of a test that passed.

Split out of exit_zero.py as a pure move.
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

try:
    from .facts_suite import _ANSI, _DIALECTS, _PARTS, _counts
    from .tally import PYTEST_CLOSES, is_tally
except ImportError:  # executed as a bare script
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from facts_suite import _ANSI, _DIALECTS, _PARTS, _counts
    from tally import PYTEST_CLOSES, is_tally

_GO = "go test -v"
# The line each runner's summary is, as strictly as the runner prints it: a log can say "3 failed", and an
# example named "reads 3 examples" is listed after rspec's own summary.
_SUMMARY = {name: re.compile(rf"(?m)^{line}") for name, line in {
    "node": r"(?:# |ℹ )tests \d+[ \t]*$",
    "unittest": r"Ran \d+ tests? in ",
    # A module's result. The lines before it are one test class each, and close on the class's time.
    "surefire": r"(?:\[\w+\] )?Tests run: \d+, Failures: \d+, Errors: \d+, Skipped: \d+(?:, Flakes: \d+)?[ \t]*$",
    "phpunit": r"(?:Tests: \d+, Assertions: \d+|OK \(\d+ tests?, )",
    "rspec": r"\d+ examples?, \d+ failures?\b",
    "cargo": r"test result: (?:ok|FAILED)\. ",
    "dotnet": r"[ \t]*(?:Passed|Failed|Skipped)![ \t]+- Failed:[ \t]*\d",
    "vitest": r"[ \t]*Tests[ \t]+.*\(\d+\)",
    "jest": r"Tests:[ \t].*\b\d+ total\b",
    "pytest": PYTEST_CLOSES,
    # It prints no totals: a line for each test that failed, and one for each package after its own.
    _GO: r"(?:--- FAIL: \S+ \(\d|FAIL[ \t]+\S+[ \t]+(?:\d|\[\w+ failed\])|ok[ \t]+\S+[ \t]+(?:\d|\(cached\)))",
}.items()}
# The ones whose summary is more than one line.
_OVER_LINES = ("node", "unittest", "vitest")
# gotestsum shows a test that failed as `go test` printed it, and may have run it again since.
_GOTESTSUM = re.compile(r"(?m)^DONE \d+ (?:runs?|tests?)\b")
# What stands beside the failed tests of a red run, by the name it gets here. Where it is a test file with
# failed tests in it, the tests say it already.
_BESIDE = {"jest": {"files not loaded": r"(?m)^Test Suites:.*?(\d+) failed"},
           "vitest": {"files not loaded": r"(?m)^[ \t]*Test Files\s+.*?(\d+) failed",
                      "errors outside the tests": r"(?m)^[ \t]*Errors[ \t]+(\d+) errors?[ \t]*$"},
           "rspec": {"errors outside the tests": r"(\d+) errors? occurred outside of examples"},
           "unittest": {"unexpected successes": r"(?m)^FAILED \(.*?unexpected successes=(\d+)"}}
_TESTS = ("failed", "errors")
_WRONG = (*_TESTS, "files not loaded", "errors outside the tests", "unexpected successes")


def _bad(row: dict) -> int:
    return sum(row.get(k, 0) for k in _WRONG)


def _ran(row: dict) -> int:
    return row.get("collected", sum(row.get(k, 0) for k in _PARTS)) - row.get("skipped", 0)


def _read(name: str, said: str) -> dict:
    """The counts in one summary of the runner `name`."""
    fields = next((f for sign, of, f in _DIALECTS if of == name and sign.search(said)), {})
    return {field: int(m.group(1)) for field, pattern in fields.items() if (m := pattern.search(said))}


def _summaries(output: str) -> list[tuple[str, dict]]:
    """The runner and the counts of each summary in the output, in order: one for each package of Go's.
    What a command prints after a summary of one line ("2 failures to connect") is no part of it."""
    text = _ANSI.sub("", output or "") + "\n"
    ran_again = bool(_GOTESTSUM.search(text))
    found = {m.start(): name for name, line in _SUMMARY.items() if name != _GO or not ran_again
             for m in line.finditer(text)}
    starts, rows, failed = sorted(found), [], 0
    for start, following in zip(starts, [*starts[1:], len(text)]):
        name = found[start]
        said = text[start:following if name in _OVER_LINES else text.index("\n", start)]
        if said.startswith("--- FAIL"):                # its package's own line comes after it
            failed += 1
            continue
        if name == _GO:
            rows.append((name, {"passed": 1} if said.startswith("ok") else {"failed": failed or 1}))
            failed = 0
            continue
        row = _read(name, said)
        above = text[text.rfind("\n", 0, max(start - 1, 0)) + 1:start]
        if not _bad(row):
            row.update({what: int(m.group(1)) for what, pattern in _BESIDE.get(name, {}).items()
                        if (m := re.search(pattern, above + said))})
        rows.append((name, row))
    return [*rows, (_GO, {"failed": failed})] if failed else rows


def _said(output: str, runners: set) -> list[tuple[str, dict]]:
    """What the output says of its tests: each summary of the `runners` the command names. Where it names
    none, every summary, and each line that tallies tests in the words of no runner or behind a label,
    `@shop/api:test: Tests: 1 failed, 2 passed, 3 total`."""
    rows = [(name, row) for name, row in _summaries(output) if not runners or name in runners]
    if runners:
        return rows
    rows += [("", _read("pytest", line)) for line in _ANSI.sub("", output).splitlines() if is_tally(line)]
    counts, dialect = _counts(output, 0)               # JUnit 4's console says `Tests run: 3,  Failures: 1`
    if dialect in _SUMMARY and dialect not in (_GO, "pytest", *dict(rows)) and "passed" in counts:
        rows.append((dialect, counts))
    return rows
