"""The money rule asks about the line a finding cites where that line is now, and about the
finding itself, never about one whose id starts the same way (2026-12-22)."""

import json
import subprocess

import pytest

from conftest import git, judgment
from verdict_mcp.finalize_policy import change_lines, gate_policy
from verdict_mcp.harness import facts_main, finalize_main
from verdict_mcp.state import names_finding

PAY = "def fee(cents):\n    return cents * 29 // 1000\n\n\ndef total(cents):\n    return cents - 1\n"
MONEY = "---\nrisk_class: money\n---\n\n# QA Profile\n"


def sha(repo, ref="HEAD"):
    return subprocess.run(["git", "-C", str(repo), "rev-parse", ref], capture_output=True, text=True,
                          check=True).stdout.strip()


def commit(repo, text, message):
    (repo / "pay.py").write_text(text, encoding="utf-8")
    git(["add", "-A"], repo)
    git(["commit", "-qm", message], repo)
    return sha(repo)


def finding(**over):
    return {"id": "W-F-1", "title": "total() is one cent short", "severity": "Major", "priority": "P1",
            "status": "open", "failure_classification": "REAL_DEFECT", "confidence": "proven",
            "evidence": ["pay.py:6 `return cents - 1`"], **over}


def run(repo, qa_root, *args, **judged):
    assert facts_main(["--repo", str(repo), "--qa-root", str(qa_root), *args]) == 0
    (qa_root / "judgment.json").write_text(json.dumps(judgment(**{"findings": [], **judged})),
                                           encoding="utf-8")
    assert finalize_main(["--qa-root", str(qa_root), "--judgment", str(qa_root / "judgment.json")]) == 0
    return json.loads((qa_root / "state.json").read_text(encoding="utf-8"))


@pytest.fixture()
def carried(repo, qa_root):
    """A proven defect the record carries, filed on an earlier commit at line 6."""
    commit(repo, PAY, "the defect, long ago")
    (qa_root / "profile.md").write_text(MONEY, encoding="utf-8")
    state = run(repo, qa_root, findings=[finding()])
    assert state["verdict"] == "pass with risks"
    return repo


HELPER = "def usd(c):\n    return f'${c / 100:.2f}'\n\n\ndef eur(c):\n    return c\n\n\n"


def test_a_helper_added_above_an_old_defect_does_not_make_it_the_changes(carried, qa_root):
    """Line 6 is the helper's now, and the change wrote it; the defect moved to line 14."""
    commit(carried, HELPER + PAY, "a helper at the top")
    state = run(carried, qa_root, still_open=["W-F-1"])
    assert state["findings"][0]["anchors"][0]["line"] == 6, "the finding keeps the number it was filed with"
    assert state["verdict"] == "pass with risks" and "verdict_rule" not in state
    assert state["release_blockers"] == []


def test_a_defect_the_change_made_still_blocks_after_it_moved(carried, qa_root):
    """The other direction: the change rewrote the cited line and pushed it down."""
    text = HELPER + PAY.replace("return cents - 1", "return cents - 2")
    base = sha(carried)
    commit(carried, text, "makes it worse")
    state = run(carried, qa_root, "--range", f"{base}..HEAD",
                findings=[finding(evidence=["pay.py:14 `return cents - 2`"])])
    assert state["verdict"] == "fail"
    assert state["verdict_rule"]["raised_by"] == ["W-F-1"]


@pytest.mark.parametrize("meanwhile", ["still uncommitted", "committed while the tester reads"])
def test_a_defect_in_uncommitted_work_is_the_changes(meanwhile, carried, qa_root):
    """A money gate asked for before the commit: blame knew no such line, and nothing blocked."""
    base = sha(carried)
    commit(carried, PAY + "\n\ndef noted(c):\n    return c\n", "a commit of the change")
    (carried / "pay.py").write_text(HELPER + PAY.replace("return cents - 1", "return cents - 2"), encoding="utf-8")
    assert facts_main(["--repo", str(carried), "--qa-root", str(qa_root), "--range", f"{base}..{sha(carried)}"]) == 0
    if meanwhile != "still uncommitted":
        git(["commit", "-qam", "the work"], carried)
    (qa_root / "judgment.json").write_text(json.dumps(judgment(findings=[
        finding(evidence=["pay.py:14 `return cents - 2`"])])), encoding="utf-8")
    assert finalize_main(["--qa-root", str(qa_root), "--judgment", str(qa_root / "judgment.json")]) == 0
    state = json.loads((qa_root / "state.json").read_text(encoding="utf-8"))
    assert state["verdict"] == "fail" and state["verdict_rule"]["raised_by"] == ["W-F-1"]


