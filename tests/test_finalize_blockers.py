"""A release blocker nobody re-read still blocks: found by the independent review of 2026-12-22."""

import json

import pytest

from test_identity import finding, gate, night as night
from verdict_mcp.finalize_blockers import _subject, hold_blockers
from verdict_mcp.state import names_finding

LINE = "W-F-1 (Critical/P1) — charges twice"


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
    assert notes == ["release blocker(s) kept, not re-read this run: W-F-1"]
    # a blocker about nothing the record holds is the last run's own word
    assert held({"verdict": "fail", "release_blockers": ["the keys are public"]})[1] == []
    assert held(None)[1] == [] == held({"verdict": "fail"})[1]


def test_a_blocker_is_about_the_first_finding_it_names():
    findings = [{"id": "W-F-1"}, {"id": "W-F-12"}, {"id": "W-F-3"}]
    assert _subject("W-F-12: refunds go out twice", findings)["id"] == "W-F-12"
    assert _subject("W-F-3: waits, see W-F-1", findings)["id"] == "W-F-3"
    assert _subject("F-1 (Critical/P1) — said by its number", findings)["id"] == "W-F-1"
    assert _subject("the keys are public", findings) is None
    assert names_finding("W-F-1, W-F-3", "W-F-3") and not names_finding("W-F-12", "W-F-1")
