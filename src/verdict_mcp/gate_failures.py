"""What a red gate said: which tests failed, and the errors that came back most often.

A red gate reached the record as its counts and one summary line. On 2026-12-09 second-brain's
nightly recorded "1 failed, 529 passed, 1 warning, 22 errors" and nothing more, and the cause,
`OSError: [Errno 24] Too many open files` under launchd's limit of 256 open files, was found
only by running the suite again by hand. These are read from the gate's own output and kept
beside its counts (`gates.<name>.failures`), so the record says why a night went red.

Only what a runner prints in a fixed shape is read: pytest's short summary and its `E` lines,
and Go's `--- FAIL:` lines. Anything else gives None, and the counts still stand. The record
may be committed by a team, so every string is cleaned first: no checkout path, no home
directory, no address, nothing credential-shaped.
"""
from __future__ import annotations

import os
import re
import sys
from collections import Counter
from pathlib import Path

try:
    from .hygiene_scrub import _scrub
except ImportError:  # executed as a bare script
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from hygiene_scrub import _scrub

MAX_TESTS = 10
MAX_ERRORS = 3
MAX_CHARS = 160

_ANSI = re.compile(r"\x1b\[[0-9;]*m")
# pytest's short summary, on by default (`-r fE`): `FAILED tests/a.py::t - …`, `ERROR tests/b.py`.
_PYTEST_ID = re.compile(r"^(?:FAILED|ERROR) (\S+)", re.M)
# Go: `--- FAIL: TestName (0.00s)`, indented for a subtest.
_GO_ID = re.compile(r"^\s*--- FAIL: (\S+)", re.M)
# pytest's `E   ` lines that name an exception, in full: the short summary cuts its message to
# the terminal's width, and a gate has no terminal (80 columns).
_PYTEST_E = re.compile(r"^E\s+((?:[A-Za-z_]\w*\.)*[A-Z]\w*(?:Error|Exception|Exit|Failure|Interrupt)"
                       r"\b.*?)\s*$", re.M)
# Folded before counting: 22 errors that differ only in the file they could not open are one.
_QUOTED = re.compile(r"'[^'\n]*'|\"[^\"\n]*\"")
_IPV4 = re.compile(r"\b(?:\d{1,3}\.){3}\d{1,3}\b")


def _clean(text: str, repo: str | None) -> str:
    """A string as the record may hold it."""
    if repo:
        text = text.replace(repo.rstrip("/") + "/", "").replace(repo, ".")
    home = os.path.expanduser("~")
    if home and home != "/":
        text = text.replace(home, "~")
    return _scrub(_IPV4.sub("<address>", text))[:MAX_CHARS]


def failures(output: str, repo: str | Path | None = None) -> dict | None:
    """The tests a red gate named as failing (at most MAX_TESTS, and how many in all) and its
    most frequent errors (at most MAX_ERRORS, each with its count). None when the output
    names neither: a runner this does not read, or a gate that is not a test suite."""
    text = _ANSI.sub("", output or "")
    where = str(repo) if repo else None
    ids = list(dict.fromkeys(_PYTEST_ID.findall(text) + _GO_ID.findall(text)))
    errors = Counter(_clean(_QUOTED.sub("'…'", e), where) for e in _PYTEST_E.findall(text))
    if not ids and not errors:
        return None
    return {"tests": [_clean(t, where) for t in ids[:MAX_TESTS]], "tests_total": len(ids),
            "errors": [{"error": e, "count": n} for e, n in errors.most_common(MAX_ERRORS)]}


def most_common_error(gates: dict) -> str | None:
    """The error the red gates printed most often, or None: for a sentence, not a table."""
    best: tuple[int, str] | None = None
    for gate in gates.values():
        if not isinstance(gate, dict) or gate.get("result") != "fail":
            continue
        for row in (gate.get("failures") or {}).get("errors") or []:
            if best is None or row.get("count", 0) > best[0]:
                best = (row.get("count", 0), str(row.get("error") or ""))
    return best[1] if best and best[1] else None


def failure_lines(gates: dict) -> list[str]:
    """One report line per red gate that named its failures."""
    out = []
    for name, gate in gates.items():
        if not isinstance(gate, dict) or gate.get("result") != "fail" or not gate.get("failures"):
            continue
        found = gate["failures"]
        tests = found.get("tests") or []
        total = found.get("tests_total", len(tests))
        line = f"- `{name}` failed"
        if tests:
            shown = ", ".join(f"`{t}`" for t in tests[:3])
            line += f": {total} failing test{'' if total == 1 else 's'}, e.g. {shown}"
        errors = found.get("errors") or []
        if errors:
            line += (f"; most often ({errors[0].get('count')}×) `{errors[0].get('error')}`")
        out.append(line)
    return out
