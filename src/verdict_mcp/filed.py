#!/usr/bin/env python3
"""Findings as files — `<qa-root>/findings/<ID>.json`, one per finding, written
the moment it is proven and validated the moment it is written.

The judgment used to be one JSON written from memory at the end of the run:
boltons paused 3:32 to write 39,500 characters, a third of them findings
re-typed from the previous state; ofetch 5:12. A finding file is written while
the evidence is still in the agent's context, the PostToolUse validator checks
it at once, and a rejection costs one file rather than the whole judgment.
`verdict-finalize` assembles the files; `judgment.json` keeps only the
run-level fields and the two cheap verbs (`still_open`, `resolved`).

`verdict-facts` moves the previous run's files to `findings.prev/`, and the
files of a run that never finished to a folder of their own inside it: they
are in no state, so the next run after that must not replace them. A retry of
the same run keeps its own files in place.
"""

from __future__ import annotations

import json
import re
import shutil
from datetime import datetime, timezone
from pathlib import Path

FINDINGS_DIR = "findings"
PREV_DIR = "findings.prev"
FILED_BY = "_filed_by"          # in a file an engine wrote; read away before anybody sees the finding
# The project's own numbering, prefix or none: Sales has filed `F-1` … `F-162` since before the
# harness existed. Requiring `<PROJECT>-F-<n>` here refused every finding file its first local
# night wrote (the dress rehearsal, 2026-09-18) once the next id was read as `F-163` — the
# harness's id rule and this one must agree, and the id rule reads the record.
_NAME = re.compile(r"^(?P<id>(?:[A-Za-z0-9_.-]+-)?F-\d+)\.json$")


def finding_file(path) -> tuple[Path, str] | None:
    """(qa_root, id) when `path` has the shape `<qa-root>/findings/<ID>.json`."""
    p = Path(path)
    m = _NAME.match(p.name)
    if not m or p.parent.name != FINDINGS_DIR:
        return None
    return p.parent.parent, m["id"]


def archive_findings(qa_root: Path, keep: bool, unfinished: dict | None = None) -> dict | None:
    """Move last run's `findings/` aside before this run starts → what was done.

    `keep` is a retry of the same run (a marker at this commit, minutes old):
    the files are this attempt's own and stay. Otherwise they go to
    `findings.prev/`, replacing the last finished run's, whose findings are in
    its state. `unfinished` is the marker of a run that wrote none: its files
    are the only copy, and go to `findings.prev/unfinished-<when>-<commit>/`."""
    d = Path(qa_root) / FINDINGS_DIR
    if not d.is_dir():
        return None
    files = sorted(p.name for p in d.iterdir() if p.is_file())
    if not files:
        return None
    if keep:
        return {"kept": len(files), "why": "an earlier attempt at this same commit — "
                                           "this run's own files, left in place"}
    prev = Path(qa_root) / PREV_DIR
    prev.mkdir(exist_ok=True)
    if unfinished:
        to = _own_folder(prev, unfinished)
        d.rename(to)
        return {"moved": len(files), "to": f"{PREV_DIR}/{to.name}",
                "why": "the finding files of a run that never finished: no state holds them, so "
                       "they keep a folder of their own"}
    for old in prev.iterdir():
        if not old.is_dir():
            old.unlink()
    for path in sorted(d.iterdir()):
        target = prev / path.name
        if target.is_dir():
            shutil.rmtree(target, ignore_errors=True)
        path.rename(target)
    d.rmdir()
    return {"moved": len(files), "to": PREV_DIR,
            "why": "last run's finding files, moved aside so this run starts empty"}


def write_filed(folder: Path, finding: dict, engine: str) -> None:
    """Write a finding file as an engine that is no tester. The file says so, the record does not."""
    (Path(folder) / f"{finding['id']}.json").write_text(json.dumps({**finding, FILED_BY: engine}, indent=1),
                                                        encoding="utf-8")


def set_aside(qa_root: Path, engine: str, unfinished: dict) -> dict | None:
    """Move what `engine` had filed out of the way of a tester who takes its measurement over → what
    was done. The tester's own files stay where they are."""
    d, found = Path(qa_root) / FINDINGS_DIR, []
    for path in sorted(d.glob("*.json")) if d.is_dir() else ():
        try:
            data = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if isinstance(data, dict) and data.get(FILED_BY) == engine:
            found.append(path)
    if not found:
        return None
    to = _own_folder(Path(qa_root) / PREV_DIR, unfinished)
    to.mkdir(parents=True)
    for path in found:
        path.rename(to / path.name)
    return {"moved": len(found), "to": f"{PREV_DIR}/{to.name}",
            "why": f"{engine} filed them before you took its measurement over; no tester has read them"}


def _own_folder(prev: Path, unfinished: dict) -> Path:
    """A folder no other run's files are in, named for the run that never finished."""
    when = re.sub(r"\D", "", str(unfinished.get("started_utc") or ""))[:14] or "undated"
    name = f"unfinished-{when}-{str(unfinished.get('git_sha') or 'unknown')[:7]}"
    n = 1
    while (prev / name).exists():
        n += 1
        name = f"{name.rsplit('_', 1)[0]}_{n}"
    return prev / name


def _stamp(ts: float) -> str:
    return datetime.fromtimestamp(ts, tz=timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def load_filed(qa_root: Path) -> tuple[list[dict], list[str]]:
    """Every finding file, oldest first → (findings, problems).

    Each finding carries two private keys the caller strips: `_file` (its
    path, for messages) and `_filed_at` (the file's modification time, the
    measured moment the finding was written)."""
    d = Path(qa_root) / FINDINGS_DIR
    if not d.is_dir():
        return [], []
    found, problems = [], []
    paths = sorted((p for p in d.iterdir() if p.is_file() and p.suffix == ".json"),
                   key=lambda p: (p.stat().st_mtime, p.name))
    for p in paths:
        rel = f"{FINDINGS_DIR}/{p.name}"
        m = _NAME.match(p.name)
        if not m:
            problems.append(f"{rel}: the filename must be the finding's id — `<PROJECT>-F-<n>.json`, "
                            "or `F-<n>.json` where the project's ids carry no prefix")
            continue
        try:
            data = json.loads(p.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            problems.append(f"{rel}: unreadable — {exc}")
            continue
        if not isinstance(data, dict):
            problems.append(f"{rel}: not a JSON object")
            continue
        if str(data.get("id") or "") != m["id"]:
            problems.append(f"{rel}: carries id {data.get('id')!r}, but the filename says "
                            f"{m['id']!r} — one finding, one file, one id")
            continue
        data.pop(FILED_BY, None)
        data["_file"] = rel
        data["_filed_at"] = _stamp(p.stat().st_mtime)
        found.append(data)
    return found, problems
