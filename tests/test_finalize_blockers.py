"""A release blocker nobody re-read still blocks: found by the independent review of 2026-12-22."""

import json
import sys

import pytest

from test_identity import accept_it, finding, gate, night as night
from verdict_mcp import accept
from verdict_mcp.finalize_blockers import _subject, cap_outgrown, hold_blockers, stood
from verdict_mcp.finalize_policy import gate_policy
from verdict_mcp.gate import news_line
from verdict_mcp.state import names_finding

LINE = "W-F-1 (Critical/P1) — charges twice"
GREEN = f"suite=\"{sys.executable}\" -c \"print('3 passed in 0.10s')\""


def state_of(qa_root):
    return json.loads((qa_root / "state.json").read_text(encoding="utf-8"))


@pytest.fixture()
def blocked(night):
    """One open Critical, a `fail` that rests on it, and the gate at exit 1."""
    night(finding(severity="Critical", title="charges twice"), verdict="fail", release_blockers=[LINE])
    return night


def test_a_run_that_never_looked_does_not_open_the_gate(blocked, qa_root, capsys):
    """A gate over a change to the README judged `pass with risks`, and exit 1 became exit 0."""
    capsys.readouterr()
    code, by_id = blocked(verdict="pass with risks")
    said, state, r = capsys.readouterr().err, state_of(qa_root), gate(qa_root)
    assert code == 0 and by_id["W-F-1"]["status"] == "open"
    assert state["verdict"] == "fail" and state["release_blockers"] == [LINE] and r["exit_code"] == 1
    assert state["verdict_rule"]["rule"] == "a release blocker nobody re-read"
    assert state["verdict_rule"]["was"] == "pass with risks" and state["verdict_rule"]["raised_by"] == ["W-F-1"]
    assert "verdict held at 'fail', not 'pass with risks': W-F-1 blocked the release" in said
    report = (qa_root / state["last_run"]["report"]).read_text(encoding="utf-8")
    assert "Set by the harness (a release blocker nobody re-read): the judgment said `pass with risks`" in report
    blocked(verdict="pass with risks")
    assert state_of(qa_root)["verdict"] == "fail", "and the night after"


@pytest.mark.parametrize("judged", [
    {"still_open": ["W-F-1"]}, {"resolved": ["W-F-1"]},
    {"findings": [finding(severity="Major", title="charges twice, on retry only")]}],
    ids=["re-read, blocks no longer", "gone", "filed again, less severe"])
def test_a_run_that_looked_has_the_last_word(judged, blocked, qa_root):
    findings = judged.pop("findings", [])
    code, _ = blocked(*findings, verdict="pass with risks", **judged)
    state = state_of(qa_root)
    assert code == 0 and state["verdict"] == "pass with risks" and state["release_blockers"] == []
    assert "verdict_rule" not in state


def test_a_judgment_that_speaks_of_the_blocker_itself_is_not_corrected(blocked, qa_root):
    blocked(verdict="pass with risks", release_blockers=["W-F-1 waits for the owner"])
    state = state_of(qa_root)
    assert state["verdict"] == "pass with risks" and state["release_blockers"] == ["W-F-1 waits for the owner"]


@pytest.mark.parametrize("between", [1, 3])
def test_a_blocked_run_in_between_lifts_nothing(between, blocked, qa_root):
    """The rule looked one run back. A night whose environment was broken stood between, and the
    silence of the one after it opened the gate: exit 1, 3, 0."""
    for _ in range(between):
        blocked(verdict="blocked")
        state = state_of(qa_root)
        assert state["verdict"] == "blocked" and state["release_blockers"] == [LINE]
    blocked(verdict="pass with risks")
    assert state_of(qa_root)["verdict"] == "fail" and gate(qa_root)["exit_code"] == 1
    blocked(still_open=["W-F-1"], verdict="pass with risks")
    assert state_of(qa_root)["verdict"] == "pass with risks", "a run that looked may"


def test_a_run_nobody_signs_still_carries_what_blocked_the_last_one():
    """On two models the rule returned before the blockers were read, and they left the record."""
    state = {"verdict": "pass with risks", "release_blockers": [],
             "findings": [{"id": "W-F-1", "status": "open", "severity": "Critical", "carried_forward": "x"}]}
    notes = gate_policy(state, {"models": {"a": 1, "b": 2}}, previous={"verdict": "fail", "release_blockers": [LINE]})
    assert state["verdict"] == "blocked" and state["release_blockers"] == [LINE] and len(notes) == 2
    assert state["verdict_rule"]["rule"] == "one model" and state["verdict_rule"]["after"]["was"] == "pass with risks"


def test_what_the_blockers_stand_behind():
    rows = [{"verdict": v} for v in ("pass", "fail", "blocked", "blocked")]
    assert stood({"verdict": "blocked"}, rows) == "fail" and stood({"verdict": "pass"}, rows) == "pass"
    assert stood({"verdict": "blocked"}, []) == "blocked" and stood(None, None) is None


