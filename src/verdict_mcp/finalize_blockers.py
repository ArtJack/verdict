"""A release blocker nobody re-read still blocks.

A run names its own release blockers, and they replaced the last run's whole. A run with a scope
of its own, a charter about typing or a gate over a change to the README, judged `pass with
risks` and never mentioned the open Critical behind the standing `fail`: the finding stayed in the
record, its blocker did not, and the gate went from exit 1 to exit 0 (found by the independent
review of 2026-12-22). Silence closes no finding (`finalize_carry.NOT_REREAD`), and it lifts no
`fail` that rests on one either.

A tester who did look says so by naming the finding: in `resolved`, or in `still_open` or a file of
its own, and then the judgment's word on what blocks is the last one.
"""
from __future__ import annotations

import sys
from pathlib import Path

try:
    from .finalize_unstarted import after
    from .state import is_open, names_finding
except ImportError:  # executed as a bare script
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from finalize_unstarted import after
    from state import is_open, names_finding

RULE = "a release blocker nobody re-read"


def _subject(line, findings: list) -> dict | None:
    """The finding a blocker is about: the first one its text names. `W-F-3: waits, see W-F-1` is
    about W-F-3."""
    words = str(line).split()
    for n in range(1, len(words) + 1):
        for f in findings:
            if names_finding(" ".join(words[:n]), f.get("id")):
                return f
    return None


def hold_blockers(state: dict, previous: dict | None, overruled: dict) -> list[str]:
    """Carry the previous run's release blockers whose finding is open and was not named this run,
    and hold the verdict they stood behind: `fail` stays `fail`, and nothing over one is a clean
    `pass`. `overruled` is `_overruled(state, judgment)`, taken by the caller."""
    findings = [f for f in state.get("findings") or [] if isinstance(f, dict) and f.get("id")]
    own = [str(b) for b in state.get("release_blockers") or []]
    held, ids = [], []
    for line in (previous or {}).get("release_blockers") or []:
        f = _subject(line, findings)
        if f is None or not is_open(f) or "carried_forward" not in f:
            continue                       # gone, decided, or named this run
        if any(names_finding(b, f["id"]) for b in own):
            continue                       # the judgment speaks of it itself
        held.append(line)
        ids.append(str(f["id"]))
    if not held:
        return []
    state["release_blockers"] = list(state.get("release_blockers") or []) + held
    was, named = state.get("verdict"), ", ".join(dict.fromkeys(ids))
    now = "fail" if (previous or {}).get("verdict") == "fail" and was in ("pass", "pass with risks") \
        else "pass with risks" if was == "pass" else was
    if now == was:
        return [f"release blocker(s) kept, not re-read this run: {named}"]
    state["verdict"] = now
    state["verdict_rule"] = {"rule": RULE, **overruled, "raised_by": list(dict.fromkeys(ids)),
                             "reason": f"{named} blocked the release on the last run, is open, and "
                                       "was not re-read on this one", **after(state)}
    return [f"verdict held at {now!r}, not {was!r}: {named} blocked the release on the last run and "
            "was not re-read. Name it in `resolved`, or in `still_open` when it no longer blocks"]
