"""Paths the profile says hold defects on purpose, and the files this engine therefore never reads.

A project that tests a tester keeps fixtures with planted defects. Verdict's own profile says so
in its prose: `eval/` holds "fixtures containing intentionally seeded defects", and "the
seeded-defect fixtures under `eval/fixtures/` must never be collected by the project suite". The
engine read only the profile's front matter. On 2026-12-11 a local gate over 89 of Verdict's own
commits filed 11 findings, and 8 of them cited files under `eval/fixtures/`: two skip markers the
answer key plants, and six "defects" in a fixture whose defects are the point (P-64).

So the profile's prose is read for the statements that call something seeded, and the paths they
name are dropped from what the run reads: the changed files of a range, the reading map, the skip
scan and the suite's question. Which paths count, from such a statement:

  - one in backticks whose last part says fixture or seed (`eval/fixtures/`), or
  - one the statement places the seeded defects in ("seeded … under `x/`", "in", "at", "inside").

A folder the statement only lists beside them is not taken: `eval/` also holds the scorer, which
is code like any other. The run says what it left out, and where the profile said it.
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

# The statement is about planted defects.
_SEEDED = re.compile(r"\bseeded\b|\bplanted\b|\bintentional(?:ly)?\b[^.]{0,40}\bdefect", re.I)
# A path-like token in backticks: no whitespace inside, at least one slash.
_TICKED = re.compile(r"`([^`\s]*/[^`\s]*)`")
# "seeded … under `x`": the statement puts the seeded defects in that path.
_PLACED = re.compile(r"\b(?:seeded|planted)\b[^`.]{0,60}?\b(?:under|in|at|inside)\s+`([^`\s]+)`",
                     re.I)
_ITEM = re.compile(r"^\s*(?:[-*+]\s|\d+[.)]\s)")


def _body(text: str) -> tuple[list, int]:
    """The profile's lines after its front matter, and the 1-based number of the first one."""
    lines = text.splitlines()
    if lines and lines[0].strip() == "---":
        for i, line in enumerate(lines[1:], start=1):
            if line.strip() == "---":
                return lines[i + 1:], i + 2
    return lines, 1


def statements(text: str) -> list:
    """(line, statement): each paragraph or list item of the profile's prose, on one line."""
    lines, first = _body(text)
    out, parts, start = [], [], None
    for n, line in enumerate(lines, start=first):
        if not line.strip() or line.lstrip().startswith("#") or _ITEM.match(line):
            if parts:
                out.append((start, " ".join(parts)))
            parts, start = [], None
            if not line.strip() or line.lstrip().startswith("#"):
                continue
        if start is None:
            start = n
        parts.append(line.strip())
    if parts:
        out.append((start, " ".join(parts)))
    return out


def _clean(token: str) -> str | None:
    token = token.strip().removeprefix("./")
    token = re.sub(r"/\*\*?$", "/", token).rstrip("*")
    if not token or token.startswith(("/", "~", "http:", "https:")) or ".." in token.split("/"):
        return None
    return token


def seeded_paths(text: str) -> list:
    """[(path, line)]: each path the profile's prose says holds seeded defects, with the line of
    the statement that says so. A folder ends in `/`."""
    out: list = []
    for line, statement in statements(text):
        if not _SEEDED.search(statement):
            continue
        placed = {_clean(t) for t in _PLACED.findall(statement)}
        for token in _TICKED.findall(statement):
            path = _clean(token)
            if path is None or any(path == p for p, _ in out):
                continue
            name = path.rstrip("/").rsplit("/", 1)[-1].lower()
            if path in placed or "fixture" in name or "seed" in name:
                out.append((path, line))
    return out


def seeded_of(qa_root) -> list:
    """The seeded paths `<qa_root>/profile.md` states; [] when there is no profile to read (the run
    already says so about the profile itself)."""
    try:
        text = (Path(qa_root) / "profile.md").read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError):
        return []
    return seeded_paths(text)


def is_seeded(path: str, seeded) -> bool:
    """Is `path` (repository-relative) at or under one of the seeded paths?"""
    path = str(path).replace("\\", "/").removeprefix("./")
    for entry in seeded:
        root = entry[0] if isinstance(entry, tuple) else entry
        if root.endswith("/") and path.startswith(root):
            return True
        if path == root or path.startswith(root.rstrip("/") + "/"):
            return True
    return False


def without_seeded(paths, seeded) -> tuple:
    """(kept, left out): `paths` split by whether the profile says they hold planted defects."""
    kept, out = [], []
    for p in paths or []:
        (out if seeded and is_seeded(p, seeded) else kept).append(p)
    return kept, out


def report_seeded(seeded, left_out) -> list:
    """Say in the run's output what was left out, and return its `not_tested` line, if any."""
    line = seeded_line(seeded, sorted(set(left_out)))
    if line:
        print(f"verdict-local: {line}", file=sys.stderr)
    return [line] if line else []


def seeded_line(seeded, left_out: list) -> str | None:
    """The `not_tested` line for what the run left out, or None when it left out nothing."""
    if not left_out:
        return None
    where = ", ".join(f"`{p}` (profile.md line {n})" for p, n in seeded)
    return (f"{len(left_out)} file(s) the profile says hold defects on purpose were not read, and "
            f"their skip markers were not scanned: {where}")
