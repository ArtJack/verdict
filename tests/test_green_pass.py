"""An unqualified `pass` has nothing against it: no red gate, no empty suite, no release blocker.

All four were recorded as `pass`, exit 0, until 2026-12-22: "1 failed, 1 passed" under a judgment
that said `pass`; a blocker reading "refunds are sent twice, do not ship"; `pytest | tail -5` with
a failure in it, read as `suite: pass`; and `node --test` whose glob matched no file.
"""

import json
import os
import sys

import pytest

from conftest import judgment
from verdict_mcp.exit_zero import behind_zero
from verdict_mcp.facts_suite import _counts, ran_nothing
from verdict_mcp.gate import evaluate
from verdict_mcp.gate_command import worth
from verdict_mcp.gates_run import run_gates
from verdict_mcp.green_pass import RULE, against_pass, cap_unjudged, refused_pass
from verdict_mcp.harness import facts_main, finalize_main
from verdict_mcp.local_verdict import counts_measured
from verdict_mcp.report_render import render_report

PY = f'"{sys.executable}"'


def says(text, code=0):
    """A gate that prints a runner's summary and ends with `code`."""
    lines = "; ".join(f"print({line!r})" for line in text.splitlines())
    return f'{PY} -c "{lines}; import sys; sys.exit({code})"'


def finalize(repo, qa_root, gate, *more, **judged):
    judged.setdefault("verdict", "pass")
    assert facts_main(["--repo", str(repo), "--qa-root", str(qa_root), "--gate", f"suite={gate}",
                       *more]) == 0
    (qa_root / "judgment.json").write_text(json.dumps(judgment(findings=[], **judged)),
                                           encoding="utf-8")
    code = finalize_main(["--qa-root", str(qa_root), "--judgment", str(qa_root / "judgment.json")])
    path = qa_root / "state.json"
    return code, json.loads(path.read_text(encoding="utf-8")) if path.is_file() else None


@pytest.mark.parametrize("gate, judged, why", [
    (says("1 failed, 1 passed in 0.10s", 1), {}, "gate suite went red: fail (1 failed)"),
    (says("2 passed in 0.10s"), {"release_blockers": ["refunds are sent twice, do not ship"]},
     "release_blockers names 1: refunds are sent twice"),
    (says("1 failed, 4 passed in 0.10s"), {}, "gate suite went red: fail (1 failed)"),
    (says("# tests 0\n# pass 0\n# fail 0"), {}, "gate suite ran no test: the runner found no test"),
    (says("3 skipped in 0.10s"), {}, "gate suite ran no test: all 3 collected tests were skipped"),
], ids=["a red suite", "a release blocker", "a pipe that hid the exit code", "no test found", "all skipped"])
def test_a_pass_is_refused_and_says_what_stands_against_it(gate, judged, why, repo, qa_root, capsys):
    code, state = finalize(repo, qa_root, gate, **judged)
    err = capsys.readouterr().err
    assert code == 1 and state is None
    assert why in err and "or `pass with risks` with the reason it does not block" in err
    # with the qualified word, the same run is recorded
    (qa_root / "judgment.json").write_text(json.dumps(judgment(
        findings=[], verdict="pass with risks", **judged)), encoding="utf-8")
    assert finalize_main(["--qa-root", str(qa_root), "--judgment", str(qa_root / "judgment.json")]) == 0


@pytest.mark.parametrize("gate, more, judged", [
    (says("2 passed in 0.10s"), [], {}),
    (says("2 passed in 0.10s"), [], {"release_blockers": ["None"]}),
    (says("2 passed in 0.10s"), [], {"release_blockers": ["no release blockers", "n/a"]}),
    (says("2 passed in 0.10s"), ["--gate", f"web={says('# tests 0')}"], {}),      # another suite ran
    (says("2 passed in 0.10s"), ["--gate", f"types={says('Found 36 errors in 4 files')}"], {}),
])
def test_an_honest_pass_is_still_a_pass(gate, more, judged, repo, qa_root, capsys):
    code, state = finalize(repo, qa_root, gate, *more, **judged)
    assert code == 0 and state["verdict"] == "pass", capsys.readouterr().err
    r = evaluate(str(qa_root), fail_on="fail", max_age_hours=None, min_run_number=None)
    assert r["exit_code"] == 0


