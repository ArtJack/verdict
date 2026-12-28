"""A saved run corrected by the tester that saved it.

Two of five testers read their own report on 2026-12-24, found something of theirs to mend and
looked for a way to say so. There was none: `verdict-finalize` refused the second save, and
`verdict-facts --reuse-if-fresh` measured again. Each check went on record as three runs, every
finding of the second one `STILL_OPEN`, and the finding files were moved from under their author.
"""

import json
import os
import shutil
from datetime import timedelta
from pathlib import Path

import pytest

from conftest import git, judgment
from verdict_mcp import clock, correction, finalize_write, questions, run_marker
from verdict_mcp.harness import facts_main, finalize_main
from verdict_mcp.hygiene import is_hygiene
from verdict_mcp.state import harness_signals, load_outcomes, load_runs

from test_hygiene import LIVE  # (one copy of the fake key)

SESSION, LAUNCH = "CLAUDE_CODE_SESSION_ID", "VERDICT_LAUNCH"
KEY = f'K = "{LIVE}"\n'            # what the hygiene scan files as a finding of its own


@pytest.fixture(autouse=True)
def _one_session(monkeypatch):
    monkeypatch.setenv(SESSION, "tester")


def finding(fid="W-F-1", **over):
    return {"id": fid, "title": f"f() is broken ({fid})", "severity": "Major", "priority": "P1",
            "status": "open", "failure_classification": "REAL_DEFECT", "confidence": "proven",
            "evidence": ["a.py:1 `x = 1`"], **over}


def file_findings(root, *found):
    folder = root / "findings"
    folder.mkdir(exist_ok=True)
    for f in found:
        path = folder / f"{f['id']}.json"
        path.write_text(json.dumps(f), encoding="utf-8")
        os.utime(path, (1_790_000_000, 1_790_000_000))      # `filed_at` is the file's own time


def facts(repo, root, *args):
    assert facts_main(["--repo", str(repo), "--qa-root", str(root), *args]) == 0
    return read(root, "facts.json")


def save(root, **judged):
    j = {"report": "", "findings": [], **judged}
    (root / "judgment.json").write_text(json.dumps(judgment(**j)), encoding="utf-8")
    return finalize_main(["--qa-root", str(root), "--judgment", str(root / "judgment.json")])


def read(root, name):
    return json.loads((root / name).read_text(encoding="utf-8"))


def commit(repo, files, message="change"):
    for name, text in files.items():
        (repo / name).write_text(text, encoding="utf-8")
    git(["add", "-A"], repo)
    git(["commit", "-qm", message], repo)


def answer(root, qid, text):
    assert questions.main([str(root), qid, "--answer", text, "--by", "Art", "--today", "2026-12-20"]) == 0


def index_rows(root):
    return [line for line in (root / "reports" / "INDEX.md").read_text(encoding="utf-8").splitlines()
            if line.startswith("| 20")]


def everything(root):
    """Every byte of the record, but for what a run measures and writes itself."""
    return {str(p.relative_to(root)): p.read_bytes() for p in sorted(root.rglob("*"))
            if p.is_file() and p.name != "judgment.json" and p.parent.name != "findings"}


@pytest.fixture()
def root(tmp_path):
    qa = tmp_path / "qa"
    qa.mkdir()
    return qa


# ── one run, however often it is saved ───────────────────────────────────────

