"""An unchanged night's re-check where it cannot be made, or cannot compare (`runner_recheck.py`).

The night repeats a standing verdict as measured only when `recheck` answers [], every gate
run again and ended as recorded. When the gates could not be run again (the record cannot be
read, verdict-facts exits non-zero or prints nothing this runner can read), the answer is
None and the reason, which the night prints as "the gates were NOT run again". A gate the
record has and the profile no longer names is said, and is not a change.

The end-to-end nights are in test_sweep.py. The harness is the real one here unless a test
needs an ending it cannot be made to have; then the child process is faked, and the
argument list it was started with is kept.
"""
import json
import subprocess
import sys

from verdict_mcp.runner_recheck import recheck

PY = f'"{sys.executable}"'
GREEN = {"result": "pass", "exit_code": 0, "summary": "1 passed", "counts": {"passed": 1}}


def _record(tmp_path, gates):
    """A record whose last run measured `gates`, and a profile that names `suite` alone."""
    repo, qa = tmp_path / "repo", tmp_path / "home" / "proj"
    repo.mkdir()
    qa.mkdir(parents=True)
    (qa / "state.json").write_text(json.dumps({"run_number": 1, "gates": gates}), encoding="utf-8")
    (qa / "profile.md").write_text(f"---\ngates:\n  suite: {PY} -c pass\n---\n", encoding="utf-8")
    return repo, qa


def _child_ends(monkeypatch, returncode, stdout="", stderr=""):
    """verdict-facts as a child process that ends as given → the argument lists it was run with."""
    started = []

    def run(cmd, **_):
        started.append(cmd)
        return subprocess.CompletedProcess(cmd, returncode, stdout, stderr)

    monkeypatch.setattr(subprocess, "run", run)
    return started


def test_a_record_that_cannot_be_read_is_no_recheck(tmp_path):
    """No record, or one a merge left conflicted: nothing to compare against, so no re-check."""
    repo, qa = _record(tmp_path, {"suite": GREEN})
    (qa / "state.json").write_text("<<<<<<< HEAD\n", encoding="utf-8")
    assert recheck(repo, qa) == (None, "the record could not be read")
    (qa / "state.json").unlink()
    assert recheck(repo, qa) == (None, "the record could not be read")


def test_a_profile_the_harness_refuses_is_no_recheck_and_the_reason_is_its_own(tmp_path):
    """The owner's profile, broken: verdict-facts refuses it with exit 2, and the night's line
    carries what it said."""
    repo, qa = _record(tmp_path, {"suite": GREEN})
    (qa / "profile.md").write_text("---\n  suite: pytest\n---\n", encoding="utf-8")
    differences, detail = recheck(repo, qa)
    assert differences is None, detail
    assert detail.startswith("verdict-facts --gates-only exited 2: verdict-facts: profile "
                             "line 2: 'suite: pytest' is indented under nothing"), detail


def test_a_crashed_harness_says_its_last_line_and_a_killed_one_its_exit(tmp_path, monkeypatch):
    """A traceback ends with the exception, so the last line is the one that says why; a
    child killed by a signal printed nothing and has only its exit code."""
    repo, qa = _record(tmp_path, {"suite": GREEN})
    raised = "OSError: " + "x" * 300
    started = _child_ends(monkeypatch, 1, stderr="Traceback (most recent call last):\n"
                                                 '  File "harness.py", line 9, in main\n'
                                                 f"{raised}\n")
    assert recheck(repo, qa) == (None, f"verdict-facts --gates-only exited 1: {raised[:200]}")
    assert started[0][4:] == ["facts", "--gates-only", "--repo", str(repo), "--qa-root", str(qa)]
    _child_ends(monkeypatch, -9)
    assert recheck(repo, qa) == (None, "verdict-facts --gates-only exited -9")


def test_a_harness_that_prints_no_readable_result_is_no_recheck(tmp_path, monkeypatch):
    """Exit 0 and output this runner cannot read measured nothing it can compare. It is never
    "the profile names no gate", which would send the owner to fix the wrong file."""
    repo, qa = _record(tmp_path, {"suite": GREEN})
    for printed in ("", "warning: a library spoke first\n{}", "[]", "null"):
        _child_ends(monkeypatch, 0, stdout=printed)
        assert recheck(repo, qa) == (None, "verdict-facts --gates-only printed no result this "
                                           "runner could read"), printed


def test_a_gate_the_profile_no_longer_names_is_said_and_is_no_change(tmp_path):
    """Run 1 measured `lint` and `web`, and the owner has since dropped both from the profile:
    the suite runs again and ends as recorded, and the line names the two not run again."""
    red = {"result": "fail", "exit_code": 1, "counts": {"failed": 1}}
    repo, qa = _record(tmp_path, {"suite": GREEN, "web": red, "lint": GREEN})
    assert recheck(repo, qa) == ([], "suite pass · not run again: lint, web (the record has it "
                                     "and the profile does not name it)")
