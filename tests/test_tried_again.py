"""A gate whose command tries its tests again: which try said what is known, not guessed from the output.

`npm test || npm test` read as a red suite however the second try ended, because "1 failed, 5 passed" and
"6 passed" after it are also what two suites print (review of 0.97.0, 2026-12-23). So the gate says a line of
its own between the tries, and what it read before is asked of each try alone.
"""

import json
import os
import sys

import pytest

from conftest import judgment
from test_green_pass import behind
from verdict_mcp.exit_zero import behind_zero, green_counts
from verdict_mcp.gate_command import _NEXT_TRY, each_try, marked, tries, worth
from verdict_mcp.gates_run import run_gates
from verdict_mcp.harness import facts_main, finalize_main

PY = f'"{sys.executable}"'
RED, GREEN = "Tests:       1 failed, 5 passed, 6 total\n", "Tests:       6 passed, 6 total\n"
# Prints the next of its texts on each run, and ends with the code that stands before it.
SCRIPT = """import pathlib
import sys

seen = pathlib.Path("seen")
n = len(seen.read_text()) if seen.exists() else 0
seen.write_text("x" * (n + 1))
code, out, err = {tries!r}[n]
sys.stdout.write(out)
sys.stderr.write(err)
sys.exit(code)
"""


def gate(repo, *each, command=f"{PY} suite.py || {PY} suite.py"):
    """The gate `command` over a script whose runs end and print as `each` says: (exit code, stdout, stderr)."""
    (repo / "suite.py").write_text(SCRIPT.format(tries=list(each)), encoding="utf-8")
    (repo / "seen").unlink(missing_ok=True)
    return run_gates(repo, [("suite", command)])[0]["suite"]


# ── through the shell ────────────────────────────────────────────────────────

@pytest.mark.parametrize("each, result, says", [
    ([(1, RED, ""), (0, GREEN, "")], "pass", "the runner counted 1 failed, and none when the command ran it again"),
    ([(1, "", RED), (0, "", GREEN)], "pass", "the runner counted 1 failed, and none"),
    ([(1, "", RED), (0, GREEN, "")], "pass", "the runner counted 1 failed, and none"),
    ([(1, "  5 passing (9ms)\n  1 failing\n", ""), (0, "  6 passing (9ms)\n", "")], "pass",
     "the runner counted 1 failed, and none"),
    # a tool that says nothing read here, and may be no test runner at all
    ([(1, "mypy....Failed\n", ""), (0, "mypy....Passed\n", "")], "pass",
     "a try of its command did not end 0, and the next one did"),
    ([(1, "x  1 of 1 failed (100%)  00:01\n", ""), (0, "All specs passed!\n", "")], "pass",
     "the runner counted 1 failed, and none"),
    ([(0, GREEN, "")], "pass", None),
    ([(0, RED, "")], "fail", "a script hid the runner's exit code"),                # `jest | tee` inside it
    ([(0, RED + GREEN, "")], "fail", "a script hid the runner's exit code"),        # two suites, one of them red
    ([(1, RED + RED, ""), (0, RED + GREEN, "")], "fail", "a script hid the runner's exit code"),
    ([(1, RED, ""), (1, RED, "")], "fail", None),
], ids=["flaky", "flaky, on stderr", "flaky, on both", "flaky, Mocha", "nobody can read it",
        "flaky, only the red one is read",
        "green", "one try that hid its exit code", "one try of two suites", "the second try hid a red suite", "red"])
def test_a_command_that_is_tried_again(each, result, says, repo):
    got = gate(repo, *each)
    assert got["result"] == result
    assert says in str(got.get("failed_first") if result == "pass" else got.get("exit_hidden")) if says else \
        "failed_first" not in got and "exit_hidden" not in got
    assert got["command"] == f"{PY} suite.py || {PY} suite.py", "the record names the profile's command"
    assert _NEXT_TRY not in json.dumps(got)


