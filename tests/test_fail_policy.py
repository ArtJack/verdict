"""A fail is never lowered past red gates, never lifted past the money rule, and the report says
which rule set it (VERDICT-F-95, F-94, F-91).

Three ways the rules of `gate_policy` met each other badly, each found by a probe of the
2026-12-10 audit and kept here as a test:

- F-95: the contract-dispute rule lowered a `fail` to `pass with risks` whenever nothing else
  blocked, and a red suite names no blocker, so a red suite's fail was lowered.
- F-94: the local tier records what a red night's verdict would be with green gates, and the
  next green night starts from it. It was counted before the money rule ran, and on a red night
  that rule does not run at all, so a proven money defect the change made was lifted away.
- F-91: when the dispute lowered a judged `fail` and the money rule raised it back, the record
  kept only the money rule, and the report said the hygiene scan had capped the verdict.
"""

import copy

from verdict_mcp.finalize_policy import gate_policy
from verdict_mcp.finalize_unstarted import RULE as UNSTARTED
from verdict_mcp.local_verdict import standing_verdict
from verdict_mcp.report_rule import rule_lines


def _disputed(fid="D-F-1", severity="Major", path="basket.py", line=10, fix_breaks=2):
    return {"id": fid, "title": "the doc says consume, the tests say keep", "status": "open",
            "severity": severity, "confidence": "proven", "failure_classification": "REAL_DEFECT",
            "fix_breaks_tests": fix_breaks, "anchors": [{"path": path, "line": line}]}


def _red_suite():
    return {"suite": {"result": "fail", "exit_code": 1, "counts": {"failed": 4, "passed": 100}}}


# ── F-95: a red suite's fail is never lowered ────────────────────────────────

def test_a_red_suites_fail_is_never_lowered_by_a_contract_dispute():
    state = {"verdict": "fail", "release_blockers": [], "gates": _red_suite(),
             "findings": [_disputed()]}
    notes = gate_policy(state, None, judgment={"verdict": "fail"})
    assert state["verdict"] == "fail", "four tests failed"
    assert "verdict_rule" not in state, "no rule changed the verdict"
    assert state["findings"][0]["contract_dispute"] is True, "the finding is still a dispute"
    assert any("the verdict stays 'fail'" in n and "suite" in n for n in notes), notes


def test_with_green_gates_the_dispute_still_lowers_a_fail_that_rested_on_it():
    state = {"verdict": "fail", "release_blockers": [],
             "gates": {"suite": {"result": "pass", "counts": {"passed": 104}}},
             "findings": [_disputed()]}
    gate_policy(state, None, judgment={"verdict": "fail"})
    assert state["verdict"] == "pass with risks"
    assert state["verdict_rule"]["rule"] == "contract dispute"


# ── F-94: a red night's fail lifts only past the money rule ──────────────────

DEFECT = {"id": "S-F-1", "title": "a refund is paid twice", "status": "open", "severity": "Major",
          "confidence": "proven", "failure_classification": "REAL_DEFECT",
          "anchors": [{"path": "orders.py", "line": 79}], "evidence": ["orders.py:79"]}


def in_night_1(path, line):
    return path == "orders.py"          # night 1's range made the defect


def in_night_2(path, line):
    return False                        # night 2's range is other commits


def _two_nights(night1_verdict, if_green):
    """Night 1 as finalize holds it (the local tier's `verdict_if_green` already in the state),
    then night 2 from the verdict `standing_verdict` hands it, with green gates."""
    s1 = {"verdict": night1_verdict, "release_blockers": [], "findings": [copy.deepcopy(DEFECT)]}
    if if_green:
        s1["last_run"] = {"local": {"model": "small", "verdict_if_green": if_green}}
    gate_policy(s1, None, risk_class="money", in_change=in_night_1)
    s2 = {"verdict": standing_verdict(s1), "release_blockers": list(s1["release_blockers"]),
          "findings": [copy.deepcopy(DEFECT)]}
    gate_policy(s2, None, risk_class="money", in_change=in_night_2)
    return s1, s2


def test_a_red_nights_fail_is_not_lifted_past_a_proven_money_defect():
    green_1, green_2 = _two_nights("pass with risks", None)
    assert green_1["verdict"] == "fail" and green_2["verdict"] == "fail", "the control"
    red_1, red_2 = _two_nights("fail", "pass with risks")
    local = red_1["last_run"]["local"]
    assert "verdict_if_green" not in local, "with green gates it still fails"
    assert local["model"] == "small", "the rest of the block stays"
    assert local["held_if_green"] == {"was": "pass with risks", "raised_by": ["S-F-1"],
                                      "rule": "risk_class money: a proven defect the change "
                                              "made blocks"}
    assert [b.split(":")[0] for b in red_1["release_blockers"]] == ["S-F-1"]
    assert red_2["verdict"] == "fail", "night 2 starts from the fail, not from a lifted verdict"


def test_a_red_nights_fail_still_lifts_when_the_money_rule_has_nothing_to_say():
    for risk_class, in_change in ((None, None), ("money", in_night_2)):
        s1 = {"verdict": "fail", "release_blockers": [], "findings": [copy.deepcopy(DEFECT)],
              "last_run": {"local": {"verdict_if_green": "pass with risks"}}}
        gate_policy(s1, None, risk_class=risk_class, in_change=in_change)
        assert s1["last_run"]["local"]["verdict_if_green"] == "pass with risks"
        assert standing_verdict(s1) == "pass with risks"


