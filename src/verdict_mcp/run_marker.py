"""The run marker, `<qa-root>/run-in-progress.json`: which run holds this QA root.

`verdict-facts` stakes it before the gates start and `verdict-finalize` takes it away, so a run
that died leaves one behind, and the next run reads what it was.
"""
from __future__ import annotations

import sys
from datetime import datetime, timezone
from pathlib import Path

try:
    from . import clock
except ImportError:  # executed as a bare script
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import clock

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


def own_retry(marker: dict | None, sha, now=None) -> bool:
    """Whether the marker a run found is its own earlier attempt at this commit."""
    age = age_hours(marker, now)
    return bool(marker) and marker.get("git_sha") == sha and sha is not None \
        and age is not None and age <= RETRY_WINDOW_HOURS