@pytest.mark.skipif(os.name == "nt", reason="cmd.exe knows no comment, and a `;` is an argument there")
@pytest.mark.parametrize("closing", ["  # one retry", ";", " ; # one retry", ";# it's one"])
def test_a_comment_after_the_command_is_none_of_it(closing, repo):
    """The two tries were not known for two, and a flaky night was red."""
    command = f"{PY} suite.py || {PY} suite.py{closing}"
    got = gate(repo, (1, RED, ""), (0, GREEN, ""), command=command)
    assert got["result"] == "pass" and "a flaky test" in got["failed_first"] and got["command"] == command
    assert gate(repo, (1, RED, ""), (0, RED, ""), command=command)["exit_hidden"]


@pytest.mark.skipif(os.name == "nt", reason="how a POSIX shell reads it")
@pytest.mark.parametrize("command, known", [
    ("pytest # all", {"pytest"}), ("pytest;", {"pytest"}), ("pytest -k 'a # b; c'", {"pytest"}),
    ("pytest a#b", {"pytest"}), ("pytest | tail -5 # all", set()), ("pytest; true # all", set()),
    ("pytest -k 'a'#b | tail", set()), ("# pytest", set()), ("pytest # all\ntrue", set()), ("pytest;;", set())])
def test_what_a_command_closes_with_hides_no_step_of_it(command, known):
    assert worth(command) == (known, "")


@pytest.mark.skipif(os.name == "nt", reason="how a POSIX shell reads it")
@pytest.mark.parametrize("command", [
    "pytest -k 'x # y;' || pytest --lf -k 'x # y;'", "pytest || pytest \\; # x", "pytest || pytest \\ #x",
    "pytest || pytest;; # x", "pytest || pytest a#x"])
def test_a_try_keeps_its_own_words_and_loses_the_comment(command):
    first, again = each_try(command, "failed")
    assert f"{first} || {again}" == command.removesuffix(" # x")


def test_a_third_try_is_told_from_the_second(repo):
    thrice = " || ".join([f"{PY} suite.py"] * 3)
    assert gate(repo, (1, RED, ""), (1, RED, ""), (0, GREEN, ""), command=thrice)["failed_first"]
    assert gate(repo, (1, RED, ""), (0, RED + GREEN, ""), command=thrice)["exit_hidden"]


def test_the_step_before_the_tries_is_not_one(repo):
    (repo / "web").mkdir()
    (repo / "web" / "suite.py").write_text(SCRIPT.format(tries=[(1, RED, ""), (0, GREEN, "")]), encoding="utf-8")
    twice = f"cd web && {PY} suite.py || {PY} suite.py"
    assert run_gates(repo, [("suite", twice)])[0]["suite"]["failed_first"]
    assert (repo / "web" / "seen").read_text() == "xx" and not (repo / "seen").exists()


@pytest.mark.skipif(os.name == "nt", reason="how a POSIX shell traces its commands")
def test_a_shell_that_traces_its_commands_says_it_once(repo):
    """`set -x` prints the line between the tries too, and the second one's output was read as a third's."""
    traced = f"set -x; {PY} suite.py || {PY} suite.py"
    assert "a flaky test" in gate(repo, (1, RED, ""), (0, GREEN, ""), command=traced)["failed_first"]
    assert "a flaky test" in gate(repo, (1, "", RED), (0, "", GREEN), command=traced)["failed_first"]
    assert "exit code" in gate(repo, (1, RED, ""), (0, RED, ""), command=traced)["exit_hidden"]
    assert "exit code" in gate(repo, (1, "", RED), (0, "", RED), command=traced)["exit_hidden"]


BROKEN = "def test_b():\n    assert 1 == 2\n"
FLAKY = ("import pathlib\n\nSEEN = pathlib.Path(__file__).with_name('seen')\n\n\ndef test_a():\n"
         "    first = not SEEN.exists()\n    SEEN.write_text('')\n    assert not first\n")
