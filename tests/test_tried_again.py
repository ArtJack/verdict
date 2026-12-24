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
from verdict_mcp.gate_command import _NEXT_TRY, _worth, marked, tries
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
    # a runner nobody here can read, red and then green
    ([(1, "  5 passing\n  1 failing\n", ""), (0, "  6 passing\n", "")], "pass",
     "a try of its command did not end 0"),
    ([(1, "x  1 of 1 failed (100%)  00:01\n", ""), (0, "All specs passed!\n", "")], "pass",
     "the runner counted 1 failed, and none"),
    ([(0, GREEN, "")], "pass", None),
    ([(0, RED, "")], "fail", "a script hid the runner's exit code"),                # `jest | tee` inside it
    ([(0, RED + GREEN, "")], "fail", "a script hid the runner's exit code"),        # two suites, one of them red
    ([(1, RED + RED, ""), (0, RED + GREEN, "")], "fail", "a script hid the runner's exit code"),
    ([(1, RED, ""), (1, RED, "")], "fail", None),
], ids=["flaky", "flaky, on stderr", "flaky, on both", "flaky, nobody can read it", "flaky, only the red one is read",
        "green", "one try that hid its exit code", "one try of two suites", "the second try hid a red suite", "red"])
def test_a_command_that_is_tried_again(each, result, says, repo):
    got = gate(repo, *each)
    assert got["result"] == result
    assert says in str(got.get("failed_first") if result == "pass" else got.get("exit_hidden")) if says else \
        "failed_first" not in got and "exit_hidden" not in got
    assert got["command"] == f"{PY} suite.py || {PY} suite.py", "the record names the profile's command"
    assert _NEXT_TRY not in json.dumps(got)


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


def test_a_first_try_that_was_not_green_is_no_clean_pass_whatever_ran(repo, qa_root, capsys):
    each = [(1, "  5 passing\n  1 failing\n", ""), (0, "  6 passing\n", "")]
    (repo / "suite.py").write_text(SCRIPT.format(tries=each), encoding="utf-8")
    assert facts_main(["--repo", str(repo), "--qa-root", str(qa_root),
                       "--gate", f"web={PY} suite.py || {PY} suite.py",
                       "--gate", f"suite={PY} -c \"print('3 passed in 0.1s')\""]) == 0
    (qa_root / "judgment.json").write_text(json.dumps(judgment(findings=[], verdict="pass")), encoding="utf-8")
    assert finalize_main(["--qa-root", str(qa_root), "--judgment", str(qa_root / "judgment.json")]) == 1
    assert "gate web was red at first: a try of its command did not end 0" in capsys.readouterr().err


# ── which commands try the same tests again ──────────────────────────────────

@pytest.mark.parametrize("command", [
    "npm test || npm test", "yarn test || yarn test", "make test || make test", "tox || tox", "./test.sh || ./test.sh",
    "docker compose run --rm web pytest -q || docker compose run --rm web pytest -q", "mvn -q test || mvn -q test",
    "uv run --frozen tox -e pytest || uv run --frozen tox -e pytest", "CI=1 npm test || CI=1 npm test",
    "cd web && npm test || npm test", "npm test > out.txt 2>&1 || npm test > out.txt 2>&1"])
def test_a_command_nobody_knows_is_tried_again_in_the_same_words(command):
    assert _worth(command) == (set(), "again") and marked(command) != command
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
    assert _worth(command)[0] == {runner} and _worth(command)[1]


@pytest.mark.parametrize("command", [
    "pnpm -r jest", "pnpm --filter web jest", "pnpm -r --no-bail exec jest", "yarn workspaces foreach -A run jest",
    "yarn test", "npm test", "coverage run tests.py", "hatch test"])
def test_a_tool_that_runs_many_suites_is_not_taken_for_its_runner(command):
    """`pnpm -r --no-bail` goes on after a red package, and the last one's summary is not everybody's."""
    assert _worth(command) == (set(), "")
    assert behind(RED + GREEN, command) == ["exit_hidden"]


@pytest.mark.skipif(os.name == "nt", reason="how a POSIX shell is told")
def test_the_words_of_a_command_stay_as_they_were():
    say = f">&2 echo {_NEXT_TRY}; echo {_NEXT_TRY}"
    assert marked("pytest -k 'a || b' || pytest --lf -k 'a || b'") == \
        f"pytest -k 'a || b' || {{ {say}; pytest --lf -k 'a || b'; }}"
    for one in ("pytest -q", "npm test", "pytest || true", "pytest | tail -5", "pytest a || pytest b", "", "true"):
        assert marked(one) == one


def test_what_each_try_printed():
    twice = "npm test || npm test"
    assert tries(twice, f"a\n{_NEXT_TRY}\nb\n", f"c\n{_NEXT_TRY}\nd\n") == ["a\nc\n", "\nb\n\nd\n"]
    assert tries(twice, "a", "c") == ["ac"] == tries("npm test", "a", "c")
    assert tries("npm test", f"a {_NEXT_TRY}", "") == [f"a {_NEXT_TRY}"], "a line somebody else printed"
