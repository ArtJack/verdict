"""A release blocker nobody re-read still blocks: found by the independent review of 2026-12-22."""

import json
import sys

import pytest

from test_identity import accept_it, finding, gate, night as night
from verdict_mcp import accept
from verdict_mcp.finalize_blockers import about, cap_outgrown, hold_blockers, rests_on, still_blocking, stood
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
    # the record says itself what is under its verdict, and its own row in the history does not
    red, idle = ({"last_run": {"local": {f"verdict_if_{key}": "pass"}}} for key in ("green", "measured"))
    assert stood({"verdict": "fail", **red}, rows) == "pass" == stood({"verdict": "blocked", **idle}, rows)
    # a tester's `blocked`, and a red night after it: the row of that night is a `fail`, and nothing stood there
    red["last_run"]["local"]["verdict_if_green"] = "blocked"
    history = [{"verdict": v, "run_number": n} for n, v in enumerate(("pass with risks", "blocked", "fail"), 1)]
    assert stood({**history[-1], **red}, history) == "pass with risks"


def held(previous, verdict="pass with risks", own=(), **f):
    state = {"verdict": verdict, "release_blockers": list(own),
             "findings": [{"id": "W-F-1", "status": "open", "carried_forward": "x", **f},
                          {"id": "W-F-12", "status": "open"}]}
    notes = hold_blockers(state, previous, {"was": verdict})
    return state, notes


def test_what_the_rule_holds_and_what_it_leaves():
    stood = {"verdict": "fail", "release_blockers": [LINE], "findings": [{"id": "W-F-1", "status": "open"}]}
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


CLOSED = {"status": "resolved", "delta": "RESOLVED", "resolved_by": "measurement (repro)"}


@pytest.mark.parametrize("night, f, line, kept", [
    ({"engine": "verdict-local"}, CLOSED, LINE, False), ({}, CLOSED, LINE, True),
    ({"engine": "verdict-local"}, {}, LINE, True), ({"engine": "verdict-local"}, CLOSED, "the keys are public", True),
    ({"engine": "verdict-local"}, {**CLOSED, "resolved_by": None}, LINE, True),
    ({"engine": "verdict-local"}, CLOSED, "W-F-1 and W-F-12: charged twice", True)],
    ids=["mended", "a tester's own line", "open as before", "about no finding", "closed another way", "one is open"])
def test_a_night_with_no_tester_keeps_no_line_over_what_it_measured_as_mended(night, f, line, kept):
    """It copies the last run's lines before any repro is weighed, so the line stayed beside a finding that its
    repro had closed (2026-12-24). The `fail` stays, for a run with judgment to lift."""
    state = {"verdict": "fail", "release_blockers": [line], "last_run": night, "findings": [
        {"id": "W-F-1", "status": "open", **f}, {"id": "W-F-12", "status": "open"}]}
    last = {"verdict": "fail", "release_blockers": [line], "findings": [{"id": "W-F-1", "status": "open"}]}
    hold_blockers(state, last, {"was": "fail"})
    assert state["release_blockers"] == ([line] if kept else []) and state["verdict"] == "fail"


def test_a_blocker_about_nothing_the_record_holds_is_dropped_aloud():
    """No later run could settle it, so it is not held: whoever judged is told, and can list it again."""
    last = {"verdict": "fail", "release_blockers": ["the keys are public"]}
    state, notes = held(last)
    assert (state["verdict"], state["release_blockers"]) == ("pass with risks", [])
    (note,) = notes
    assert note.startswith("release blocker(s) of the last run dropped") and "the keys are public" in note
    assert held(last, own=["the keys are public"])[1] == [], "listed again"
    # so is one about a finding that was settled before the line was written
    worse = {"verdict": "fail", "release_blockers": ["W-F-1 is worse than it was accepted as"],
             "findings": [{"id": "W-F-1", "status": "accepted"}]}
    (note,) = held(worse, status="accepted")[1]
    assert "worse than it was accepted as" in note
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


