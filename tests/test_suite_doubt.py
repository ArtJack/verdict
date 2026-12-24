"""A line that may count failed tests, on a gate that ended 0 by an exit code nobody can place.

`health check: 1 passed, 2 failed` made a green suite red where its code had logged it, and read as a log line it
let a red suite pass (third review of 0.97.0, 2026-12-23). Nobody can tell, and the gate says that.
"""

import json
import os
from pathlib import Path

import pytest

from conftest import judgment
from test_green_pass import PY, behind, finalize, says
from verdict_mcp.exit_zero import behind_zero
from verdict_mcp.gate_command import worth
from verdict_mcp.gates_run import run_gates
from verdict_mcp.green_pass import RULE, cap_unjudged
from verdict_mcp.harness import finalize_main
from verdict_mcp.report_render import render_report
from verdict_mcp.suite_summary import _WRONG, said_of_tests

LINE = "health check: 1 passed, 2 failed"
MAY = {
    "a tally": [LINE, "sync finished: 2 failed, 8 passed", "1 failed, 30 passed", "e2e: 2 failed, 30 passed",
                "10 tests, 2 failed", "Ran 12 tests: 10 passed, 2 failed", "3 suites failed, 5 passed",
                "8 passed 2 failed",
                "Results: 10 passed, 2 failed, 12 total", "uploads: 2 failed, 8 total", "12 run, 10 passed, 2 failed",
                "8 passed, 2 interrupted", "api-1  | 8 ok, 2 failed", "✘ 2 failed, 3 passed", "8 passed, 1 error",
                "──── FAILED in 0.53 seconds [ 1 FAILED  3 PASSED ] ────",                            # ward
                "  Ran 3 tests with 1 failures, 0 errors and 0 skipped in 0.001 seconds."],           # zope.testrunner
    "the number last": ["Passed: 8, Failed: 2", "PASSED: 8 FAILED: 2", "passed=8 failed=2", "FAIL: 2, PASS: 8",
                        "PASS: 8  FAIL: 2", "Total: 10, Passed: 8, Failed: 2", "Tests run: 12, Failures: 2",
                        "Failed tests: 2", "Failing tests: 2", "Test failures: 2", "Failed: 2 tests",
                        "Tests failed: 2", "Failed: 1. Passed: 2.", "failed-tests: 2, passed-tests: 8",
                        "tests_passed=8 tests_failed=2", "Passed:  8   Failed:  2",
                        "Done. PASS=4 WARN=0 ERROR=1 SKIP=0 NO-OP=0 TOTAL=5",                         # dbt
                        "FAILED: Cases: 3 Tried: 3 Errors: 0 Failures: 1 Skip:  0 Todo: 0 Timeouts: 0."],     # OUnit
    "a share": ["2 of 9 tests failed", "2/9 tests failed", "failed 1 of 3 tests", "1 test failed out of 3",
                "1 of 12 checks failed", "2 tests failed"],
    "in other words": ["5 ok, 1 fail", "5  ok, 1  fail", "5 ok, 1 ko", "5 tests passed, 1 broken",
                       "passing: 5, failing: 1",
                       "8 successful, 2 failed", "3 cases ok, 1 invalid", "health: 5 checks, 1 failed",
                       "Suites:   1 pass  1 fail  2 of 2 complete", "2 test(s) failed", "8 passed, 2 failed, 3 slow",
                       "3 tests, 1 crashed", "8 passed, 1 aborted", "8 passed, 1 timed out", "8 passed, 2 exceptions",
                       "2 Passed, 1 Failed, 0 Incomplete.", "8 passed, 1 failed, 2 warn(s), 4 filtered out",
                       "Tests: 1 passed, 1 failed, 0 skipped, 0 ignored, 0 filtered out",
                       "[====] Synthesis: Tested: 3 | Passing: 2 | Failing: 1 | Crashing: 0 "],       # Criterion
    "without a number": ["npm ERR! Test failed.  See above for more details.", " ELIFECYCLE  Test failed. See above.",
                         "[ELIFECYCLE] Test failed. See above for more details.",       # pnpm 11
                         "web:test: npm error Test failed.  See above for more details.", "make: *** [test] Error 1",
                         "make[1]: *** [Makefile:3: unit-tests] Error 2", "gmake: *** [Makefile:9: check] Error 2",
                         "FAILURES!", "FAILED (failures=1)", "FAILED tests/test_a.py::test_x - assert 1 == 2",
                         "[test] FAILED tests/test_a.py::test_x", "ERROR tests/test_a.py - ImportError: no",
                         " FAIL  src/a.test.ts > adds", "FAIL src/a.test.js", "[ERROR] There are test failures.",
                         "> There were failing tests. See the report at: file:///x", "Some tests failed.",
                         "Test Run Failed.", "Test Run Aborted.", "Some tests failed (see above)", "FAILED (2/10)",
                         "FAIL: 1/3", "make: *** [Makefile:3: test] Segmentation fault: 11",
                         "make: *** [test] Aborted", "The following tests FAILED:", "Errors while running CTest",
                         "Failed tests:", "[error] Failed tests:", "Failing tests:",
                         "ERROR: file or directory not found: tests/unit", "ERROR: not found: /w/test_a.py::test_x",
                         "error: could not compile `shop` (lib test) due to 1 previous error",
                         "[ERROR] COMPILATION ERROR : ",
                         "[ERROR] The forked VM terminated without properly saying goodbye. VM crash or",
                         '{"Time":"2026-12-24T10:11:12Z","Action":"fail","Package":"shop","Elapsed":0.005}',
                         '{"Action":"fail","Package":"shop","Test":"TestSub","Elapsed":0}',
                         "✗ Tests failed", "The test suite has failed.", "Overall result: Failed", "FAIL", "FAILED",
                         "error: Test failed", "error: test failed, to rerun pass `--lib`", "error: test run failed"]}
