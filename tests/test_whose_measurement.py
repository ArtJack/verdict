"""A measurement says whose it is, so no run signs another one's.

`test_two_runs.py` covers two runs whose marker is still there and says who staked it. The
independent review of 2026-12-22 found three ways past it: the second run took its marker away
again, it ran outside any Claude Code session, or both testers were started by one session.
"""

import json
import sys
from pathlib import Path

import pytest

from test_two_runs import (LAUNCH, SESSION, facts, file_finding, finalize, pair as pair, record, sha)
from verdict_mcp import run_marker, runner
from verdict_mcp.local_env import measure
from verdict_mcp.runner_local import clear_marker


@pytest.fixture()
def interrupted(pair, qa_root, monkeypatch, capsys):
    """Tester A measured its worktree and filed a Critical, and somebody measured another one."""
    a, b = pair
    monkeypatch.chdir(a)
    monkeypatch.setenv(SESSION, "A")
    facts(a, qa_root)
    file_finding(qa_root)

    def by(session, where=b):
        monkeypatch.delenv(SESSION)
        if session:
            monkeypatch.setenv(SESSION, session)
        monkeypatch.chdir(where)
        ran = facts(b, qa_root)
        monkeypatch.setenv(SESSION, "A")
        monkeypatch.chdir(a)
        capsys.readouterr()
        return ran
    return by


def refused(qa_root, capsys):
    assert finalize(qa_root, verdict="fail") == 1 and not (qa_root / "state.json").exists()
    return capsys.readouterr().err


def test_a_night_that_measured_and_left_without_a_judge_is_not_signed_for(interrupted, qa_root, capsys):
    """The gateway was down, so the night took its marker away. Its facts.json stayed, and the
    tester signed them: another commit, none of its findings, exit 0."""
    interrupted(None)
    clear_marker(qa_root)
    said = refused(qa_root, capsys)
    assert "a run outside this Claude Code session measured this QA root after this one did" in said
    assert str(Path("findings.prev") / "unfinished-") in said, "and where its finding is"


def test_a_job_started_nowhere_near_a_checkout_is_another_run(interrupted, qa_root, tmp_path, capsys):
    interrupted(None, where=tmp_path)                     # launchd: no session, and cwd is /
    assert "a run outside this Claude Code session" in refused(qa_root, capsys)


def test_two_testers_of_one_session_are_two_runs(pair, interrupted, qa_root, monkeypatch, capsys):
    ran = interrupted("A")
    assert "another tester of this session measured this QA root from" in refused(qa_root, capsys)
    monkeypatch.chdir(pair[1])                            # the second one finishes as it would alone
    assert finalize(qa_root) == 0, capsys.readouterr().err
    assert record(qa_root)["last_run"]["git_sha"] == ran["last_run"]["git_sha"] == sha(pair[1])


def test_a_measurement_of_ones_own_from_a_terminal_is_taken_over(repo, qa_root, monkeypatch, capsys):
    facts(repo, qa_root)                                  # a person, in a terminal
    monkeypatch.setenv(SESSION, "A")
    assert "`verdict-facts --reuse-if-fresh` takes it over" in refused(qa_root, capsys)
    facts(repo, qa_root, "--reuse-if-fresh")
    assert "reusing facts measured" in capsys.readouterr().err
    assert finalize(qa_root) == 0, capsys.readouterr().err


def test_taking_over_leaves_a_run_that_is_measuring_now_alone(repo, qa_root, monkeypatch, capsys):
    """facts.json is an hour old and somebody else's suite is running."""
    facts(repo, qa_root)
    monkeypatch.setenv(SESSION, "B")
    theirs = run_marker.stake(qa_root, repo, sha(repo))
    monkeypatch.setenv(SESSION, "A")
    facts(repo, qa_root, "--reuse-if-fresh")
    assert json.loads((qa_root / "run-in-progress.json").read_text(encoding="utf-8")) == theirs
    assert "not the measurement of the run that holds this QA root" in refused(qa_root, capsys)
    # and one's own attempt that died in the suite is no obstacle
    monkeypatch.setenv(SESSION, "B")
    facts(repo, qa_root, "--reuse-if-fresh")
    assert finalize(qa_root) == 0, capsys.readouterr().err