def test_the_second_save_replaces_the_first(repo, root, capsys):
    facts(repo, root)
    file_findings(root, finding(severity="Critical"))
    assert save(root, verdict="fail", release_blockers=["W-F-1: f() is broken"]) == 0
    said = capsys.readouterr().out
    assert "run 1" in said and "type this command again" in said and "it replaces run 1" in said

    file_findings(root, finding(evidence=["a.py:1 `x = 1`, and only when nobody looks"]))
    assert save(root) == 0, capsys.readouterr().err
    assert "corrected run 1" in capsys.readouterr().out

    state = read(root, "state.json")
    [f] = state["findings"]
    assert (state["run_number"], state["run_type"], state["verdict"]) == (1, "baseline", "pass with risks")
    assert (f["delta"], f["severity"]) == ("NEW", "Major"), "its own first save is no earlier run"
    [row] = index_rows(root)
    assert "| pass with risks |" in row and "0/0/1/0" in row
    [report] = [p for p in (root / "reports").iterdir() if p.name != "INDEX.md"]
    assert "only when nobody looks" in report.read_text(encoding="utf-8")
    lines = [json.loads(x) for x in (root / "runs.jsonl").read_text(encoding="utf-8").splitlines()]
    assert [(x["verdict"], x.get("revision")) for x in lines] == [("fail", None), ("pass with risks", 1)], \
        "history is appended to, and the version it was keeps its line"
    assert [r["verdict"] for r in load_runs(root)[0]] == ["pass with risks"]
    assert all(harness_signals(state, root).values()), harness_signals(state, root)
    assert not (root / "state.json.prev").exists(), "nothing came before run 1"


def a_history(repo, root):
    """Three runs with something in every ledger, and the measurement of the fourth."""
    facts(repo, root)
    file_findings(root, finding("W-F-1"), finding("W-F-2", title="comes back later"),
                  finding("W-F-3", title="was never real"))
    assert save(root, questions=[{"question": "Is a file without a test meant to be?"},
                                 {"question": "Who owns the settings?", "finding": "W-F-1"},
                                 {"question": "Does the night need the network?"}]) == 0
    answer(root, "W-Q-1", "Yes, all of the scripts are.")
    commit(repo, {"b.py": "import os\n" + KEY}, "a key")
    facts(repo, root)
    file_findings(root, finding("W-F-3", title="was never real", status="withdrawn"))
    assert save(root, still_open=["W-F-1"], resolved=["W-F-2"]) == 0
    commit(repo, {"b.py": "import os\n", "c.py": "import re\n"}, "and without it")
    facts(repo, root)
    assert save(root, still_open=["W-F-1"]) == 0
    assert "W-F-2" not in {f["id"] for f in read(root, "state.json")["findings"]}
    answer(root, "W-Q-3", "It does not, and it should not ask for it.")
    commit(repo, {"b.py": "import os\n" + KEY, "d.py": "import sys\n"}, "both at once")
    commit(repo, {"e.py": KEY}, "and another")
    return facts(repo, root)


def test_a_corrected_run_is_the_run_saved_right_the_first_time(repo, root, tmp_path, capsys):
    """Every ledger is folded again from where the run found it, not from its own first save: a
    finding that came back is REGRESSED both times, an answer is news both times, a row of junk is
    as old, and the scan's own finding keeps its id."""
    a_history(repo, root)
    once = tmp_path / "once"
    shutil.copytree(root, once)
    right = [finding("W-F-2", title="comes back later"), finding("W-F-6", title="new here")]
    asked = [{"question": "May the sweep delete drafts?"}, {"question": "Who owns the settings?"}]

    file_findings(root, right[0], finding("W-F-6", title="new here", severity="Critical", evidence=["a.py:1"]))
    assert save(root, verdict="fail", still_open=["W-F-1"], release_blockers=["W-F-6: new here"],
                questions=[*asked, {"question": "Something it takes back a minute later?"}]) == 0
    first = read(root, "state.json")
    for where in (once, root):
        file_findings(where, *right)
        assert save(where, still_open=["W-F-1"], questions=asked, topic="release") == 0, capsys.readouterr().err

    def known(where, name):
        doc = read(where, name)
        if name == "state.json":
            doc["last_run"] = {k: v for k, v in doc["last_run"].items() if k not in ("chain", "corrected", "report")}
        doc.pop("chain", None)
        return doc
    for name in ("state.json", "state.json.prev", "outcomes.json", "questions.json", "hygiene-ledger.json"):
        assert known(root, name) == known(once, name), name
    state = read(root, "state.json")
    deltas = {f["id"]: f["delta"] for f in state["findings"]}
    assert deltas["W-F-2"] == "REGRESSED" and deltas["W-F-6"] == "NEW" and deltas["W-F-1"] == "STILL_OPEN"
    scan = [f["id"] for f in first["findings"] if is_hygiene(f)]
    assert scan and scan == [f["id"] for f in state["findings"] if is_hygiene(f)]
    assert [q["id"] for q in state["questions"]["answered_since_last_run"]] == ["W-Q-3"], "no run had read it"
    assert [q["id"] for q in state["questions"]["parked"]] == ["W-Q-2", "W-Q-4"]
    assert len(index_rows(root)) == len(index_rows(once)) == 4
    assert state["last_run"]["report"] == first["last_run"]["report"], "a new topic is no new report"
    assert read(once, "state.json")["last_run"]["report"].endswith("-release.md")