def test_a_piped_suite_is_recorded_as_the_failure_it_is(repo):
    (gate,) = run_gates(repo, [("suite", says("FAILED tests/a.py::test_x - assert 1 == 2\n"
                                              "1 failed, 4 passed in 0.10s"))])[0].values()
    assert gate["result"] == "fail" and gate["exit_code"] == 0
    assert "the command ended 0 and its runner counted 1 failed: a pipe" in gate["exit_hidden"]
    assert gate["failures"]["tests"] == ["tests/a.py::test_x"]


@pytest.mark.parametrize("output, says", [
    ("1 failed, 4 passed in 0.10s", "exit_hidden"),
    ("Ran 5 tests in 0.10s\n\nFAILED (failures=1)", "exit_hidden"),
    ("Tests: 1 failed, 4 passed, 5 total", "exit_hidden"),
    ("test result: FAILED. 4 passed; 1 failed; 0 ignored", "exit_hidden"),
    ("5 examples, 1 failure", "exit_hidden"),
    ("5 passed in 0.10s", ""),
    ("4 passed, 1 xfailed in 0.10s", ""),
    ("Found 36 errors in 27 files (checked 90 source files)", ""),           # a checker's ratchet
    ("DONE 13 tests, 1 failure in 2.10s", "exit_hidden"),
    ("--- FAIL: TestA (0.00s)\nFAIL\tshop\t0.1s\nok  \tshop\t0.1s\n"
     "DONE 2 runs, 13 tests, 1 failure in 2.10s", "exit_unsure"),             # tried again, and it may have passed
    ("ok  \tweb\t0.2s\nFAIL\tshop [build failed]\nFAIL", "exit_hidden"),
    ("panic: no\nFAIL\tshop\t0.1s\nFAIL\nok  \tweb\t(cached)", "exit_hidden"),
    # surefire's lines for a class close on its time, and a test that failed there may have run again
    ("[ERROR] Tests run: 3, Failures: 1, Errors: 0, Skipped: 0, Time elapsed: 0.1 s <<< FAILURE! -- in a.T\n"
     "[WARNING] Tests run: 3, Failures: 0, Errors: 0, Skipped: 0, Flakes: 1", ""),
    ("[INFO] Tests run: 3, Failures: 0, Errors: 0, Skipped: 0, Time elapsed: 0.1 s -- in a.T\n"
     "[ERROR] Tests run: 6, Failures: 1, Errors: 0, Skipped: 0", "exit_hidden"),
    ("Tests run: 3,  Failures: 1", "exit_hidden"),                           # JUnit 4's own console
    ("Ran 2 tests in 0.10s\n\nFAILED (unexpected successes=1)", "exit_hidden"),
    ("      Tests  2 passed (2)\n     Errors  1 error\n   Start at  10:00:00", "exit_hidden"),
])
def test_which_summaries_say_that_a_green_exit_is_not_one(output, says):
    assert behind(output) == ([says] if says else [])
    counts, dialect = _counts(output)
    assert behind_zero(1, counts, dialect, [output], worth("make test")) == {}, "the exit code said it already"


def behind(output, command="make test"):
    """Which key a gate that ended 0 gets when its command printed this, or a list, one for each try."""
    printed = [output] if isinstance(output, str) else output
    assert len(printed) == 1 or worth(command)[1], "one try, as the command is read"
    counts, dialect = _counts("".join(printed), 0)
    return list(behind_zero(0, counts, dialect, printed, worth(command)))


NODE = "# tests {}\n# suites 0\n# pass {}\n# fail {}\n# cancelled 0\n# skipped 0\n# duration_ms 76.1\n"


