"""A finding keeps its place: a defect that comes back is recognised, an accepted risk covers what
was accepted, and a second defect does not take the first one's place (2026-12-22)."""

import json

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

    def run(*findings, **judged):
        n[0] += 1
        monkeypatch.setattr(clock, "now", lambda: start + timedelta(minutes=n[0]))
        (repo / "n.md").write_text(f"{n[0]}\n", encoding="utf-8")
        git(["add", "-A"], repo)
        git(["commit", "-qm", f"night {n[0]}"], repo)
        assert facts_main(["--repo", str(repo), "--qa-root", str(qa_root)]) == 0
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


def test_a_new_defect_is_new(night):
    night(finding())
    night(resolved=["W-F-1"])
    night()
    _, by_id = night(finding("W-F-2", title="the fee is never added"))
    assert by_id["W-F-2"]["delta"] == "NEW" and "earlier_id" not in by_id["W-F-2"]


def test_a_first_run_reports_no_regressions(night, qa_root):
    """A ledger without a state is a record somebody started over: a baseline has no deltas."""
    night(finding())
    (qa_root / "state.json").unlink()
    _, by_id = night(finding())
    assert by_id["W-F-1"]["delta"] == "NEW"


def test_a_finding_withdrawn_as_never_real_does_not_come_back_as_a_regression(night, qa_root):
    night(finding())
    night(finding(status="withdrawn"))
    state = json.loads((qa_root / "state.json").read_text(encoding="utf-8"))
    state["findings"] = []                                  # as a restored older state would read
    (qa_root / "state.json").write_text(json.dumps(state), encoding="utf-8")
    _, by_id = night(finding("W-F-2"))
    assert by_id["W-F-2"]["delta"] == "NEW"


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

    night(still_open=["W-F-1"])                            # the next night it stands, and is not news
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
