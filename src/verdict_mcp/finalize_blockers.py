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

One line may name two findings, and only the first was looked for: with that one fixed, the second
blocked nothing any more. And a `fail` whose list is empty, or names no finding, was lifted by the
next run whatever it said of the Critical behind it (both found by the review of 2026-12-23).
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

try:
    from .finalize_unstarted import after
    from .hygiene import is_hygiene
    from .local_verdict import standing_verdict
    from .state import is_open, names_finding
except ImportError:  # executed as a bare script
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from finalize_unstarted import after
    from hygiene import is_hygiene
    from local_verdict import standing_verdict
    from state import is_open, names_finding

RULE = "a release blocker nobody re-read"
REFUSED = "a release blocker called gone that is still there"
_UNREAD = "was not re-read on this one"
_STILL_THERE = "was called resolved on this one, over a measurement that says it is still there"
_BLOCKED = "blocked the release on the last run, is open, and"
_UNDER = "was open under the last run's `fail`, which named no finding, is open still, and"
_POINTS = {"see", "cf", "like", "unlike"}                     # the word before a finding a line only points to
_JOINS = {"and", "or", "also", "&", "+", "/"}
# What stands between two findings of a list: `W-F-1 (Critical/P1), W-F-2 (Major)`.
_GRADE = re.compile(r"(?:(?:blocker|critical|major|minor|trivial|p[0-4])/?)+")


def about(line, findings: list) -> list:
    """The findings a blocker line is about: the first one it names, and every other but one it only
    points to. `W-F-1 and W-F-2: charged twice` is about both, `W-F-3: waits, see W-F-1` about W-F-3.
    No `fail` rests on a Minor, so one that a line comes to later, `(same function as W-F-2)`, is only
    mentioned: with the Critical mended, it kept the release blocked (2026-12-23)."""
    named, pointing, later = [], False, False
    for word in str(line).split():
        here = [f for f in findings if names_finding(word, f.get("id")) and f not in named]
        named += [f for f in here if not named or not (
            pointing or (later and f.get("severity") in ("Minor", "Trivial")))]
        bare = word.strip("(),;:.").lower()
        if not here and bare not in _JOINS and not _GRADE.fullmatch(bare):
            pointing, later = bare in _POINTS, bool(named)
    return named


def still_blocking(lines, findings: list, settled) -> list:
    """The blocker lines that stay when the findings with the ids in `settled` block no more: a line
    goes when it is about one of them and about no other that is open."""
    gone = {str(i) for i in settled}

    def stays(line) -> bool:
        ids = {str(f["id"]): is_open(f) for f in about(line, findings)}
        return not gone & ids.keys() or any(is_open_ for fid, is_open_ in ids.items() if fid not in gone)
    return [line for line in lines or [] if stays(line)]


def stood(previous: dict | None, rows: list | None) -> str | None:
    """The verdict the last run's blockers stand behind: the one its record says a run may start from
    (`standing_verdict`), or, when that is `blocked`, that of the last run that could judge. A `blocked`
    run between two others tested nothing, and a `fail` was lifted by the silence of the one after it.
    And a `fail` that red gates alone had made came back over a green suite, when the night between them
    ran no test: its own record said what was under it, and only the history was asked (2026-12-23)."""
    verdict = standing_verdict(previous)
    for row in reversed(rows or []):
        if verdict != "blocked":
            break
        if row.get("run_number") is None or row["run_number"] != (previous or {}).get("run_number"):
            verdict = row.get("verdict")
    return verdict


def _unnamed(previous: dict, stand: str | None, findings: list) -> list:
    """What a `fail` that does not name it rests on. It takes a Critical or a Blocker (the tester's
    contract), so every one that was open stands behind it, but for the scan's own, which is measured
    again. `stand` is `stood`: no `fail` that red gates alone made, and one that a night whose suite ran
    nothing came after."""
    if stand != "fail":
        return []
    were = {str(f.get("id")) for f in previous.get("findings") or [] if isinstance(f, dict) and is_open(f)
            and f.get("severity") in ("Critical", "Blocker") and not is_hygiene(f)}
    return [f for f in findings if str(f["id"]) in were]


def _standing(previous: dict | None, stand: str | None, findings: list, own: list) -> tuple[list, dict, list]:
    """The last run's blockers, which stand behind the verdict `stand`, against this run's findings → the
    lines to keep, why each finding behind one still blocks, by its id, and the lines about no finding
    of the record."""
    behind = [(line, about(line, findings), _BLOCKED) for line in (previous or {}).get("release_blockers") or []]
    nameless = [str(line) for line, named, _how in behind if not named and str(line) not in own]
    if previous and not any(named for _line, named, _how in behind):
        behind = [(f"{f['id']}: {f.get('title') or ''} ({f.get('severity')})", [f], _UNDER)
                  for f in _unnamed(previous, stand, findings)]
    spoken = [f["id"] for line in own for f in about(line, findings)]     # the judgment speaks of it itself
    lines, why = [], {}
    for line, named, how in behind:
        for f in named:
            if is_open(f) and "resolution_refused" in f:      # but not when it was wrong that it is gone
                why[str(f["id"])] = (how, _STILL_THERE)
            elif is_open(f) and "carried_forward" in f and f["id"] not in spoken:
                why[str(f["id"])] = (how, _UNREAD)
            else:
                continue                                      # gone, decided, or named this run
            if f["id"] not in spoken and line not in lines:
                lines.append(line)
    return lines, why, nameless


def hold_blockers(state: dict, previous: dict | None, overruled: dict,
                  rows: list | None = None) -> list[str]:
    """Carry the previous run's release blockers whose finding is open and was not named this run, or
    was named `resolved` and is measured to be there, and hold the verdict they stood behind: `fail`
    stays `fail`, and nothing over one is a clean `pass`. `overruled` is `_overruled(state,
    judgment)`, taken by the caller, and `rows` the run history before this run."""
    findings = [f for f in state.get("findings") or [] if isinstance(f, dict) and f.get("id")]
    stand, was = stood(previous, rows), state.get("verdict")
    lines, why, nameless = _standing(previous, stand, findings, [str(b) for b in state.get("release_blockers") or []])
    # No later run could settle a line about nothing the record holds, so it is not held, only said.
    lost = [f"release blocker(s) of the last run dropped, because they name no finding of the record: "
            f"{'; '.join(nameless)[:300]}. List one again if it still blocks"] if nameless and stand == "fail" else []
    if not why:
        return lost
    state["release_blockers"] = [*(state.get("release_blockers") or []), *lines]
    reason = "; ".join(f"{', '.join(i for i in why if why[i] == said)} {' '.join(said)}"
                       for said in dict.fromkeys(why.values()))
    now = "fail" if stand == "fail" and was in ("pass", "pass with risks") \
        else "pass with risks" if was == "pass" else was
    if now == was:
        return [f"release blocker(s) kept: {reason}", *lost]
    unread = any(word == _UNREAD for _how, word in why.values())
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