@pytest.mark.parametrize("command, first, again", [
    ("rspec || rspec --only-failures",
     "10 examples, 1 failure\n\nFailed examples:\n\nrspec ./spec/a_spec.rb:3 # Pay reads 3 examples\n",
     "Run options: include {:last_run_status=>\"failed\"}\n.\n\nFinished in 0.1 seconds\n1 example, 0 failures\n"),
    ("cd web && npx jest --ci || npx jest --ci --onlyFailures",
     "Test Suites: 1 failed, 2 passed, 3 total\nTests:       2 failed, 38 passed, 40 total\nTime: 2 s\n",
     "Test Suites: 1 passed, 1 total\nTests:       12 passed, 12 total\nTime: 1 s\n"),
    ("export CI=1; vitest run || vitest run",
     " Test Files  1 failed | 2 passed (3)\n      Tests  1 failed | 27 passed (28)\n",
     " Test Files  1 passed (1)\n      Tests  1 passed | 6 skipped (7)\n"),
    ("node --import tsx --test || node --import tsx --test", NODE.format(2, 1, 1), NODE.format(2, 2, 0)),
    ("python3 -m unittest -v || python3 -m unittest", "Ran 2 tests in 0.001s\n\nFAILED (failures=1)\n",
     "Ran 2 tests in 0.000s\n\nOK\n"),
    ("vendor/bin/phpunit || vendor/bin/phpunit", "Tests: 5, Assertions: 10, Failures: 1.\n",
     "OK (1 test, 2 assertions)\n"),
    ("CI=1 uv run --with pytest-xdist pytest -n 4 -rx tests 2>&1 || CI=1 uv run --with pytest-xdist pytest --lf tests",
     "==== 1 failed, 1 passed in 0.01s ====\n", "==== 1 passed, 1 deselected in 0.00s ====\n"),
    # one summary for each binary, project or package of one run
    ("cargo test || cargo test", "test result: FAILED. 2 passed; 1 failed; 0 ignored\n",
     "test result: ok. 1 passed; 0 failed; 0 ignored\ntest result: ok. 9 passed; 0 failed; 0 ignored\n"),
    ("dotnet test || dotnet test --no-build", "Failed!  - Failed: 1, Passed: 4, Skipped: 0, Total: 5\n",
     "Passed!  - Failed: 0, Passed: 5, Skipped: 0, Total: 5\n"),
    ("go test ./... || go test ./...", "--- FAIL: TestA (0.00s)\nFAIL\nFAIL\tshop\t0.1s\n",
     "ok  \tweb\t0.2s\nok  \tshop\t0.1s\n"),
], ids=["rspec", "jest", "vitest", "node", "unittest", "phpunit", "pytest", "cargo", "dotnet", "go"])
def test_a_suite_that_passed_when_it_ran_again_is_green_and_says_so(command, first, again):
    """`jest || jest --onlyFailures` ends 0 honestly, and it was recorded as red (VERDICT-F-100)."""
    assert behind([first, again], command) == ["failed_first"]
    assert behind([first, first], command) == ["exit_hidden"], "a red one is the last word"
    assert behind(again, command) == [], "one try was enough"
    # The same words where nobody can tell are a red suite and a green one after it (2026-12-23).
    for hidden in ("npm test --workspaces 2>&1 | tee out.txt", command.replace(" || ", "; "), f"({command})"):
        assert behind(first + again, hidden) == ["exit_hidden"], hidden


def test_a_file_that_did_not_load_at_first_is_a_failure_too():
    first = "Test Suites: 1 failed, 2 passed, 3 total\nTests:       5 passed, 5 total\nTime: 2 s\n"
    again = "Test Suites: 1 passed, 1 total\nTests:       3 passed, 3 total\nTime: 1 s\n"
    assert behind([first, again], "jest || jest -f") == ["failed_first"]
    assert behind(first + again, "jest; jest -f") == ["exit_hidden"]


@pytest.mark.parametrize("command", [
    "pytest || true",
    "pytest || exit 0",
    "pytest tests || pytest tests/unit",            # fewer tests
    "pytest || pytest -k unit",
    "pytest || vitest run",
    "pytest -x || pytest --lf",                     # what never ran is not among the failed
    "rspec --fail-fast || rspec --only-failures",
    "pytest a && pytest b || pytest b",
    "pytest a || pytest a && make e2e",
    "pytest || make test",
    "pytest || pytest --lf | tail -5",
    "pytest || pytest --lf &",
    "pytest || pytest --lf; true",
    "cd api || pytest || pytest --lf",
    "pytest || pytest --lf\ntrue",
    "pytest || pytest --lf 'unclosed",
    "jest --bail a.test.js || jest --bail b.test.js",
    "npm test || npm test -- --onlyFailures",       # what a script does with an option nobody can tell
])
def test_not_every_second_try_is_one(command):
    assert worth(command)[1] == ""
    assert behind("1 failed, 4 passed in 0.10s\n9 passed in 0.20s", command) == ["exit_hidden"]


@pytest.mark.parametrize("command", ["pytest -x || pytest -x", "pytest -xq || pytest", "pytest --lf || pytest --lf -x"])
def test_a_first_try_that_stopped_early_is_made_up_by_the_whole_suite(command):
    assert behind(["1 failed, 4 passed in 0.10s\n", "9 passed in 0.20s"], command) == ["failed_first"]


