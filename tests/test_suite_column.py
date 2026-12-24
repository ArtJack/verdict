"""Tests counted one line at a time, or as a share, on a gate whose exit code was lost.

`Total: 3`, `Passed: 2`, `Failed: 1` on lines of their own is how a script that runs a project's tests ends, and such a
red suite was recorded as `suite: pass` with nothing said (fifth review of 0.97.0, 2026-12-24).
"""

import pytest

from test_green_pass import behind, finalize, says
from verdict_mcp.facts_suite import _counts
from verdict_mcp.gates_run import run_gates
from verdict_mcp.suite_column import failures_between_lines
from verdict_mcp.suite_summary import said_of_tests

MAY = {
    "a script's": ("Total:    3\nPassed:   2\nFailed:   1", "Total:    3, Passed:   2, Failed:   1"),
    "run first": ("Tests run: 3\nPassed: 2\nFailed: 1", "Tests run: 3, Passed: 2, Failed: 1"),
    "with signs": ("Results:\n  ✓ 2 passed\n  ✗ 1 failed", "✓ 2 passed, ✗ 1 failed"),
    "in capitals": ("PASS: 8\nFAIL: 2", "PASS: 8, FAIL: 2"),
    "without a sign between": ("Passed 8\nFailed 2", "Passed 8, Failed 2"),
    "a table": ("| passed | 8 |\n| failed | 2 |", "| passed | 8 |, | failed | 2 |"),
    "in all": ("Total passed: 8\nTotal failed: 2", "Total passed: 8, Total failed: 2"),
    "in words of its own": ("Test cases: 10\nPassed: 9 tests\nCrashed: 1",
                            "Test cases: 10, Passed: 9 tests, Crashed: 1"),
    "lines between": ("Passed: 8\n\n-----\nFailed: 2", "Passed: 8, Failed: 2"),
    "another count between": ("Passed: 8\nBrowsers: 2\nFailed: 2", "Passed: 8, Failed: 2"),
    "tests and errors": ("5 tests\n1 error", "5 tests, 1 error"),
    "shares of a hundred": ("8 passed (80%)\n2 failed (20%)", "8 passed (80%), 2 failed (20%)"),
    "tap-spec": ("  total:     3\n  passing:   2\n  failing:   1\n  duration:  12ms",
                 "total:     3, passing:   2, failing:   1"),
    "of how many": ("Passed: 2/3\nFailed: 1/3", "Passed: 2/3, Failed: 1/3"),
    "Octave": ("Summary:\n\n  PASS                             12\n  FAIL                              1",
               "PASS                             12, FAIL                              1"),
    "hurl": ("Executed files:    2\nExecuted requests: 2 (100.0/s)\nSucceeded files:   1 (50.0%)\n"
             "Failed files:      1 (50.0%)\nDuration:          105 ms",
             "Succeeded files:   1 (50.0%), Failed files:      1 (50.0%)"),
    "pytest-sugar": ("Results (0.10s):\n       2 passed\n       1 failed\n         - tests/test_a.py:3 test_a",
                     "2 passed, 1 failed"),
    "behind a name": ("api-1  | Passed: 8\nweb-1  | Passed: 3\napi-1  | Failed: 2", "Passed: 8, Failed: 2"),
    "behind a level": ("[INFO] Passed: 8\n[INFO] Failed: 2", "Passed: 8, Failed: 2"),
    "a red one, then a green one": ("Passed: 8\nFailed: 2\nnow the slow ones\nPassed: 3\nFailed: 0",
                                    "Passed: 8, Failed: 2")}
SHARES = ["18/20 tests passed", "Passed 8/10", "Passed: 8/10", "8 of 10 passed", "8 out of 10 specs passed",
          "Results: 18/20 tests passed (90%)", "Tests: 18/20 passed", "18 / 20 tests have passed", "PASS 8/10 cases",
          "0 of 1 test suites (0 of 1 test cases) passed.", "3 of 4 checks ok"]
NOT = [
    "Total: 3\nPassed: 3\nFailed: 0", "PASS: 3/3\nFAIL: 0/3", "3 passed\n3 passed",
    # one count, or one count many times over
    "Failed: 2", "Failed: 0\nFailed: 1\nFailed: 2", "Results:\n  2 failed",
    # of something else, or nobody says of what
    "loaded: 8\nfailed: 2", "users: 10\nerrors: 2", "Files: 3\nErrors: 2", "Errors: 2\nWarnings: 3",
    "Total: 5\nErrors: 1",
    # lines of something else between them
    "Passed: 8\nnow the upload\nFailed: 2", "Passed: 8 of them\nFailed: 2",
    # all of them, or the count on the way there
    "20/20 tests passed", "1/3 tests passed\n2/3 tests passed\n3/3 tests passed",
    # some were left out, and the line says so
    "18/20 tests passed, 2 skipped", "18/20 passed (2 ignored)",
    # no share of the tests
    "attempt 1 of 3 passed", "step 2 of 5 passed", "✓ 18/20 passed", "2 of 9 links ok", "1/2 done"]


@pytest.mark.parametrize("name", MAY)
def test_counts_on_lines_of_their_own_are_read_together(name):
    lines, said = MAY[name]
    assert said_of_tests(f"started\n{lines}\ndone\n") == ([], said)
    assert behind(f"{lines}\n") == ["exit_unsure"] and behind(f"{lines}\n", "pytest -q") == []


@pytest.mark.parametrize("line", SHARES)
def test_a_share_of_the_tests_that_is_not_all_of_them(line):
    assert said_of_tests(f"started\n{line}\ndone\n") == ([], line)
    assert behind(f"{line}\n") == ["exit_unsure"] and behind(f"{line}\n", "pytest -q") == []


@pytest.mark.parametrize("lines", NOT)
def test_lines_that_do_not_say_that_tests_failed(lines):
    assert said_of_tests(f"started\n{lines}\ndone\n")[1] == "" and behind(f"started\n{lines}\ndone\n") == []


def test_the_last_share_is_the_one_that_counts():
    assert failures_between_lines(["20/20 tests passed", "18/20 tests passed"]) == "18/20 tests passed"
    assert failures_between_lines(["18/20 tests passed", "20/20 tests passed"]) == ""


def test_a_runner_s_own_close_is_not_read_twice():
    """`Total tests: 3` and the lines under it are dotnet's, and they say more than a doubt."""
    dotnet = "Total tests: 3\n     Passed: 2\n     Failed: 1\n"
    (row,), doubt = said_of_tests(dotnet)
    assert row == ("dotnet", {"passed": 2, "failed": 1, "collected": 3}) and doubt == ""
    assert failures_between_lines(["Passed: 2", None, "Failed: 1"]) == ""


def test_the_counts_of_such_a_suite_have_its_failed_tests():
    """`Tests run: 3` was read as three that passed."""
    lines = "Tests run: 3\nPassed: 2\nFailed: 1\n"
    assert _counts(lines, 1) == ({"collected": 3, "failed": 1, "passed": 2}, "surefire")


def test_a_script_that_counts_its_tests_itself(repo, qa_root, capsys):
    gate = says("Total:  3\nPassed: 2\nFailed: 1")
    suite = run_gates(repo, [("suite", gate)])[0]["suite"]
    assert suite["result"] == "pass" and suite["exit_unsure"].startswith("`Total:  3, Passed: 2, Failed: 1` may count")
    code, state = finalize(repo, qa_root, gate)
    assert code == 1 and state is None
    assert "gate suite may hide failed tests: `Total:  3, Passed: 2, Failed: 1`" in capsys.readouterr().err