NOT_LOADED = FLAKY.replace("\n\n\ndef test_a():\n    first", "\nfirst").replace("    ", "").replace(
    "assert not first\n", "assert not first\n\n\ndef test_a():\n    pass\n")


TAKEN_DOWN = ("import pathlib\nimport pytest\n\nSEEN = pathlib.Path(__file__).with_name('seen')\n\n\n@pytest.fixture\n"
              "def shop():\n    first = not SEEN.exists()\n    yield first\n    SEEN.write_text('')\n"
              "    assert not first\n\n\ndef test_a(shop):\n    assert not shop\n\n\ndef test_c():\n    pass\n")


@pytest.mark.parametrize("report", ["", " --junitxml={report}"])
def test_a_flaky_test_that_failed_twice_over_is_one_test(report, repo):
    """In its body, and again when it was taken down: "1 failed, 1 passed, 1 error" of two tests."""
    (repo / "test_a.py").write_text(TAKEN_DOWN, encoding="utf-8")
    command = f"{PY} -m pytest -q{report} || {PY} -m pytest -q --lf{report}"
    results, ids = run_gates(repo, [("suite", command)])
    got = results["suite"]
    assert got["result"] == "pass" and "1 failed, 1 errors" in got["failed_first"], got
    assert got["counts"]["passed"] == 2 and got["counts"].get("collected", 2) == 2
    assert set(ids) == ({"test_a::test_a", "test_a::test_c"} if report else set())


@pytest.mark.parametrize("report", ["", " --junitxml={report}"])
def test_a_first_try_that_broke_before_it_had_a_test_leaves_the_second_one_s(report, repo):
    """The counts and the names of a whole suite that ran were dropped, and the record kept the night before's."""
    (repo / "conftest.py").write_text(NOT_LOADED.split("\n\n\ndef")[0] + "\n", encoding="utf-8")
    (repo / "test_b.py").write_text("def test_b():\n    pass\n\n\ndef test_c():\n    pass\n", encoding="utf-8")
    results, ids = run_gates(repo, [("suite", f"{PY} -m pytest -q{report} || {PY} -m pytest -q --lf{report}")])
    got = results["suite"]
    assert got["result"] == "pass" and "1 runs that ended red" in got["failed_first"], got
    assert got["counts"]["passed"] == 2 and sorted(ids) == (["test_b::test_b", "test_b::test_c"] if report else [])


@pytest.mark.parametrize("settings, broken_import, first, again", [
    ("addopts = -x", False, "-q", "-q --lf"), ("", False, "-q --maxfail 1", "-q --maxfail 1 --lf"),
    ("", False, "-q -x --lf", "-q -x --lf"), ("", True, "-q", "-q --lf"),
    ("addopts = --maxfail=1", False, "-q", "--lf")])
def test_a_first_try_that_stopped_left_a_broken_test_out(settings, broken_import, first, again, repo):
    """The suite has a test that fails every time. The first try stopped before it, the second one was not told of
    it, and the gate was green."""
    (repo / "test_a.py").write_text(NOT_LOADED if broken_import else FLAKY, encoding="utf-8")
    (repo / "test_b.py").write_text(BROKEN, encoding="utf-8")
    (repo / "pytest.ini").write_text(f"[pytest]\n{settings}\n", encoding="utf-8")
    got = run_gates(repo, [("suite", f"{PY} -m pytest {first} || {PY} -m pytest {again}")])[0]["suite"]
    assert got["result"] == "fail" and got["exit_code"] == 0
    assert "exit_hidden" in got and "failed_first" not in got


