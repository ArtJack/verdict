"""A release blocker nobody re-read still blocks.

A run names its own release blockers, and they replaced the last run's whole. A run with a scope
of its own, a charter about typing or a gate over a change to the README, judged `pass with
risks` and never mentioned the open Critical behind the standing `fail`: the finding stayed in the
record, its blocker did not, and the gate went from exit 1 to exit 0 (found by the independent
review of 2026-12-22). Silence closes no finding (`finalize_carry.NOT_REREAD`), and it lifts no
`fail` that rests on one either.

A tester who did look says so by naming the finding: in `resolved`, or in `still_open` or a file of
its own, and then the judgment's word on what blocks is the last one. Unless it called the finding
`resolved` and a measurement says it is still there: the resolution was refused, and the blocker it
had taken off the list stayed off, so a Critical whose repro reproduced at HEAD opened the gate
(VERDICT-F-97).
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
REFUSED = "a release blocker called gone that is still there"
_UNREAD = "was not re-read on this one"
_STILL_THERE = "was called resolved on this one, over a measurement that says it is still there"


def _subject(line, findings: list) -> dict | None:
    """The finding a blocker is about: the first one its text names. `W-F-3: waits, see W-F-1` is
    about W-F-3."""
    words = str(line).split()
    for n in range(1, len(words) + 1):
        for f in findings:
            if names_finding(" ".join(words[:n]), f.get("id")):
                return f
    return None


def stood(previous: dict | None, rows: list | None) -> str | None:
    """The verdict the last run's blockers stand behind: its own, or, when it was `blocked`, that of
    the last run that could judge. A `blocked` run between two others tested nothing, and a `fail`
    was lifted by the silence of the one after it."""
    verdict = (previous or {}).get("verdict")
    for row in reversed(rows or []):
        if verdict != "blocked":
            break
        verdict = row.get("verdict")
    return verdict


def _standing(previous: dict | None, findings: list, own: list) -> tuple[list, dict, list]:
    """The last run's blockers against this run's findings → the lines to keep, why each finding
    behind one still blocks, by its id, and the lines about no finding of the record."""
    lines, why, nameless = [], {}, []
    for line in (previous or {}).get("release_blockers") or []:
        f = _subject(line, findings)
        if f is None:
            nameless += [str(line)] if str(line) not in own else []
            continue
        spoken = any(names_finding(b, f["id"]) for b in own)      # the judgment speaks of it itself
        if is_open(f) and "resolution_refused" in f:      # but not when it was wrong that it is gone
            why[str(f["id"])] = _STILL_THERE
        elif is_open(f) and "carried_forward" in f and not spoken:
            why[str(f["id"])] = _UNREAD
        else:
            continue                                      # gone, decided, or named this run
        lines += [] if spoken else [line]
    return lines, why, nameless


def hold_blockers(state: dict, previous: dict | None, overruled: dict,
                  rows: list | None = None) -> list[str]:
    """Carry the previous run's release blockers whose finding is open and was not named this run, or
    was named `resolved` and is measured to be there, and hold the verdict they stood behind: `fail`
    stays `fail`, and nothing over one is a clean `pass`. `overruled` is `_overruled(state,
    judgment)`, taken by the caller, and `rows` the run history before this run."""
    findings = [f for f in state.get("findings") or [] if isinstance(f, dict) and f.get("id")]
    lines, why, nameless = _standing(previous, findings, [str(b) for b in state.get("release_blockers") or []])
    stand, was = stood(previous, rows), state.get("verdict")
    # No later run could settle a line about nothing the record holds, so it is not held, only said.
    lost = [f"release blocker(s) of the last run dropped, because they name no finding of the record: "
            f"{'; '.join(nameless)[:300]}. List one again if it still blocks"] if nameless and stand == "fail" else []
    if not why:
        return lost
    state["release_blockers"] = [*(state.get("release_blockers") or []), *lines]
    reason = "; ".join(f"{', '.join(i for i in why if why[i] == word)} blocked the release on the last run, "
                       f"is open, and {word}" for word in dict.fromkeys(why.values()))
    now = "fail" if stand == "fail" and was in ("pass", "pass with risks") \
        else "pass with risks" if was == "pass" else was
    if now == was:
        return [f"release blocker(s) kept: {reason}", *lost]
    unread = _UNREAD in why.values()
    state["verdict"] = now
    state["verdict_rule"] = {"rule": RULE if unread else REFUSED, **overruled, "raised_by": list(why),
                             "reason": reason, **after(state)}
    return [f"verdict held at {now!r}, not {was!r}: {reason}. Name it in "
            f"{'`resolved` when it is gone, or in ' if unread else ''}`still_open` when it no longer blocks",
            *lost]


def cap_outgrown(state: dict, overruled: dict) -> list[str]:
    """A `pass` over an open Critical is refused, and here the harness opened it: its acceptance was
    taken back, or was for less than the finding is now (`state.covers`). Refused, a record that held one lost
    every night after, because a night with no judge carries `pass` and cannot mend it. So the
    harness caps what it opened itself, as it does for the hygiene scan. A tester who files a
    Critical beside its own `pass` is still sent back, before any of this runs."""
    ids = [str(f.get("id")) for f in state.get("findings") or []
           if is_open(f) and (f.get("accepted_outgrown") or f.get("accepted_revoked"))
           and f.get("severity") in ("Critical", "Blocker")]
    if state.get("verdict") != "pass" or not ids:
        return []
    state["verdict"] = "pass with risks"
    state["verdict_rule"] = {"rule": "an acceptance that no longer holds", **overruled, "raised_by": ids,
                             "reason": f"the acceptance of {', '.join(ids)} was taken back, or was for a "
                                       "less severe finding, and it is open again", **after(state)}
    return [f"verdict capped at 'pass with risks', not 'pass': the acceptance of {', '.join(ids)} was taken "
            "back, or was for a less severe finding, and it is open again. verdict-accept takes it on "
            "as it is now"]