NOT = [
    # something else is counted
    "import finished: 8 loaded, 2 failed", "sync: 2 failed, 8 sent", "batch done ok=8 failed=2", "3 jobs run, 1 failed",
    "2 of 9 links failed", "upload: 2 failed", "3 failed, 10 synced in 2.5s", "Failed: 2 uploads", "3 failed logins",
    "Found 36 errors in 27 files", "✖ 3 problems (1 error, 2 warnings)", "failed to load 3 tests", "failed 2 times",
    # one count, and nothing says that it is of tests
    "  2 failed", "2 failed in 0.3s", "Failed: 2", "failures: 2", "  - 2 failed", 'level=error msg="2 failed"',
    # nothing failed
    "0 failed, 8 passed", "Passed: 8, Failed: 0", "failures=0", "0 tests failed", "Failed tests: 0", "All tests passed",
    "0 of 9 tests failed", "0/9 tests failed", "FAIL: 0/3", "Failed tests: none", "tests_passed=8 tests_failed=0",
    "- 100 passing examples, 0 failing examples, 12 invalid examples",                                # Hypothesis
    '{"Action":"pass","Package":"shop","Elapsed":0.005}', "8 passed, 2 skips, 1 warn", "[ 3 PASSED ]",
    "No tests failed", "    1 failed as expected", "8 passed, 1 warning", "PASS: 8", "Tests failed (as expected)",
    # the line of a test that passed
    "✓ prints 1 failed, 2 passed", "ok 4 1 failed, 2 passed", "PASS 1 failed, 2 passed",
    "prints 1 failed, 3 passed in case_2 PASSED",
    "# Subtest: 1 failed, 2 passed",
    "tests/test_x.py::test_a[1 failed, 4 passed in 0.1s] PASSED", "test tests::reads_1_failed ... ok",
    "tests/test_x.py::test_a[1 failed, 4 passed]", "web:test: ✓ prints 1 failed, 2 passed", "PASS: test-failed-login",
    "PASSED tests/test_x.py::test_a[x 1 failed, 4 passed]",
    "  FAILED", "  failing",
    # another step
    "make: *** [Makefile:12: typecheck] Error 2", "make: *** [lint] Error 1", "BUILD FAILED in 2s",
    "make: *** [build] Killed: 9", "make: [test] Error 1 (ignored)", "login_failed=3 login_ok=9",
    "ERROR sync.py - timeout", "ERROR: not found: user 7",
    "error Command failed with exit code 1.", "npm ERR! code ELIFECYCLE", "api-1 exited with code 1", ""]


# A runner's own last line, when it is all that a name stands before: the package it came from, or a log.
BEHIND_ONE_NAME = [
    "1 failed, 4 passed in 0.10s", "5 examples, 1 failure", "5 runs, 5 assertions, 1 failures, 0 errors, 0 skips",
    "test result: FAILED. 0 passed; 1 failed; 0 ignored; 0 measured; 3 filtered out; finished in 0.00s",
    "Failed!  - Failed:     1, Passed:     0, Skipped:     0, Total:     1, Duration: 12 ms - T.dll", "  1 failing"]


@pytest.mark.parametrize("line", [f"{name}{line}" for line in BEHIND_ONE_NAME
                                  for name in ("web:test: ", "[web] ", "api-1  | web:test: ")])
def test_a_runner_s_last_line_behind_a_name_that_no_other_has(line):
    assert said_of_tests(f"started\n{line}\ndone\n") == ([], line)
    assert behind(f"{line}\n") == ["exit_unsure"] and behind(f"{line}\n", "pytest -q") == []


@pytest.mark.parametrize("line", [line for lines in MAY.values() for line in lines])
def test_a_line_that_may_count_failed_tests(line):
    rows, doubt = said_of_tests(f"started\n{line}\ndone\n")
    assert doubt == line and not any(row.get(what) for _, row in rows for what in _WRONG)
    assert behind(f"started\n{line}\ndone\n") == ["exit_unsure"]
    assert behind(f"{line}\n", "pytest -q") == [], "the runner's own exit code"


@pytest.mark.parametrize("line", NOT)
def test_a_line_that_does_not(line):
    assert said_of_tests(f"started\n{line}\ndone\n")[1] == ""
    assert behind(f"started\n{line}\ndone\n") == []


