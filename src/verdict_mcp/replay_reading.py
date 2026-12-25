"""What one run of a finding's `repro` says when it does not show the defect: that the defect is
gone, or nothing at all.

"Not reproduced" closes a finding as a verified fix, and it used to mean only that the exit code
or the text did not match. On 2026-11-01 a function in one of the maintainer's branches lost a
parameter: seven probes of seven findings stopped on the same `TypeError`, and the record says
all seven were fixed and measured. A skipped test, a renamed file and a missing fixture read the
same way (2026-12-22). So the reading is earned: the command ran to its own end, and the defect
was not there. Anything else is `could not run`, which closes nothing and verifies nothing.

For a test runner its own end is a test that passed, and a runner is not always called one: Django's
`manage.py test` over a test somebody had skipped closed a live Critical as a verified fix
(VERDICT-F-98). So a run is also known by its last words. What Node and its runners say is read in
`node_reading.py`.
"""
from __future__ import annotations

import ast
import re
import shlex
import sys
from pathlib import Path

try:
    from . import node_reading
    from .facts_suite import _counts, _summary_line
    from .repro_shape import _program
except ImportError:  # executed as a bare script
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import node_reading
    from facts_suite import _counts, _summary_line
    from repro_shape import _program

TRACEBACK = "Traceback (most recent call last)"
TEXTS = {"stdout_contains", "stderr_contains"}
TEST_RUNNERS = ("pytest", "unittest", "doctest")
DJANGO = "manage.py test"
_ASSIGNS = re.compile(r"[A-Za-z_][A-Za-z0-9_]*=")
_FRAME = re.compile(r'^  File "([^"]+)", line \d+', re.M)
# `/x/.venv/bin/python: No module named pytest`: the interpreter speaks, and not the program.
_NO_MODULE = re.compile(r"(?i)(?!\w+Error: )[^\n]*(?:python|pypy)[\w.]*(?:\.exe)?: "
                        r"((?:Error while finding module specification for [^\n]*)?No module named '?([\w.]*\w)[^\n]*)$")
_DASH_M = re.compile(r"\s-[A-Za-z]*m\s*([\w.]+)")
# A frame of a traceback, and the source lines Python repeats under it.
_ECHO = re.compile(r'^(  File "[^"\n]+", line \d+.*\n)((?:    .*(?:\n|\Z))+)', re.M)
_ASSERTS = re.compile(r"(?:^|[;:])\s*(?:assert\b|self\.(?:assert|fail))")
_IN_A_SHELL = re.compile(r"(?:^|[\s;&|/])(pytest)(?=\s|$)|-m\s*(pytest|unittest|doctest)\b|\b(manage\.py test)\b")
# How unittest, with Django's line after it, and pytest end what they print.
_LAST_WORDS = re.compile(
    r"^(?:Ran \d+ tests? in [\d.]+s\s+(?:OK|FAILED|NO TESTS RAN)\b.*(?:\nDestroying test database.*)*"
    r"|=* ?(?:no tests ran|\d+ (?:passed|failed|errors?|skipped|deselected|xfailed|xpassed)\b.*) in [\d.]+s.*)\s*\Z",
    re.M)


def said_on_stderr(text: str, err: str) -> bool:
    """Whether a program said `text`, and not only its source. A traceback repeats the line it stopped
    on, and since Python 3.13 the whole program of a `python -c`: `import shop; assert …, "charged
    twice"` printed "charged twice" when shop could not be imported, and read as the defect on every
    commit. A repeated line counts when it holds the assertion that failed, and no other."""
    if text in _ECHO.sub(r"\1", err):
        return True
    return any(text in frame[2] and len(_ASSERTS.findall(frame[2])) == 1
               and err.startswith("AssertionError", frame.end()) for frame in _ECHO.finditer(err))


def past_the_environment(words: list) -> list:
    """`env A=1 pytest …` starts pytest."""
    while words and (_ASSIGNS.match(words[0]) or Path(words[0]).name == "env"):
        words = words[1:]
    return words


def test_runner(argv) -> str:
    """The test runner a command starts, or "". A list is the argv the harness runs by itself;
    a string is a person's command, which a shell reads."""
    if isinstance(argv, str):
        m = _IN_A_SHELL.search(argv)
        return m.group(m.lastindex) if m else node_reading.runner(argv)
    words = past_the_environment([str(w) for w in argv])
    if not words or node_reading.of_node(words):
        return node_reading.runner(words) if words else ""
    name = Path(words[0]).name.lower()
    name = name[:-4] if name.endswith(".exe") else name
    if name == "pytest":
        return name
    kind, value = _program(words)
    if kind == "script" and Path(value).name == "manage.py":
        return DJANGO if words[words.index(value) + 1:][:1] == ["test"] else ""
    return value if kind == "-m" and value in TEST_RUNNERS else ""


