"""The throwaway checkout a finding's proof runs on, where git may write and where it may not.

In both paid gates on Opus 5.6 (2026-12-21 and 22) no proof was replayed: the sandbox the runner
gives its tester keeps the repository's git directory read-only, and `git worktree add` writes
there.
"""

import json
import shutil
import subprocess
import sys

import pytest

from conftest import git
from test_sandbox import MAC_BOX
from verdict_mcp import sandbox
from verdict_mcp.fresh_tree import check_out, drop

PY = sys.executable


def out(repo, *args):
    return subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True,
                          check=True).stdout.strip()


@pytest.fixture()
def history(repo):
    """Two commits; the first is what every test below checks out."""
    first = out(repo, "rev-parse", "HEAD")
    (repo / "a.py").write_text("x = 2\n", encoding="utf-8")
    git(["commit", "-qam", "second"], repo)
    return repo, first


def worktrees(repo):
    return out(repo, "worktree", "list", "--porcelain").count("worktree ")


def test_a_worktree_where_git_may_write(history, tmp_path):
    repo, first = history
    tree = tmp_path / "tree"
    assert check_out(repo, first, tree) == ""
    assert (tree / "a.py").read_text(encoding="utf-8") == "x = 1\n" and (tree / ".git").is_file()
    assert worktrees(repo) == 2
    assert drop(repo, tree) == "" and not tree.exists() and worktrees(repo) == 1


@pytest.mark.parametrize("asked_from", ["the main checkout", "a linked worktree"])
def test_a_borrowed_clone_where_it_may_not(asked_from, history, tmp_path):
    repo, first = history
    source = repo
    if asked_from == "a linked worktree":
        source = tmp_path / "linked"
        git(["worktree", "add", "-q", "--detach", str(source)], repo)
        # the next worktree would be recorded beside this one; a file is in its place
        (repo / ".git" / "worktrees" / "tree").write_text("", encoding="utf-8")
        (repo / ".git" / "worktrees").chmod(0o555)
    else:
        (repo / ".git" / "worktrees").write_text("", encoding="utf-8")
    tree = tmp_path / "tree"
    try:
        assert check_out(source, first, tree) == ""
    finally:
        if asked_from == "a linked worktree":
            (repo / ".git" / "worktrees").chmod(0o755)
            (repo / ".git" / "worktrees" / "tree").unlink(missing_ok=True)
    assert (tree / "a.py").read_text(encoding="utf-8") == "x = 1\n"
    assert out(tree, "rev-parse", "HEAD") == first, "git works in it: a version read from git still is"
    if asked_from == "the main checkout" or not sys.platform.startswith("win"):
        assert (tree / ".git").is_dir(), "a clone, and nothing was written into the repository"
    assert drop(source, tree) == "" and not tree.exists()


def test_a_project_in_a_folder_of_its_repository_is_cloned_from_the_top(repo, tmp_path):
    """Git clones a repository, not a folder of one: "does not exist", and no tree (VERDICT-F-101)."""
    (repo / "back end").mkdir()
    (repo / "back end" / "b.py").write_text("y = 1\n", encoding="utf-8")
    git(["add", "-A"], repo)
    git(["commit", "-qm", "a folder"], repo)
    (repo / ".git" / "worktrees").write_text("", encoding="utf-8")
    assert check_out(repo / "back end", out(repo, "rev-parse", "HEAD"), tmp_path / "tree") == ""
    assert (tmp_path / "tree" / "back end" / "b.py").is_file() and (tmp_path / "tree" / "a.py").is_file()


@pytest.fixture()
def large(repo, tmp_path, monkeypatch):
    """Two commits of a file kept in Git LFS, whose content is in this machine's own store. Only the
    repository's own settings know Git LFS, whatever this machine's do."""
    if shutil.which("git-lfs") is None:
        pytest.skip("no git-lfs here")
    (tmp_path / "gitconfig").write_text("", encoding="utf-8")
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", str(tmp_path / "gitconfig"))
    monkeypatch.setenv("GIT_CONFIG_NOSYSTEM", "1")
    git(["lfs", "install", "--local", "--skip-repo"], repo)
    (repo / "data").mkdir()
    (repo / "data" / ".gitattributes").write_text("*.csv filter=lfs diff=lfs merge=lfs -text\n", encoding="utf-8")
    shas = []
    for rate in ("1", "2"):
        (repo / "data" / "rates.csv").write_bytes(f"rate\n{rate}\n".encode())
        git(["add", "-A"], repo)
        git(["commit", "-qm", f"rate {rate}"], repo)
        shas.append(out(repo, "rev-parse", "HEAD"))
    assert out(repo, "show", "HEAD:data/rates.csv").startswith("version https://git-lfs")
    return repo, shas


@pytest.mark.parametrize("where", ["a worktree", "a clone"])
def test_a_large_file_is_there_in_full(where, large, tmp_path):
    """A true proof that read one was refused over the pointer in its place (VERDICT-F-99)."""
    repo, (first, _) = large
    if where == "a clone":
        (repo / ".git" / "worktrees").write_text("", encoding="utf-8")
    tree = tmp_path / "tree"
    assert check_out(repo, first, tree) == "" and (tree / ".git").is_dir() is (where == "a clone")
    assert (tree / "data" / "rates.csv").read_bytes() == b"rate\n1\n"
    assert out(tree, "status", "--porcelain") == "", "and the tree is that commit, not a changed one"


