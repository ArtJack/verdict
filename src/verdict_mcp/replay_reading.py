"""What one run of a finding's `repro` says when it does not show the defect: that the defect is
gone, or nothing at all.

"Not reproduced" closes a finding as a verified fix, and it used to mean only that the exit code
or the text did not match. On 2026-11-01 a function in one of the maintainer's branches lost a
parameter: seven probes of seven findings stopped on the same `TypeError`, and the record says
all seven were fixed and measured. A skipped test, a renamed file and a missing fixture read the
same way (2026-12-22). So the reading is earned: the command ran to its own end, and the defect
was not there. Anything else is `could not run`, which closes nothing and verifies nothing.
"""
from __future__ import annotations

import ast
import re
import shlex
import sys
from pathlib import Path

try:
    from .facts_suite import _counts, _summary_line
    from .repro_shape import _program
except ImportError:  # executed as a bare script
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from facts_suite import _counts, _summary_line
    from repro_shape import _program

TRACEBACK = "Traceback (most recent call last)"
TEST_RUNNERS = ("pytest", "unittest")
_ASSIGNS = re.compile(r"[A-Za-z_][A-Za-z0-9_]*=")
_FRAME = re.compile(r'^  File "([^"]+)", line \d+', re.M)
_IN_A_SHELL = re.compile(r"(?:^|[\s;&|/])(pytest)(?=\s|$)|-m\s*(pytest|unittest)\b")


def test_runner(argv) -> str:
    """The test runner a command starts, or "". A list is the argv the harness runs by itself;
    a string is a person's command, which a shell reads."""
    if isinstance(argv, str):
        m = _IN_A_SHELL.search(argv)
        return (m.group(1) or m.group(2)) if m else ""
    words = [str(w) for w in argv]
    while words and (_ASSIGNS.match(words[0]) or Path(words[0]).name == "env"):
        words = words[1:]                                  # `env A=1 pytest …` starts pytest
    if not words:
        return ""
    name = Path(words[0]).name.lower()
    name = name[:-4] if name.endswith(".exe") else name
    if name == "pytest":
        return name
    kind, value = _program(words)
    return value if kind == "-m" and value in TEST_RUNNERS else ""


def test_counts(argv, out: str, err: str) -> dict:
    """How many tests a repro's own runner passed, failed and skipped; {} for a plain program."""
    return _counts(out + "\n" + err)[0] if test_runner(argv) else {}


def unfinished(argv, expect: dict, returncode: int, out: str, err: str) -> str:
    """Why a run that did not show the defect says nothing about it, or "" when it does."""
    runner = test_runner(argv)
    if runner:
        counts = test_counts(argv, out, err)
        if returncode == 0 and counts.get("passed") \
                and not (counts.get("failed") or counts.get("errors")):
            return ""
        return (f"{runner} did not end with a passing test (exit {returncode}: "
                f"{_summary_line(out + chr(10) + err)[:100] or 'it printed nothing'})")
    said = next((line.strip() for line in reversed(err.splitlines()) if line.strip()), "")
    if TRACEBACK in err:
        return "" if _own_check_failed(argv, expect, said, err) else f"it stopped on another error ({said[:140]})"
    if returncode == 0:
        return ""
    # A probe may say "not shown" with an exit code of its own, 3 where 0 shows the defect. 1 and
    # 2 are also what an interpreter ends on when it cannot go on, so they count when silent.
    if (expect or {"exit": 0}).get("exit") in (0, None) and 0 < returncode < 126 \
            and (returncode > 2 or not said):
        return ""
    return (f"it ended with exit {returncode}{f' ({said[:140]})' if said else ''}, which does not "
            "say that the defect is gone")


def _own_check_failed(argv, expect: dict, said: str, err: str) -> bool:
    """Whether a probe that asserts the defect and expects exit 0, the first shape a tester is
    taught (`python -c "…; assert …"`), got to that assertion and it did not hold. Only when it is
    the probe's one `assert`: of two, the first may be what the probe needs, not what it checks."""
    if not said.startswith("AssertionError") or set(expect or {}) - {"exit"} \
            or (expect or {}).get("exit") not in (0, None):
        return False
    frames = _FRAME.findall(err[err.rindex(TRACEBACK):])
    if not frames or frames[-1] != frames[0]:          # raised in the code the probe called
        return False
    try:
        kind, code = _program(shlex.split(argv) if isinstance(argv, str) else [str(w) for w in argv])
        source = code if kind == "-c" else Path(frames[0]).read_text(encoding="utf-8")
        return sum(isinstance(node, ast.Assert) for node in ast.walk(ast.parse(source))) == 1
    except (OSError, ValueError, SyntaxError):         # no shape this can read: nothing is said
        return False


def errors_alone(expect: dict, counts: dict) -> bool:
    """A test runner that met `expect` on its exit code while no test failed: a fixture or an
    import broke, and exit 1 says so with the same number a failing test does."""
    return bool(counts.get("errors")) and not counts.get("failed") \
        and expect.get("exit") not in (0, None) \
        and not ({"stdout_contains", "stderr_contains"} & set(expect))


def fewer_tests(before: dict, after: dict) -> str:
    """Why two readings of a test runner did not look at the same tests, or ""."""
    ran = sum(int(before.get(k) or 0) for k in ("passed", "failed", "errors"))
    passed = int(after.get("passed") or 0)
    return (f"{ran} test(s) ran at the previous commit and only {passed} passed at HEAD"
            if passed < ran else "")