@pytest.mark.parametrize("broken", ["its verdict", "its proof", "its file"])
def test_a_refused_correction_leaves_the_saved_run_as_it_was(broken, repo, root, capsys):
    facts(repo, root)
    file_findings(root, finding())
    assert save(root) == 0
    was = everything(root)
    if broken == "its proof":
        file_findings(root, finding(repro={"command": "python3 -c 'print(1)'", "cwd": "repo",
                                           "expect": {"exit": 0, "stdout_contains": "never said"}}))
    elif broken == "its file":
        (root / "findings" / "W-F-1.json").write_text("{", encoding="utf-8")
    assert save(root, verdict="splendid" if broken == "its verdict" else "pass with risks") != 0
    now = everything(root)
    now.pop("replays.jsonl", None)               # what was run is kept, whatever came of it
    was.pop("replays.jsonl", None)
    assert now == was, capsys.readouterr().err
    file_findings(root, finding(title="mended"))
    assert save(root) == 0, "and it can still be corrected"


def test_the_runs_before_it_are_the_only_ones_its_verdict_answers_to(repo, root, capsys):
    """A `blocked` run is no verdict, so the one before it stands (`finalize_blockers.stood`): that is
    run 1's, never the `fail` this same run was saved with a minute ago."""
    facts(repo, root)
    file_findings(root, finding(severity="Critical"))
    assert save(root, release_blockers=["W-F-1: f() is broken"]) == 0
    facts(repo, root)
    assert save(root, verdict="blocked", still_open=["W-F-1"], release_blockers=["W-F-1: f() is broken"]) == 0
    facts(repo, root)
    assert save(root, verdict="fail", still_open=["W-F-1"], release_blockers=["W-F-1: f() is broken"]) == 0
    assert save(root) == 0, capsys.readouterr().err
    assert read(root, "state.json")["verdict"] == "pass with risks"


# ── what was saved does not leave without a word ─────────────────────────────

def test_a_finding_that_was_saved_is_filed_again_or_withdrawn(repo, root, capsys):
    facts(repo, root)
    file_findings(root, finding(), finding("W-F-2", title="two of these", severity="Critical"))
    assert save(root) == 0
    (root / "findings" / "W-F-2.json").unlink()
    was = everything(root)
    capsys.readouterr()
    assert save(root) == 1
    err = capsys.readouterr().err
    assert "W-F-2 (Critical: two of these)" in err and "`status: withdrawn`" in err
    assert everything(root) == was
    file_findings(root, finding("W-F-2", title="two of these", severity="Critical", status="withdrawn",
                                evidence=["a.py:1 is the default, and documented"]))
    assert save(root) == 0, capsys.readouterr().err
    assert {f["id"]: f["delta"] for f in read(root, "state.json")["findings"]} == \
        {"W-F-1": "NEW", "W-F-2": "WITHDRAWN"}


