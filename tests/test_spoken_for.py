"""A tool that runs its failed tests again itself: Gradle's retry plugin, `gotestsum --rerun-fails`, xcodebuild, dotnet.

Its first run closes red and the tool ends well over it, so a green build was recorded as a red suite, even beside a
report file with every test in it passed (fifth review of 0.97.0, 2026-12-24). The same lines stand there when it was
told to go on over failed tests, so nobody can tell.
"""

import sys

import pytest

from test_green_pass import behind
from verdict_mcp.exit_zero import behind_zero, green_counts
from verdict_mcp.facts_suite import _counts
from verdict_mcp.gate_command import worth
from verdict_mcp.gates_run import run_gates
from verdict_mcp.suite_summary import _bad, ran_tests, said_of_tests

XCODE = "\t Executed {} tests, with {} failure{} (0 unexpected) in 0.014 (0.018) seconds\n"
DOTNET = ("Test run summary: {}! - bin/Debug/net9.0/Shop.Tests.dll (net9.0|x64)\n  total: {}\n  failed: {}\n"
          "  succeeded: {}\n  skipped: 0\n  duration: 212ms\n")
TOX = ("{}\npy315: exit 1 (0.30 seconds) /shop> pytest -q pid=123\n  py312: OK (0.50=setup[0.20]+cmd[0.30] seconds)\n"
       "  py315: {} code 1 (0.40=setup[0.10]+cmd[0.30] seconds)\n  {} (0.95 seconds)\n")
WELL = {
    "gradle": "4 tests completed, 1 failed\n\nBUILD SUCCESSFUL in 3s\n3 actionable tasks: 1 executed\n",
    "gradle, two modules": "4 tests completed, 1 failed\n2 tests completed, 2 failed\n\nBUILD SUCCESSFUL in 3s\n",
    "gotestsum": "DONE 5 tests, 1 failure in 0.412s\n✓  shop (101ms)\nDONE 2 runs, 6 tests, 1 failure in 0.5s\n",
    "gotestsum, twice": "DONE 5 tests, 2 failures in 0.4s\nDONE 2 tests, 1 failure in 0.1s\n"
                        "DONE 3 runs, 8 tests, 3 failures in 0.6s\n",
    "xcodebuild": XCODE.format(2, 1, "") + XCODE.format(2, 1, "") + "** TEST SUCCEEDED **\n",
    "dotnet": DOTNET.format("Failed", 3, 1, 2) + "Tests suite failed, total failed tests: 1, exit code: 2, "
              "attempt: 1/4\n" + DOTNET.format("Passed", 1, 0, 1)
              + "Tests suite completed successfully in 2 attempts\n",
    # an environment under `ignore_outcome`, whoever its runner is
    "tox": "2 passed in 0.02s\n" + TOX.format("1 failed, 1 passed in 0.02s", "IGNORED FAIL", "congratulations :)"),
    "tox, unittest": TOX.format("Ran 2 tests in 0.001s\n\nFAILED (failures=1)", "IGNORED FAIL", "congratulations :)"),
    "tox, two red ones": "3 failed in 0.03s\n" + TOX.format("1 failed, 1 passed in 0.02s", "IGNORED FAIL",
                                                            "congratulations :)")}
RED = {
    "gradle": "4 tests completed, 1 failed\n\nBUILD FAILED in 3s\n",
    "gradle, and a green build after it": "4 tests completed, 1 failed\nBUILD FAILED in 3s\n\nBUILD SUCCESSFUL in 1s\n",
    "gradle, cut short": "4 tests completed, 1 failed\n",
    "gotestsum, another suite before it": "DONE 9 tests, 1 failure in 0.4s\n" + WELL["gotestsum"],
    "xcodebuild": XCODE.format(2, 1, "") + "** TEST FAILED **\n" + XCODE.format(1, 0, "s") + "** TEST SUCCEEDED **\n",
    "dotnet, another project before it": DOTNET.format("Failed", 3, 1, 2) + WELL["dotnet"],
    "tox": TOX.format("1 failed, 1 passed in 0.02s", "FAIL", "evaluation failed :("),
    "tox, and a green one after it": TOX.format("1 failed, 1 passed in 0.02s", "FAIL", "evaluation failed :(")
                                     + TOX.format("2 passed in 0.02s", "OK", "congratulations :)"),
    "tox, and a red suite after it": TOX.format("2 passed in 0.02s", "OK", "congratulations :)")
                                     + "1 failed in 0.10s\n",
    "another runner's": "1 failed, 2 passed in 0.10s\nBUILD SUCCESSFUL in 3s\n"}


@pytest.mark.parametrize("name", WELL)
def test_nobody_can_tell_what_the_tool_made_of_them(name):
    rows, doubt = said_of_tests(WELL[name])
    assert not any(_bad(row) for _, row in rows) and doubt
    assert behind(WELL[name]) == ["exit_unsure"]


