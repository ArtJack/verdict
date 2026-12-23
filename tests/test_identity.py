"""A finding keeps its place: a defect that comes back is recognised, an accepted risk covers what
was accepted, and a second defect does not take the first one's place (2026-12-22)."""

import json
from datetime import date, timedelta

import pytest

from conftest import git, judgment
from verdict_mcp import accept
from verdict_mcp.gate import evaluate, news_line
from verdict_mcp.harness import facts_main, finalize_main
from verdict_mcp.state import covers, fold_accepted


def finding(fid="W-F-1", **over):
    return {"id": fid, "title": "division by zero when n is 0", "severity": "Major", "priority": "P1",
            "status": "open", "failure_classification": "REAL_DEFECT", "confidence": "probable",
            "evidence": ["a.py:1 `x = 1`"], **over}


@pytest.fixture()
def night(repo, qa_root, monkeypatch):
    """One whole run on a commit of its own → (exit code, the findings by id)."""
    from datetime import datetime, timedelta, timezone

    from verdict_mcp import clock
    n = [0]
    start = datetime.now(timezone.utc) - timedelta(hours=20)

    def run(*findings, gate=None, **judged):
        n[0] += 1
        monkeypatch.setattr(clock, "now", lambda: start + timedelta(minutes=n[0]))
        (repo / "n.md").write_text(f"{n[0]}\n", encoding="utf-8")
        git(["add", "-A"], repo)
        git(["commit", "-qm", f"night {n[0]}"], repo)
        assert facts_main(["--repo", str(repo), "--qa-root", str(qa_root),
                           *(["--gate", gate] if gate else [])]) == 0
        (qa_root / "judgment.json").write_text(
            json.dumps(judgment(findings=list(findings), **judged)), encoding="utf-8")
        code = finalize_main(["--qa-root", str(qa_root), "--judgment", str(qa_root / "judgment.json")])
        path = qa_root / "state.json"
        state = json.loads(path.read_text(encoding="utf-8")) if path.is_file() else {"findings": []}
        return code, {f["id"]: f for f in state["findings"]}
    return run


def gate(qa_root):
    return evaluate(str(qa_root), fail_on="fail", max_age_hours=None, min_run_number=None)


# ── a defect that comes back ─────────────────────────────────────────────────

@pytest.mark.parametrize("quiet", [0, 1, 4])
def test_a_defect_that_comes_back_is_regressed_however_long_it_was_gone(quiet, night, qa_root):
    """After one quiet run it was NEW and first seen today. The state keeps a resolved finding for
    one run; the ledger keeps it."""
    night(finding())
    first = json.loads((qa_root / "state.json").read_text(encoding="utf-8"))["findings"][0]
    old = json.loads((qa_root / "outcomes.json").read_text(encoding="utf-8"))
    old["findings"][first["hash"]]["first_seen"] = "2026-10-01"
    (qa_root / "outcomes.json").write_text(json.dumps(old), encoding="utf-8")
    state = json.loads((qa_root / "state.json").read_text(encoding="utf-8"))
    state["findings"][0]["first_seen"] = "2026-10-01"
    (qa_root / "state.json").write_text(json.dumps(state), encoding="utf-8")
    night(resolved=["W-F-1"])
    for _ in range(quiet):
        _, by_id = night()
        assert by_id == {}, "gone from the state"
    code, by_id = night(finding())
    f = by_id["W-F-1"]
    assert code == 0 and f["delta"] == "REGRESSED" and f["first_seen"] == "2026-10-01"
    assert f["regressed_at_run"] == 3 + quiet and f["outcome"] == "confirmed"
    news = gate(qa_root)["news"]
    assert [(x["id"], x["delta"]) for x in news["new"]] == [("W-F-1", "REGRESSED")]


