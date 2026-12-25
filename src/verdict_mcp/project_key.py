"""Reference implementation of docs/project-key.md — the project-key spec.

The agent's §0 carries the same rule as a shell recipe; this module is the
programmatic form used by `verdict-gate` to resolve a checkout to its solo
key. If the two ever disagree, docs/project-key.md wins. Stdlib only.
"""

# Lazy annotations, so this module IMPORTS on the interpreter it is actually
# invoked with. `hooks.json` and the agent contract both spell it `python3`, and on
# a stock Mac that is /usr/bin/python3 = 3.9, where `str | None` is evaluated at
# function-definition time and raises TypeError. The Bash guard died that way while
# the write guard beside it kept denying, so a strict session looked armed with half
# its controls missing (VERDICT-F-55). `requires-python` binds pip; a plugin is not
# installed by pip.
from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path

try:
    from .gitenv import git_env
except ImportError:  # imported as a plain module, as the Stop and SessionStart hooks do
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from gitenv import git_env

_UNSAFE = re.compile(r"[^a-z0-9._-]")


def sanitize(name: str) -> str:
    name = name.lower()
    if name.endswith(".git"):
        name = name[: -len(".git")]
    return _UNSAFE.sub("-", name) or "-"


def derive_key(cwd: str | Path = ".") -> tuple[str, str]:
    """Return (key, source): the project key for a checkout.

    source is "git" (main-worktree basename — the normal case, immune to git
    worktrees) or "directory" (fallback outside any repository).
    """
    path = Path(cwd).resolve()
    main = main_worktree(path)
    if main:
        return sanitize(Path(main).name), "git"
    return sanitize(path.name), "directory"


def main_worktree(path) -> str | None:
    """The folder of a repository's main worktree, which git lists first from any linked one, or
    None outside a repository."""
    listed = git_says(path, "worktree", "list", "--porcelain") or ""
    if not listed.startswith("worktree "):
        return None
    return listed.splitlines()[0][len("worktree "):].strip() or None


def git_says(path, *args) -> str | None:
    """What git prints about `path`, or None: no git, no repository, no answer in ten seconds. A partial clone
    asked for a commit it lacks would go and fetch it."""
    try:
        proc = subprocess.run(["git", "-C", str(path), *args], capture_output=True, text=True, timeout=10,
                              env={**git_env(), "GIT_NO_LAZY_FETCH": "1"})
    except (OSError, subprocess.TimeoutExpired):
        return None
    return proc.stdout if proc.returncode == 0 else None