def test_a_first_try_that_was_not_green_is_no_clean_pass_whatever_ran(repo, qa_root, capsys):
    each = [(1, "mypy....Failed\n", ""), (0, "mypy....Passed\n", "")]
    (repo / "suite.py").write_text(SCRIPT.format(tries=each), encoding="utf-8")
    assert facts_main(["--repo", str(repo), "--qa-root", str(qa_root),
                       "--gate", f"web={PY} suite.py || {PY} suite.py",
                       "--gate", f"suite={PY} -c \"print('3 passed in 0.10s')\""]) == 0
    (qa_root / "judgment.json").write_text(json.dumps(judgment(findings=[], verdict="pass")), encoding="utf-8")
    assert finalize_main(["--qa-root", str(qa_root), "--judgment", str(qa_root / "judgment.json")]) == 1
    assert "gate web was red at first: a try of its command did not end 0" in capsys.readouterr().err


# ── which commands try the same tests again ──────────────────────────────────

@pytest.mark.parametrize("command", [
    "npm test || npm test", "yarn test || yarn test", "make test || make test", "./test.sh || ./test.sh",
    "docker compose run --rm web pytest -q || docker compose run --rm web pytest -q", "CI=1 npm test || CI=1 npm test",
    "cd web && npm test || npm test", "npm test > out.txt 2>&1 || npm test > out.txt 2>&1"])
def test_a_command_nobody_knows_is_tried_again_in_the_same_words(command):
    assert worth(command) == (set(), "again") and marked(command, "again") != command
    assert behind([RED, GREEN], command) == ["failed_first"]
    assert behind(RED + GREEN, command) == ["exit_hidden"], "one try, and a red suite in it"
    assert behind([RED, RED + GREEN], command) == ["exit_hidden"]


@pytest.mark.parametrize("command, runner", [
    ("yarn jest || yarn jest --onlyFailures", "jest"), ("yarn run jest || yarn run jest", "jest"),
    ("bunx jest || bunx jest", "jest"), ("pnpm vitest run || pnpm vitest run", "vitest"),
    ("npm exec -- jest --ci || npm exec -- jest --ci", "jest"),
    ("npx --no-install jest || npx --no-install jest", "jest"),
    ("hatch run pytest -q || hatch run pytest -q --lf", "pytest"), ("pdm run pytest || pdm run pytest --lf", "pytest"),
    ("coverage run -m pytest || coverage run -m pytest --lf", "pytest"),
    ("pytest --cov shop || pytest --cov shop --lf --cov-append", "pytest"),
    ("pytest --no-header || pytest --lf --durations=5 --color=yes", "pytest")])
def test_a_runner_started_through_another_tool_is_tried_again(command, runner):
    assert worth(command)[0] == {runner} and worth(command)[1]


@pytest.mark.parametrize("command", [
    "pnpm -r jest", "pnpm --filter web jest", "pnpm --recursive jest", "pnpm -r --no-bail exec jest",
    "yarn workspaces foreach -A run jest",
    "yarn test", "npm test", "coverage run tests.py", "hatch test"])
def test_a_tool_that_runs_many_suites_is_not_taken_for_its_runner(command):
    """`pnpm -r --no-bail` goes on after a red package, and the last one's summary is not everybody's."""
    assert worth(command) == (set(), "")
    assert behind(RED + GREEN, command) == ["exit_hidden"]


@pytest.mark.skipif(os.name == "nt", reason="how a POSIX shell is told")
def test_the_words_of_a_command_stay_as_they_were():
    say = f">&2 echo {_NEXT_TRY}; echo {_NEXT_TRY}"
    assert marked("pytest -k 'a || b' || pytest --lf -k 'a || b'", "failed") == \
        f"pytest -k 'a || b' || {{ {say}; pytest --lf -k 'a || b'; }}"
    for one in ("pytest -q", "npm test", "pytest || true", "pytest | tail -5", "pytest a || pytest b", "", "true"):
        assert marked(one, worth(one)[1]) == one


PLAYWRIGHT = "npx playwright test || npx playwright test --last-failed"


