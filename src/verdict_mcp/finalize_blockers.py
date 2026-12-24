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

So a line leaves with the last finding it may rest on (`rests_on`), and not by how the sentence is
read: `charged twice, like W-F-2` was taken for a pointer, and the gate opened over W-F-2. And a line
that names nothing, beside others that do, may rest on any Critical that was open.
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

try:
    from .finalize_carry import with_judgment
    from .finalize_unstarted import after
    from .hygiene import is_hygiene
    from .standing import standing_verdict
    from .state import is_open, names_finding
except ImportError:  # executed as a bare script
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from finalize_carry import with_judgment
    from finalize_unstarted import after
    from hygiene import is_hygiene
    from standing import standing_verdict
    from state import is_open, names_finding

RULE = "a release blocker nobody re-read"
REFUSED = "a release blocker called gone that is still there"
_UNREAD = "was not re-read on this one"
_STILL_THERE = "was called resolved on this one, over a measurement that says it is still there"
_BLOCKED = "blocked the release on the last run, is open, and"
_UNDER = "was open under the last run's `fail`, which did not name all it rests on, is open still, and"
_POINTS = {"see", "cf", "like", "unlike"}                     # the word before a finding a line only points to
_JOINS = {"and", "or", "also", "&", "+", "/"}
# What stands between two findings of a list: `W-F-1 (Critical/P1), W-F-2 (Major)`.
_GRADE = re.compile(r"(?:(?:blocker|critical|major|minor|trivial|p[0-4])/?)+")
# Ids a line does not write out: `W-F-1..W-F-3`, `W-F-1 to W-F-3`, `W-F-1-3`, and `W-F-1/2`, `W-F-1, 2 and 3`.
_OF = r"(?:[\w.]+-)*?"                                         # a project's key: `EXAMPLE.COM-`, for a site
_FIRST = rf"(?<![\w.-])({_OF})F-(\d{{1,9}})"
_SPAN = re.compile(_FIRST + rf"(?:(?:\s*(?:\.\.+|…|[-–]|\bto\b|\bthrough\b)\s*|—){_OF}F-|\.\.+|…|[-–—])"
                   r"(\d{1,9})(?![\w-])")
_LIST = re.compile(_FIRST + r"((?:[/,+&]\d{1,9})+(?!\w)|(?:, ?\d{1,9})+,? (?:and|or|&) \d{1,9}(?!\w)"
                   r"|(?:,? (?:and |or |& )?\d{1,9})+(?=[:;,.)]|$))")
_OWN_ID = re.compile(r"(.*?)F-(\d+)$", re.S)


def _spelled_out(line, findings: list) -> str:
    """The line with every finding of a span or a list of numbers in it by its whole id. With W-F-1 and
    W-F-3 mended, `W-F-1..W-F-3: charged twice` was about nothing any more, and W-F-2 was open."""
    ids = [(m[1], int(m[2]), m[0]) for m in (_OWN_ID.fullmatch(str(f.get("id"))) for f in findings) if m]

    def whole(prefix, numbers) -> str:
        return " ".join(fid for of, number, fid in ids if prefix in ("", of) and number in numbers)

    def span(m) -> str:
        low, high = sorted((int(m[2]), int(m[3])))
        return whole(m[1], range(low, high + 1))
    return _LIST.sub(lambda m: whole(m[1], [int(m[2]), *map(int, re.findall(r"\d+", m[3]))]),
                     _SPAN.sub(span, str(line)))


