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
from test_local_delta import ScriptedModel
from test_replay_earned import commit
from verdict_mcp import run_marker, runner, runner_sweep, small
from verdict_mcp.local_env import measure
from verdict_mcp.runner_local import clear_marker

GREEN = f"\"{sys.executable}\" -c \"print('3 passed in 0.10s')\""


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


@pytest.mark.parametrize("others", [2, 3])
def test_however_many_testers_one_session_started(others, pair, qa_root, monkeypatch, capsys):
    """The marker remembered one worktree. A second tester that measured twice, or a third one, and
    the first signed for them again."""
    a, b = pair
    monkeypatch.setenv(SESSION, "A")
    monkeypatch.chdir(a)
    facts(a, qa_root)
    for n in range(others):
        monkeypatch.chdir(b)
        (b / "b2.py").write_text(f"y = {n}\n", encoding="utf-8")
        facts(b, qa_root)
    monkeypatch.chdir(a)
    assert "another tester of this session" in refused(qa_root, capsys)
    monkeypatch.chdir(b)
    assert finalize(qa_root) == 0, capsys.readouterr().err


def test_a_finalize_from_a_folder_that_is_gone(repo, qa_root, tmp_path, monkeypatch, capsys):
    gone = tmp_path / "gone"
    gone.mkdir()
    facts(repo, qa_root)
    if sys.platform == "win32":
        pytest.skip("Windows keeps a folder somebody stands in")
    monkeypatch.chdir(gone)
    gone.rmdir()
    assert finalize(qa_root) == 0, capsys.readouterr().err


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


@pytest.mark.parametrize("session", ["a tester's", None])
def test_a_tester_may_take_over_what_a_dead_local_run_measured(session, repo, qa_root, monkeypatch, capsys):
    """The marker kept the engine's name, so the tester's own finalize was refused, `--reuse-if-fresh`
    ran in a circle, and measuring again moved its Critical away: a `fail` with no finding."""
    seen = measure(repo, qa_root, [], {}, None, [])
    seen["last_run"].update(model="local:chat", local={"calls": 0})
    (qa_root / "facts.json").write_text(json.dumps(seen), encoding="utf-8")
    if session:
        monkeypatch.setenv(SESSION, session)
        monkeypatch.setenv("VERDICT_MODEL", "opus")
    facts(repo, qa_root, "--reuse-if-fresh")
    file_finding(qa_root)
    assert finalize(qa_root) == 0, capsys.readouterr().err
    state = record(qa_root)
    assert [f["id"] for f in state["findings"]] == ["W-F-1"]
    assert not {"engine", "local"} & set(state["last_run"]) and state["last_run"].get("model") == (
        "opus" if session else None), "and the tester judged it"


def test_a_night_that_was_overtaken_writes_nothing_over_the_testers_files(repo, qa_root, tmp_path, capsys):
    """It wrote its judgment.json over the tester's before anyone asked whose root it was: the tester,
    who had written `fail`, signed the night's `pass with risks`."""
    base = sha(repo)
    commit(repo, {"other.py": "def other(x):\n    return x + 1\n"})
    class Overtaken(ScriptedModel):
        def ask(self, prompt, max_tokens=1200):
            if not self.prompts and self.name == "overtaken":     # while it reads its first function
                facts(repo, qa_root)
                file_finding(qa_root, "WIDGET-F-9", title="refunds are paid twice", evidence=["other.py:2 x"])
                (qa_root / "judgment.json").write_text("the tester's", encoding="utf-8")
            return super().ask(prompt, max_tokens)

    def night(name, root):
        root.mkdir(exist_ok=True)
        (root / "profile.md").write_text(f"---\ngates:\n  suite: {GREEN}\n---\n\n# QA Profile\n", encoding="utf-8")
        model = Overtaken([{"verdict": "mismatch", "line": 2, "mechanism": "it adds one nobody asked for"},
                           {"is_real": True, "severity": "Major", "title": "other() is one too high", "impact": "x"}],
                          name=name)
        code = small.run(repo, root, model, 4, None, 0, prove=False, sha_range=f"{base}..HEAD")
        assert not model.replies
        return code, [p.name for p in (root / "findings").iterdir()]

    assert night("alone", tmp_path / "another") == (0, ["WIDGET-F-1.json"]), "left alone, it files what it found"
    capsys.readouterr()
    assert night("overtaken", qa_root) == (1, ["WIDGET-F-9.json"]), "nor does it file into the tester's folder"
    assert "refusing to write" in capsys.readouterr().err
    assert (qa_root / "judgment.json").read_text(encoding="utf-8") == "the tester's"
    assert finalize(qa_root, verdict="fail") == 0, capsys.readouterr().err
    assert record(qa_root)["verdict"] == "fail" and [f["id"] for f in record(qa_root)["findings"]] == ["WIDGET-F-9"]


def test_a_sweep_that_was_refused_is_the_same_verdict_run(repo, qa_root, monkeypatch):
    """The paid run that followed told its tester that an earlier run's "work is lost"."""
    ran = runner_sweep._harness("facts", "--repo", str(repo), "--qa-root", str(qa_root), launch="one-run")
    assert ran.returncode == 0, ran.stderr
    monkeypatch.setenv(LAUNCH, "one-run")
    seen = facts(repo, qa_root)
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
