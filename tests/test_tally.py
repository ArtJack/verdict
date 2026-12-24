"""Which lines of output tally tests, and which only hold a number beside the same words.

A green suite read as a red gate because a test was called "locks the account after 3 failed logins", or
because the code under test logged "import finished: 8 loaded, 2 failed" (review of 0.97.0, 2026-12-23).
"""

import subprocess
import sys
import time

import pytest

from test_green_pass import behind
from verdict_mcp.facts_suite import _counts
from verdict_mcp.facts_verify import _classify
from verdict_mcp.gates_run import run_gates
from verdict_mcp.replay_reading import test_run as reading_of
from verdict_mcp.tally import is_tally

TITLE = "locks the account after 3 failed logins"
LOGGED = "import finished: 8 loaded, 2 failed"
TALLIES = {
    "pytest": ["1 failed, 5 passed in 0.30s", "= 1 failed, 2 passed, 1 quarantined in 0.20s =", "2 errors in 0.31s",
               "1 failed, 2 passed, 1 quarantined in 0.20s", "  1 passed, 1 warning in 0.01s", "1 failed in 0.30s",
               "=== 1 failed in 75.32s (0:01:15) ===", "2 failed in 100000.12s (1 day, 3:46:40)",
               "1 failed in 0.12 seconds"],
    "Playwright": ["  2 passed (3.2s)"],
    "Jest": ["Tests:       1 failed, 2 passed, 3 total"],
    "behind a label": ["@shop/api:test: Tests:       1 failed, 2 passed, 3 total", "e2e: 2 failed, 30 passed",
                       "@shop/api:test: Tests:       2 failed, 2 total", "[0] Tests: 1 failed, 2 passed, 3 total",
                       "packages/api test:       Tests  1 failed | 2 passed (3)", "sync finished: 2 failed, 8 passed",
                       "api-1  | 1 failed, 5 passed in 0.30s", "Test Files  1 failed (1)"],
    "nextest": ["Summary [   0.008s] 2 tests run: 1 passed, 1 failed, 0 skipped"],
    "Gradle": ["2 tests completed, 1 failed"],
    "Deno": ["FAILED | 1 passed | 1 failed (12ms)", "ok | 1 passed | 0 failed (12ms)"],
    "Pest": ["Tests:    1 failed, 1 passed (2 assertions)"],
    "Cypress": ["✖  1 of 1 failed (100%)    00:01    2    1    1    -    -"],
    "Cucumber": ["3 scenarios (1 failed, 2 passed)"],
    "somebody's own": ["Ran 12 tests: 10 passed, 2 failed", "2 failed, 30 passed", "2 failed, 1 error"]}


@pytest.mark.parametrize("line", [line for lines in TALLIES.values() for line in lines])
def test_a_tally_of_tests(line):
    assert is_tally(line)


@pytest.mark.parametrize("line", [
    # titles, as each runner prints them
    TITLE, f"✔ {TITLE}", "✔ 3 failed logins lock the account", f"✓  2 tests/a.spec.ts:9:1 › {TITLE} (1.4s)",
    f"00:01 +0: {TITLE}", f"* test {TITLE} (0.1ms) [L#4]", f"LoginTest > {TITLE} PASSED", f"{TITLE} ... ok",
    f"ok 1 {TITLE}", "✓ 1 failed (2 ms)", "✓ prints 1 failed, 2 passed", "ok 4 1 failed",
    "✓ report: 1 failed, 2 passed", "PASS 1 failed, 2 passed",
    "prints 1 failed, 2 passed", "tests/test_x.py::test_a[1 failed, 4 passed in 0.1s] PASSED",
    "retries 2 failed, keeps 3 passed",
    # what the code under test logs
    LOGGED, "sync: 2 failed, 8 sent", "10:01:02.000 [warning] batch 7: 2 failed, 8 sent",
    "import: 5 skipped, 2 failed", "import: 8 loaded, 2 passed, 1 failed", "session: 5 passed, 3 failed logins",
    "sync: 3 failed, 10 synced in 2.5s", "3 failed, 10 synced in 2.5s", "upload: 2 failed",
    "uploads: 2 failed, 8 total",
    "warning: 3 failed logins", "note: 1 failed download", "  1 failed upload", "health: 5 checks, 1 failed",
    # one count alone, and a checker's
    "1 failed", "2 passed", "    1 failed", "  1 failed", "  1 flaky", "  3 skipped", "1 failed in 0.3s", "1 error",
    "3 errors", "3 errors, 1 warning", "2 failures", "1 of 3",
    "Found 36 errors in 27 files (checked 90 source files)", "✖ 3 problems (1 error, 2 warnings)", "",
    "svelte-check found 2 errors and 1 warning", "All done: 12 passed", "failed", "3 of them"])
def test_a_line_that_only_holds_the_words(line):
    assert not is_tally(line)


@pytest.mark.parametrize("line", ["7" * 40_000, " " * 100_000, "7 " * 100_000 + "passed", "= 1 a" + " a" * 100_000],
                         ids=["digits", "spaces", "numbers", "words"])
def test_a_very_long_line_is_read_at_once(line):
    """A test that prints a number of forty thousand digits held the run up for eighteen seconds."""
    began = time.monotonic()
    assert not is_tally(line)
    assert time.monotonic() - began < 5


@pytest.mark.parametrize("much", ["7" * 60_000, "\n" * 150_000], ids=["digits", "empty lines"])
def test_a_gate_that_prints_much_is_read_at_once(much):
    """A search that begins again at each of them takes the square of their number."""
    began = time.monotonic()
    assert _counts(f"{much}\n3 passed in 0.10s\n", 0) == ({"passed": 3}, "pytest")
    assert _counts(f"{much}\n3 examples, 1 failure\n")[0] == {"collected": 3, "failed": 1, "passed": 2}
    assert time.monotonic() - began < 2