@pytest.mark.parametrize("command, first, again", [
    ("pytest || pytest --lf", "!!!!!!!!!! stopping after 1 failures !!!!!!!!!!\n1 failed, 4 passed in 0.10s\n",
     "1 passed in 0.10s\n"),
    ("pytest || pytest --lf", "!!!!! Interrupted: 1 error during collection !!!!!\n1 error in 0.10s\n",
     "3 passed in 0.10s\n"),
    ("jest || jest --onlyFailures", "Test Suites: 1 failed, 1 of 3 total\nTests:       1 failed, 1 total\n",
     "Test Suites: 1 passed, 1 total\nTests:       1 passed, 1 total\n"),
    ("jest || jest -f", "Test Suites: 1 failed, 1 skipped, 1 passed, 2 of 4 total\nTests:       1 failed, 5 total\n",
     "Test Suites: 1 passed, 1 total\nTests:       1 passed, 1 total\n"),
    (PLAYWRIGHT, "  1 failed\n    [chromium] › a.spec.ts:3:1 › a ────\n  Testing stopped early after 1 maximum allowed "
     "failures.\n", "  1 passed (1.2s)\n"),
    (PLAYWRIGHT, "  1 failed\n    [chromium] › a.spec.ts:3:1 › a ────\n  3 did not run\n  2 passed (1.2s)\n",
     "  1 passed (1.2s)\n")])
def test_what_a_first_try_left_out_no_retry_of_the_failed_makes_up(command, first, again):
    why = "a try stopped before every test had run, and the next one ran only what had failed"
    for colour in ("", "\x1b[31m"):
        assert why in behind_zero(0, {}, None, [f"{colour}{first}", again], worth(command))["exit_hidden"]
    alone = command.split(" || ")[0]
    assert behind([first, again], f"{alone} || {alone}") == ["failed_first"], "the whole suite makes it up"


@pytest.mark.parametrize("command, first, again", [
    ("jest || jest --onlyFailures", "Test Suites: 1 failed, 1 skipped, 1 passed, 2 of 3 total\nTests:       1 failed, "
     "5 passed, 6 total\n", "Test Suites: 1 passed, 1 total\nTests:       1 passed, 1 total\n"),
    ("npx playwright test || npx playwright test --last-failed", "  1 failed\n    [chromium] › a.spec.ts:3:1 › a ────\n"
     "  5 passed (3.2s)\n", "  1 passed (1.2s)\n"),
    ("npx playwright test --workers=1 || npx playwright test --last-failed --retries=2",
     "  2 failed\n    [chromium] › a.spec.ts:3:1 › a ────\n", "  1 flaky\n    [chromium] › a.spec.ts:3:1 › a ────\n"
     "  1 passed (1.2s)\n"),
    ("pytest --maxfail 3 -n 4 || pytest --maxfail 3 -n 2", "1 failed, 4 passed in 0.10s\n", "5 passed in 0.10s\n")])
def test_a_flaky_test_that_passed_when_it_ran_again(command, first, again):
    said = behind_zero(0, {}, None, [first, again], worth(command))
    assert worth(command)[1] and list(said) == ["failed_first"] and "a flaky test" in said["failed_first"]


@pytest.mark.parametrize("command, output", [
    ("go test -race ./... || go test ./...", "--- FAIL: TestPay (0.00s)\nFAIL\nFAIL\tshop\t0.1s\nok  \tshop\t0.1s\n"),
    ("pytest || pytest -n 0 -p no:randomly", "1 failed, 4 passed in 0.10s\n5 passed in 0.10s\n"),
    ("pytest --maxfail 1 || pytest --maxfail 1 --lf", "1 failed in 0.10s\n1 passed in 0.10s\n"),
    ("pytest -m slow || pytest -m fast", "1 failed, 4 passed in 0.10s\n5 passed in 0.10s\n"),
    ("npx playwright test --project=web || npx playwright test --project=mobile",
     "  1 failed\n    [web] › a.spec.ts:3:1 › a ────\n  5 passed (3.2s)\n  6 passed (3.2s)\n")])
