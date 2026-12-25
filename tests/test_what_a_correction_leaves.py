"""What is left of a run's first version when its tester has corrected it, and who may do that.

The review of `correction.py` on 2026-12-25 found that a Critical could be filed again as a typo under the
same id with its title left in no file, that an answer the owner typed between the two saves reached no
tester, that a terminal could replace a session's run, and that typing the command twice was recorded as
a correction.
"""

import json
import shutil

import pytest

from conftest import git
from test_correction import (SESSION, a_history, answer, commit, everything, facts, file_findings, finding,
                             read, save)
from test_correction import _one_session as _one_session
from test_correction import root as root
from verdict_mcp.gate import evaluate
from verdict_mcp.run_marker import LAUNCH_ENV
from verdict_mcp.state import load_outcomes

A, B = ({"question": f"Is {x} what the owner wants here?"} for x in "AB")


def report(root):
    return (root / read(root, "state.json")["last_run"]["report"]).read_text(encoding="utf-8")


def corrected(root):
    return read(root, "state.json")["last_run"]["corrected"]


# ── what the version before had said ─────────────────────────────────────────

def test_a_finding_that_was_something_else_keeps_its_name_in_the_record(repo, root, capsys):
    facts(repo, root)
    file_findings(root, finding(title="anyone can read\nthe orders", severity="Critical"),
                  finding("W-F-2", title="stays as it is"))
    assert save(root, verdict="fail", release_blockers=["W-F-1: anyone can read the orders"]) == 0
    was = {"id": "W-F-1", "severity": "Critical", "title": "anyone can read\nthe orders", "status": "open"}

    file_findings(root, finding(title="typo in a comment", severity="Trivial", priority="P3"))
    assert save(root) == 0, capsys.readouterr().err
    assert corrected(root) == [{"revision": 0, "verdict": "fail", "changed": [was],
                                "open_by_severity": {"Critical": 1, "Major": 1}}]
    said = report(root)
    assert "this version replaces it" in said
    assert "  - W-F-1 was Critical: anyone can read the orders\n" in said and "W-F-2 was" not in said

    # Withdrawn next, and then filed as it had been at first: each version says what it was.
    file_findings(root, finding(title="typo in a comment", severity="Trivial", priority="P3", status="withdrawn"))
    assert save(root) == 0, capsys.readouterr().err
    typo = {"id": "W-F-1", "severity": "Trivial", "title": "typo in a comment", "status": "open"}
    assert [v.get("changed") for v in corrected(root)] == [[was], [typo]]
    file_findings(root, finding(title="anyone can read\nthe orders", severity="Critical"))
    assert save(root) == 0, capsys.readouterr().err
    assert [v.get("changed") for v in corrected(root)] == [None, [typo], [{**typo, "status": "withdrawn"}]], \
        "what it is again is no change"
    assert "  - W-F-1 was Trivial, withdrawn: typo in a comment\n" in report(root)


def test_what_the_first_version_had_carried_or_closed_is_named_too(repo, root, capsys):
    """An old finding is `left_out`'s business no more than the scan's are: the record says what became of it."""
    facts(repo, root)
    file_findings(root, finding(), finding("W-F-2", title="the other one"))
    assert save(root) == 0
    commit(repo, {"b.py": "import os\n"})
    facts(repo, root)
    assert save(root, still_open=["W-F-1"], resolved=["W-F-2"]) == 0
    assert save(root, still_open=["W-F-1", "W-F-2"]) == 0, capsys.readouterr().err
    assert corrected(root)[0]["changed"] == [
        {"id": "W-F-2", "severity": "Major", "title": "the other one", "status": "resolved"}]


def test_a_long_list_of_changes_is_cut_in_the_report_only(repo, root, capsys):
    facts(repo, root)
    many = [finding(f"W-F-{n}", title=f"the {word} thing", severity="Minor", priority="P3") for n, word in enumerate(
        "red orange yellow green blue indigo violet black white grey brown pink gold silver".split(), 1)]
    file_findings(root, *many, finding("W-F-15", title="the worst", severity="Blocker"))
    assert save(root, verdict="fail", release_blockers=["W-F-15: the worst"]) == 0
    file_findings(root, *[{**f, "status": "withdrawn"} for f in many], finding("W-F-15", title="less than that"))
    assert save(root) == 0, capsys.readouterr().err
    lines = [line for line in report(root).splitlines() if line.startswith("  - ")]
    assert lines[0] == "  - W-F-15 was Blocker: the worst" and len(lines) == 11
    assert lines[-1] == "  - and 5 more, all in `last_run.corrected`"
    assert len(corrected(root)[0]["changed"]) == 15