@pytest.mark.parametrize("line, ids", [
    ("W-F-12: refunds go out twice", ["W-F-12"]),
    ("F-1 (Critical/P1) — said by its number", ["W-F-1"]),
    ("W-F-1 and W-F-3 (Critical): the customer is charged twice", ["W-F-1", "W-F-3"]),
    ("charged twice (W-F-3/W-F-12); so is a refund, W-F-1", ["W-F-3", "W-F-12", "W-F-1"]),
    ("W-F-3: waits, see W-F-1", ["W-F-3"]),
    ("W-F-3: waits (see also W-F-1, W-F-12)", ["W-F-3"]),
    ("W-F-3: waits, see W-F-1. A refund is wrong too: W-F-12", ["W-F-3", "W-F-12"]),
    ("see W-F-1", ["W-F-1"]),
    ("W-F-1 charges twice, W-F-1 refunds twice", ["W-F-1"]),
    ("the keys are public", []),
    # ids nobody wrote out: with both ends mended, the ones between them blocked nothing any more
    ("W-F-1..W-F-4: charged twice", ["W-F-1", "W-F-3"]), ("W-F-3..W-F-1 charge twice", ["W-F-1", "W-F-3"]),
    ("F-2 to F-12 (Critical)", ["W-F-3", "W-F-12"]), ("W-F-2 through W-F-4", ["W-F-3"]),
    ("W-F-1–W-F-3", ["W-F-1", "W-F-3"]), ("W-F-2-11: charged twice", ["W-F-3"]), ("X-F-1..X-F-3", []),
    ("W-F-1/3 charge twice", ["W-F-1", "W-F-3"]), ("W-F-2, 3 and 12 charge twice", ["W-F-3", "W-F-12"]),
    ("W-F-1 and 3: charged twice", ["W-F-1", "W-F-3"]),
    # and numbers that are none
    ("W-F-1, 3 customers were charged twice", ["W-F-1"]), ("W-F-1: charged 3 times", ["W-F-1"]),
    ("W-F-1 and 3 others", ["W-F-1"]), ("W-F-1 — W-F-12 waits for it", ["W-F-1", "W-F-12"]),
    ("W-F-1-2026-12-23: charged twice", ["W-F-1"])])
def test_what_a_blocker_line_is_about(line, ids):
    findings = [{"id": "W-F-1"}, {"id": "W-F-12"}, {"id": "W-F-3"}, {"title": "no id"}]
    assert sorted(f["id"] for f in about(line, findings)) == sorted(ids)
    assert names_finding("W-F-1, W-F-3", "W-F-3") and not names_finding("W-F-12", "W-F-1")


@pytest.mark.parametrize("key", ["EXAMPLE.COM-", "my.site-2-", "W-", "A.B.C-"])
@pytest.mark.parametrize("line, numbers", [
    ("{0}F-1..{0}F-3: the money is wrong", "123"), ("{0}F-1 to {0}F-2 (Critical)", "12"), ("{0}F-2..3: twice", "23"),
    ("{0}F-1, 2 and 3 (Critical): the money is wrong", "123"), ("F-1..F-2", "12"), ("{0}F-3: a label", "3"),
    ("{0}F-1—{0}F-3", "123"), ("0.96.{0}F-1 is another project's", "")])
def test_the_name_of_a_project_may_hold_a_dot(line, numbers, key):
    """`verdict-facts` mints `EXAMPLE.COM-F-1` in a folder called `example.com`. There a range named its two ends,
    and the Critical between them was let go (2026-12-24)."""
    findings = [{"id": f"{key}F-{n}"} for n in (1, 2, 3)]
    assert [f["id"][-1] for f in about(line.format(key), findings)] == list(numbers)


GRADED = [{"id": "W-F-1", "severity": "Critical"}, {"id": "W-F-2", "severity": "Minor"},
          {"id": "W-F-3", "severity": "Critical"}, {"id": "W-F-4", "severity": "Major"},
          {"id": "W-F-5", "severity": "Trivial"}]


@pytest.mark.parametrize("line, ids", [
    ("W-F-1: charges twice (same function as W-F-2)", ["W-F-1"]),
    ("W-F-1: charges twice. W-F-5 is cosmetic and does not block", ["W-F-1"]),
    ("W-F-1: charges twice, W-F-2 and W-F-3 too", ["W-F-1", "W-F-3"]),
    ("W-F-1, W-F-2: money moves twice", ["W-F-1", "W-F-2"]),
    ("W-F-1 (Critical/P1), W-F-2 (Minor/P3) — money moves twice", ["W-F-1", "W-F-2"]),
    ("W-F-1: charges twice; W-F-4 ships twice", ["W-F-1", "W-F-4"]),
    ("a label is wrong, W-F-2, and W-F-1 charges twice", ["W-F-2", "W-F-1"])])