def test_run(argv, returncode: int, out: str, err: str, cwd=None) -> tuple[str, dict]:
    """The test runner a repro ran, and how many tests passed, failed and were skipped; ("", {}) for a
    plain program. `python tests/test_a.py` and a project's own `runtests.py` run tests as well, and
    say so in their last words, with the exit code that goes with them. A probe that runs some tests
    and then prints or returns what it makes of them speaks for itself. `cwd`: where it ran, for a runner
    that names its files from there."""
    named = test_runner(argv)
    if on_node := named if named in node_reading.NAMES else "" if named else node_reading.closing_runner(out, err):
        return named or "its test run", node_reading.counts(on_node, returncode, out, err, cwd)
    counts = _counts(out + "\n" + err, returncode)[0]
    if named:
        return named, counts
    if _LAST_WORDS.search(out) or _LAST_WORDS.search(err):
        bad = counts.get("failed") or counts.get("errors")
        if returncode == 0 or (bad and returncode in (1, 2)) or (returncode == 5 and not counts.get("passed")):
            return "its test run", counts
    return "", {}


SILENT = ("it ended with exit 0 and printed nothing, and Node ends so too when what a script waits for never comes: "
          "print what was measured, right or wrong")


def unfinished(argv, expect: dict, returncode: int, out: str, err: str, cwd=None) -> str:
    """Why a run that did not show the defect says nothing about it, or "" when it does."""
    runner, counts = test_run(argv, returncode, out, err, cwd)
    if runner:
        if returncode == 0 and counts.get("passed") \
                and not (counts.get("failed") or counts.get("errors")):
            return ""
        if runner in node_reading.NAMES or node_reading.closing_runner(out, err):
            said = node_reading.summary(counts)
        else:
            said = _summary_line(out + "\n" + err)[:100] or "it printed nothing"
        if counts.get("skipped") and "skipped" not in said:      # unittest says it a line further down
            said += f", {counts['skipped']} skipped"
        return f"{runner} did not end with a passing test (exit {returncode}: {said})"
    said = next((line.strip() for line in reversed(err.splitlines()) if line.strip()), "")
    if on_node := node_reading.of_node(argv):
        said = node_reading.last_word(err)
        if error := node_reading.crashed(returncode, out, err):
            return f"it stopped on another error ({error[:140]})"
    elif TRACEBACK in err:
        return "" if _own_check_failed(argv, expect, said, err) else f"it stopped on another error ({said[:140]})"
    if returncode == 0:
        return SILENT if on_node and node_reading.own_script(argv) and node_reading.silent(out, err) else ""
    # A probe may say "not shown" with an exit code of its own, 3 where 0 shows the defect. 1 and
    # 2 are also what an interpreter ends on when it cannot go on, so they count when silent.
    if (expect or {"exit": 0}).get("exit") in (0, None) and 0 < returncode < 126 \
            and (node_reading.own_exit(returncode, err) if on_node else returncode > 2 or not said):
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


def no_module(argv, returncode: int, err: str) -> str:
    """Python's word on the `-m` of a command that it does not have, or "". It ends with 1 then, as a failing test
    does: `python -m pytest` in an environment without pytest read as the defect on every commit, the fixed one too.
    A `-m` that the project's own code starts, on a package nobody declared, may well be the defect."""
    said = err.strip().rpartition("\n")[2]
    m = _NO_MODULE.match(said) if returncode == 1 and TRACEBACK not in err else None
    asked = _DASH_M.findall(argv if isinstance(argv, str) else " ".join(map(str, argv)))
    return m[1] if m and any(f"{name}.".startswith(f"{m[2]}.") or m[2] == f"{name}.__main__" for name in asked) else ""


def errors_alone(expect: dict, counts: dict) -> bool:
    """A test runner that met `expect` on its exit code while no test failed: a fixture or an
    import broke, and exit 1 says so with the same number a failing test does."""
    return bool(counts.get("errors")) and not counts.get("failed") \
        and expect.get("exit") not in (0, None) \
        and not TEXTS & set(expect)


def nothing_ran(expect: dict, runner: str, counts: dict) -> bool:
    """A test run that met `expect` on its exit code while it ran no test: each was skipped, or, where the runner
    ends such a run with 0 as Node does, none has the name that was asked for."""
    return bool(runner) and not any(counts.get(key) for key in ("passed", "failed", "errors")) \
        and bool(counts.get("skipped") or runner not in (*TEST_RUNNERS, DJANGO)) and not TEXTS & set(expect or {})


def fewer_tests(before: dict, after: dict) -> str:
    """Why two readings of a test runner did not look at the same tests, or "": the one that had failed may
    have been skipped, and another one passed."""
    ran = sum(int(before.get(k) or 0) for k in ("passed", "failed", "errors"))
    passed = int(after.get("passed") or 0)
    return f"only {passed} of its {ran} tests passed" if passed < ran else ""
