"""One night on which the suite ran no test does not decide the ones after it.

A local run over a suite that skipped every test is `blocked`: nothing was measured (2026-12-22).
It cannot lift a `blocked` it did not make, so the night after, with the suite green again, was
`blocked` too, and every one after that; the `fail` a tester had given was gone from under it. What
the run would have said is kept, and the next one starts from it.
"""

import json
from datetime import date

import pytest

from conftest import git, judgment
from test_local_delta import ScriptedModel
from verdict_mcp import small
from verdict_mcp.finalize_policy import gate_policy
from verdict_mcp.gate_outcome import changes, describe, how_gates_ended
from verdict_mcp.harness import facts_main, finalize_main
from verdict_mcp.local_verdict import beneath, standing_verdict
from verdict_mcp.runner_sweep import sweep_blockers

RAN, SKIPPED = "3 passed in 0.1s", "5 skipped in 0.1s"
SUITE = {"result": "pass", "counts": {"passed": 3}}
IDLE = {"result": "pass", "counts": {"skipped": 5}, "executed_nothing": "all 5 were skipped"}
RED, CRASHED = {"result": "fail", "exit_code": 1, "counts": {"failed": 1}}, {"result": "fail", "exit_code": 2}


@pytest.fixture()
def nights(repo, qa_root):
    """Each call is one commit and one local night whose suite prints `says`."""
    (qa_root / "profile.md").write_text(
        "---\ngates:\n  suite: cat suite.txt; exit $(cat code.txt)\n---\n\n# QA Profile\n", encoding="utf-8")

    def night(says, code=0, tester=None):
        (repo / "suite.txt").write_text(f"{says}\n", encoding="utf-8")
        (repo / "code.txt").write_text(f"{code}\n", encoding="utf-8")
        (repo / "n.md").write_text((repo / "n.md").read_text(encoding="utf-8") + "n\n" if (repo / "n.md").exists()
                                   else "n\n", encoding="utf-8")
        git(["add", "-A"], repo)
        git(["commit", "-qm", "n"], repo)
        if tester is not None:
            assert facts_main(["--repo", str(repo), "--qa-root", str(qa_root)]) == 0
            (qa_root / "judgment.json").write_text(json.dumps(judgment(**tester)), encoding="utf-8")
            assert finalize_main(["--qa-root", str(qa_root), "--judgment", str(qa_root / "judgment.json")]) == 0
        else:
            assert small.run(repo, qa_root, ScriptedModel(), 4, None, 0, prove=False, delta=True) == 0
        return json.loads((qa_root / "state.json").read_text(encoding="utf-8"))["verdict"]
    return night


@pytest.mark.parametrize("stood", ["pass with risks", "fail"])
def test_a_night_that_ran_nothing_is_blocked_and_the_next_one_is_not(stood, nights, qa_root):
    assert nights(RAN, tester={"verdict": stood}) == stood
    assert nights(SKIPPED) == "blocked"
    report = (qa_root / json.loads((qa_root / "state.json").read_text(encoding="utf-8"))["last_run"]["report"])
    said = report.read_text(encoding="utf-8")
    assert "None of the project's tests ran (5 skipped), so this run judged nothing." in said
    assert "| `suite` | pass, ran no test | 0 |" in said, "and why it is blocked is in the table"
    assert nights(SKIPPED) == "blocked", "and a second one keeps what the first kept"
    assert nights(RAN) == stood
    local = json.loads((qa_root / "state.json").read_text(encoding="utf-8"))["last_run"]["local"]
    assert "verdict_if_measured" not in local


def test_a_night_that_ran_nothing_keeps_a_fail_the_gates_alone_had_made(nights):
    assert nights(RAN, tester={}) == "pass with risks"
    assert nights("1 failed in 0.1s", code=1) == "fail"
    assert nights(SKIPPED) == "blocked" and nights(RAN) == "pass with risks"


def test_what_a_tester_blocked_stays_blocked(nights):
    assert nights(RAN, tester={"verdict": "blocked"}) == "blocked"
    assert nights(SKIPPED) == "blocked" and nights(RAN) == "blocked"


def test_what_a_run_keeps_beneath_its_verdict():
    def facts(**gates):
        return {"gates": gates}
    assert beneath(facts(suite=SUITE), "pass") == {} == beneath(facts(suite=SUITE), "fail")
    assert beneath(facts(suite=RED), "pass with risks") == {"verdict_if_green": "pass with risks"}
    assert beneath(facts(suite=RED), "fail") == {}, "a fail without the red gate is judgment's"
    assert beneath(facts(suite=IDLE), "fail") == {"verdict_if_measured": "fail"}
    assert beneath(facts(suite=IDLE, lint=CRASHED), "pass") == {"verdict_if_measured": "pass"}

    def after(verdict, **local):
        return standing_verdict({"verdict": verdict, "last_run": {"local": local}})
    assert after("blocked", verdict_if_measured="fail") == "fail"
    assert after("blocked", verdict_if_measured="pass") == "pass"
    assert after("blocked", verdict_if_measured="fine") == "blocked", "no word a verdict can be"
    assert after("blocked", verdict_if_green="pass") == "blocked"
    assert after("fail", verdict_if_measured="pass") == "fail", "only the block is lifted"


def test_the_money_rule_reads_the_verdict_beneath_a_block():
    """The next night's range does not hold the defect any more, so the rule runs now or never."""
    def night(mine):
        state = {"verdict": "blocked", "release_blockers": [], "findings": [{
                     "id": "S-F-1", "title": "charged twice", "severity": "Major", "status": "open",
                     "confidence": "proven", "failure_classification": "REAL_DEFECT",
                     "anchors": [{"path": "pay.py", "line": 6}]}],
                 "last_run": {"local": {"model": "small", "verdict_if_measured": "pass with risks"}}}
        return state, gate_policy(state, None, risk_class="money", in_change=lambda path, line: mine)
    state, notes = night(True)
    assert state["verdict"] == "blocked" and standing_verdict(state) == "fail"
    assert [b.split(":")[0] for b in state["release_blockers"]] == ["S-F-1"]
    assert state["last_run"]["local"]["held_if_green"]["was"] == "pass with risks"
    assert notes == ["verdict under the 'blocked' is 'fail': risk_class money: a proven defect the change made "
                     "blocks, and S-F-1 proven in the change — the next run starts from the fail, not from "
                     "'pass with risks'"]
    state, _ = night(False)
    assert standing_verdict(state) == "pass with risks" and state["release_blockers"] == []


def test_a_suite_that_ran_nothing_did_not_end_as_one_that_ran():
    """Read as the same `pass`, a quiet night repeated the block, and a sweep carried it."""
    assert describe(IDLE) == "ran no test" and describe(SUITE) == "pass"
    assert changes({"suite": IDLE}, {"suite": SUITE}) == ["gate suite: ran no test → pass"]
    assert changes({"suite": SUITE}, {"suite": IDLE}) == ["gate suite: pass → ran no test"]
    assert changes({"suite": IDLE}, {"suite": IDLE}) == []
    assert changes(how_gates_ended({"suite": IDLE}), {"suite": SUITE}) == ["gate suite: ran no test → pass"]
    facts = {"evidence_drift": {"status": "measured", "summary": {}}, "gates": {"suite": SUITE},
             "test_ids": {"status": "measured", "added_count": 0, "removed_count": 0}}
    assert sweep_blockers(facts, {"run_number": 17, "gates": {"suite": IDLE}}, [], date(2026, 12, 8)) == [
        "gate suite ran no test in run 17 and passes now"]
