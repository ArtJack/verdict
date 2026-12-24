"""What a command that ended 0 leaves out: the tests its own runner counted as failed.

`verdict-facts` reads a gate's result off its exit code, and that code is not always the runner's.
"""
from __future__ import annotations


# Runners whose summary closes the run, so a failure in it is the run's last word. Not surefire,
# whose first line is one class of many, and not gotestsum, which counts a test that failed once
# and passed when it was tried again.
_CLOSING = ("node", "unittest", "phpunit", "rspec", "cargo", "dotnet", "vitest", "jest", "pytest",
            "go test -v")


def hidden_failure(returncode, counts: dict, dialect: str | None) -> str | None:
    """Why a command that ended 0 is a failure all the same: its own runner counted tests that
    did not pass. `pytest -q | tail -5` ends with tail's exit code, and `… || true` with none, so
    a red suite was recorded as `suite: pass` beside `failed: 1` (2026-12-22)."""
    if returncode != 0 or not (dialect in _CLOSING or str(dialect).startswith("report/")):
        return None
    bad = [f"{counts[k]} {k}" for k in ("failed", "errors") if counts.get(k)]
    return (f"the command ended 0 and its runner counted {', '.join(bad)}: a pipe, `|| true` or a "
            "wrapper hid the runner's exit code") if bad else None