def test_the_last_such_line_is_named_and_a_runner_s_own_says_more():
    assert said_of_tests(f"{LINE}\n9 passed, 1 failed\ndone\n")[1] == "9 passed, 1 failed"
    assert behind(f"{LINE}\n9 passed in 0.10s\n") == ["exit_unsure"]
    assert behind(f"{LINE}\n1 failed, 9 passed in 0.10s\n") == ["exit_hidden"]
    # what a runner fails on or not, as it is told
    assert behind("3 scenarios (1 undefined, 2 passed)\n") == ["exit_unsure"]
    assert behind("3 scenarios (3 passed)\n") == []


def test_of_two_tries_only_the_last_is_asked():
    """The first one did not end 0, so it was red whatever it printed."""
    twice = "npm test || npm test"
    assert behind([f"{LINE}\n", "3 passed\n"], twice) == ["failed_first"]
    assert behind([f"{LINE}\n", f"{LINE}\n"], twice) == ["failed_first", "exit_unsure"]


def test_a_report_file_settles_it():
    said = worth("make test")
    assert list(behind_zero(0, {"passed": 3}, "report/junit", [f"{LINE}\n"], said)) == []
    assert list(behind_zero(0, {"passed": 3, "failed": 1}, "report/junit", [f"{LINE}\n"], said)) == ["exit_hidden"]


def test_what_the_gate_says(repo):
    home = Path(os.path.expanduser("~"))
    printed = f"5 passed in 0.10s\n{home}/e2e: 1 passed, 2 failed {'x, ' * 60}\n{LINE}"
    gate = run_gates(repo, [("suite", says(printed))])[0]["suite"]
    assert gate["result"] == "pass" and gate["exit_code"] == 0 and gate["counts"] == {"passed": 5}
    said = gate["exit_unsure"]
    assert said.startswith(f"`{LINE}` may count tests that failed, and a pipe, `|| true`, a later command")
    assert "let the profile's command start the runner itself, or write a report file (`{report}`)" in said
    said = behind_zero(0, {}, None, [f"  {home}/{'e2e/' * 40}run: 1 passed, 2 failed\n"], worth("make test"), repo)
    assert said["exit_unsure"].startswith("`~/e2e/e2e/") and str(home) not in said["exit_unsure"]
    assert len(said["exit_unsure"].split("`")[1]) == 120


def test_an_unqualified_pass_does_not_stand_over_it(repo, qa_root, capsys):
    gate = says(f"3 passed in 0.10s\n{LINE}")
    code, state = finalize(repo, qa_root, gate)
    assert code == 1 and state is None
    assert f"gate suite may hide failed tests: `{LINE}` may count tests that failed" in capsys.readouterr().err
    (qa_root / "judgment.json").write_text(json.dumps(judgment(findings=[], verdict="pass with risks")),
                                           encoding="utf-8")
    assert finalize_main(["--qa-root", str(qa_root), "--judgment", str(qa_root / "judgment.json")]) == 0
    state = json.loads((qa_root / "state.json").read_text(encoding="utf-8"))
    assert state["tests"]["passed"] == 3 and not state["tests"].get("failed")
    assert "| `suite` | pass, may hide failed tests | 0 |" in render_report(state)


def test_a_night_nobody_judges_is_lowered_over_it():
    state = {"verdict": "pass", "last_run": {"engine": "verdict-local"},
             "gates": {"suite": {"result": "pass", "exit_unsure": f"`{LINE}` may count tests that failed"}}}
    (note,) = cap_unjudged(state, {"was": "pass"})
    assert state["verdict"] == "pass with risks" and state["verdict_rule"]["rule"] == RULE
    assert "gate suite may hide failed tests" in note


def test_a_green_gate_counts_no_failed_test(repo):
    """What the code under test logged stood under `tests` as two failed ones, on a suite that was green."""
    for text, code, counts in (
            (LINE, 0, {"passed": 1}), ("5 passed in 0.10s", 0, {"passed": 5}),
            ("# tests 2\n# pass 2\n# fail 0", 0, {"collected": 2, "passed": 2, "failed": 0}),
            ("Found 36 errors in 4 files", 0, {"errors": 36}), ("2 failed, 1 passed", 1, {"passed": 1, "failed": 2})):
        assert run_gates(repo, [("suite", says(text, code))])[0]["suite"]["counts"] == counts


def test_counts_after_a_second_try_are_of_the_whole_suite(repo):
    """`pytest || pytest --lf` ran ten tests, and its record said one."""
    (repo / "test_a.py").write_text(
        "import pathlib\nSEEN = pathlib.Path(__file__).with_name('seen')\n\n\n"
        "def test_a():\n    if not SEEN.exists():\n        SEEN.write_text('')\n        assert 0\n\n\n"
        "def test_b():\n    pass\n\n\ndef test_c():\n    pass\n", encoding="utf-8")
    suite = f"{PY} -m pytest -q test_a.py"
    for again, counts in ((f"{suite} --lf", {"passed": 3}), (suite, {"passed": 3})):
        (repo / "seen").unlink(missing_ok=True)
        gate = run_gates(repo, [("suite", f"{suite} || {again}")])[0]["suite"]
        assert gate["failed_first"] and gate["counts"] == counts