def test_a_finding_that_had_not_come_back_after_all_is_resolved_again(repo, root, capsys):
    """Withdrawn, a fix somebody had verified would go down as a finding that was never real."""
    a_history(repo, root)
    file_findings(root, finding("W-F-2", title="comes back later"))
    assert save(root, still_open=["W-F-1"]) == 0
    (root / "findings" / "W-F-2.json").unlink()
    capsys.readouterr()
    assert save(root, still_open=["W-F-1"]) == 1
    err = capsys.readouterr().err
    assert "`status: resolved` if it has not come back" in err and "withdrawn" not in err
    file_findings(root, finding("W-F-2", title="comes back later", status="resolved"))
    assert save(root, still_open=["W-F-1"]) == 0, capsys.readouterr().err
    assert {f["id"]: f["delta"] for f in read(root, "state.json")["findings"]}["W-F-2"] == "RESOLVED"
    [row] = [r for r in load_outcomes(root).values() if r["id"] == "W-F-2"]
    assert (row["outcome"], row["status"]) == ("unknown", "resolved"), "no return of it settled anything"


def test_the_scans_findings_keep_their_ids_and_nobody_takes_them(repo, root, capsys):
    commit(repo, {"b.py": KEY, "c.py": KEY}, "two keys")
    facts(repo, root)
    file_findings(root, finding())
    assert save(root) == 0
    scan = {f["id"]: f["hygiene"]["path"] for f in read(root, "state.json")["findings"] if is_hygiene(f)}
    assert sorted(scan) == ["W-F-2", "W-F-3"]
    file_findings(root, finding("W-F-2", title="one more"))
    capsys.readouterr()
    assert save(root) == 1
    err = capsys.readouterr().err
    assert "W-F-2 is the hygiene scan's own finding" in err and "W-F-4" in err
    (root / "findings" / "W-F-2.json").unlink()
    file_findings(root, finding("W-F-4", title="one more"))
    assert save(root) == 0, capsys.readouterr().err
    state = read(root, "state.json")
    assert {f["id"]: f["hygiene"]["path"] for f in state["findings"] if is_hygiene(f)} == scan
    assert "W-F-4" in {f["id"] for f in state["findings"]}


def test_a_question_keeps_its_id_and_an_answer_is_never_anothers(repo, root, capsys):
    facts(repo, root)
    file_findings(root, finding())
    a, b, c, d = ({"question": f"Is {x} what the owner wants here?"} for x in "ABCD")
    assert save(root, questions=[a, b]) == 0
    answer(root, "W-Q-1", "No, and it never was meant to be.")
    assert save(root, questions=[b, c]) == 0, capsys.readouterr().err

    def ledger():
        return {k: q["question"] for k, q in read(root, "questions.json")["questions"].items()}
    kept = {"W-Q-1": a["question"]}
    assert ledger() == {**kept, "W-Q-2": b["question"], "W-Q-3": c["question"]}, "A was taken back, and is answered"
    assert save(root, questions=[d]) == 0
    assert ledger() == {**kept, "W-Q-4": d["question"]}, "an answer to A is no answer to D"
    assert save(root) == 0
    assert ledger() == kept and not read(root, "state.json")["questions"]["parked"], "and nobody is asked D any more"


