"""A throwaway checkout of one commit: where a finding's `repro` and its `verification_test` run,
on a tree the tester never touched.

`git worktree add` makes it, and writes into the repository's own git directory to do so. Inside
the sandbox a paid run gives its tester that directory is read-only, on purpose
(`runner_provision.tester_sandbox`), so the checkout was refused there: in both paid gates on
Opus 5.6 (2026-12-21 and 22) no proof was replayed and no earlier commit was looked at, and the
log said "measured at HEAD" beside three zeros. Where git may not add a worktree, the tree is a
clone that borrows the repository's objects: it reads the repository and writes only itself.
"""
from __future__ import annotations

import shutil
import subprocess
import sys
from pathlib import Path

try:
    from .gitenv import git_env
except ImportError:  # executed as a bare script
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from gitenv import git_env


def _git(*args) -> tuple[bool, str]:
    """(did it work, git's own last word when it did not). Large files stay the pointers they are
    in the repository: fetching one is a network call nobody asked for."""
    proc = subprocess.run(["git", *map(str, args)], capture_output=True, text=True,
                          env={**git_env(), "GIT_LFS_SKIP_SMUDGE": "1"})
    said = [line.strip() for line in (proc.stderr or "").splitlines() if line.strip()]
    return proc.returncode == 0, (said[-1].removeprefix("fatal: ")[:200] if said
                                  else f"git exited {proc.returncode}")


def check_out(repo: Path, sha: str, dest: Path) -> str:
    """Put commit `sha` of `repo` at `dest`, a path that does not exist or is an empty directory
    → "", or why there is no tree there."""
    ok, refused = _git("-C", repo, "worktree", "add", "--detach", "-q", dest, sha)
    if ok:
        return ""
    shutil.rmtree(dest, ignore_errors=True)
    # `reset --hard`, not `checkout`: with a file's content missing (a partial clone, offline)
    # checkout leaves the file out and exits 0, and half a tree is worse than none.
    for step in (["clone", "-q", "--shared", "--no-checkout", repo, dest],
                 ["-C", dest, "update-ref", "--no-deref", "HEAD", sha],
                 ["-C", dest, "reset", "-q", "--hard"]):
        ok, why = _git(*step)
        if not ok:
            break
    if ok:
        return ""
    shutil.rmtree(dest, ignore_errors=True)
    return f"git would not add a worktree ({refused}) or clone the repository ({why})"


def drop(repo: Path, dest: Path) -> str:
    """Remove a tree `check_out` made → "", or what git said when it kept its own entry of it."""
    borrowed = (Path(dest) / ".git").is_dir()          # a clone; a worktree has a file there
    ok, why = (True, "") if borrowed else _git("-C", repo, "worktree", "remove", "--force", dest)
    shutil.rmtree(dest, ignore_errors=True)
    return "" if ok else why