def test_a_retry_has_room_for_every_test_that_failed():
    twice, first = "pytest || pytest --lf", "3 failed, 7 passed in 0.10s\n"
    assert behind([first, "3 passed in 0.10s"], twice) == ["failed_first"]
    for again in ("4 skipped in 0.10s", "no tests ran in 0.10s", "jest: No failed test found."):
        assert behind([first, again], twice) == ["exit_hidden"], again
        assert behind([first, again], "pytest || pytest") == ["failed_first"], "every test was asked again"
    said = behind_zero(0, {}, None, [first, "4 skipped in 0.10s"], worth(twice))["exit_hidden"]
    assert "counted 3 failed: no test was counted in its second try of what had failed" in said
    second, thrice = "1 failed, 2 passed in 0.10s\n", "pytest || pytest --lf || pytest --lf"
    assert behind([first, second, "1 passed in 0.10s"], thrice) == ["failed_first"]
    assert behind([first, second, second], thrice) == ["exit_hidden"]


@pytest.mark.parametrize("first, again, ran", [
    ("1 failed, 2 passed, 1 error in 0.10s", "1 passed, 2 deselected in 0.10s", "1 test"),
    ("3 failed, 7 passed in 0.10s", "2 passed in 0.10s", "2 tests"), ("3 failed in 0.10s", "3 passed in 0.10s", ""),
    ("3 failed, 2 passed in 0.10s", "2 passed, 3 subtests passed in 0.10s", "")])
def test_a_second_try_of_fewer_tests_than_had_failed_says_so(first, again, ran):
    """pytest counts a test that fails in its body and again when it is taken down twice, and it ran once. That was
    a red suite, and in 0.96.5 a green one that said nothing."""
    said = behind_zero(0, {}, None, [first, again], worth("pytest || pytest --lf"))
    assert list(said) == ["failed_first"] and said["failed_first"].endswith(
        f"when the command ran it again, which ran {ran}: a flaky test, or one that was not run again" if ran else
        "when the command ran it again: a flaky test")


@pytest.mark.parametrize("command", [
    "make test", "npm test", "python manage.py check", "python -m tox", "node build.js --test", "go run ./e2e test",
    "cargo run", "$PYTEST -q", "bash -c 'pytest | tail -5'", "uv run --frozen tox -e pytest", "",
    "pytest -q | tail -5", "pytest 2>&1 | tee a.log && pytest e2e", "pytest & pytest e2e", "(pytest a) && pytest e2e",
    "pytest a; pytest e2e", "pytest a\npytest e2e", "source ./run_tests.sh && pytest e2e",
    "pytest `cat a` && pytest e2e",
])
def test_where_nobody_can_tell_every_summary_counts(command):
    assert behind("1 failed, 4 passed in 0.10s\n9 passed in 0.20s", command) == ["exit_hidden"]
    assert behind("9 passed in 0.20s\n2 passed in 0.10s", command) == []


@pytest.mark.parametrize("command", [
    "pytest -q", "python -m pytest -q -rA tests", "cd api && ../.venv/bin/python3.12 -m pytest > out.txt 2>&1",
    "source .venv/bin/activate && pytest -k 'a or b; c | d'",
    pytest.param("uv run --group dev python -m pytest \\\n -q", marks=pytest.mark.skipif(
        os.name == "nt", reason="a line does not go on after a backslash in cmd.exe")),
    "pytest api && echo done && npx jest", "CI=1 env FORCE_COLOR=1 pytest", "set -e; rm -f a.db; pytest",
    "CI=1; pytest", "ruff check . && mypy src && pytest", "npm ci && pytest e2e",
    "cross-env CI=1 FORCE_COLOR=0 pytest", "timeout 600 pytest", "python -m coverage run -m pytest",
])
def test_a_runner_that_ended_0_itself_is_believed(command):
    """A test printed it, or ran another suite inside, and the runner's last word is its own."""
    for output in ("3 failed, 10 synced in 2.50s\n2 passed in 0.10s", "5 failed in 0.10s\n1 passed in 0.20s",
                   "2 passed in 0.10s\nsync finished: 2 failed, 8 passed", "2 passed in 0.10s\nTotal: 3, Failed: 1",
                   "test result: FAILED. 4 passed; 1 failed; 0 ignored\n2 passed in 0.10s",
                   "2 passed in 0.10s\n5 examples, 1 failure"):
        assert behind(output, command) == [], output
    # Its own last summary says otherwise only when it was told to end 0 over it.
    assert behind("9 passed in 0.10s\n5 failed in 0.10s", command) == ["exit_hidden"]


