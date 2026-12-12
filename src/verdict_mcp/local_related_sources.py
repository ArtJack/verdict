"""The checkout's own Python as local_related.py reads it: the files git tracks, less tests and
the files the profile calls seeded, as they are now, and one file as it was at the range's base.
"""
from __future__ import annotations

import subprocess
from pathlib import Path

try:
    from .gitenv import git_env
    from .harness import is_test_file
    from .local_seeded import is_seeded
except ImportError:  # executed as a bare script
    from gitenv import git_env
    from harness import is_test_file
    from local_seeded import is_seeded


def tracked_python(repo: Path) -> list:
    proc = subprocess.run(["git", "-C", str(repo), "ls-files", "-z", "--", "*.py"],
                          capture_output=True, env=git_env())
    if proc.returncode != 0:
        return []
    return sorted(n for n in proc.stdout.decode("utf-8", "replace").split("\0") if n)


def sources_of(repo: Path, seeded=()) -> dict:
    """{path: text} of the checkout's own Python, less tests and seeded files."""
    out = {}
    for rel in tracked_python(repo):
        if is_test_file(rel) or is_seeded(rel, seeded):
            continue
        try:
            out[rel] = (repo / rel).read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
    return out


def base_text(repo: Path, ref: str, rel: str) -> str | None:
    proc = subprocess.run(["git", "-C", str(repo), "show", f"{ref}:{rel}"], capture_output=True,
                          text=True, errors="replace", env=git_env())
    return proc.stdout if proc.returncode == 0 else None