def held(previous, verdict="pass with risks", own=(), **f):
    state = {"verdict": verdict, "release_blockers": list(own),
             "findings": [{"id": "W-F-1", "status": "open", "carried_forward": "x", **f},
                          {"id": "W-F-12", "status": "open"}]}
    notes = hold_blockers(state, previous, {"was": verdict})
    return state, notes


def test_what_the_rule_holds_and_what_it_leaves():
    stood = {"verdict": "fail", "release_blockers": [LINE]}
    assert held(stood)[0]["verdict"] == "fail"
    for untouched in ({"status": "resolved"}, {"status": "accepted"}):       # settled since
        state, notes = held(stood, **untouched)
        assert (state["verdict"], state["release_blockers"], notes) == ("pass with risks", [], [])
    # what stood was not a `fail`: the blocker is kept, and nothing over one is a clean pass
    state, notes = held({**stood, "verdict": "pass with risks"}, verdict="pass")
    assert state["verdict"] == "pass with risks" and state["verdict_rule"]["was"] == "pass"
    state, notes = held(stood, verdict="blocked")
    assert state["verdict"] == "blocked" and state["release_blockers"] == [LINE] and "verdict_rule" not in state
    assert notes == ["release blocker(s) kept: W-F-1 blocked the release on the last run, is open, and "
                     "was not re-read on this one"]
    assert held(None)[1] == [] == held({"verdict": "fail"})[1]


def test_a_blocker_about_nothing_the_record_holds_is_dropped_aloud():
    """No later run could settle it, so it is not held: whoever judged is told, and can list it again."""
    last = {"verdict": "fail", "release_blockers": ["the keys are public"]}
    state, notes = held(last)
    assert (state["verdict"], state["release_blockers"]) == ("pass with risks", [])
    (note,) = notes
    assert note.startswith("release blocker(s) of the last run dropped") and "the keys are public" in note
    assert held(last, own=["the keys are public"])[1] == [], "listed again"
    assert held({**last, "verdict": "pass with risks"})[1] == [], "it held no `fail`"
    state, notes = held({**last, "release_blockers": [LINE, "the keys are public"]})
    assert state["verdict"] == "fail" and state["release_blockers"] == [LINE] and len(notes) == 2


SHOWS = {"command": f"{sys.executable} -c \"import sys; sys.exit('charged twice')\"",
         "expect": {"exit": 1, "stderr_contains": "charged twice"}}


def test_a_resolution_the_harness_refused_opens_no_gate(night, qa_root, capsys):
    """Named `resolved` while its repro still reproduces: the finding stayed open, its blocker left the
    list and the gate went from exit 1 to exit 0 without a word (VERDICT-F-97)."""
    night(finding(severity="Critical", title="charges twice", repro=SHOWS), verdict="fail", release_blockers=[LINE])
    assert gate(qa_root)["exit_code"] == 1
    capsys.readouterr()
    code, by_id = night(resolved=["W-F-1"], verdict="pass with risks")
    said, state = capsys.readouterr().err, state_of(qa_root)
    assert code == 0 and by_id["W-F-1"]["status"] == "open"
    assert "still reproduces" in by_id["W-F-1"]["resolution_refused"]
    assert state["verdict"] == "fail" and state["release_blockers"] == [LINE] and gate(qa_root)["exit_code"] == 1
    rule = state["verdict_rule"]
    assert rule["rule"] == "a release blocker called gone that is still there" and rule["raised_by"] == ["W-F-1"]
    assert "verdict held at 'fail', not 'pass with risks': W-F-1 blocked the release" in said
    assert "was called resolved on this one, over a measurement that says it is still there" in said
    # The mark is that run's alone: a tester who then says it is there and no longer blocks is heard.
    night(still_open=["W-F-1"], verdict="pass with risks")
    assert state_of(qa_root)["verdict"] == "pass with risks" and state_of(qa_root)["release_blockers"] == []


def test_a_refused_resolution_has_no_word_on_what_blocks():
    last = {"verdict": "fail", "release_blockers": [LINE]}
    refused = {"resolution_refused": "its repro still reproduces"}
    state = {"verdict": "pass with risks", "release_blockers": ["W-F-1 waits for the owner"],
             "findings": [{"id": "W-F-1", "status": "open", **refused}]}
    (note,) = hold_blockers(state, last, {"was": "pass with risks"})
    assert state["verdict"] == "fail" and state["release_blockers"] == ["W-F-1 waits for the owner"]
    assert "Name it in `still_open` when it no longer blocks" in note
    # beside one nobody re-read, each is given its own reason
    state = {"verdict": "pass", "findings": [{"id": "W-F-1", "status": "open", **refused},
                                             {"id": "W-F-2", "status": "open", "carried_forward": "x"}]}
    hold_blockers(state, {**last, "release_blockers": [LINE, "W-F-2 too"]}, {"was": "pass"})
    assert state["verdict_rule"]["raised_by"] == ["W-F-1", "W-F-2"]
    assert state["verdict_rule"]["rule"] == "a release blocker nobody re-read"
    assert state["verdict_rule"]["reason"].count("blocked the release on the last run") == 2