def test_an_old_defect_in_a_file_with_uncommitted_work_is_not_the_changes(carried, qa_root):
    base = sha(carried)
    commit(carried, PAY + "\n\ndef noted(c):\n    return c\n", "a commit of the change")
    (carried / "pay.py").write_text(HELPER + PAY, encoding="utf-8")       # the defect itself is untouched
    state = run(carried, qa_root, "--range", f"{base}..{sha(carried)}",
                findings=[finding(evidence=["pay.py:14 `return cents - 1`"])])
    assert state["verdict"] == "pass with risks" and "verdict_rule" not in state


TAX = "\n\ndef tax(cents):\n    return cents * 100\n"


@pytest.mark.parametrize("before", ["a first run", "HEAD has not moved", "HEAD has moved"])
@pytest.mark.parametrize("where", ["a new line", "a line that reads like an old one", "a new file"])
def test_uncommitted_work_is_a_change_with_or_without_a_range(before, where, repo, qa_root):
    """The first money gate of a project, or a second one asked for before anybody committed: no range,
    or an empty one, and "nothing can be told apart" let a proven defect through."""
    commit(repo, PAY, "sound")
    (qa_root / "profile.md").write_text(MONEY, encoding="utf-8")
    if before != "a first run":
        run(repo, qa_root)
    if before == "HEAD has moved":
        (repo / "n.md").write_text("n\n", encoding="utf-8")
        commit(repo, PAY, "a note")
    file, line, text = {"a new line": ("pay.py", 10, PAY + TAX),
                        "a line that reads like an old one": ("pay.py", 10, PAY + TAX.replace("* 100", "- 1")),
                        "a new file": ("tax.py", 4, TAX)}[where]
    (repo / file).write_text(text, encoding="utf-8")
    state = run(repo, qa_root, findings=[finding(title="tax() is wrong", evidence=[f"./{file}:{line} the line"])])
    assert state["verdict"] == "fail" and state["verdict_rule"]["raised_by"] == ["W-F-1"]
    state = run(repo, qa_root, verdict="pass with risks", still_open=["W-F-1"], release_blockers=[])
    assert state["verdict"] == "fail", "and it still does while nobody has committed or fixed it"


def test_a_defect_beside_uncommitted_work_is_not_the_changes(repo, qa_root):
    commit(repo, PAY, "the defect, long ago")
    (qa_root / "profile.md").write_text(MONEY, encoding="utf-8")
    (repo / "pay.py").write_text(HELPER + PAY, encoding="utf-8")
    state = run(repo, qa_root, findings=[finding(evidence=["pay.py:14 `return cents - 1`"])])
    assert state["verdict"] == "pass with risks" and "verdict_rule" not in state


def test_a_line_rewritten_long_ago_is_not_the_changes_for_a_loose_comment(carried, qa_root, capsys):
    """The cited text is gone from the commit and from the checkout: nobody can say whose it is, and a
    comment somebody has not committed yet made it the change's."""
    commit(carried, PAY.replace("def total(cents):\n    return cents - 1", "def total(c):\n    return c - 1"), "a rename")
    assert run(carried, qa_root)["verdict"] == "pass with risks"
    (carried / "pay.py").write_text((carried / "pay.py").read_text(encoding="utf-8") + "# TODO: ask Ann\n", encoding="utf-8")
    capsys.readouterr()
    assert run(carried, qa_root)["verdict"] == "pass with risks"
    assert "the code W-F-1 cites is not in this commit any more" in capsys.readouterr().err


def test_a_cited_line_that_is_gone_is_said_not_guessed(carried, qa_root, capsys):
    commit(carried, HELPER + PAY.replace("return cents - 1", "return cents"), "gone")
    # filed again with other evidence that names no line, and the old anchors read by the rule
    in_change = change_lines(carried, "HEAD~1..HEAD")
    state = json.loads((qa_root / "state.json").read_text(encoding="utf-8"))
    notes = gate_policy(state, None, risk_class="money", in_change=in_change)
    assert state["verdict"] == "pass with risks"
    assert notes == ["risk_class money: the code W-F-1 cites is not in this commit any more, so the "
                     "rule cannot say whether the change made it"]