def test_a_history_with_a_broken_byte_in_it_can_still_be_corrected(repo, root, capsys):
    facts(repo, root)
    file_findings(root, finding())
    assert save(root) == 0
    with (root / "runs.jsonl").open("ab") as history:
        history.write(b"\xff cut short\n")
    file_findings(root, finding(severity="Critical"))
    assert save(root, verdict="fail", release_blockers=["W-F-1: it is"]) == 0, capsys.readouterr().err
    assert [v["changed"][0]["id"] for v in corrected(root)] == ["W-F-1"]


def test_the_command_typed_twice_is_no_correction(repo, root, capsys):
    facts(repo, root)
    file_findings(root, finding())
    assert save(root) == 0
    capsys.readouterr()
    assert save(root) == 0
    assert "saved run 1 again" in capsys.readouterr().out
    said = report(root)
    assert "- **Saved again.** The version before it had the same verdict and the same findings." in said
    assert "Corrected" not in said and "changed" not in corrected(root)[0]
    file_findings(root, finding(), finding("W-F-2", title="one more", severity="Minor", priority="P3"))
    assert save(root) == 0
    assert "corrected run 1" in capsys.readouterr().out and "- **Corrected.** Saved 2 times before" in report(root)


def test_a_reading_of_another_proof_is_not_the_findings(repo, root, capsys):
    """The gate goes by the finding's id, and showed what the first version's proof had read."""
    def proof(word):
        return {"command": f"python3 -c \"print('{word}')\"", "cwd": "repo",
                "expect": {"exit": 0, "stdout_contains": word}}
    facts(repo, root)
    file_findings(root, finding(repro=proof("one")), finding("W-F-2", title="another", repro=proof("two")))
    assert save(root) == 0, capsys.readouterr().err

    def gate():
        r = evaluate(str(root), "fail", None, None)
        return r["replays"]["reproduced"], {f["id"] for f in r["findings_open"] if "replay" in f}
    assert gate() == (["W-F-1", "W-F-2"], {"W-F-1", "W-F-2"})
    file_findings(root, finding(confidence="probable"))
    assert save(root) == 0, capsys.readouterr().err
    assert gate() == (["W-F-2"], {"W-F-2"})
    doc = read(root, "state.json")
    [first] = [f for f in doc["findings"] if f["id"] == "W-F-1"]
    first["repro"] = {**proof("one"), "expect": {"exit": 0, "stdout_contains": "something else"}}
    (root / "state.json").write_text(json.dumps(doc), encoding="utf-8")
    assert gate() == (["W-F-2"], {"W-F-2"}), "the same command, waiting for another word"
    rows = [json.loads(line) for line in (root / "replays.jsonl").read_text(encoding="utf-8").splitlines()]
    (root / "replays.jsonl").write_text("".join(json.dumps(
        {k: v for k, v in row.items() if k != "repro"}) + "\n" for row in rows), encoding="utf-8")
    assert gate()[1] == {"W-F-1", "W-F-2"}, "a row from before 0.97.0 does not say what it asked"


# ── an answer typed in the meantime ──────────────────────────────────────────

def told(repo, root):
    """The answers the next tester is shown."""
    return [q["id"] for q in facts(repo, root).get("questions", {}).get("answered_since_last_run", [])]


@pytest.mark.parametrize("saves", [1, 2])
def test_an_answer_is_read_by_the_run_that_was_shown_it(saves, repo, root, capsys):
    facts(repo, root)
    file_findings(root, finding())
    assert save(root, questions=[A]) == 0
    facts(repo, root)
    if saves == 2:
        assert save(root, still_open=["W-F-1"]) == 0
    answer(root, "W-Q-1", "No, and it never was meant to be.")
    assert save(root, still_open=["W-F-1"]) == 0, capsys.readouterr().err
    assert "No, and it never was" in report(root), "a person reads it there at once"
    assert told(repo, root) == ["W-Q-1"], "no tester had seen it"
    assert save(root, still_open=["W-F-1"]) == 0
    assert read(root, "questions.json")["questions"]["W-Q-1"]["acknowledged_at_run"] == 3
    assert told(repo, root) == []


