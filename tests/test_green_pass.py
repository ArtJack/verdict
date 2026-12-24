"""An unqualified `pass` has nothing against it: no red gate, no empty suite, no release blocker.

All four were recorded as `pass`, exit 0, until 2026-12-22: "1 failed, 1 passed" under a judgment
that said `pass`; a blocker reading "refunds are sent twice, do not ship"; `pytest | tail -5` with
a failure in it, read as `suite: pass`; and `node --test` whose glob matched no file.
"""

import json
import sys

import pytest

from conftest import judgment
from verdict_mcp.exit_zero import hidden_failure
from verdict_mcp.facts_suite import _counts, ran_nothing
from verdict_mcp.gate import evaluate
from verdict_mcp.gates_run import run_gates
from verdict_mcp.green_pass import RULE, against_pass, cap_unjudged, refused_pass
from verdict_mcp.harness import facts_main, finalize_main
from verdict_mcp.local_verdict import counts_measured

PY = f'"{sys.executable}"'


def says(text, code=0):
    """A gate that prints a runner's summary and ends with `code`."""
    lines = "; ".join(f"print({line!r})" for line in text.splitlines())
    return f'{PY} -c "{lines}; import sys; sys.exit({code})"'


def finalize(repo, qa_root, gate, *more, **judged):
    assert facts_main(["--repo", str(repo), "--qa-root", str(qa_root), "--gate", f"suite={gate}",
                       *more]) == 0
    (qa_root / "judgment.json").write_text(json.dumps(judgment(findings=[], verdict="pass", **judged)),
                                           encoding="utf-8")
    code = finalize_main(["--qa-root", str(qa_root), "--judgment", str(qa_root / "judgment.json")])
    path = qa_root / "state.json"
    return code, json.loads(path.read_text(encoding="utf-8")) if path.is_file() else None


@pytest.mark.parametrize("gate, judged, why", [
    (says("1 failed, 1 passed in 0.1s", 1), {}, "gate suite went red: fail (1 failed)"),
    (says("2 passed in 0.1s"), {"release_blockers": ["refunds are sent twice, do not ship"]},
     "release_blockers names 1: refunds are sent twice"),
    (says("1 failed, 4 passed in 0.1s"), {}, "gate suite went red: fail (1 failed)"),
    (says("# tests 0\n# pass 0\n# fail 0"), {}, "gate suite ran no test: the runner found no test"),
    (says("3 skipped in 0.1s"), {}, "gate suite ran no test: all 3 collected tests were skipped"),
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
    (says("2 passed in 0.1s"), [], {}),
    (says("2 passed in 0.1s"), [], {"release_blockers": ["None"]}),
    (says("2 passed in 0.1s"), [], {"release_blockers": ["no release blockers", "n/a"]}),
    (says("2 passed in 0.1s"), ["--gate", f"web={says('# tests 0')}"], {}),      # another suite ran
    (says("2 passed in 0.1s"), ["--gate", f"types={says('Found 36 errors in 4 files')}"], {}),
])
def test_an_honest_pass_is_still_a_pass(gate, more, judged, repo, qa_root, capsys):
    code, state = finalize(repo, qa_root, gate, *more, **judged)
    assert code == 0 and state["verdict"] == "pass", capsys.readouterr().err
    r = evaluate(str(qa_root), fail_on="fail", max_age_hours=None, min_run_number=None)
    assert r["exit_code"] == 0


def test_a_piped_suite_is_recorded_as_the_failure_it_is(repo):
    (gate,) = run_gates(repo, [("suite", says("FAILED tests/a.py::test_x - assert 1 == 2\n"
                                              "1 failed, 4 passed in 0.1s"))])[0].values()
    assert gate["result"] == "fail" and gate["exit_code"] == 0
    assert "the command ended 0 and its runner counted 1 failed" in gate["exit_hidden"]
    assert gate["failures"]["tests"] == ["tests/a.py::test_x"]


@pytest.mark.parametrize("output, hidden", [
    ("1 failed, 4 passed in 0.1s", True),
    ("Ran 5 tests in 0.1s\n\nFAILED (failures=1)", True),
    ("Tests: 1 failed, 4 passed, 5 total", True),
    ("test result: FAILED. 4 passed; 1 failed; 0 ignored", True),
    ("5 examples, 1 failure", True),
    ("5 passed in 0.1s", False),
    ("4 passed, 1 xfailed in 0.1s", False),
    ("Found 36 errors in 27 files (checked 90 source files)", False),        # a checker's ratchet
    ("DONE 13 tests, 1 failure in 2.1s", False),                             # tried again and passed
    ("Tests run: 3, Failures: 1, Errors: 0, Skipped: 0\nTests run: 3, Failures: 0, Errors: 0, Skipped: 0", False),
])
def test_which_summaries_say_that_a_green_exit_is_not_one(output, hidden):
    counts, dialect = _counts(output)
    assert counts, output
    assert bool(hidden_failure(0, counts, dialect)) is hidden
    assert hidden_failure(1, counts, dialect) is None, "the exit code said it already"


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