def test_a_minor_that_a_line_only_mentions_is_not_what_it_is_about(line, ids):
    assert [f["id"] for f in about(line, GRADED)] == ids


@pytest.mark.parametrize("line, about_it, rests", [
    ("W-F-1: charged twice, like W-F-3", ["W-F-1"], ["W-F-1", "W-F-3"]),
    ("W-F-1: charged twice (see also W-F-4, W-F-5)", ["W-F-1"], ["W-F-1", "W-F-4"]),
    ("charged twice, see W-F-3 and W-F-1", ["W-F-3", "W-F-1"], ["W-F-3", "W-F-1"]),
    ("W-F-1: charged twice, like W-F-3..W-F-5", ["W-F-1"], ["W-F-1", "W-F-3", "W-F-4"]),
    ("W-F-2: a label", ["W-F-2"], ["W-F-2"]), ("the keys are public", [], [])])
def test_a_line_may_rest_on_every_finding_it_names_but_a_minor_it_only_mentions(line, about_it, rests):
    """Read as a pointer, `like W-F-3` blocked nothing: with W-F-1 mended, the gate opened over a Critical
    the same line named (2026-12-23)."""
    assert [f["id"] for f in about(line, GRADED)] == about_it and [f["id"] for f in rests_on(line, GRADED)] == rests


# ── a line about two findings, and a `fail` that names none ──────────────────

TWO = [finding(severity="Critical", title="charges twice", repro=SHOWS),
       finding(severity="Critical", title="refunds twice", id="W-F-2", evidence=["app/b.py:1 — `def b():`"])]


BOTH = ["W-F-2 and W-F-1 (Critical): the customer is charged twice"]
SEE, LIKE = ["the customer is charged twice (see W-F-2, W-F-1)"], ["W-F-2: refunds go out twice, like W-F-1"]


@pytest.mark.parametrize("lines, judged, behind", [
    (SEE, {"resolved": ["W-F-2"]}, ["W-F-1"]), (LIKE, {"resolved": ["W-F-2"]}, ["W-F-1"]),
    (["W-F-1..W-F-2: money moves twice"], {"still_open": ["W-F-1"]}, ["W-F-2"]),
    (BOTH, {"resolved": ["W-F-1", "W-F-2"]}, ["W-F-1"]), (BOTH, {"resolved": ["W-F-2"]}, ["W-F-1"]),
    (BOTH, {"resolved": ["W-F-1"]}, ["W-F-1", "W-F-2"]),
    (BOTH, {"resolved": ["W-F-2"], "still_open": ["W-F-1"]}, []),
    ([], {}, ["W-F-1", "W-F-2"]), ([], {"still_open": ["W-F-1", "W-F-2"]}, []),
    (["the customer is charged twice, do not ship"], {"resolved": ["W-F-1", "W-F-2"]}, ["W-F-1"])],
    ids=["both only pointed to", "one only pointed to", "one end of a span, unread",
         "one still there", "one nobody named", "one still there, one unread", "both settled",
         "no line, nobody looked", "no line, both re-read", "a line without an id, one still there"])
def test_every_finding_behind_a_fail_is_settled_before_it_is_lifted(lines, judged, behind, night, qa_root, capsys):
    """With the first finding of a line fixed, the second blocked nothing; and a `fail` with no line,
    or none that named a finding, was lifted whatever a measurement said: exit 1, then exit 0."""
    night(*TWO, verdict="fail", release_blockers=lines)
    assert gate(qa_root)["exit_code"] == 1
    capsys.readouterr()
    code, by_id = night(verdict="pass with risks", **judged)
    said, state = capsys.readouterr().err, state_of(qa_root)
    assert code == 0 and state["verdict"] == ("fail" if behind else "pass with risks")
    assert gate(qa_root)["exit_code"] == (1 if behind else 0)
    assert sorted((state.get("verdict_rule") or {}).get("raised_by") or []) == behind
    named = lines if lines and "W-F" in lines[0] else [
        f"{i}: {by_id[i]['title']} (Critical)" for i in ("W-F-1", "W-F-2") if i in behind]
    assert state["release_blockers"] == (named if behind else [])
    if behind and named != lines:
        assert "was open under the last run's `fail`, which did not name all it rests on, is open still, and" in said
        night(verdict="pass with risks")            # and from then on the record names them
        assert state_of(qa_root)["verdict"] == "fail" and state_of(qa_root)["release_blockers"] == named


