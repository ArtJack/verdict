"""The checkout's own Python as local_related.py reads it: the files git tracks, less tests and
the files the profile calls seeded, as they are now, and one file as it was at the range's base.

A read that fails is said, never taken for a checkout with less code in it: a failed `git
ls-files`, and each tracked file that cannot be read, add a sentence to `unavailable`. The run
prints it, keeps it in `facts.related_unavailable` and lists it in what it did not test.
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

NAMED = 3                       # unreadable files named in the sentence; the rest are counted


def tracked_python(repo: Path, unavailable: list) -> list:
    proc = subprocess.run(["git", "-C", str(repo), "ls-files", "-z", "--", "*.py"],
                          capture_output=True, env=git_env())
    if proc.returncode != 0:
        said = next((ln.strip() for ln in proc.stderr.decode("utf-8", "replace").splitlines()
                     if ln.strip()), "")
        unavailable.append(f"`git ls-files` failed (exit {proc.returncode}"
                           f"{': ' + said[:160] if said else ''}), so no sibling or caller of "
                           "the changed code was looked for")
        return []
    return sorted(n for n in proc.stdout.decode("utf-8", "replace").split("\0") if n)


def sources_of(repo: Path, seeded, unavailable: list) -> dict:
    """{path: text} of the checkout's own Python, less tests and seeded files; what could not be
    read is said in `unavailable`."""
    out, unread = {}, []
    for rel in tracked_python(repo, unavailable):
        if is_test_file(rel) or is_seeded(rel, seeded):
            continue
        try:
            out[rel] = (repo / rel).read_text(encoding="utf-8", errors="replace")
        except OSError as exc:
            unread.append(f"{rel} ({exc.strerror or type(exc).__name__})")
    if unread:
        more = f" and {len(unread) - NAMED} more" if len(unread) > NAMED else ""
        unavailable.append(f"{len(unread)} tracked Python file(s) could not be read, so no "
                           f"sibling or caller in them was looked for: "
                           f"{', '.join(unread[:NAMED])}{more}")
    return out


def base_text(repo: Path, ref: str, rel: str) -> str | None:
    proc = subprocess.run(["git", "-C", str(repo), "show", f"{ref}:{rel}"], capture_output=True,
                          text=True, errors="replace", env=git_env())
    return proc.stdout if proc.returncode == 0 else None