# ── one verdict-run is one run ───────────────────────────────────────────────

def test_the_second_attempt_of_a_paid_run_keeps_what_the_first_one_filed(repo, qa_root, monkeypatch, capsys):
    """Each attempt is a session of its own. One that measured again took the first one's files for
    a dead run's and moved them away."""
    monkeypatch.setenv(LAUNCH, "one-run")
    monkeypatch.setenv(SESSION, "attempt 1")
    facts(repo, qa_root)
    file_finding(qa_root)
    monkeypatch.setenv(SESSION, "attempt 2")
    seen = facts(repo, qa_root)
    assert seen["findings_archived"]["kept"] == 1 and "previous_attempt_this_run" in seen
    assert finalize(qa_root) == 0, capsys.readouterr().err
    assert [f["id"] for f in record(qa_root)["findings"]] == ["W-F-1"]


def test_two_paid_runs_on_one_commit_are_two_runs(repo, qa_root, monkeypatch, capsys):
    """Both had measured the same commit before their tester started, and that was the whole test."""
    for launch, session in (("one", "tester 1"), ("two", "tester 2")):
        monkeypatch.setenv(LAUNCH, launch)
        monkeypatch.setenv(SESSION, session)
        monkeypatch.setenv("VERDICT_FACTS_PREMEASURED", "0" * 40)
        facts(repo, qa_root)
        file_finding(qa_root)
    monkeypatch.setenv(LAUNCH, "one")
    monkeypatch.setenv(SESSION, "tester 1")
    assert "another verdict-run measured this QA root" in refused(qa_root, capsys)


def test_verdict_run_names_its_run_in_every_session_it_starts(tmp_path, monkeypatch):
    seen = []
    monkeypatch.setattr(runner, "_run_streaming",
                        lambda cmd, repo, env, timeout: seen.append(env[run_marker.LAUNCH_ENV]) or (0, ""))
    monkeypatch.setenv("VERDICT_HOME", str(tmp_path))
    (tmp_path / "r").mkdir()
    for _ in range(2):
        runner.main(["r", "--repo", str(tmp_path / "r"), "--claude-cmd", sys.executable, "--no-provision",
                     "--no-premeasure"])
    assert len(seen) == 4 and seen[0] == seen[1] != seen[2] == seen[3], "two attempts each"


# ── the free checker ─────────────────────────────────────────────────────────

def test_the_free_checker_knows_its_own_retry_from_inside_a_session(repo, qa_root, monkeypatch):
    """Its marker carries no session, so from a desktop session its own dead attempt read as a
    night that was lost."""
    monkeypatch.setenv(SESSION, "desktop")
    run_marker.stake(qa_root, repo, sha(repo), engine="verdict-local")
    seen = measure(repo, qa_root, [], {}, None, [])
    assert "previous_attempt_this_run" in seen and "previous_run_incomplete" not in seen


def test_the_free_checker_signs_only_what_it_measured(repo, qa_root, capsys):
    """Two at once in one root: the engine, the commit and the marker are all the same."""
    first = measure(repo, qa_root, [], {}, None, [])
    second = measure(repo, qa_root, [], {}, None, [])
    (qa_root / "facts.json").write_text(json.dumps(second), encoding="utf-8")
    on_disk = json.loads((qa_root / "facts.json").read_text(encoding="utf-8"))
    ask = {"engine": "verdict-local"}
    assert "not the measurement" in run_marker.another_run(qa_root, on_disk, run_id=first["run_id"], **ask)
    assert run_marker.another_run(qa_root, on_disk, run_id=second["run_id"], **ask) is None


def test_a_record_from_before_measurements_were_signed_is_read_as_before(repo, qa_root):
    assert run_marker.another_run(qa_root, {"run_id": "x", "last_run": {}}) is None
