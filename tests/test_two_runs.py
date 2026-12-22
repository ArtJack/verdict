"""Two runs that meet in one QA root, and a commit that lands while the tester works.

Every worktree of a repository shares one solo root. Until 2026-12-22 a second `verdict-facts`
moved the first run's finding files away and replaced facts.json, and the first
`verdict-finalize` signed its verdict on the second one's commit with no findings, exit 0.
"""

import json
import subprocess
import sys

import pytest

from conftest import git, judgment
from verdict_mcp import run_marker
from verdict_mcp.filed import archive_findings
from verdict_mcp.harness import facts_main, finalize_main

PY = sys.executable
SESSION, LAUNCH = "CLAUDE_CODE_SESSION_ID", "VERDICT_LAUNCH"


def sha(repo, ref="HEAD"):
    return subprocess.run(["git", "-C", str(repo), "rev-parse", ref], capture_output=True, text=True,
                          check=True).stdout.strip()


def finding(fid="W-F-1", **over):
    return {"id": fid, "title": f"f() is broken ({fid})", "severity": "Critical", "priority": "P1",
            "status": "open", "failure_classification": "REAL_DEFECT", "confidence": "proven",
            "evidence": ["a.py:1 `x = 1`"], **over}


def file_finding(root, fid="W-F-1", **over):
    (root / "findings").mkdir(exist_ok=True)
    path = root / "findings" / f"{fid}.json"
    path.write_text(json.dumps(finding(fid, **over)), encoding="utf-8")
    return path


def facts(repo, root, *args):
    assert facts_main(["--repo", str(repo), "--qa-root", str(root), *args]) == 0
    return json.loads((root / "facts.json").read_text(encoding="utf-8"))


def finalize(root, **judged):
    (root / "judgment.json").write_text(json.dumps(judgment(**{"findings": [], **judged})),
                                        encoding="utf-8")
    return finalize_main(["--qa-root", str(root), "--judgment", str(root / "judgment.json")])


def record(root):
    return json.loads((root / "state.json").read_text(encoding="utf-8"))


@pytest.fixture()
def pair(repo, tmp_path):
    """Two worktrees of one repository, each on a commit of its own."""
    trees = []
    for name in ("a", "b"):
        tree = tmp_path / f"wt-{name}"
        git(["worktree", "add", "-q", "-b", f"feat-{name}", str(tree)], repo)
        (tree / f"{name}2.py").write_text("y = 1\n", encoding="utf-8")
        git(["add", "-A"], tree)
        git(["commit", "-qm", name], tree)
        trees.append(tree)
    return trees


def test_the_first_run_is_told_and_its_finding_is_kept(pair, qa_root, monkeypatch, capsys):
    a, b = pair
    monkeypatch.chdir(a)
    facts(a, qa_root)
    file_finding(qa_root)
    monkeypatch.chdir(b)
    seen = facts(b, qa_root)
    kept = seen["findings_archived"]["to"]
    assert kept.startswith("findings.prev/unfinished-") and kept.endswith(sha(a)[:7])

    monkeypatch.chdir(a)
    capsys.readouterr()
    assert finalize(qa_root) == 1
    err = capsys.readouterr().err
    assert "refusing to write" in err and "this QA root was last measured from" in err
    assert b.name in err and sha(b)[:7] in err
    assert str(qa_root / kept) in err, "and where its finding files are"
    assert not (qa_root / "state.json").exists()

    monkeypatch.chdir(b)                      # the second run is untouched by the refusal
    file_finding(qa_root, title="b2 is wrong", evidence=["b2.py:1 `y = 1`"])
    assert finalize(qa_root) == 0, capsys.readouterr().err
    assert record(qa_root)["last_run"]["git_sha"] == sha(b)

    monkeypatch.chdir(a)                      # and the first one goes on as it was told to
    again = facts(a, qa_root)
    lost = json.loads((qa_root / kept / "W-F-1.json").read_text(encoding="utf-8"))
    fid = again["next_finding_id"]
    file_finding(qa_root, fid, title=lost["title"])
    assert finalize(qa_root) == 0, capsys.readouterr().err
    state = record(qa_root)
    assert state["last_run"]["git_sha"] == sha(a)
    assert {f["id"]: f["status"] for f in state["findings"]} == {"W-F-1": "open", fid: "open"}


def test_two_sessions_on_one_commit_are_two_runs(repo, qa_root, monkeypatch, capsys):
    monkeypatch.setenv(SESSION, "first")
    facts(repo, qa_root)
    file_finding(qa_root)
    monkeypatch.setenv(SESSION, "second")
    seen = facts(repo, qa_root)
    assert seen["findings_archived"]["to"].startswith("findings.prev/unfinished-"), "not taken over"
    assert "previous_run_incomplete" in seen and "previous_attempt_this_run" not in seen
    monkeypatch.setenv(SESSION, "first")
    assert finalize(qa_root) == 1
    assert "another Claude Code session" in capsys.readouterr().err
    monkeypatch.setenv(SESSION, "second")
    assert finalize(qa_root) == 0


def test_a_run_that_is_still_measuring_already_holds_the_root(repo, qa_root, capsys):
    """facts.json is the first run's until the second one's suite ends; its files are gone already."""
    facts(repo, qa_root)
    run_marker.stake(qa_root, repo, sha(repo))
    assert finalize(qa_root) == 1
    assert "not the measurement of the run that holds this QA root" in capsys.readouterr().err