# ── F-91: the report names the rule that set the verdict, and the one before it ──

def _wording_state():
    return {"verdict": "fail", "release_blockers": ["T-F-1: total wrong"], "findings": [
        _disputed("T-F-1", "Critical", "old.py", 5, 3),
        {"id": "T-F-2", "title": "rounding", "status": "open", "severity": "Minor",
         "confidence": "proven", "failure_classification": "REAL_DEFECT",
         "anchors": [{"path": "new.py", "line": 9}], "evidence": ["new.py:9"]}]}


def test_the_dispute_lowered_and_the_money_rule_raised_and_both_are_on_the_record():
    state = _wording_state()
    gate_policy(state, None, risk_class="money", in_change=lambda path, line: path == "new.py",
                judgment={"verdict": "fail"})
    rule = state["verdict_rule"]
    assert state["verdict"] == "fail" and rule["rule"].startswith("risk_class money")
    assert (rule["was"], rule["judgment_said"]) == ("pass with risks", "fail")
    assert rule["after"] == {"rule": "contract dispute", "was": "fail", "capped": ["T-F-1"]}
    first, second = rule_lines(state)[:2]
    assert "hygiene scan" not in first, "the hygiene scan filed nothing"
    assert first == ("> Set by the harness (risk_class money: a proven defect the change made "
                     "blocks): the judgment said `fail`, which the contract dispute rule made "
                     "`pass with risks`; T-F-2.")
    assert second == ("> The contract dispute rule, before it: T-F-1 filed as a contract "
                      "dispute, the fix failing tests that pass at HEAD.")


def test_the_dispute_alone_says_what_it_capped():
    state = {"verdict": "fail", "release_blockers": [], "findings": [_disputed()]}
    gate_policy(state, None, judgment={"verdict": "fail"})
    assert rule_lines(state)[0] == (
        "> Set by the harness (contract dispute): the judgment said `fail`; D-F-1 filed as a "
        "contract dispute, the fix failing tests that pass at HEAD.")


def test_a_gate_that_never_started_after_a_dispute_names_both():
    state = {"verdict": "fail", "release_blockers": [], "findings": [_disputed()],
             "gates": {"suite": {"result": "unavailable", "exit_code": 127,
                                 "unavailable": "the command could not start (exit 127) — "
                                                "the environment is missing something"}}}
    gate_policy(state, None, judgment={"verdict": "fail"})
    assert state["verdict"] == "blocked"
    assert state["verdict_rule"]["rule"] == UNSTARTED
    assert state["verdict_rule"]["after"]["rule"] == "contract dispute"
    assert rule_lines(state)[0].startswith(
        f"> Set by the harness ({UNSTARTED}): the judgment said `fail`, which the contract "
        "dispute rule made `pass with risks`; gate suite never started")


# ── F-94 through finalize: the record the next night starts from ─────────────

import json  # noqa: E402

import pytest  # noqa: E402

from conftest import judgment  # noqa: E402
from test_filed import finding, run_finalize, three_lines, write_finding  # noqa: E402
from test_local_delta import PY  # noqa: E402
from verdict_mcp.harness import facts_main  # noqa: E402

RED = f"{PY} -c \"import sys; print('1 failed, 3 passed in 0.01s'); sys.exit(1)\""


@pytest.mark.parametrize("line,held", [(2, True), (1, False)])
def test_finalize_holds_a_red_nights_green_verdict_over_a_proven_money_defect(repo, qa_root,
                                                                              line, held):
    """Line 2 is the change's own (HEAD~1..HEAD); line 1 was there before it."""
    three_lines(repo)
    (qa_root / "profile.md").write_text(f"---\nrisk_class: money\ngates:\n  suite: {RED}\n---\n\n"
                                        "# QA Profile — widget\n", encoding="utf-8")
    assert facts_main(["--repo", str(repo), "--qa-root", str(qa_root),
                       "--range", "HEAD~1..HEAD"]) == 0
    facts_path = qa_root / "facts.json"
    facts = json.loads(facts_path.read_text(encoding="utf-8"))
    assert facts["gates"]["suite"]["result"] == "fail"
    # The program's own exit. A shell that cannot parse the command exits 2, and its error
    # quotes the line, summary and all, so the counts alone are no proof the suite ran.
    assert facts["gates"]["suite"]["exit_code"] == 1, "a suite that ran and failed"
    # What the local tier writes before it finalizes (small.py): red gates alone made the fail.
    facts["last_run"]["local"] = {"model": "small", "verdict_if_green": "pass with risks"}
    facts_path.write_text(json.dumps(facts), encoding="utf-8")
    write_finding(qa_root, finding("W-F-1", severity="Minor",
                                   evidence=[f"a.py:{line} — the guard"]))
    rc, state = run_finalize(qa_root, judgment(verdict="fail", findings=[]))
    assert rc == 0 and state["verdict"] == "fail"
    local = state["last_run"]["local"]
    if held:
        assert "verdict_if_green" not in local
        assert local["held_if_green"]["raised_by"] == ["W-F-1"]
        assert [str(b).split(":")[0] for b in state["release_blockers"]] == ["W-F-1"]
        assert standing_verdict(state) == "fail"
    else:
        assert local["verdict_if_green"] == "pass with risks" and "held_if_green" not in local
        assert standing_verdict(state) == "pass with risks"