def test_a_mended_critical_opens_the_gate_when_its_line_only_mentions_a_minor(night, qa_root):
    minor = finding(id="W-F-2", severity="Minor", priority="P3", title="no currency sign",
                    evidence=["app/b.py:1 — `def b():`"])
    night(finding(severity="Critical", title="charges twice"), minor, verdict="fail",
          release_blockers=["W-F-1: charges twice (same function as W-F-2)"])
    assert gate(qa_root)["exit_code"] == 1
    night(resolved=["W-F-1"], verdict="pass with risks")
    state = state_of(qa_root)
    assert (state["verdict"], state["release_blockers"], gate(qa_root)["exit_code"]) == ("pass with risks", [], 0)


@pytest.mark.parametrize("lines", [[], ["the customer is charged twice, do not ship"]])
def test_a_fail_in_words_outlives_a_night_that_could_not_judge(lines, blocked, qa_root):
    """A night whose suite ran no test read every finding and judged nothing. The rule asked what the last run
    had said, which was `blocked`, and the silence of the next one opened the gate over a live Critical."""
    blocked(finding(severity="Critical", title="charges twice"), verdict="fail", release_blockers=lines)
    blocked(verdict="blocked", still_open=["W-F-1"])
    assert state_of(qa_root)["release_blockers"] == []
    blocked(verdict="pass with risks")
    state = state_of(qa_root)
    assert state["verdict"] == "fail" and state["release_blockers"] == ["W-F-1: charges twice (Critical)"]
    assert gate(qa_root)["exit_code"] == 1


def test_what_stands_behind_a_fail_that_names_no_finding():
    def after(previous=(), rows=None, **f):
        was = {"id": "W-F-1", "status": "open", "severity": "Critical", "title": "charges twice", **f}
        state = {"verdict": "pass with risks", "findings": [{**was, "status": "open", "carried_forward": "x"}]}
        hold_blockers(state, {"verdict": "fail", "findings": [was], **dict(previous)}, {"was": "pass with risks"}, rows)
        assert bool(state.get("release_blockers")) is (state["verdict"] == "fail")
        return state["verdict"]
    assert after() == "fail" == after(severity="Blocker")
    assert after({"release_blockers": ["W-F-1 charges twice"]}) == "fail"
    assert after({"release_blockers": ["W-F-9's fix refunds twice: take it back"]}) == "fail", "and W-F-9 is closed"
    # not what is no reason for a `fail`, was somebody's decision then, or is the scan's own to measure
    for not_behind in ({"severity": "Major"}, {"status": "accepted"}, {"source": "hygiene"}):
        assert after(**not_behind) == "pass with risks", not_behind
    # nor when the record says red gates alone made the `fail`, or it was none
    assert after({"last_run": {"local": {"verdict_if_green": "pass with risks"}}}) == "pass with risks"
    assert after({"last_run": {"local": {}}}) == "fail" and after({"verdict": "pass with risks"}) == "pass with risks"
    blocked = {"verdict": "blocked"}                       # and behind a `blocked` night, what stood before it
    assert after(blocked, [{"verdict": "fail"}, blocked]) == "fail"
    assert after(blocked, [{"verdict": "pass with risks"}, blocked]) == "pass with risks"


def test_a_line_that_names_nothing_beside_one_that_does_may_rest_on_any_critical(night, qa_root, capsys):
    """`W-F-2: …` and `the customer is charged twice, do not ship`: with W-F-2 mended the second line was
    dropped, aloud, and the gate opened over the Critical it was about (2026-12-23)."""
    words = "the customer is charged twice, do not ship"
    night(*TWO, verdict="fail", release_blockers=["W-F-2: refunds twice", words])
    capsys.readouterr()
    night(resolved=["W-F-2"], verdict="pass with risks")
    said, state = capsys.readouterr().err, state_of(qa_root)
    assert (state["verdict"], state["release_blockers"]) == ("fail", ["W-F-1: charges twice (Critical)"])
    assert f"because they name no finding that was open: {words}" in said and gate(qa_root)["exit_code"] == 1
    night(still_open=["W-F-1"], verdict="pass with risks")
    assert gate(qa_root)["exit_code"] == 0, "a run that looked may"