def test_an_answer_to_a_question_that_was_taken_back_is_still_news(repo, root, capsys):
    facts(repo, root)
    file_findings(root, finding())
    assert save(root, questions=[A]) == 0 and save(root) == 0
    assert read(root, "questions.json")["questions"] == {}, "nobody has answered it, and nobody is asked it"
    assert save(root, questions=[A, B]) == 0
    answer(root, "W-Q-1", "No, and it never was meant to be.")
    assert save(root) == 0, capsys.readouterr().err
    asked = read(root, "state.json")["questions"]
    assert asked["parked"] == [] and [q["id"] for q in asked["answered_since_last_run"]] == ["W-Q-1"]
    assert save(root, questions=[A]) == 0
    assert read(root, "state.json")["questions"]["parked"] == [], "asked again, it has its answer"
    assert list(read(root, "questions.json")["questions"]) == ["W-Q-1"]
    assert told(repo, root) == ["W-Q-1"]


# ── who may do it, and until when ────────────────────────────────────────────

@pytest.mark.parametrize("whose, said", [(SESSION, "a Claude Code session"), (LAUNCH_ENV, "a verdict-run")])
def test_a_terminal_does_not_correct_a_sessions_run(whose, said, repo, root, monkeypatch, capsys):
    monkeypatch.delenv(SESSION)
    monkeypatch.setenv(whose, "one of them")
    facts(repo, root)
    file_findings(root, finding(severity="Critical"))
    monkeypatch.delenv(whose)
    assert save(root, verdict="fail", release_blockers=["W-F-1: f() is broken"]) == 0, "finishing one is another thing"
    was = everything(root)
    capsys.readouterr()
    assert save(root) == 1
    err = capsys.readouterr().err
    assert f"measured in {said}, and this command was typed outside one. Nothing was written" in err
    assert everything(root) == was

    facts(repo, root)
    assert save(root, still_open=["W-F-1"], verdict="fail", release_blockers=["W-F-1: f() is broken"]) == 0
    assert save(root, still_open=["W-F-1"]) == 0, "measured, saved and corrected outside any session"


def test_nobody_corrects_a_run_whose_checkout_is_gone(repo, root, tmp_path, capsys):
    """Its cited lines cannot be read any more: the record lost them, and the next run carried a finding by id
    over code that had changed."""
    tree = tmp_path / "tree"
    git(["worktree", "add", "-q", "--detach", str(tree)], repo)
    facts(tree, root)
    file_findings(root, finding())
    assert save(root) == 0
    was = everything(root)
    for gone in ("only its .git", "all of it"):
        (tree / ".git").unlink() if gone == "only its .git" else shutil.rmtree(tree)
        capsys.readouterr()
        assert save(root, verdict="fail", release_blockers=["W-F-1: f() is broken"]) == 1
        err = capsys.readouterr().err
        assert "the checkout it measured is gone, or git cannot read it" in err and str(tree) in err
        assert everything(root) == was


def test_a_finding_that_came_back_under_a_new_id_is_closed_as_the_old_one(repo, root, capsys):
    a_history(repo, root)
    [before] = [r for r in load_outcomes(root).values() if r["id"] == "W-F-2"]
    file_findings(root, finding("W-F-6", title="comes back later"))
    assert save(root, still_open=["W-F-1"]) == 0, capsys.readouterr().err
    assert {f["id"]: f.get("earlier_id") for f in read(root, "state.json")["findings"]}["W-F-6"] == "W-F-2"
    (root / "findings" / "W-F-6.json").unlink()
    capsys.readouterr()
    assert save(root, still_open=["W-F-1"]) == 1
    err = capsys.readouterr().err
    assert "`status: resolved` if it has not come back" in err and "withdrawn" not in err
    file_findings(root, finding("W-F-6", title="comes back later", status="resolved"))
    assert save(root, still_open=["W-F-1"]) == 0, capsys.readouterr().err
    [now] = [r for r in load_outcomes(root).values() if r["id"] in ("W-F-2", "W-F-6")]
    assert (now["outcome"], now["status"]) == (before["outcome"], before["status"])