def test_a_second_run_of_something_else_is_no_retry(command, output):
    """`go test -race` finds a race, and the run without it does not."""
    assert worth(command) == (set(), "") and behind(output, command) == ["exit_hidden"]


def test_what_is_known_of_a_second_try():
    """Tools that count no test, `pre-commit` among them, said "a flaky test" too."""
    hooks = "pre-commit run -a || pre-commit run -a"
    said = behind_zero(0, {}, None, ["trailing-whitespace.....Failed\n", "trailing-whitespace.....Passed\n"],
                       worth(hooks))
    assert said == {"failed_first": "a try of its command did not end 0, and the next one did"}


def test_the_counts_of_a_command_that_ran_again():
    """The last try's, or the first one's where the next ran only what had failed in it: those passed since."""
    first, again = "2 failed, 1 error, 6 passed, 1 skipped in 0.10s\n", "3 passed, 7 deselected in 0.10s\n"
    assert green_counts([first, again], "failed", {}, None) == ({"passed": 9, "skipped": 1}, "pytest")
    assert green_counts([first, "9 passed, 1 skipped in 0.10s\n"], "again", {}, None)[0] == {"passed": 9, "skipped": 1}
    assert green_counts(["nothing read here", again], "failed", {}, None) == ({"passed": 3}, "pytest")
    assert green_counts(["nothing read here"] * 2, "failed", {}, None) == ({}, None)
    none = "Test Suites: 1 failed, 1 total\nTests:       0 total\n"     # its one file did not load
    assert green_counts([none, GREEN], "failed", {}, None) == ({"collected": 6, "passed": 6}, "jest")
    assert green_counts([first, "nothing read here"], "failed", {}, None)[0] == {"passed": 9, "skipped": 1}
    # One test failed in its body and again when it was taken down.
    twice, one = "1 failed, 2 passed, 1 error in 0.10s\n", "1 passed, 2 deselected in 0.10s\n"
    assert green_counts([twice, one], "failed", {}, None)[0] == {"passed": 3}
    # A gate that ran once keeps what was counted, and a green one no failed test.
    once = {"passed": 3, "failed": 1, "errors": 0}
    assert green_counts([first], "", once, "pytest") == ({"passed": 3, "errors": 0}, "pytest")
    assert green_counts([first, again], "failed", {"errors": 36}, "checker") == ({"errors": 36}, "checker")
    # A report file outranks what was printed: the last try's, or the first one's where the next ran less.
    file = {"passed": 7, "failed": 2, "errors": 1, "skipped": 0, "collected": 10}
    assert green_counts([first, again], "again", {"passed": 9}, "report/junit") == ({"passed": 9}, "report/junit")
    assert green_counts([first, again], "failed", {"passed": 3}, "report/junit", (file, "report/junit")) == \
        ({"passed": 10, "skipped": 0, "collected": 10}, "report/junit")
    assert green_counts([first, again], "failed", {"passed": 3}, "report/junit")[0] == {"passed": 9, "skipped": 1}
    assert green_counts([first, again], "failed", {"passed": 2, "collected": 2}, "report/junit",
                        (file, "report/junit")) == ({"passed": 9, "skipped": 0, "collected": 9}, "report/junit")
    empty = ({"passed": 0, "failed": 0, "errors": 0, "collected": 0}, "report/junit")
    assert green_counts(["x", again], "failed", {"passed": 3, "collected": 3}, "report/junit", empty) == \
        ({"passed": 3, "collected": 3}, "report/junit")


def test_what_each_try_printed():
    assert tries("again", f"a\n{_NEXT_TRY}\nb\n", f"c\n{_NEXT_TRY}\nd\n") == ["a\nc\n", "\nb\n\nd\n"]
    assert tries("again", "a", "c") == ["ac"] == tries("", "a", "c")
    assert tries("", f"a {_NEXT_TRY}", "") == [f"a {_NEXT_TRY}"], "a line somebody else printed"
