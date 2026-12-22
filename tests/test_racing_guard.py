"""The test a finding cites closes it only when it answers the same way every time.

A finding nobody named is closed by its `verification_test` alone: failed at the previous commit,
passes at HEAD. On one run a side a test that fails every other time closed a live defect as a
measured fix, for good, within a few nights, once on a HEAD that had never moved (found by the
independent review of 2026-12-22). A repro has been asked three times a side since the same day.
"""

import pytest

from conftest import git
from test_replay_earned import commit, sha
from verdict_mcp.facts_verify import _apply_verification, verify_findings
from verdict_mcp.finalize_carry import _stamp_outcome, hold_unmentioned

ANSWER = {"F": "fail", "P": "pass", "E": "error"}


class Scripted:
    """Stands in for the project's runner: answers the cited test from a list, per side."""

    def __init__(self, before="", head=""):
        self.answers, self.asked = {"before": list(before), "head": list(head)}, []

    def __call__(self, template, test_id, cwd, repo, timeout, pythonpath=None):
        side = "before" if pythonpath else "head"
        self.asked.append(side)
        return {"result": ANSWER[self.answers[side].pop(0)], "summary": "", "exit_code": 0}


@pytest.fixture()
def prior(repo):
    commit(repo, {"tests/test_a.py": "def test_a():\n    pass\n"})
    return {"id": "W-F-1", "status": "open", "severity": "Major", "title": "a race",
            "evidence": ["a.py:1"], "verification_test": "tests/test_a.py::test_a"}


def measured(repo, prior, before, run):
    records, notes = verify_findings(repo, {"findings": [prior]}, "run {id}", before, run=run)
    carried = hold_unmentioned(prior)
    _apply_verification(carried, prior, records, "2026-12-22T00:00:00Z")
    return records["W-F-1"], {**carried, **_stamp_outcome(carried, prior)}, notes


def test_three_answers_a_side_close_a_finding_nobody_named(repo, prior):
    before = sha(repo)
    commit(repo, {"b.py": "b = 1\n"})
    run = Scripted(before="FFF", head="PPP")
    rec, f, _ = measured(repo, prior, before, run)
    assert "unsettled" not in rec and run.asked == ["head", "before", "before", "before", "head", "head"]
    assert f["status"] == "resolved" and f["outcome"] == "confirmed" and f["outcome_basis"] == "measured"


@pytest.mark.parametrize("answers, side", [
    ({"before": "FP", "head": "P"}, "the previous commit"), ({"before": "FFP", "head": "P"}, "the previous commit"),
    ({"before": "FFF", "head": "PF"}, "HEAD"), ({"before": "FFF", "head": "PPF"}, "HEAD"),
    ({"before": "FFF", "head": "PE"}, "HEAD")])
def test_a_test_that_answers_both_ways_closes_nothing(answers, side, repo, prior):
    before = sha(repo)
    commit(repo, {"b.py": "b = 1\n"})
    rec, f, _ = measured(repo, prior, before, Scripted(**answers))
    assert f"three times at {side}" in rec["unsettled"]
    assert (rec["at_previous"], rec["at_head"]) == ("fail", "pass"), "what the first run of each said"
    assert f["status"] == "open" and f["outcome"] == "unknown" and "fix_verified" not in f
    # and a tester who names it resolved is believed, not called measured
    named = {**prior, "status": "resolved", "delta": "RESOLVED"}
    _apply_verification(named, prior, {"W-F-1": rec}, "2026-12-22T00:00:00Z")
    assert named["status"] == "resolved" and "fix_verified" not in named
    assert _stamp_outcome(named, prior)["outcome"] == "unknown"


def test_a_reading_that_did_not_change_is_asked_once(repo, prior):
    before = sha(repo)
    commit(repo, {"b.py": "b = 1\n"})
    run = Scripted(before="F", head="F")
    rec, f, _ = measured(repo, prior, before, run)
    assert run.asked == ["head", "before"] and rec["at_head"] == "fail" and f["status"] == "open"


def test_a_commit_is_never_the_previous_one_to_itself(repo, prior):
    run = Scripted(head="P")
    rec, f, notes = measured(repo, prior, sha(repo), run)
    assert run.asked == ["head"] and rec["at_previous"] == "unavailable" and f["status"] == "open"
    assert notes == ["HEAD has not moved since the previous run — verification ran at HEAD only"]
    git(["worktree", "prune"], repo)