def test_a_defect_that_comes_back_under_a_new_id_says_which_one_it_was(night, qa_root):
    night(finding())
    night(resolved=["W-F-1"])
    night()
    _, by_id = night(finding("W-F-2"))
    assert by_id["W-F-2"]["delta"] == "REGRESSED" and by_id["W-F-2"]["earlier_id"] == "W-F-1"
    assert "Filed before as W-F-1, resolved then, and back under this id" in "".join(
        p.read_text(encoding="utf-8") for p in (qa_root / "reports").glob("*.md"))
    _, by_id = night(still_open=["W-F-2"])
    assert by_id["W-F-2"]["earlier_id"] == "W-F-1", "and it is still said on the next run"
    # a judgment cannot claim a history of its own
    _, by_id = night(finding("W-F-3", title="another thing", earlier_id="W-F-1"))
    assert "earlier_id" not in by_id["W-F-3"] and by_id["W-F-3"]["delta"] == "NEW"


def test_a_finding_that_was_never_fixed_does_not_come_back(night, qa_root):
    """The way to retry a run is to put state.json.prev back (docs/state-schema.md). The ledger then
    holds a row of a finding the state never had: it read as resolved, so a defect nobody had fixed
    was "regressed: it was fixed and came back", confirmed for good."""
    night()
    night(finding())
    (qa_root / "state.json").write_bytes((qa_root / "state.json.prev").read_bytes())
    row, = json.loads((qa_root / "outcomes.json").read_text(encoding="utf-8"))["findings"].values()
    assert row["id"] == "W-F-1" and row["status"] == "open"
    _, by_id = night(finding("W-F-2"))
    f = by_id["W-F-2"]
    assert f["delta"] == "NEW" and "earlier_id" not in f and f["outcome"] == "unknown"


def test_a_row_written_before_rows_said_how_a_finding_stood_is_a_resolved_one(night, qa_root):
    night(finding())
    night(resolved=["W-F-1"])
    night()
    ledger = json.loads((qa_root / "outcomes.json").read_text(encoding="utf-8"))
    row, = ledger["findings"].values()
    assert row.pop("status") == "resolved"
    (qa_root / "outcomes.json").write_text(json.dumps(ledger), encoding="utf-8")
    _, by_id = night(finding())
    assert by_id["W-F-1"]["delta"] == "REGRESSED"


def test_a_new_defect_is_new(night):
    night(finding())
    night(resolved=["W-F-1"])
    night()
    _, by_id = night(finding("W-F-2", title="the fee is never added"))
    assert by_id["W-F-2"]["delta"] == "NEW" and "earlier_id" not in by_id["W-F-2"]


def test_a_first_run_reports_no_regressions(night, qa_root):
    """A ledger without a state is a record somebody started over: a baseline has no deltas."""
    night(finding())
    night(resolved=["W-F-1"])
    (qa_root / "state.json").unlink()
    _, by_id = night(finding())
    assert by_id["W-F-1"]["delta"] == "NEW"


@pytest.mark.parametrize("old_row", [False, True], ids=["now", "a row that does not say how it stood"])
def test_a_finding_withdrawn_as_never_real_does_not_come_back_as_a_regression(old_row, night, qa_root):
    night(finding())
    night(finding(status="withdrawn"))
    if old_row:
        ledger = json.loads((qa_root / "outcomes.json").read_text(encoding="utf-8"))
        assert [row.pop("status") for row in ledger["findings"].values()] == ["withdrawn"]
        (qa_root / "outcomes.json").write_text(json.dumps(ledger), encoding="utf-8")
    state = json.loads((qa_root / "state.json").read_text(encoding="utf-8"))
    state["findings"] = []                                  # as a restored older state would read
    (qa_root / "state.json").write_text(json.dumps(state), encoding="utf-8")
    _, by_id = night(finding("W-F-2"))
    assert by_id["W-F-2"]["delta"] == "NEW"


# ── an id the record holds is that finding ───────────────────────────────────