# ── a green suite stays green ────────────────────────────────────────────────

MOCHA = f"  login\n    ✔ {TITLE}\n\n\n  2 passing (4ms)\n"


@pytest.mark.parametrize("output", [
    MOCHA, f"  login\n    ✔ keeps the last batch: {LOGGED}\n\n  2 passing (4ms)\n", f"{LOGGED}\n  3 passing (9ms)\n",
    f"2 specs, 0 failures\n{TITLE}\n", f"✓ {TITLE} [0.10ms]\n\n 1 pass\n 0 fail\nRan 1 test across 1 file.\n",
    f"  {TITLE}\n    ✓ 1 failed (2 ms)\n\n  1 passing (3ms)\n", f"* test {TITLE} (0.1ms)\n\n1 test, 0 failures\n",
    f"LoginTest > {TITLE} PASSED\n\nBUILD SUCCESSFUL in 1s\n"])
def test_a_title_or_a_log_line_makes_no_green_suite_red(output, repo):
    """`npm test` over a green Mocha suite was a red gate: "1 failed" stood in a title."""
    for command in ("npm test", "npm test 2>&1 | tee out.txt", "npm test; echo done"):
        assert behind(output, command) == []
    got = gate_that_prints(output, repo)
    assert got["result"] == "pass" and "failures" not in got and not (got.get("counts") or {}).get("failed")


def gate_that_prints(output, repo):
    (repo / "out.txt").write_text(output, encoding="utf-8")
    show = f"\"{sys.executable}\" -c \"import sys; sys.stdout.buffer.write(open('out.txt', 'rb').read())\""
    return run_gates(repo, [("suite", show)])[0]["suite"]


def test_a_title_is_no_count_of_a_red_suite_behind_a_0(repo):
    got = gate_that_prints(MOCHA.replace("  2 passing (4ms)\n", "  1 passing (4ms)\n  1 failing\n"), repo)
    assert got["result"] == "fail" and "exit_hidden" in got and "counts" not in got


@pytest.mark.parametrize("output, counted", [
    (MOCHA, {}), (f"{LOGGED}\n5 passed in 0.10s\n", {"passed": 5}), (f"5 passed in 0.10s\n{LOGGED}\n", {"passed": 5}),
    (f"3 passed in 0.10s\n{TITLE}\n", {"passed": 3}), ("1 failed, 4 passed in 0.10s\n", {"passed": 4, "failed": 1}),
    # another tally after pytest's own is somebody else's
    ("5 passed in 0.10s\nhealth check: 1 passed, 2 failed\n", {"passed": 5}),
    ("health check: 1 passed, 2 failed\n", {"passed": 1, "failed": 2})])
def test_the_counts_are_of_the_line_that_tallies(output, counted):
    assert _counts(output, 0)[0] == counted


def test_a_red_exit_code_is_read_as_it_was():
    """There the suite is red already, and what is counted only says why."""
    assert _counts(MOCHA, 1)[0] == _counts(MOCHA)[0] == {"failed": 3}
    assert _counts(f"1 failed, 4 passed in 0.1s\n{LOGGED}\n", 1)[0] == {"passed": 4, "failed": 1}


@pytest.mark.parametrize("code, output, result", [
    (0, MOCHA, "pass"), (0, f"{LOGGED}\n1 passed in 0.10s\n", "pass"), (0, f"1 passed in 0.10s\n{LOGGED}\n", "pass"),
    (1, "1 failed in 0.10s\n", "fail"), (1, f"1 failed in 0.10s\n{LOGGED}\n", "fail")])
def test_a_cited_test_is_read_by_its_own_tally(code, output, result):
    """One whose title holds "3 failed" had failed, so its fix was never shown (review of 0.97.0)."""
    assert _classify(subprocess.CompletedProcess([], code, output, ""), output) == result


def test_a_repro_that_runs_tests_is_read_by_their_tally():
    assert reading_of(["pytest", "-q"], 0, f"1 passed in 0.10s\n{LOGGED}\n", "") == ("pytest", {"passed": 1})
    # `-qq` prints no tally, and what the code logged is none after a 0
    assert reading_of(["pytest", "-qq"], 0, f"{LOGGED}\n.   [100%]\n", "") == ("pytest", {})


# ── a red one behind a label is read ─────────────────────────────────────────

@pytest.mark.parametrize("output", [
    "@shop/api:test: Test Suites: 1 failed, 1 total\n@shop/api:test: Tests:       1 failed, 2 passed, 3 total\n"
    "@shop/web:test: Tests:       7 passed, 7 total\n",
    "packages/api test:  Test Files  1 failed (1)\npackages/api test:       Tests  1 failed | 2 passed (3)\n"
    "packages/web test:       Tests  7 passed (7)\n",
    "api-1  | 1 failed, 5 passed in 0.30s\nweb-1  | 7 passed in 0.20s\n",
    "  1 failed\n    [chromium] › tests/login.spec.ts:9:1 › locks the account ───\n  2 passed (3.2s)\n",
    "✖  1 of 2 failed (50%)    00:01    2    1    1    -    -\n",
    "FAILED | 1 passed | 1 failed (12ms)\n3 passed in 0.10s\n"],
    ids=["turbo", "pnpm -r", "docker compose", "playwright", "cypress", "deno, then pytest"])
def test_a_red_suite_behind_a_label_is_red(output):
    assert behind(output, "npm test 2>&1 | tee out.txt") == ["exit_hidden"]
    assert behind(output.replace("1 failed", "0 failed").replace("1 of 2", "0 of 2").replace("FAILED", "ok")) == []
