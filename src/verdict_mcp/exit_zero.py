"""What a command that ended 0 leaves out: the tests its own runner counted as failed.

`verdict-facts` reads a gate's result off its exit code, and that code is not always the runner's.
`pytest -q | tail -5` ends with tail's, and `… || true` with none, so a red suite was recorded as
`suite: pass` beside `failed: 1` (2026-12-22). Nor is a failed test always the last word on it:
`jest || jest --onlyFailures` ends 0 because the tests that failed passed when they ran again, and
that was recorded as a red suite (VERDICT-F-100).
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

try:
    from .facts_suite import _ANSI, _DIALECTS, _PARTS
except ImportError:  # executed as a bare script
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from facts_suite import _ANSI, _DIALECTS, _PARTS

# Runners whose summary closes the run, so a second summary is a second run. Not cargo and dotnet,
# which print one for each binary or project of the same run, nor `go test -v`, counted by the line.
_ONE_A_RUN = ("node", "unittest", "phpunit", "rspec", "vitest", "jest", "pytest")
# Not surefire, whose first line is one class of many, and not gotestsum, which counts a test that
# failed once and passed when it was tried again.
_READ = (*_ONE_A_RUN, "cargo", "dotnet", "go test -v")
# The ones whose summary is more than one line.
_OVER_LINES = ("node", "unittest")
# The line a summary is, where the dialect's signature only tells the runner: an example named "reads
# 3 examples" is listed after rspec's own summary, and a log line can say "3 failed".
_SUMMARY = {"vitest": re.compile(r"(?m)^[ \t]*Tests\s+.*\(\d+\)"),
            "rspec": re.compile(r"(?m)^\d+ examples?, \d+ failures?\b"),
            "pytest": re.compile(r"(?m)^[= ]*\d+ [a-z]+(?:, \d+ [a-z]+)* in \d+(?:\.\d+)?s\b")}
# A test file that could not be loaded, which these three count beside their tests: jest and vitest on
# the line above. The other runners count it as a test in error.
_UNLOADED = {"jest": re.compile(r"(?m)^Test Suites:.*?(\d+) failed"),
             "vitest": re.compile(r"(?m)^[ \t]*Test Files\s+.*?(\d+) failed"),
             "rspec": re.compile(r"(\d+) errors? occurred outside of examples")}


def _bad(row: dict) -> int:
    return row.get("failed", 0) + row.get("errors", 0)


def _ran(row: dict) -> int:
    return row.get("collected", sum(row.get(k, 0) for k in _PARTS)) - row.get("skipped", 0)


def summaries(output: str, dialect: str | None) -> list[dict]:
    """The counts of each summary this runner printed, in order. What a command prints after a
    summary of one line ("2 failures to connect") is no part of it."""
    text = _ANSI.sub("", output or "") + "\n"
    found = {}
    for signature, name, fields in _DIALECTS:
        for m in _SUMMARY.get(name, signature).finditer(text) if name == dialect else ():
            found[text.rfind("\n", 0, m.start()) + 1] = fields
    starts, rows = sorted(found), []
    for start, following in zip(starts, [*starts[1:], len(text)]):
        said = text[start:following if dialect in _OVER_LINES else text.index("\n", start)]
        row = {field: int(m.group(1)) for field, pattern in found[start].items()
               if (m := pattern.search(said))}
        above = text[text.rfind("\n", 0, max(start - 1, 0)) + 1:start]
        # A file with a failed test in it is counted as failed too, and the test says it already.
        if dialect in _UNLOADED and not _bad(row) and (m := _UNLOADED[dialect].search(above + said)):
            row["errors"] = int(m.group(1))
        rows.append(row)
    return rows


def behind_zero(returncode, counts: dict, dialect: str | None, output: str) -> dict:
    """What a gate that ended 0 has to say of its own tests, as keys of its record: `exit_hidden`
    when tests failed and the exit code was lost (the gate is red); `failed_first` when they failed and
    a later run in the same command had none (it is green, and no unqualified `pass` stands over it).

    A second summary is a retry only where it has room for every test that failed before it: after
    `jest a; jest b`, forty red tests are not settled by twelve green ones."""
    if returncode != 0 or not (dialect in _READ or str(dialect).startswith("report/")):
        return {}
    said = summaries(output, dialect)
    # The gate's own counts are the last word for pytest, and a failure nothing above explains.
    if _bad(counts) and (dialect == "pytest" or not any(map(_bad, said))):
        said = [counts]
    red = [i for i, row in enumerate(said) if _bad(row)]
    if not red:
        return {}
    bad = ", ".join(f"{said[red[0]][k]} {k}" for k in ("failed", "errors") if said[red[0]].get(k))
    after = [*said[1:], {}]                             # nothing ran after the last one
    if dialect in _ONE_A_RUN and all(_bad(said[i]) <= _ran(after[i]) for i in red):
        return {"failed_first": f"the runner counted {bad}, and none when it ran again in the same command: a "
                                "flaky test, or another suite after a red one whose exit code was lost"}
    return {"exit_hidden": f"the command ended 0 and its runner counted {bad}: a pipe, `|| true`, a later "
                           "command or a wrapper hid the runner's exit code"}
