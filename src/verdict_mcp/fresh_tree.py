"""A throwaway checkout of one commit: where a finding's `repro` and its `verification_test` run,
on a tree the tester never touched.

`git worktree add` makes it, and writes into the repository's own git directory to do so. Inside
the sandbox a paid run gives its tester that directory is read-only, on purpose
(`runner_provision.tester_sandbox`), so the checkout was refused there: in both paid gates on
Opus 5.6 (2026-12-21 and 22) no proof was replayed and no earlier commit was looked at, and the
log said "measured at HEAD" beside three zeros. Where git may not add a worktree, the tree is a
clone that borrows the repository's objects: it reads the repository and writes only itself.

Large files kept in Git LFS come from this machine's own store, and nothing is downloaded.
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


def _run(*args) -> subprocess.CompletedProcess:
    """One git call. Git LFS must not download on its own: that is a network call nobody asked for."""
    return subprocess.run(["git", *map(str, args)], capture_output=True, text=True, encoding="utf-8",
                          errors="replace", env={**git_env(), "GIT_LFS_SKIP_SMUDGE": "1"})


def _git(*args) -> tuple[bool, str]:
    """(did it work, git's own last word when it did not)."""
    proc = _run(*args)
    said = [line.strip() for line in proc.stderr.splitlines() if line.strip()]
    return proc.returncode == 0, (said[-1].removeprefix("fatal: ")[:200] if said
                                  else f"git exited {proc.returncode}")


def check_out(repo: Path, sha: str, dest: Path) -> str:
    """Put commit `sha` of `repo` at `dest`, a path that does not exist or is an empty directory
    → "", or why there is no tree there."""
    ok, refused = _git("-C", repo, "worktree", "add", "--detach", "-q", dest, sha)
    if not ok:
        shutil.rmtree(dest, ignore_errors=True)
        # A repository is what git clones, and the project may be a folder of one.
        top = _run("-C", repo, "rev-parse", "--show-toplevel").stdout.rstrip("\n") or repo
        # `reset --hard`, not `checkout`: with a file's content missing (a partial clone, offline)
        # checkout leaves the file out and exits 0, and half a tree is worse than none.
        for step in (["clone", "-q", "--shared", "--no-checkout", top, dest],
                     ["-C", dest, "update-ref", "--no-deref", "HEAD", sha],
                     ["-C", dest, "reset", "-q", "--hard"]):
            ok, why = _git(*step)
            if not ok:
                shutil.rmtree(dest, ignore_errors=True)
                return f"git would not add a worktree ({refused}) or clone the repository ({why})"
    if lost := _fill_large_files(repo, dest):
        drop(repo, dest)
    return lost


def _fill_large_files(repo: Path, dest: Path) -> str:
    """Put a tree's Git LFS files in place of their pointers → "", or what this machine lacks. Left as
    pointers, a true proof that reads one was refused (VERDICT-F-99). A file whose content is only in
    the project's own folder makes the tree another one: a test that reads it fails there and passes
    here, and that shows no fix."""
    if not _git("-C", dest, "grep", "-q", "filter=lfs", "--", "*.gitattributes")[0]:
        return ""
    if (Path(dest) / ".git").is_dir():                 # a clone has none of the repository's settings
        _git("-C", dest, "lfs", "install", "--local", "--skip-repo")
    _git("-C", dest, "lfs", "checkout")
    lost = sorted(_large_files(dest, "-") & _large_files(repo, "*"))
    return (f"{len(lost)} of its Git LFS files {'is' if len(lost) == 1 else 'are'} not on this machine "
            f"({', '.join(lost[:3])})") if lost else ""


def _large_files(tree: Path, mark: str) -> set[str]:
    """The Git LFS files a checkout holds in full (`*`) or as pointers (`-`)."""
    rows = [line.split(" ", 2) for line in _run("-C", tree, "lfs", "ls-files").stdout.splitlines()]
    return {row[2] for row in rows if len(row) == 3 and row[1] == mark}


def drop(repo: Path, dest: Path) -> str:
    """Remove a tree `check_out` made → "", or what git said when it kept its own entry of it."""
    borrowed = (Path(dest) / ".git").is_dir()          # a clone; a worktree has a file there
    ok, why = (True, "") if borrowed else _git("-C", repo, "worktree", "remove", "--force", dest)
    shutil.rmtree(dest, ignore_errors=True)
    return "" if ok else why