def test_a_runner_told_to_end_0_over_failed_tests_is_red():
    red, green = "Tests:       1 failed, 4 passed, 5 total\n", "      Tests  2 passed (2)\n"
    told = "npx jest --testFailureExitCode=0 && npx vitest run"
    assert behind(red + green, told) == ["exit_hidden"]
    counts, dialect = _counts(red)
    said = behind_zero(0, counts, dialect, [red], worth(told))["exit_hidden"]
    assert "an option or a plugin of the runner's own" in said
    # `--dangerouslyIgnoreUnhandledErrors`: every test passed, and the project says what to do with the rest.
    ignored = green + "     Errors  1 error\n"
    assert behind(ignored, "vitest run --dangerouslyIgnoreUnhandledErrors") == []
    assert behind(ignored, "npm test") == ["exit_hidden"]


def test_a_report_file_has_the_last_word_only_on_its_own_run():
    red, green = {"passed": 1, "failed": 1}, {"passed": 9, "failed": 0}
    both = ["1 failed, 1 passed in 0.10s\n", "9 passed in 0.10s"]
    assert list(behind_zero(0, red, "report/junit", [""], worth("pytest --junitxml=r"))) == ["exit_hidden"]
    assert behind_zero(0, green, "report/junit", ["".join(both)], worth("pytest --junitxml=r")) == {}
    # Two suites that write one file: the second one's is left, and the first one's words.
    twice = "pytest a --junitxml=r; pytest b --junitxml=r"
    assert list(behind_zero(0, green, "report/junit", ["".join(both)], worth(twice))) == ["exit_hidden"]
    again = worth("pytest --junitxml=r || pytest --junitxml=r --lf")
    assert list(behind_zero(0, green, "report/junit", both, again)) == ["failed_first"]
    assert list(behind_zero(0, red, "report/junit", both, again)) == ["exit_hidden"]


@pytest.mark.parametrize("output", [
    "Tests: 40 failed, 40 total\nTests: 12 passed, 12 total",
    # a red package and a bigger green one, which has room for every test that failed (2026-12-23)
    "Tests: 9 failed, 5 passed, 14 total\nTests: 14 passed, 14 total",
    "Tests: 3 failed, 9 passed, 12 total\nTests: 38 skipped, 2 passed, 40 total",
    "3 failed, 7 passed in 0.10s\n1 failed, 2 passed in 0.10s",
    # two runners, and the counts are the second one's
    "1 failed, 2 passed in 0.10s\n" + NODE.format(9, 9, 0),
    NODE.format(2, 1, 1) + "9 passed in 0.10s",
    "Ran 2 tests in 0.10s\n\nFAILED (failures=1)\n9 passed in 0.10s",
    # a plugin's own word between pytest's `=`
    "=== 1 failed, 2 passed, 1 quarantined in 0.20s ===\n3 passed in 0.10s",
    # three suites in a row: the big green one at the end is not the red one tried again
    "Tests: 40 failed, 40 total\nTests: 12 passed, 12 total\nTests: 90 passed, 90 total",
    # rspec lists the examples that failed after its summary
    "10 examples, 1 failure\n\nrspec ./spec/a_spec.rb:3 # Pay reads 3 examples",
    # cargo and dotnet print one summary for each binary or project of one run
    "test result: ok. 3 passed; 0 failed; 0 ignored\ntest result: FAILED. 4 passed; 1 failed; 0 ignored",
    "test result: FAILED. 4 passed; 1 failed; 0 ignored\ntest result: ok. 9 passed; 0 failed; 0 ignored",
    "Failed!  - Failed: 1, Passed: 4, Skipped: 0, Total: 5\nPassed!  - Failed: 0, Passed: 9, Skipped: 0, Total: 9",
    # a test file that could not be loaded: every test that ran passed
    "Test Suites: 1 failed, 2 passed, 3 total\nTests:       5 passed, 5 total\nTime: 1 s",
    " Test Files  1 failed | 2 passed (3)\n      Tests  5 passed (5)\n   Start at  10:00:00",
    "7 examples, 0 failures, 1 error occurred outside of examples",
    # another tool closes the command, in words no pattern here takes for pytest's own
    "1 failed, 8 passed in 0.10s\n9 passed in 0.10s\ne2e: 2 failed, 30 passed",
])
def test_a_red_suite_with_a_green_one_after_it_is_still_red(output):
    assert behind(output) == ["exit_hidden"]


