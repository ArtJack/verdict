"""The verdict the next run starts from, and which verdicts may stand under a red gate's `fail`.

Split out of local_verdict.py as a pure move: finalize reads it too, for the release blockers a
standing `fail` rests on (`finalize_blockers.py`), and the copy of the plugin the directory gets
holds none of the local tier (`.github/directory_branch.py`).
"""
from __future__ import annotations

import sys
from pathlib import Path

try:
    from .finalize_unstarted import RULE as UNSTARTED
except ImportError:  # executed as a bare script
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from finalize_unstarted import RULE as UNSTARTED

# The verdicts a red gate's `fail` may fall back to once the gates pass again. Not `fail`: a
# fail that was a fail before the gates went red is judgment's, and stays.
LIFTABLE = ("pass", "pass with risks", "blocked")


def standing_verdict(previous: dict | None) -> str | None:
    """The verdict a local run starts from: `None` for a baseline, else the previous run's,
    with three exceptions. A `fail` that red gates alone made, recorded by that run as
    `last_run.local.verdict_if_green`, stands at what it would have been with green gates.
    This run's own gates then decide: red, and the verdict is `fail` again; green, and the
    fail is lifted. A `blocked` the harness made because a gate never started
    (`verdict_rule.rule`, `finalize_unstarted.RULE`) stands at the verdict it blocked, and
    this run's gates decide the same way. So does one a local run gave because no suite ran a
    test, at `last_run.local.verdict_if_measured`: one night of skipped tests kept every later one
    `blocked`, and a `fail` a tester had given was gone from under it (2026-12-22).

    `local_verdict` keeps a `fail` because something with judgment found a defect and nothing
    here may say it is gone. A red gate is a measurement, and a measurement can be taken
    again. Measured 2026-12-09: second-brain's run 19 went red under launchd's limit of 256
    open files on an unchanged HEAD, run 20 measured the same suite green, and the record
    stayed `fail`. The run before had been a paid re-baseline, run for the same reason."""
    if not previous:
        return None
    standing = previous.get("verdict") or "blocked"
    if standing == "fail":
        if_green = ((previous.get("last_run") or {}).get("local") or {}).get("verdict_if_green")
        if if_green in LIFTABLE:
            return if_green
    if standing == "blocked":
        if_measured = ((previous.get("last_run") or {}).get("local") or {}).get("verdict_if_measured")
        if if_measured in (*LIFTABLE, "fail"):
            return if_measured
    rule = previous.get("verdict_rule") if isinstance(previous.get("verdict_rule"), dict) else {}
    if standing == "blocked" and rule.get("rule") == UNSTARTED \
            and rule.get("was") in ("pass", "pass with risks"):
        # The harness blocked a green verdict because a gate never started
        # (`finalize_unstarted.py`). That is a measurement too: this run's gates decide again.
        return rule["was"]
    return standing