def test_a_finding_reworded_like_another_open_one_does_not_take_its_place(night, qa_root):
    """One title in two files. The second was filed again with the first one's file in front: it was
    taken for the first, and the Critical nobody had named was gone, exit 0, "no news"."""
    title = "HTTP call has no timeout"
    night(finding(severity="Critical", title=title, evidence=["client.py:1 get()"]),
          finding("W-F-2", title=title, evidence=["sync.py:1 post()"]))
    code, by_id = night(finding("W-F-2", title=title,
                                evidence=["client.py:1 the same helper", "sync.py:1 post()"]))
    assert code == 0 and set(by_id) == {"W-F-1", "W-F-2"}
    assert by_id["W-F-1"]["severity"] == "Critical" and by_id["W-F-1"]["status"] == "open"
    assert by_id["W-F-2"]["delta"] == "STILL_OPEN" and "earlier_id" not in by_id["W-F-2"]
    assert len({f["hash"] for f in by_id.values()}) == 2
    ledger = json.loads((qa_root / "outcomes.json").read_text(encoding="utf-8"))["findings"]
    assert {row["id"] for row in ledger.values()} == {"W-F-1", "W-F-2"}


def test_a_record_with_no_fingerprints_keeps_its_findings_too(night, qa_root):
    """A state somebody wrote by hand carries none, and a new finding took an open one's place."""
    night(finding(severity="Critical"))
    state = json.loads((qa_root / "state.json").read_text(encoding="utf-8"))
    del state["findings"][0]["hash"]
    (qa_root / "state.json").write_text(json.dumps(state), encoding="utf-8")
    code, _ = night(finding("W-F-2"))
    assert code == 1, "sent back: it has the title and the file of W-F-1"


def test_a_new_finding_in_a_reworded_ones_words_stops_no_later_night(night):
    """A finding keeps the fingerprint of its first title. Another one filed later under its present
    title shared no fingerprint with it that night, and every night after, when both were carried
    by their ids: "shares hash", nothing written."""
    night(finding(title="division by zero"))
    night(finding(title="division by zero when the list is empty"))
    code, by_id = night(finding("W-F-2", title="division by zero when the list is empty"))
    assert code == 0 and set(by_id) == {"W-F-1", "W-F-2"}
    for _ in range(2):
        code, by_id = night(still_open=["W-F-1", "W-F-2"])
        assert code == 0 and {f["delta"] for f in by_id.values()} == {"STILL_OPEN"}
    code, by_id = night()
    assert code == 0 and set(by_id) == {"W-F-1", "W-F-2"}


def test_a_defect_back_the_next_night_under_a_new_id_says_which_one_it_was_too(night):
    night(finding())
    night(resolved=["W-F-1"])
    _, by_id = night(finding("W-F-2"))
    assert by_id["W-F-2"]["delta"] == "REGRESSED" and by_id["W-F-2"]["earlier_id"] == "W-F-1"


def test_a_finding_grows_older_whether_or_not_a_run_names_it(night, qa_root):
    """Held open by silence it kept the age it had: "0 days" on its fortieth."""
    night(finding(), finding("W-F-2", title="another", severity="Minor"), finding("W-F-3", title="a third"))
    accept_it(qa_root, "W-F-2")
    state = json.loads((qa_root / "state.json").read_text(encoding="utf-8"))
    for f in state["findings"]:
        f["first_seen"] = (date.fromisoformat(f["first_seen"]) - timedelta(days=40)).isoformat()
    (qa_root / "state.json").write_text(json.dumps(state), encoding="utf-8")
    _, by_id = night(still_open=["W-F-3"])
    assert {i: f["age_days"] for i, f in by_id.items()} == {"W-F-1": 40, "W-F-2": 40, "W-F-3": 40}
    assert [by_id[i]["status"] for i in sorted(by_id)] == ["open", "accepted", "open"]


# ── an accepted risk ─────────────────────────────────────────────────────────

def accept_it(qa_root, fid="W-F-1"):
    return accept.main([str(qa_root), fid, "--cite", "ADR-7 log format", "--by", "Art",
                        "--reason", "cosmetic, only the log line"])