@pytest.mark.parametrize("name", RED)
def test_a_red_run_the_tool_did_not_end_well_over_is_red(name):
    assert behind(RED[name]) == ["exit_hidden"]


@pytest.mark.parametrize("name", WELL)
def test_a_report_file_with_the_last_runs_in_it_settles_it(name):
    assert behind_zero(0, {"passed": 3, "failed": 0}, "report/junit", [WELL[name]], worth("make test")) == {}


def test_the_gate_says_what_a_tool_may_have_done():
    said = behind_zero(0, {}, None, [WELL["gradle"]], worth("make test"))["exit_unsure"]
    assert said.startswith("`4 tests completed, 1 failed` may count tests that failed, and a pipe, `|| true`")
    assert "or the tool ran them again itself, or was told to go on over them" in said


def test_a_build_that_ended_well_ran_no_test_for_that():
    assert not ran_tests("BUILD SUCCESSFUL in 3s\n") and said_of_tests("BUILD FAILED in 2s\n") == ([], "")
    assert ran_tests("** TEST SUCCEEDED **\n") and behind("BUILD SUCCESSFUL in 3s\n") == []


def test_the_counts_a_green_run_of_its_own_word_has_are_kept():
    rows, doubt = said_of_tests("4 tests completed, 0 failed, 1 skipped\nBUILD SUCCESSFUL in 3s\n")
    assert rows == [("gradle", {"collected": 4, "failed": 0, "skipped": 1})] and doubt == ""


@pytest.mark.parametrize("output, dialect, counts", [
    (WELL["gotestsum"], "gotestsum", {"collected": 5, "passed": 5}),
    ("DONE 5 tests, 1 skipped, 1 failure in 0.4s\nDONE 2 runs, 6 tests, 1 skipped, 1 failure in 0.5s\n", "gotestsum",
     {"collected": 5, "skipped": 1, "passed": 4}),
    ("[ERROR] Tests run: 2, Failures: 1, Errors: 0, Skipped: 0 <<< FAILURE! -- in FlakyTest\n"
     "[WARNING] Tests run: 2, Failures: 0, Errors: 0, Skipped: 0, Flakes: 1\n", "surefire",
     {"collected": 2, "errors": 0, "skipped": 0, "passed": 2}),
    # one that says how many passed is taken at its word
    ("OK (5 tests, 9 assertions)\n", "phpunit", {"passed": 5})])
def test_a_test_the_runner_ran_again_itself_is_among_the_passed(output, dialect, counts):
    """`collected 5, passed 4`, and nothing said of the fifth."""
    assert green_counts([output], "", *_counts(output, 0)) == (counts, dialect)


@pytest.mark.parametrize("output, counts", [
    ("Tests run: 3\nPassed: 2\nFailed: 1\n", {"collected": 3, "passed": 2}),
    ("[info] 4 examples, 1 failure, 1 pending\n", {"collected": 4, "skipped": 1, "passed": 2}),
    (WELL["gotestsum"], {"collected": 5, "passed": 4}),
    # another line is the one in doubt
    ("Ran 3 tests in 0.001s\n\nOK (skipped=1)\nsync: 1 test failed\n", {"collected": 3, "skipped": 1, "passed": 2})])
def test_a_test_that_may_have_failed_is_not_among_the_passed(output, counts, tmp_path):
    """`passed 3` stood beside "may count tests that failed"."""
    (tmp_path / "says.txt").write_text(output, encoding="utf-8")
    ask = f'"{sys.executable}" -c "import sys; sys.stdout.buffer.write(open(\'says.txt\', \'rb\').read())"'
    suite = run_gates(tmp_path, [("suite", ask)])[0]["suite"]
    assert suite["result"] == "pass" and "exit_unsure" in suite and suite["counts"] == counts


def test_subtests_that_pass_are_tests_that_ran():
    """pytest 9 counts the subtests that failed as failed, and the ones that passed by themselves."""
    first, again = "3 failed, 2 passed in 0.02s\n", "1 passed, 3 subtests passed in 0.01s\n"
    assert behind([first, again], "pytest -q || pytest -q --lf") == ["failed_first"]
    said = behind_zero(0, {}, None, [first, "1 passed in 0.01s\n"], worth("pytest -q || pytest -q --lf"))
    assert "which ran 1 test: a flaky test, or one that was not run again" in said["failed_first"]
    assert behind([first, "3 subtests passed in 0.01s\n"], "pytest -q || pytest -q --lf") == ["failed_first"]
    assert behind([first, "no tests ran in 0.01s\n"], "pytest -q || pytest -q --lf") == ["exit_hidden"]
