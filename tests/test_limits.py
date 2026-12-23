"""A limit that reopens in hours is worth waiting for; one that reopens in days is not.

The CLI reports both in the same shape ("You've hit your … limit · resets …"), and
the runner knew only the word "session": a weekly limit read as an ordinary
failure, so an unattended run spent its retry on a second identical refusal and
reported a lost run, leaving the real reason in a log nobody was reading. These
tests hold the distinction, and hold the runner to acting on it.
"""

import json
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "src"))
sys.path.insert(0, str(REPO / "tests"))
from test_runner import write_stub  # noqa: E402  (one portable stub, not two)
from verdict_mcp import runner  # noqa: E402

WEEKLY = "You've hit your weekly limit · resets Sep 10 at 7pm (America/Los_Angeles)"
SESSION = "You've hit your session limit · resets 11:30pm (America/Los_Angeles)"


def test_limit_kind_separates_the_two_windows_and_ignores_everything_else():
    assert runner.limit_kind(WEEKLY) == "weekly"
    assert runner.limit_kind(SESSION) == "session"
    assert runner.limit_kind("Error: connection reset by peer") is None
    assert runner.limit_kind("") is None


def test_a_weekly_limit_is_never_slept_through():
    assert runner.seconds_until_reset(WEEKLY) is None, \
        "days away — a runner that sleeps on this hangs the night"
    assert runner.seconds_until_reset(SESSION) is not None


def test_limit_line_returns_the_clis_own_sentence():
    assert runner.limit_line("noise\n" + WEEKLY + "\nmore noise") == WEEKLY
    assert "usage limit" in runner.limit_line("nothing here")


def _stub(tmp_path: Path, output: str, name="claude-stub") -> Path:
    """A `claude` stand-in that prints the limit message and fails, as the real CLI does.

    Built with the suite's portable helper: a bare `#!/bin/sh` script is not executable
    on Windows, where it fails with `WinError 193` — a trap this repository has already
    recorded once."""
    body = ("import sys\n"
            f"sys.stdout.write({output!r} + chr(10))\n"
            "sys.exit(1)\n")
    return write_stub(tmp_path, body, name=name)


def _profile(qa_root: Path, repo: Path) -> None:
    qa_root.mkdir(parents=True, exist_ok=True)
    (qa_root / "profile.md").write_text(
        f"---\ngates: {{}}\n---\n\n# QA Profile — t\n\nProject-Key: t\nRepo-Path: {repo}\n"
        "Security-Pass: disabled\nSchema-Version: 1\n", encoding="utf-8")


def test_the_runner_stops_on_a_weekly_limit_instead_of_spending_its_retry(
        tmp_path, monkeypatch, capsys):
    repo, home = tmp_path / "repo", tmp_path / "home"
    repo.mkdir()
    monkeypatch.setenv("VERDICT_HOME", str(home))
    _profile(home / "t", repo)
    stub = _stub(tmp_path, WEEKLY)

    calls = []
    real = runner._run_streaming

    def counting(cmd, cwd, env, timeout_s):
        calls.append(cmd)
        return real(cmd, cwd, env, timeout_s)

    monkeypatch.setattr(runner, "_run_streaming", counting)
    def sleep(s):                  # `subprocess` naps for a millisecond while it waits for a child
        assert s < 1, f"slept {s}s on a limit that reopens in days"

    monkeypatch.setattr(runner.time, "sleep", sleep)

    code = runner.main(["t", "--repo", str(repo), "--claude-cmd", str(stub), "--no-provision"])
    err = capsys.readouterr().err
    assert len(calls) == 1, "one refusal is enough; the second would be identical"
    assert "weekly limit" in err and "Sep 10 at 7pm" in err, err
    assert code != 0


def test_the_runner_still_waits_out_a_session_limit(tmp_path, monkeypatch):
    repo, home = tmp_path / "repo", tmp_path / "home"
    repo.mkdir()
    monkeypatch.setenv("VERDICT_HOME", str(home))
    _profile(home / "t", repo)
    stub = _stub(tmp_path, SESSION, name="claude-session")
    slept = []
    monkeypatch.setattr(runner.time, "sleep", lambda s: slept.append(s))
    runner.main(["t", "--repo", str(repo), "--claude-cmd", str(stub), "--no-provision",
                 "--reset-ceiling-s", "120"])
    assert slept and slept[0] <= 120, "a window that reopens in hours is worth waiting for"



def test_a_run_that_wrote_its_state_is_never_retried_over_a_session_limit_notice(tmp_path, monkeypatch):
    """2026-10-18: the tester finalized, the CLI then printed a session-limit notice, and the
    runner slept an hour and paid for a second session that wrote a second run."""
    repo, home = tmp_path / "repo", tmp_path / "home"
    repo.mkdir()
    monkeypatch.setenv("VERDICT_HOME", str(home))
    _profile(home / "t", repo)
    state = home / "t" / "state.json"
    body = ("import json, sys\n"
            f"open({str(state)!r}, 'w').write(json.dumps({{'run_number': 1}}))\n"
            f"sys.stdout.write({SESSION!r} + chr(10))\n")
    stub = write_stub(tmp_path, body, name="claude-finished")
    calls, slept = [], []
    real = runner._run_streaming
    monkeypatch.setattr(runner, "_run_streaming", lambda *a: calls.append(a) or real(*a))
    monkeypatch.setattr(runner.time, "sleep", lambda s: slept.append(s))
    runner.main(["t", "--repo", str(repo), "--claude-cmd", str(stub), "--no-provision",
                 "--reset-ceiling-s", "120"])
    assert len(calls) == 1 and slept == [], "the run is on disk; nothing is waited for or retried"

def test_the_external_key_batch_stops_when_the_week_is_spent():
    sys.path.insert(0, str(REPO / "eval"))
    import swebench  # noqa: PLC0415  (an eval script, imported for its rule)
    source = Path(swebench.__file__).read_text(encoding="utf-8")
    assert 'if (result.get("run") or {}).get("limit") == "weekly":' in source, \
        "every remaining instance would fail the same way and be written as a run that never ran"
    assert '"limit": limit_kind(output)' in source


def test_the_fixture_eval_refuses_rather_than_retries_on_a_weekly_limit():
    source = (REPO / "eval" / "run_eval.py").read_text(encoding="utf-8")
    assert 'if _limit_kind(combined) == "weekly":' in source
    assert json.dumps  # the import is used elsewhere in this module