def test_the_record_and_the_report_say_that_it_was_corrected(repo, root):
    facts(repo, root)
    file_findings(root, finding(severity="Critical"), finding("W-F-2", title="another"))
    assert save(root, verdict="fail", release_blockers=["W-F-1: f() is broken"]) == 0
    assert "corrected" not in read(root, "state.json")["last_run"]
    file_findings(root, finding())
    assert save(root) == 0
    state = read(root, "state.json")
    assert state["last_run"]["corrected"] == [
        {"revision": 0, "verdict": "fail", "open_by_severity": {"Critical": 1, "Major": 1},
         "changed": [{"id": "W-F-1", "severity": "Critical", "title": finding()["title"], "status": "open"}]}]
    report = (root / state["last_run"]["report"]).read_text(encoding="utf-8")
    assert "- **Corrected.** Saved before as `fail` (1 Critical, 1 Major open); this version replaces it." in report
    assert save(root, verdict="fail", release_blockers=["W-F-1: f() is broken"]) == 0
    state = read(root, "state.json")
    assert [(v["revision"], v["verdict"]) for v in state["last_run"]["corrected"]] == \
        [(0, "fail"), (1, "pass with risks")]
    report = (root / state["last_run"]["report"]).read_text(encoding="utf-8")
    assert "Saved 2 times before: `fail` (1 Critical, 1 Major open), then `pass with risks` (2 Major open)" in report
    facts(repo, root)
    assert save(root, still_open=["W-F-1", "W-F-2"]) == 0
    assert "corrected" not in read(root, "state.json")["last_run"], "the next run is another one"


# ── whose run, and until when ────────────────────────────────────────────────

def test_nobody_else_corrects_it(repo, root, monkeypatch, capsys):
    facts(repo, root)
    file_findings(root, finding())
    assert save(root) == 0
    was = everything(root)
    monkeypatch.setenv(SESSION, "somebody else")
    assert save(root, verdict="fail") == 1
    assert "another Claude Code session measured this QA root" in capsys.readouterr().err
    assert everything(root) == was


@pytest.mark.parametrize("since", ["a commit", "a day", "an older harness", "a restored record"])
def test_what_can_no_longer_be_corrected_says_why(since, repo, root, monkeypatch, capsys):
    facts(repo, root)
    file_findings(root, finding())
    assert save(root) == 0
    facts(repo, root)
    assert save(root, still_open=["W-F-1"]) == 0
    if since == "a commit":
        commit(repo, {"a.py": "x = 2\n"}, "the fix")
        why = "HEAD has moved since"
    elif since == "a day":
        later = clock.now() + timedelta(hours=run_marker.AT_WORK_HOURS + 1)
        monkeypatch.setattr(clock, "now", lambda: later)
        why = "was measured 25 hours ago"
    elif since == "an older harness":
        doc = read(root, "facts.json")
        assert doc.pop(correction.KEPT)
        (root / "facts.json").write_text(json.dumps(doc), encoding="utf-8")
        why = "kept nothing to correct it from"
    else:
        shutil.copy(root / "state.json", root / "state.json.prev")
        why = "state.json.prev is not the record run 2 started from"
    was = everything(root)
    capsys.readouterr()
    assert save(root, verdict="fail", still_open=["W-F-1"]) == 1
    err = capsys.readouterr().err
    assert why in err and "run verdict-facts" in err and "Nothing was written" in err
    assert everything(root) == was


def test_a_sweep_and_the_local_checker_correct_nothing(repo, root, capsys):
    """Nobody reads what they wrote and thinks again: a second one on the same facts is a mistake."""
    facts(repo, root)
    file_findings(root, finding())
    assert save(root) == 0
    was = everything(root)
    judged = ["--qa-root", str(root), "--judgment", str(root / "judgment.json")]
    assert finalize_main([*judged, "--sweep"]) == 1
    assert "run_number did not advance" in capsys.readouterr().err
    ran = read(root, "facts.json")
    ran["staked"]["engine"] = "verdict-local"
    (root / "facts.json").write_text(json.dumps(ran), encoding="utf-8")
    was["facts.json"] = (root / "facts.json").read_bytes()
    assert finalize_main(judged, gateway="http://gateway.example:4000/v1", run_id=ran["run_id"]) == 1
    assert "run_number did not advance" in capsys.readouterr().err
    assert everything(root) == was


# ── the measuring command, typed again after the save ────────────────────────