def test_where_a_cited_line_is_now(carried):
    from verdict_mcp.anchors import anchor
    filed = anchor(carried, "pay.py", 6)
    commit(carried, HELPER + PAY, "moved")
    lines = change_lines(carried, "HEAD~1..HEAD")
    assert lines.now(filed) == 14 and lines(filed["path"], 14) is False and lines("pay.py", 6) is True
    assert lines.now({"path": "pay.py", "line": 6}) == 6, "an anchor with no hash keeps its number"
    assert lines.now({**filed, "line_sha": "0" * 16}) is None
    assert lines.now({**filed, "path": "gone.py"}) is None
    commit(carried, PAY + "\n\ndef other(cents):\n    return cents - 1\n", "the same text twice")
    assert change_lines(carried, "HEAD~1..HEAD").now(filed) == 6, "the nearest, and here it never moved"


# ── whole ids ────────────────────────────────────────────────────────────────

@pytest.mark.parametrize("text, fid, named", [
    ("R-F-1: total() is short", "R-F-1", True),
    ("R-F-12: total() is short", "R-F-1", False),
    ("R-F-1", "R-F-12", False),
    ("F-096 (Critical/P1) — waits on a decision", "SALES-F-96", True),
    ("F-096 (Critical/P1) — waits on a decision", "F-096", True),
    ("see VERDICT-F-115", "SALES-F-115", False),
    ("TRADE-USA-STORE-F-10 and F-3", "TRADE-USA-STORE-F-3", True),
    ("TRADE-USA-STORE-F-10 and F-3", "TRADE-USA-STORE-F-1", False),
    ("HF-1 is a part number", "F-1", False),
    ("nothing here", "R-F-1", False),
    ("", "", False),
])
def test_a_line_names_a_finding_by_its_whole_id(text, fid, named):
    assert names_finding(text, fid) is named


def test_a_contract_dispute_takes_only_its_own_blocker_off_the_list():
    """`r07`: F-1 filed as a dispute took F-12, a proven Major, with it, and `fail` became
    `pass with risks`, exit 0."""
    state = {"verdict": "fail", "gates": {}, "release_blockers": ["R-F-1: tests say so", "R-F-12: charged twice"],
             "findings": [finding(id="R-F-1", fix_breaks_tests=2, severity="Critical"),
                          finding(id="R-F-12", confidence="probable")]}
    gate_policy(state, None, judgment={})
    assert state["release_blockers"] == ["R-F-12: charged twice"] and state["verdict"] == "fail"


def test_a_local_night_that_resolves_f_1_keeps_the_blocker_for_f_12():
    from verdict_mcp.local_carry import blockers_left
    previous = {"release_blockers": ["S-F-1", "S-F-12", "F-1 (Critical) — said by a person",
                                     "S-F-3: waits, see S-F-1", "S-F-1 and S-F-12: charged twice"],
                "findings": [{"id": f"S-F-{n}", "status": "open"} for n in (1, 3, 12)]}
    assert blockers_left(previous, ["S-F-1"]) == ["S-F-12", "S-F-3: waits, see S-F-1",
                                                  "S-F-1 and S-F-12: charged twice"]
    assert blockers_left(previous, []) == previous["release_blockers"] and blockers_left(None, ["S-F-1"]) == []
    taken = {"S-F-1": {"by": "Art", "on": "2026-12-23"}}                 # somebody has taken that risk on
    assert blockers_left(previous, [], taken) == blockers_left(previous, ["S-F-1"])


@pytest.mark.parametrize("status", ["resolved", "withdrawn", "accepted"])
def test_a_local_night_keeps_a_blocker_about_a_finding_that_was_closed_before_it(status):
    """`S-F-1's fix refunds every order twice` is about the fix: the first night after it took the line for
    settled, because S-F-1 is (2026-12-23)."""
    from verdict_mcp.local_carry import blockers_left
    lines = ["S-F-1's fix refunds every order twice: revert it before the release", "S-F-3: charged twice"]
    previous = {"release_blockers": lines, "findings": [{"id": "S-F-1", "status": status},
                                                        {"id": "S-F-3", "status": "open"}]}
    assert blockers_left(previous, []) == lines and blockers_left(previous, ["S-F-3"]) == lines[:1]


def test_a_blocker_for_f_12_does_not_hide_that_f_1_blocks_too():
    state = {"verdict": "pass with risks", "gates": {}, "release_blockers": ["R-F-12: charged twice"],
             "findings": [finding(id="R-F-1", anchors=[{"path": "pay.py", "line": 6}])]}
    gate_policy(state, None, risk_class="money", in_change=lambda path, line: True)
    assert [b.split(":")[0] for b in state["release_blockers"]] == ["R-F-12", "R-F-1"]