@pytest.mark.parametrize("output", [
    "2 passed in 0.10s\nwarning: 3 failed logins\n4 passed in 0.10s",
    "5 examples, 0 failures\n\nlog: 2 failures to connect",
    "test result: ok. 3 passed; 0 failed; 0 ignored\nnote: 1 failed download",
    "\n\n Test Files  2 passed (2)\n      Tests  28 passed (28)\n\n  1 failed upload\n",
    "3 failed, 10 synced in 2.50s\n2 passed in 0.10s",
    "2 examples, 0 failures\nlocks the account after 3 examples, or 3 failures",
])
def test_a_log_line_is_no_summary(output):
    assert behind(output) == []


FLAKY = """import pathlib

SEEN = pathlib.Path(__file__).with_name("seen")


def test_steady():
    assert True


def test_flaky():
    if not SEEN.exists():
        SEEN.write_text("")
        assert 0
"""


def test_a_pass_over_a_suite_that_was_red_at_first_says_so(repo, qa_root, capsys):
    """A flaky test is no clean pass, and no `fail` either."""
    (repo / "test_flaky.py").write_text(FLAKY, encoding="utf-8")
    suite = f"{PY} -m pytest -q -p no:cacheprovider test_flaky.py"
    code, state = finalize(repo, qa_root, f"{suite} || {suite}")
    assert code == 1 and state is None
    assert "gate suite was red at first: the runner counted 1 failed, and none when the command ran it again" \
        in capsys.readouterr().err
    (repo / "seen").unlink()
    code, _ = finalize(repo, qa_root, f"{suite} || {suite}", **{"verdict": "pass with risks"})
    state = json.loads((qa_root / "state.json").read_text(encoding="utf-8"))
    gate = state["gates"]["suite"]
    assert code == 0 and gate["result"] == "pass" and gate["failures"]["tests"] == ["test_flaky.py::test_flaky"]
    assert "| `suite` | pass, red at first | 0 |" in render_report(state)
    # The same two suites with nothing between them but a `;` are two suites.
    (repo / "seen").unlink()
    assert run_gates(repo, [("suite", f"{suite}; {suite}")])[0]["suite"]["result"] == "fail"


@pytest.mark.parametrize("output, empty", [
    ("# tests 0\n# pass 0\n# fail 0", True),
    ("0 examples, 0 failures", True),
    ("test result: ok. 0 passed; 0 failed; 0 ignored", True),
    # cargo prints a line for each binary, and the first one here has no tests
    ("test result: ok. 0 passed; 0 failed; 0 ignored\ntest result: ok. 7 passed; 0 failed; 0 ignored", False),
    ("# tests 3\n# pass 3", False),
    ("Found 0 errors in 3 files", False),
    ("all good", False),
])
def test_a_runner_that_found_no_test_says_so(output, empty):
    counts, dialect = _counts(output)
    assert bool(ran_nothing(counts, dialect, output)) is empty
    assert ran_nothing({"passed": 0, "failed": 0, "skipped": 0, "errors": 0}, "report/junit", "")


def test_a_night_nobody_judges_is_lowered_not_lost():
    """A sweep carries the last verdict and a local night computes one: neither can mend a
    judgment, and a refused state is a lost night."""
    blocked = {"verdict": "pass", "release_blockers": ["F-2 (Critical) — waits on a decision"], "gates": {}}
    for engine in ({"run_type": "sweep"}, {"last_run": {"engine": "verdict-local"}}):
        state = {**blocked, **engine}
        (note,) = cap_unjudged(state, {"was": "pass"})
        assert state["verdict"] == "pass with risks" and "release_blockers names 1" in note
        assert state["verdict_rule"]["rule"] == RULE and refused_pass(state) == []
        from verdict_mcp.finalize_policy import gate_policy
        state = {**blocked, **engine, "findings": []}
        assert any("lowered from 'pass'" in n for n in gate_policy(state, None)), "finalize asks it"
    judged = {**blocked, "last_run": {"model": "claude-opus-5-6"}}
    assert cap_unjudged(judged, {"was": "pass"}) == [] and judged["verdict"] == "pass"
    assert against_pass({"verdict": "pass", "gates": {"suite": {"result": "pass", "counts": {"passed": 3}}}}) == []


def test_a_local_night_over_a_suite_that_ran_nothing_is_blocked():
    ran = {"result": "pass", "counts": {"passed": 3}}
    idle = {"result": "pass", "counts": {"skipped": 3}, "executed_nothing": "all 3 were skipped"}
    assert counts_measured({"gates": {"suite": ran, "web": idle}}) is True
    assert counts_measured({"gates": {"suite": idle}}) is False