def test_the_local_checker_and_a_tester_are_two_runs(repo, qa_root, capsys):
    ran = facts(repo, qa_root)
    marker = json.loads((qa_root / "run-in-progress.json").read_text(encoding="utf-8"))
    run_marker.write(qa_root, {**marker, "engine": "verdict-local"})
    assert run_marker.another_run(qa_root, ran, engine="verdict-local", run_id=ran["run_id"]) is None
    assert finalize(qa_root) == 1
    assert "verdict-local measured this QA root after this run did" in capsys.readouterr().err


@pytest.mark.parametrize("where", ["another worktree, same session", "outside any checkout",
                                   "another repository", "measured by verdict-run first"])
def test_an_ordinary_finalize_is_never_refused(where, pair, qa_root, tmp_path, monkeypatch, capsys):
    a, b = pair
    monkeypatch.chdir(a)
    if where != "another repository":
        monkeypatch.setenv(SESSION, "s")
    if where == "measured by verdict-run first":
        monkeypatch.setenv(LAUNCH, "one-run")
    facts(a, qa_root)
    if where == "another worktree, same session":
        monkeypatch.chdir(b)                                  # a tester's own scratch worktree
    elif where == "outside any checkout":
        monkeypatch.delenv(SESSION)
        monkeypatch.chdir(tmp_path)
    elif where == "another repository":
        other = tmp_path / "other"
        other.mkdir()
        git(["init", "-q"], other)
        monkeypatch.chdir(other)
    else:
        monkeypatch.setenv(SESSION, "tester")
    assert finalize(qa_root) == 0, capsys.readouterr().err


def test_reusing_a_measurement_takes_the_root_over(repo, qa_root, monkeypatch, capsys):
    monkeypatch.setenv(SESSION, "first")
    facts(repo, qa_root)
    monkeypatch.setenv(SESSION, "second")
    facts(repo, qa_root, "--reuse-if-fresh")
    assert "reusing facts measured" in capsys.readouterr().err
    assert finalize(qa_root) == 0
    assert not (qa_root / "run-in-progress.json").exists()


def test_the_files_of_every_unfinished_run_are_kept(qa_root):
    """The folder was replaced on every run, so the second dead night erased the first one's."""
    file_finding(qa_root, "W-F-1")
    first = archive_findings(qa_root, keep=False, unfinished={"started_utc": "2026-12-20T03:15:00Z",
                                                              "git_sha": "abcdef0123"})
    assert first["to"] == "findings.prev/unfinished-20261220031500-abcdef0"
    file_finding(qa_root, "W-F-1", title="the second night's")
    second = archive_findings(qa_root, keep=False, unfinished={"started_utc": "2026-12-20T03:15:00Z",
                                                               "git_sha": "abcdef0123"})
    assert second["to"] == first["to"] + "_2", "even one with the same name"
    file_finding(qa_root, "W-F-2")
    assert archive_findings(qa_root, keep=False)["to"] == "findings.prev"
    file_finding(qa_root, "W-F-3")
    assert archive_findings(qa_root, keep=False)["moved"] == 1
    kept = sorted(p.relative_to(qa_root / "findings.prev").as_posix()
                  for p in (qa_root / "findings.prev").rglob("*.json"))
    assert kept == ["W-F-3.json", "unfinished-20261220031500-abcdef0/W-F-1.json",
                    "unfinished-20261220031500-abcdef0_2/W-F-1.json"], "a finished run's are replaced"
    assert archive_findings(qa_root, keep=False, unfinished={}) is None, "nothing to move"


# ── a commit made while the tester works ─────────────────────────────────────

def test_the_record_describes_the_commit_that_was_measured(repo, qa_root, capsys):
    """facts measured one commit, somebody committed, and finalize replayed, anchored and blamed
    at the new HEAD under the old one's name: a true proof was refused."""
    (repo / "f.py").write_text("def f():\n    return 1\n", encoding="utf-8")
    git(["add", "-A"], repo)
    git(["commit", "-qm", "f"], repo)
    base, measured = sha(repo, "HEAD~1"), sha(repo)
    (qa_root / "profile.md").write_text("---\nrisk_class: money\n---\n\n# QA Profile\n", encoding="utf-8")
    facts(repo, qa_root, "--range", f"{base}..{measured}")
    (repo / "f.py").write_text("# a note\n# another\n\ndef f():\n    return 2\n", encoding="utf-8")
    git(["commit", "-qam", "fixed meanwhile"], repo)
    file_finding(qa_root, title="f() is one short", evidence=["f.py:2 `return 1`"],
                 repro={"command": f"{PY} -c \"from f import f; print('GOT', f())\"",
                        "expect": {"stdout_contains": "GOT 1"}})
    assert finalize(qa_root, verified_intact=["f.py:1 the name is right"]) == 0, capsys.readouterr().err
    state = record(qa_root)
    (f,) = state["findings"]
    assert state["last_run"]["git_sha"] == measured
    assert f["replay"]["at_head"] == "reproduced" and f["replay"]["head_sha"] == measured
    from verdict_mcp.anchors import line_sha
    assert f["anchors"][0]["line_sha"] == line_sha(b"    return 1")
    assert state["verified_intact_anchors"][0][0]["line_sha"] == line_sha(b"def f():")
    assert state["verdict"] == "fail" and "proven, in the change" in state["release_blockers"][0], \
        "blame, too, reads the commit that was judged"


def test_an_uncommitted_file_is_anchored_as_the_tester_read_it(repo, qa_root):
    (repo / "a.py").write_text("x = 1\ny = 2\n", encoding="utf-8")            # HEAD has one line
    facts(repo, qa_root)
    file_finding(qa_root, evidence=["a.py:2 `y = 2`"])
    assert finalize(qa_root) == 0
    assert "line_sha" in record(qa_root)["findings"][0]["anchors"][0]
