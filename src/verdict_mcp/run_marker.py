"""The run marker, `<qa-root>/run-in-progress.json`: which run holds this QA root.

`verdict-facts` stakes it before the gates start and `verdict-finalize` takes it away, so a run
that died leaves one behind, and the next run reads what it was.

Every worktree of a repository shares one solo root, so two live runs can meet there too. There
is no lock, on purpose: a run that died would hold it all night. So the second one is let in, and
the first is told when it comes back (`another_run`). Until 2026-12-22 nobody was told: the second
`verdict-facts` moved the first run's finding files away and replaced `facts.json`, and the first
`verdict-finalize` then signed its verdict on the second one's commit, with no findings.
"""
from __future__ import annotations

import json
import os
import sys
import uuid
from datetime import datetime, timezone
from pathlib import Path

try:
    from . import clock
    from .harness_common import _git, _read_json, _session_identity
except ImportError:  # executed as a bare script
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import clock
    from harness_common import _git, _read_json, _session_identity

MARKER = "run-in-progress.json"
# A run marker at the same commit, this recent, is a retry rather than a night
# that was lost. Generous: a mistyped gate command and a re-run can straddle a
# long investigation.
RETRY_WINDOW_HOURS = 6


def parse_time(value):
    try:
        return datetime.strptime(str(value), "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)
    except (ValueError, TypeError):
        return None


def age_hours(marker: dict | None, now=None) -> float | None:
    """How long ago a marker was staked, or None when it does not say."""
    started = parse_time((marker or {}).get("started_utc"))
    return ((now or clock.now()) - started).total_seconds() / 3600 if started else None


def own_retry(marker: dict | None, sha, now=None, engine: str | None = None) -> bool:
    """Whether the marker a run found is its own earlier attempt at this commit: the same session
    (or, on both sides, none that says so) and the same engine. Two sessions on one commit are two
    runs, and the second used to take the first one's finding files for its own."""
    age = age_hours(marker, now)
    return bool(marker) and marker.get("git_sha") == sha and sha is not None \
        and age is not None and age <= RETRY_WINDOW_HOURS \
        and marker.get("engine") == engine \
        and marker.get("session_id") == _session_identity().get("session_id")


def _worktree() -> str | None:
    """The checkout this process stands in, or None outside one."""
    return _git(["rev-parse", "--show-toplevel"], Path.cwd())


def stake(qa_root: Path, repo: Path, sha, archived: dict | None = None,
          engine: str | None = None) -> str:
    """Write this run's marker → its run id, which goes into facts.json as well."""
    run_id = uuid.uuid4().hex[:12]
    marker = {
        "run_id": run_id, "started_utc": clock.stamp(), "repo": str(repo),
        # The commit is what separates "my own retry" from "last night died".
        "git_sha": sha,
        # Which session staked this claim, when the CLI says. It is what lets the
        # stop hook tell "the run this agent started and never finalized" from a
        # marker somebody else's night left behind, and what lets finalize find this
        # run's own transcript. Absent outside Claude Code, where the checkout the
        # command was typed in is the next best thing.
        **({"engine": engine} if engine else _session_identity()),
        "started_in": _worktree(),
        **({"moved_aside": archived["to"]} if archived and archived.get("to") else {})}
    write(qa_root, marker)
    return run_id


def write(qa_root: Path, marker: dict) -> None:
    (Path(qa_root) / MARKER).write_text(json.dumps(marker, indent=2) + "\n", encoding="utf-8")


def restake(qa_root: Path) -> None:
    """The marker `verdict-run`'s own measurement staked, claimed for this session: the stop hook
    and finalize's bill read the session from it."""
    write(qa_root, {**(_read_json(Path(qa_root) / MARKER) or {}), **_session_identity(),
                    "started_in": _worktree()})


def _elsewhere(there) -> str | None:
    """The other worktree of the same repository this process stands in, or None."""
    here = _worktree()
    if not here or not there or os.path.realpath(here) == os.path.realpath(there):
        return None
    shared = [_git(["rev-parse", "--path-format=absolute", "--git-common-dir"], d) for d in (here, there)]
    return here if shared[0] and shared[0] == shared[1] else None


def another_run(qa_root: Path, facts: dict, engine: str | None = None,
                premeasured: str | None = None) -> str | None:
    """Why the measurement in this QA root is not this run's, or None when nothing says so.

    `engine` is who asks: `verdict-local` finalizes in its own process. `premeasured` is the
    commit `verdict-run` measured before it started this session (`$VERDICT_FACTS_PREMEASURED`):
    that measurement is this session's, whoever staked it."""
    marker = _read_json(Path(qa_root) / MARKER)
    if not isinstance(marker, dict) or not marker:
        return None
    sha = str((facts.get("last_run") or {}).get("git_sha") or "")
    mine, theirs = _session_identity().get("session_id"), marker.get("session_id")
    if marker.get("run_id") and facts.get("run_id") and marker["run_id"] != facts["run_id"]:
        why = "facts.json is not the measurement of the run that holds this QA root"
    elif marker.get("engine") != engine:
        why = f"{marker.get('engine') or 'a tester'} measured this QA root after this run did"
    elif engine or (premeasured and premeasured == sha):
        return None
    elif mine and theirs:
        if mine == theirs:
            return None
        why = "another Claude Code session measured this QA root after this one did"
    elif here := _elsewhere(marker.get("started_in")):
        why = f"this QA root was last measured from {marker['started_in']}, and this is {here}"
    else:
        return None
    moved = marker.get("moved_aside")
    return (f"{why}. It holds commit {str(marker.get('git_sha') or '?')[:7]} of {marker.get('repo')}, "
            f"started {marker.get('started_utc')}. Two runs share this record, and only one can write "
            "it at a time. When that run has finished, run verdict-facts again where your code is, "
            + (f"copy your finding files back from {Path(qa_root) / moved} under the ids it gives, "
               if moved else "")
            + "and finalize then")