def test_a_critical_the_lines_leave_out_blocks_only_when_a_line_names_nothing():
    """Every line names what it is about: the tester knew of W-F-1, and did not say that it blocks."""
    def after(*lines, own=()):
        were = [{"id": f"W-F-{n}", "status": "open", "severity": "Critical", "title": "x"} for n in (1, 2)]
        state = {"verdict": "pass with risks", "release_blockers": list(own),
                 "findings": [{**were[0], "carried_forward": "x"}, {**were[1], "status": "resolved"}]}
        notes = hold_blockers(state, {"verdict": "fail", "findings": were, "release_blockers": list(lines)},
                              {"was": "pass with risks"})
        return state["verdict"], state["release_blockers"], len(notes)
    assert after("W-F-2: refunds twice") == ("pass with risks", [], 0)
    assert after("W-F-2: refunds twice", "do not ship") == ("fail", ["W-F-1: x (Critical)"], 2)
    assert after("W-F-1: charges twice", "do not ship") == ("fail", ["W-F-1: charges twice"], 2), "once"
    # the same words again are no word on W-F-1, and the finding itself is
    assert after("do not ship", own=["do not ship"]) == ("fail", ["do not ship", "W-F-1: x (Critical)"], 1)
    assert after("do not ship", own=["W-F-1 waits for the owner"])[0] == "pass with risks"


def test_the_last_runs_line_listed_again_speaks_of_all_it_names():
    line = "W-F-1: charged twice, like W-F-2"
    were = [{"id": f"W-F-{n}", "status": "open", "severity": "Critical", "carried_forward": "x"} for n in (1, 2)]
    for own, verdict in (([line], "pass with risks"), (["W-F-1 waits for the owner"], "fail")):
        state = {"verdict": "pass with risks", "release_blockers": list(own), "findings": were}
        hold_blockers(state, {"verdict": "fail", "findings": were, "release_blockers": [line]}, {})
        assert state["verdict"] == verdict and state["release_blockers"] == [*own, *([line] if own != [line] else [])]


def test_a_line_leaves_with_the_last_finding_it_is_about():
    findings = [{"id": f"W-F-{n}", "status": s} for n, s in ((1, "open"), (2, "open"), (3, "accepted"), (12, "open"))]
    both, first, taken, other = "W-F-1 and W-F-2: charged twice", "W-F-1 alone", "W-F-1, W-F-3", "W-F-12, see W-F-1"
    like = "W-F-1: charged twice, like W-F-2"
    lines = [both, first, taken, other, like, "the keys are public"]
    assert still_blocking(lines, findings, ["W-F-1"]) == [both, other, like, "the keys are public"]
    assert still_blocking(lines, findings, ["W-F-1", "W-F-2"]) == [other, "the keys are public"]
    assert still_blocking(lines, findings, []) == lines and still_blocking(None, findings, ["W-F-1"]) == []


def test_a_dispute_over_one_finding_leaves_the_other_of_its_line_blocking():
    state = {"verdict": "fail", "release_blockers": ["W-F-1 and W-F-2: charged twice"],
             "findings": [finding(severity="Critical", fix_breaks_tests=2), finding(id="W-F-2", status="open")]}
    gate_policy(state, None, judgment={})
    assert state["verdict"] == "fail" and state["release_blockers"] == ["W-F-1 and W-F-2: charged twice"]


def test_a_risk_somebody_took_on_stays_theirs_when_a_run_was_wrong_that_it_is_gone(night, qa_root):
    """Accepted, then named `resolved` while its repro still reproduced: it came back open, and with it
    the `fail` the maintainer had decided about."""
    night(TWO[0], verdict="fail", release_blockers=[LINE])
    assert accept_it(qa_root) == 0
    code, by_id = night(resolved=["W-F-1"], verdict="pass with risks")
    f, state = by_id["W-F-1"], state_of(qa_root)
    assert code == 0 and (f["status"], f["delta"]) == ("accepted", "ACCEPTED") and f["accepted"]["by"]
    assert "still reproduces" in f["resolution_refused"] and "accepted_outgrown" not in f
    assert state["verdict"] == "pass with risks" and state["release_blockers"] == [] and gate(qa_root)["exit_code"] == 0


def test_an_acceptance_outgrown_covers_no_refused_resolution_either(night, qa_root):
    night(finding(severity="Minor", priority="P3", repro=SHOWS), verdict="pass with risks")
    assert accept_it(qa_root) == 0
    _, by_id = night(finding(severity="Critical", priority="P0", status="resolved", repro=SHOWS),
                     verdict="pass with risks")
    f = by_id["W-F-1"]
    assert f["status"] == "open" and "resolution_refused" in f and "accepted" not in f
    assert f["accepted_outgrown"]["at_run"] == 2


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
