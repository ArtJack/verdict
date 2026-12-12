"""A related read that fails is said, never taken for a range with nothing related.

The siblings and callers of a changed function are looked for in the Python files git tracks.
When `git ls-files` failed, or a tracked file could not be read, the plan came back without them
and the run said nothing: a failure that looked like a range with no related code. Each is now
said in the run's output, in `facts.related_unavailable` and in what the run did not test.

Everything here is synthetic.
"""

import json
import os
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "src"))
from verdict_mcp.local_related import related_plan  # noqa: E402

from test_local_delta import git  # noqa: E402
from test_local_gate import gate_run, throwaway_root  # noqa: E402
from test_local_related import BILLING, CALLER, GUARDED, STORE, Reader, repo_with  # noqa: E402

HANDLES = {"verdict": "handles", "line": 6, "mechanism": "n/a"}


def run_of(tmp_path, repo, sha_range, capsys):
    qa = throwaway_root(tmp_path)
    model = Reader({CALLER: HANDLES})
    assert gate_run(repo, qa, sha_range, model=model) == 0
    facts = json.loads((qa / "facts.json").read_text(encoding="utf-8"))
    state = json.loads((qa / "state.json").read_text(encoding="utf-8"))
    return model, facts, state, capsys.readouterr().err


def said(lines, *words):
    return [str(line) for line in lines or [] if all(w in str(line) for w in words)]


def test_a_failed_git_ls_files_is_said_in_the_output_the_facts_and_the_not_tested(
        tmp_path, capsys):
    repo, sha_range = repo_with(tmp_path, {"store.py": STORE, "billing.py": BILLING},
                                {"store.py": GUARDED})
    (repo / ".git" / "index").write_bytes(b"DIRC-not-an-index")    # `git ls-files` reads it
    model, facts, state, err = run_of(tmp_path, repo, sha_range, capsys)
    assert not model.asked(CALLER), "nothing was there to ask about"
    [reason] = facts["related_unavailable"]
    assert "`git ls-files` failed (exit 128" in reason and "no sibling or caller" in reason, reason
    assert f"verdict-local: related reads unavailable: {reason}" in err
    assert said(state.get("not_tested"), "related reads unavailable", "`git ls-files` failed"), \
        state.get("not_tested")


def test_a_tracked_file_that_cannot_be_read_is_said_and_the_rest_is_still_asked(
        tmp_path, capsys):
    repo, sha_range = repo_with(tmp_path, {"store.py": STORE, "billing.py": BILLING},
                                {"store.py": GUARDED})
    os.symlink("gone.py", repo / "legacy.py")                        # tracked, reads nothing
    git(repo, "add", "-A")
    git(repo, "commit", "-qm", "a link to a file that is not there")
    sha_range = sha_range.split("..")[0] + "..HEAD"
    model, facts, state, err = run_of(tmp_path, repo, sha_range, capsys)
    assert model.asked(CALLER), "the files that could be read are still asked about"
    [reason] = facts["related_unavailable"]
    assert reason.startswith("1 tracked Python file(s) could not be read") and \
        "legacy.py (No such file or directory)" in reason, reason
    assert f"verdict-local: related reads unavailable: {reason}" in err
    assert said(state.get("not_tested"), "related reads unavailable", "legacy.py"), \
        state.get("not_tested")


def test_many_unreadable_files_are_counted_and_three_are_named(tmp_path):
    repo, sha_range = repo_with(tmp_path, {"store.py": STORE, "billing.py": BILLING},
                                {"store.py": GUARDED})
    for i in range(5):
        os.symlink("gone.py", repo / f"link{i}.py")
    git(repo, "add", "-A")
    git(repo, "commit", "-qm", "links")
    plan = related_plan(repo, sha_range.split("..")[0] + "..HEAD", ["store.py"])
    [reason] = plan.unavailable
    assert reason.startswith("5 tracked Python file(s)") and reason.endswith(" and 2 more"), reason
    assert [(r.kind, r.focus.qual) for r in plan] == [("caller", "charge")]


def test_a_plan_that_read_everything_says_nothing_was_unavailable(tmp_path, capsys):
    repo, sha_range = repo_with(tmp_path, {"store.py": STORE, "billing.py": BILLING},
                                {"store.py": GUARDED})
    model, facts, _, err = run_of(tmp_path, repo, sha_range, capsys)
    assert model.asked(CALLER) and facts["related_unavailable"] == []
    assert "related reads unavailable" not in err
    assert related_plan(repo, None, ["store.py"]).unavailable == [], "no range, nothing read"