def test_reusing_a_measurement_after_the_save_is_a_correction(repo, root, capsys):
    ran = repo / "ran"
    (repo / ".git" / "info" / "exclude").write_text("ran\n", encoding="utf-8")
    gate = ("--gate", "suite=echo x >> ran")
    facts(repo, root, *gate)
    file_findings(root, finding())
    assert save(root) == 0
    capsys.readouterr()
    again = facts(repo, root, *gate, "--reuse-if-fresh")
    said = capsys.readouterr()
    assert again["run_number"] == 1 and ran.read_text(encoding="utf-8").split() == ["x"], "nothing ran again"
    assert (root / "findings" / "W-F-1.json").is_file(), "its author's files stay where they are"
    assert "run 1 is saved already" in said.err and "it replaces run 1" in said.err
    assert "without --reuse-if-fresh" in said.err and "starts run 2" in said.err
    assert correction.KEPT not in json.loads(said.out) and "tree" not in json.loads(said.out)
    assert not (root / "run-in-progress.json").exists(), "no run was started"
    assert save(root, verdict="fail", release_blockers=["W-F-1: f() is broken"]) == 0
    assert read(root, "state.json")["run_number"] == 1

    assert facts(repo, root, *gate)["run_number"] == 2, "and without the flag it is a new run"
    assert not (root / "findings").exists()


def test_a_run_that_died_measuring_is_measured_again(repo, root):
    """The marker is the next run's by then, and `facts.json` still the saved one's."""
    sha = facts(repo, root)["last_run"]["git_sha"]
    assert save(root) == 0
    run_marker.stake(root, repo, sha)
    assert facts(repo, root, "--reuse-if-fresh")["run_number"] == 2


@pytest.mark.parametrize("who", ["another session", "nobody knows"])
def test_a_measurement_somebody_else_saved_is_used_up(who, repo, root, monkeypatch):
    if who == "nobody knows":
        monkeypatch.delenv(SESSION)
    facts(repo, root)
    file_findings(root, finding())
    assert save(root) == 0
    if who == "another session":
        monkeypatch.setenv(SESSION, "somebody else")
    assert facts(repo, root, "--reuse-if-fresh")["run_number"] == 2


def test_a_correction_needs_the_same_code_and_a_fresh_measurement_here_too(repo, root, monkeypatch):
    facts(repo, root)
    assert save(root) == 0
    (repo / "a.py").write_text("x = 3\n", encoding="utf-8")
    assert facts(repo, root, "--reuse-if-fresh")["run_number"] == 2, "the code was edited"
    assert save(root) == 0
    monkeypatch.setenv("VERDICT_FACTS_PREMEASURED", read(root, "facts.json")["last_run"]["git_sha"])
    assert facts(repo, root)["run_number"] == 3, "what verdict-run measured is used up like any other"
    assert save(root) == 0
    monkeypatch.delenv("VERDICT_FACTS_PREMEASURED")
    assert facts(repo, root, "--reuse-if-fresh", "--reuse-max-age-min", "-1")["run_number"] == 4
    commit(repo, {"b.py": "y = 1\n"})
    facts(repo, root, "--range", "HEAD~1..HEAD")
    assert save(root) == 0
    assert facts(repo, root, "--reuse-if-fresh", "--range", "HEAD~1..HEAD")["run_number"] == 4, "the same question"
    assert facts(repo, root, "--reuse-if-fresh", "--range", "HEAD^..HEAD")["run_number"] == 5, "another one"


# ── a save that was cut short ────────────────────────────────────────────────