def test_a_blocker_is_about_the_first_finding_it_names():
    findings = [{"id": "W-F-1"}, {"id": "W-F-12"}, {"id": "W-F-3"}]
    assert _subject("W-F-12: refunds go out twice", findings)["id"] == "W-F-12"
    assert _subject("W-F-3: waits, see W-F-1", findings)["id"] == "W-F-3"
    assert _subject("F-1 (Critical/P1) — said by its number", findings)["id"] == "W-F-1"
    assert _subject("the keys are public", findings) is None
    assert names_finding("W-F-1, W-F-3", "W-F-3") and not names_finding("W-F-12", "W-F-1")


# ── an acceptance that no longer holds ───────────────────────────────────────

def test_an_old_record_with_an_outgrown_acceptance_loses_no_night(night, qa_root, capsys):
    """Accepted as Minor, filed again as Critical, and still `accepted`: what the record held before
    2026-12-22. The finding is open again, and every night that carries `pass` was refused for it."""
    night(finding(severity="Minor", priority="P3"), verdict="pass", gate=GREEN)
    assert accept_it(qa_root) == 0
    state = state_of(qa_root)
    state["findings"][0].update(severity="Critical", priority="P0", status="accepted", delta="ACCEPTED",
                                accepted={"by": "Art", "on": "2026-12-01", "citation": "x", "reason": "y"})
    (qa_root / "state.json").write_text(json.dumps(state), encoding="utf-8")
    capsys.readouterr()
    code, by_id = night(verdict="pass", gate=GREEN)
    said, state, f = capsys.readouterr().err, state_of(qa_root), by_id["W-F-1"]
    assert code == 0 and state["verdict"] == "pass with risks" and f["status"] == "open"
    assert "carried_forward" in f and f["accepted_outgrown"]["at_run"] == 2 and "accepted" not in f
    assert "verdict capped at 'pass with risks', not 'pass': the acceptance of W-F-1 was taken back, or" in said
    assert "W-F-1 (Critical, " in news_line(gate(qa_root)), "and the night says so"
    code, by_id = night(verdict="pass with risks")
    assert code == 0 and by_id["W-F-1"]["accepted_outgrown"]["at_run"] == 2
    assert not gate(qa_root)["news"]["new"], "once"


def test_taking_an_acceptance_back_loses_no_night(night, qa_root, capsys):
    """A Critical somebody had accepted, under a `pass`. The gate says fail at once; every sweep and
    every local night after it was refused, until a tester ran."""
    night(finding(severity="Critical", priority="P0"), verdict="pass with risks", gate=GREEN)
    assert accept_it(qa_root) == 0
    code, by_id = night(verdict="pass", gate=GREEN)
    assert code == 0 and by_id["W-F-1"]["status"] == "accepted" and state_of(qa_root)["verdict"] == "pass"
    assert accept.main([str(qa_root), "W-F-1", "--revoke", "--by", "Art", "--reason", "it is real money"]) == 0
    code, by_id = night(verdict="pass", gate=GREEN)
    state = state_of(qa_root)
    assert code == 0 and by_id["W-F-1"]["status"] == "open" and state["verdict"] == "pass with risks"
    assert state["verdict_rule"]["rule"] == "an acceptance that no longer holds"


def test_a_pass_the_tester_gives_over_its_own_critical_is_still_refused(night, qa_root, capsys):
    night(finding(severity="Minor", priority="P3"), verdict="pass", gate=GREEN)
    assert accept_it(qa_root) == 0
    code, _ = night(finding(severity="Critical", priority="P0"), verdict="pass", gate=GREEN)
    assert code == 1 and "`pass` with open Critical/Blocker findings: W-F-1" in capsys.readouterr().err


def test_what_the_cap_is_for():
    grew = {"id": "W-F-1", "status": "open", "severity": "Critical", "accepted_outgrown": {}, "carried_forward": "x"}
    grew["accepted_outgrown"] = {"by": "Art"}
    for f, verdict, now in ((grew, "pass", "pass with risks"), (grew, "blocked", "blocked"),
                            ({**grew, "severity": "Major"}, "pass", "pass"),
                            ({**grew, "status": "accepted"}, "pass", "pass")):
        state = {"verdict": verdict, "findings": [f]}
        notes = cap_outgrown(state, {"was": verdict})
        assert state["verdict"] == now and bool(notes) is (now != verdict)