def empty_store(repo):
    """What `git lfs prune` leaves of old versions, and a clone made without large files of any."""
    for held in (repo / ".git" / "lfs" / "objects").rglob("*"):
        if held.is_file():
            held.chmod(0o644)
            held.unlink()


def test_a_commit_whose_large_files_are_elsewhere_has_no_tree(large, tmp_path):
    """Nothing is downloaded. With a pointer where the project's own folder has the file, a test that
    reads it fails there and passes here, and reads as a fix."""
    repo, (first, _) = large
    empty_store(repo)
    tree = tmp_path / "tree"
    assert check_out(repo, first, tree) == "1 of its Git LFS files is not on this machine (data/rates.csv)"
    assert not tree.exists() and worktrees(repo) == 1


def test_where_no_large_file_was_ever_fetched_the_pointers_are_the_tree(large, tmp_path):
    """A CI checkout has the pointers too, unless it asks for more: both sides are the same."""
    repo, (first, second) = large
    empty_store(repo)
    pointer = out(repo, "show", f"{second}:data/rates.csv") + "\n"
    (repo / "data" / "rates.csv").write_bytes(pointer.encode())
    tree = tmp_path / "tree"
    assert check_out(repo, first, tree) == ""
    assert (tree / "data" / "rates.csv").read_text(encoding="utf-8").startswith("version https://git-lfs")


def test_a_commit_nobody_can_check_out_leaves_nothing_behind(history, tmp_path):
    repo, _ = history
    tree = tmp_path / "tree"
    said = check_out(repo, "f" * 40, tree)
    assert said.startswith("git would not add a worktree (") and "or clone the repository (" in said
    assert not tree.exists() and worktrees(repo) == 1


@MAC_BOX
def test_the_proofs_run_inside_the_sandbox_a_paid_run_gives_its_tester(history, tmp_path):
    """The whole path, in a real sandbox that keeps the git directory read-only as
    `tester_sandbox` does: facts measures the finding at both commits, and says it did."""
    repo, first = history
    qa = tmp_path / "qa"
    (qa / "reports").mkdir(parents=True)
    finding = {"id": "W-F-1", "hash": "abc", "title": "x is one", "severity": "Major", "priority": "P1",
               "status": "open", "first_seen": "2026-12-20", "evidence": ["a.py:1 `x = 1`"],
               "repro": {"command": f"{PY} -c \"import a; assert a.x == 2, a.x\"",
                         "expect": {"exit": 1, "stderr_contains": "AssertionError: 1"}}}
    (qa / "state.json").write_text(json.dumps({
        "project": "widget", "run_number": 1, "verdict": "pass with risks", "findings": [finding],
        "last_run": {"git_sha": first, "timestamp_utc": "2026-12-20T00:00:00Z"}}), encoding="utf-8")
    code = ("import json, sys; from pathlib import Path; from verdict_mcp.harness import facts_main; "
            "from verdict_mcp import sandbox; code = facts_main(['--repo', sys.argv[1], '--qa-root', "
            "sys.argv[2]]); print('NESTED', sandbox.nested(), file=sys.stderr); sys.exit(code)")
    deny = f'(version 1)(allow default)(deny file-write* (subpath "{(repo / ".git").resolve()}"))'
    proc = subprocess.run([sandbox.SANDBOX_EXEC, "-p", deny, PY, "-c", code, str(repo), str(qa)],
                          capture_output=True, text=True, timeout=120)
    assert proc.returncode == 0 and "NESTED True" in proc.stderr, proc.stderr[-600:]
    facts = json.loads((qa / "facts.json").read_text(encoding="utf-8"))
    rec = facts["replay"]["W-F-1"]
    assert (rec["at_previous"], rec["at_head"]) == ("reproduced", "not reproduced"), facts["replay_notes"]
    assert rec["shows_fix"] is True
    assert worktrees(repo) == 1


def test_a_replay_that_had_no_tree_says_nothing_was_measured(history, tmp_path):
    """The log said "measured at HEAD — 0 reproduced, 0 not reproduced, 0 could not run"."""
    from verdict_mcp import replay_measure
    repo, first = history
    for commit in (first, "HEAD"):                  # both commits are here, and neither one's file is
        lost = out(repo, "rev-parse", f"{commit}:a.py")
        path = repo / ".git" / "objects" / lost[:2] / lost[2:]
        path.chmod(0o644)
        path.unlink()
    f = {"id": "W-F-1", "status": "open", "severity": "Major", "repro": {"command": "x"}}
    records, notes = replay_measure.measure_findings(repo, [f], first, tmp_path, "t")
    assert records["W-F-1"]["at_head"] == records["W-F-1"]["at_previous"] == "unavailable"
    assert notes[-1].startswith("replay: 0 open finding(s) measured at HEAD") and notes[-1].endswith(
        "; 1 NOT measured")
    assert sum("git would not add a worktree" in n for n in notes) == 2, notes