@pytest.mark.parametrize("before", ["hygiene-ledger.json", "state.json", "outcomes.json", "INDEX.md"])
def test_a_save_that_was_cut_short_is_finished_by_the_next_one(before, repo, root, tmp_path, monkeypatch):
    """Killed between two files, the record named a run its history did not hold, and typing the
    command again was refused: `run_number did not advance`."""
    a_history(repo, root)
    whole = tmp_path / "whole"
    shutil.copytree(root, whole)
    real = finalize_write._atomic_write

    def cut(path, text):
        if path.name == before:
            raise KeyboardInterrupt
        real(path, text)
    judged = {"still_open": ["W-F-1"], "questions": [{"question": "Who watches the watchmen?"}]}
    file_findings(root, finding("W-F-2", title="comes back later"))
    file_findings(whole, finding("W-F-2", title="comes back later"))
    with monkeypatch.context() as patched:
        patched.setattr(finalize_write, "_atomic_write", cut)
        with pytest.raises(KeyboardInterrupt):
            save(root, **judged)
    assert save(root, **judged) == 0 and save(whole, **judged) == 0
    cut_short, saved = read(root, "state.json"), read(whole, "state.json")
    if before != "INDEX.md":
        assert cut_short == saved, "nobody ever read the first one: it is no correction"
        assert [json.loads(x).get("revision") for x in
                (root / "runs.jsonl").read_text(encoding="utf-8").splitlines()] == [None] * 4
    assert load_outcomes(root) == load_outcomes(whole)
    assert read(root, "questions.json") == read(whole, "questions.json")
    assert len(index_rows(root)) == 4 and all(harness_signals(cut_short, root).values())


# ── one bill for one run ─────────────────────────────────────────────────────

def test_the_bill_of_a_corrected_run_is_one_line_from_its_start(repo, root, tmp_path, monkeypatch):
    """The second save read a session from a marker the first one had taken away: with none, the bill
    began with whatever the session had been doing for hours, and the one-model rule read that."""
    monkeypatch.setenv("CLAUDE_CONFIG_DIR", str(tmp_path / "cfg"))
    at = clock.now()

    def request(n, minutes, model="claude-opus-5-6"):
        stamp = (at + timedelta(minutes=minutes)).strftime("%Y-%m-%dT%H:%M:%S.000Z")
        return json.dumps({"type": "assistant", "requestId": f"r{n}", "timestamp": stamp,
                           "message": {"model": model, "usage": {"output_tokens": 10}}})
    log = tmp_path / "cfg" / "projects" / "-x" / "tester.jsonl"
    log.parent.mkdir(parents=True)
    ran = facts(repo, root)
    lines = [request(1, -90, "claude-haiku-5-5"), json.dumps({"type": "user", "message": {"content": ran["measured_at"]}}),
             request(2, 1)]
    log.write_text("\n".join(lines) + "\n", encoding="utf-8")
    assert save(root) == 0
    log.write_text("\n".join([*lines, request(3, 2)]) + "\n", encoding="utf-8")
    assert save(root) == 0
    [row] = [json.loads(x) for x in (root / "usage.jsonl").read_text(encoding="utf-8").splitlines()]
    assert (row["run_number"], row["usage"]["requests"], row["model"]) == (1, 2, "claude-opus-5-6")
    assert read(root, "state.json")["verdict"] == "pass with risks", "one model, from the run's start"
    log.unlink()
    assert save(root) == 0
    [kept] = [json.loads(x) for x in (root / "usage.jsonl").read_text(encoding="utf-8").splitlines()]
    assert kept["usage"]["requests"] == 2, "a bill that was read is not replaced by one that cannot be"


def test_the_help_says_how_a_saved_run_is_corrected(capsys):
    with pytest.raises(SystemExit):
        finalize_main(["--help"])
    said = " ".join(capsys.readouterr().out.split())
    assert "corrects the run it wrote" in said
    with pytest.raises(SystemExit):
        facts_main(["--help"])
    assert "after it was saved" in " ".join(capsys.readouterr().out.split())


def test_the_docs_tell_a_reader_too():
    text = (Path(__file__).resolve().parent.parent / "docs" / "state-schema.md").read_text(encoding="utf-8")
    assert f"`{correction.KEPT}`" in text and "`last_run.corrected`" in text