def about(line, findings: list) -> list:
    """The findings a blocker line is about: the first one it names, and every other but one it only
    points to. `W-F-1 and W-F-2: charged twice` is about both, `W-F-3: waits, see W-F-1` about W-F-3.
    Of these alone a judgment that writes the line has spoken. A Minor that a line comes to later,
    `(same function as W-F-2)`, is only mentioned: with the Critical mended, it kept the release blocked
    (2026-12-23). One that does block, under `risk_class: money`, has a line of its own."""
    named, pointing, later = [], False, False
    for word in _spelled_out(line, findings).split():
        here = [f for f in findings if names_finding(word, f.get("id")) and f not in named]
        named += [f for f in here if not named or not (
            pointing or (later and f.get("severity") in ("Minor", "Trivial")))]
        bare = word.strip("(),;:.").lower()
        if not here and bare not in _JOINS and not _GRADE.fullmatch(bare):
            pointing, later = bool(named) and bare in _POINTS, bool(named)
    return named


def rests_on(line, findings: list) -> list:
    """The findings a blocker line may rest on: those it is about, and any other it names that is worse
    than a Minor, however it comes to it. `W-F-1: charged twice, like W-F-2` left with W-F-1 mended and
    W-F-2, a Critical, as open as before (2026-12-23). Held for nothing, a line costs a word in the next
    judgment; let go for nothing, it opens the gate."""
    named, line = about(line, findings), _spelled_out(line, findings)
    return [*named, *(f for f in findings if f not in named and names_finding(line, f.get("id"))
                      and f.get("severity") not in ("Minor", "Trivial"))]


def still_blocking(lines, findings: list, settled) -> list:
    """The blocker lines that stay when the findings with the ids in `settled` block no more: a line
    goes when it is about one of them and rests on no other that is open."""
    gone = {str(i) for i in settled}

    def stays(line) -> bool:
        return not any(str(f["id"]) in gone for f in about(line, findings)) \
            or any(is_open(f) for f in rests_on(line, findings) if str(f["id"]) not in gone)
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
    lines to keep, why each finding behind one still blocks, by its id, and the lines about nothing that
    was open: `W-F-1's fix refunds every order twice`, and W-F-1 was closed the day before."""
    were = {str(f.get("id")) for f in (previous or {}).get("findings") or [] if isinstance(f, dict) and is_open(f)}
    behind = [(line, [f for f in rests_on(line, findings) if is_open(f) or str(f["id"]) in were], _BLOCKED)
              for line in (previous or {}).get("release_blockers") or []]
    nameless = [str(line) for line, named, _how in behind if not named]
    # The judgment speaks of a finding itself in a line about it, or by listing the last run's line again.
    spoken = [f["id"] for line in own for f in about(line, findings)] \
        + [f["id"] for line, named, _how in behind for f in named if str(line) in own]
    if previous and (nameless or not behind):
        listed = {f["id"] for _line, named, _how in behind for f in named}
        behind += [(f"{f['id']}: {f.get('title') or ''} ({f.get('severity')})", [f], _UNDER)
                   for f in _unnamed(previous, stand, findings) if f["id"] not in listed]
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
    return lines, why, [line for line in nameless if line not in own]


def hold_blockers(state: dict, previous: dict | None, overruled: dict,
                  rows: list | None = None) -> list[str]:
    """Carry the previous run's release blockers whose finding is open and was not named this run, or
    was named `resolved` and is measured to be there, and hold the verdict they stood behind: `fail`
    stays `fail`, and nothing over one is a clean `pass`. `overruled` is `_overruled(state,
    judgment)`, taken by the caller, and `rows` the run history before this run."""
    findings = [f for f in state.get("findings") or [] if isinstance(f, dict) and f.get("id")]
    if not with_judgment(state):             # copied from the last run before any repro was weighed
        state["release_blockers"] = still_blocking(state.get("release_blockers"), findings, [
            f["id"] for f in findings if str(f.get("resolved_by")).startswith("measurement")])
    stand, was = stood(previous, rows), state.get("verdict")
    lines, why, nameless = _standing(previous, stand, findings, [str(b) for b in state.get("release_blockers") or []])
    # No later run could settle a line about nothing the record holds, so it is not held, only said.
    lost = [f"release blocker(s) of the last run dropped, because they name no finding that was open: "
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