def test_an_acceptance_ends_when_the_finding_gets_worse(night, qa_root, capsys):
    """`r21`: a Minor accepted as cosmetic, filed again as "charges ten times the rate"."""
    night(finding(severity="Minor", priority="P3"))
    assert accept_it(qa_root) == 0
    _, by_id = night(still_open=[])
    assert by_id["W-F-1"]["status"] == "accepted"
    code, by_id = night(finding(severity="Critical", priority="P0", confidence="proven"))
    f = by_id["W-F-1"]
    assert code == 0 and f["status"] == "open" and "accepted" not in f
    assert f["accepted_outgrown"]["severity"] == "Minor" and f["accepted_outgrown"]["by"] == "Art"
    r = gate(qa_root)
    assert [x["id"] for x in r["findings_open"]] == ["W-F-1"] and r["accepted_risks"] == 0
    assert "W-F-1 (Critical, STILL_OPEN)" in news_line(r), "and the night says so"
    report = "".join(p.read_text(encoding="utf-8") for p in (qa_root / "reports").glob("*.md"))
    assert "Accepted as Minor by Art on" in report and "it is Critical now" in report

    night(still_open=["W-F-1"], verdict="pass with risks")  # the next night it stands, and is not news
    r = gate(qa_root)
    assert [x["id"] for x in r["findings_open"]] == ["W-F-1"] and not r["news"]["new"]

    capsys.readouterr()
    assert accept_it(qa_root) == 0, "the larger risk can be accepted without revoking the smaller one"
    ledger = json.loads((qa_root / "accepted.json").read_text(encoding="utf-8"))["accepted"]["W-F-1"]
    assert ledger["severity"] == "Critical" and ledger["previously"]["severity"] == "Minor"
    assert gate(qa_root)["findings_open"] == []
    assert accept_it(qa_root) == 2, "twice at one severity is still refused"


@pytest.mark.parametrize("was, now, held", [("Minor", "Minor", True), ("Critical", "Minor", True),
                                            ("Minor", "Major", False), ("Major", "Critical", False),
                                            ("Critical", "Blocker", False), (None, "Critical", True)])
def test_what_an_acceptance_covers(was, now, held):
    row = {"by": "Art", "on": "2026-12-01", "severity": was}
    assert covers(row, {"severity": now}) is held
    assert covers({**row, "revoked": {"by": "Art"}}, {"severity": now}) is False
    (f,) = fold_accepted([{"id": "W-F-1", "status": "open", "severity": now}], {"W-F-1": row})
    assert (f["status"] == "accepted") is held, "the gate folds the ledger by the same rule"


# ── two defects, one title ───────────────────────────────────────────────────

def test_a_second_defect_with_the_first_ones_title_is_sent_back(night, qa_root, capsys):
    """`r22`: identity is the file and the title, so W-F-2 replaced W-F-1 and said nothing."""
    night(finding(severity="Critical"))
    code, by_id = night(finding("W-F-2", evidence=["a.py:5 another line of the same file"]))
    err = capsys.readouterr().err
    assert code == 1 and "W-F-2 has the title and the file of W-F-1, which is open" in err
    assert by_id["W-F-1"]["status"] == "open", "nothing was written over it"
    code, by_id = night(finding("W-F-2", title="division by zero in g() when n is 0"))
    assert code == 0 and set(by_id) == {"W-F-1", "W-F-2"}


def test_a_copy_of_an_accepted_finding_is_sent_back_too(night, qa_root, capsys):
    night(finding(severity="Minor", priority="P3"))
    accept_it(qa_root)
    night()
    code, _ = night(finding("W-F-2", severity="Minor", priority="P3"))
    assert code == 1 and "W-F-1 is already decided" in capsys.readouterr().err


def test_a_defect_resolved_last_run_may_come_back_under_a_new_id(night):
    night(finding())
    night(resolved=["W-F-1"])
    code, by_id = night(finding("W-F-2"))
    assert code == 0 and by_id["W-F-2"]["delta"] == "REGRESSED"
