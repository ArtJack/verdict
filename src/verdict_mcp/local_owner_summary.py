"""The owner's summary a local run writes (`prose.summary`), from what it measured. Stdlib only.

Since #205 every report opens with `## In short`: the verdict in plain words, then the
tester's own answer to "what do I fix first". The local tier wrote none, so every nightly
report said "Not written" in the one place its owner reads first. A local run has no
judgment of its own to sum up, but it has the measurements: the project's checks, what it
filed, what it carried from before, and how much it did not read. This says those, in
plain words.

It meets the rule a tester's summary meets (`report_summary.summary_problems`). A finding
title that carries the tool's own words is left out, and a summary that would still fail
the rule is not written at all: the report then says "Not written", as before. A summary
never costs a run its state.
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

try:
    from .report_summary import SUMMARY_MAX_CHARS, summary_problems, tool_words
except ImportError:  # executed as a bare script
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from report_summary import SUMMARY_MAX_CHARS, summary_problems, tool_words

SEVERITIES = ("Blocker", "Critical", "Major", "Minor", "Trivial")
TITLE_CHARS = 110
NAMED = 3

# A status the tester wrote into a title — "STILL OPEN, RE-ANCHORED:", "NEW (#366):",
# "STANDING, TWELFTH CONSECUTIVE UNCHANGED READING:". The record carries the delta, and the
# owner's sentence already says "new" or "still open"; quoted, the label pushed the defect out
# of the cut (Sales, 2026-12-05). Every capitalised label before a colon in the records on
# 2026-12-08 was such a status, none an acronym naming the subject.
_STATUS_LABEL = re.compile(r"^[A-Z][A-Z0-9 ,'#/&+.\-]*(?:\([^)]*\))?\s*:\s+(?=\S)")
# Words a cut title must not end on: the phrase would stop halfway ("is still unbooked — the…").
_DANGLING = frozenset(("a", "an", "the", "and", "or", "but", "to", "of", "by", "in", "on", "at",
                       "for", "from", "with", "as", "is", "are", "was", "were", "be", "that",
                       "which", "its", "their", "still", "not", "no"))
_SEPARATORS = " ,;:—–-("


def _plain_title(title) -> str:
    """The defect as the title says it: one status label off the front, and a long title cut
    at a word, never on a separator or a word that leaves the phrase hanging."""
    text = _STATUS_LABEL.sub("", " ".join(str(title or "").split()), count=1)
    if len(text) <= TITLE_CHARS:
        return text
    words = text[:TITLE_CHARS].rsplit(" ", 1)[0].split(" ")
    while len(words) > 1 and (words[-1].lower().strip(_SEPARATORS) in _DANGLING
                              or not words[-1].strip(_SEPARATORS)):
        words.pop()
    return " ".join(words).rstrip(_SEPARATORS) + "…"


def _count(n: int, one: str, many: str) -> str:
    return f"{n:,} {one if n == 1 else many}"


def _checks(facts: dict) -> str:
    """The project's own checks: red first, then the test counts, or that none were counted."""
    gates = facts.get("gates") if isinstance(facts.get("gates"), dict) else {}
    red = [name for name, g in gates.items() if isinstance(g, dict) and str(g.get("result")) == "fail"]
    t = facts.get("tests") if isinstance(facts.get("tests"), dict) else {}
    counts = [f"{int(t[k]):,} {word}" for k, word in (("passed", "passed"), ("failed", "failed"),
                                                      ("skipped", "skipped"))
              if isinstance(t.get(k), int) and (t[k] or k == "passed")]
    said = ", ".join(counts)
    if red:
        return (f"The project's own checks failed ({', '.join(red)})"
                + (f": {said}" if said else "") + ". Fix that first.")
    if said:
        return f"The project's tests ran: {said}."
    return "No test counts came back from the project's checks, so this run judged nothing."


def _named(findings: list) -> str:
    """Up to NAMED findings, the most serious first: id, severity and, when it is plain, the title."""
    rank = {s: i for i, s in enumerate(SEVERITIES)}
    ordered = sorted(findings, key=lambda f: rank.get(str(f.get("severity")), len(rank)))
    out = []
    for f in ordered[:NAMED]:
        title = _plain_title(f.get("title"))
        head = f"{f.get('id')} ({f.get('severity') or 'unrated'})"
        if title and not tool_words(title):
            head += f": {title}"
        out.append(head)
    rest = len(ordered) - len(out)
    return "; ".join(out) + (f"; and {rest} more" if rest > 0 else "")


def _end(sentence: str) -> str:
    """A full stop, unless the sentence already ends in one or in a cut title's ellipsis."""
    return sentence if sentence.endswith((".", "…")) else sentence + "."


def owner_summary(facts: dict, new: list, refiled: list, carried: list, resolved: int,
                  read: int, skipped: int, cold_lines: int) -> str | None:
    """A few plain sentences for the project's owner, or None when they would break the rule.

    `new`: findings filed this run and not re-filed; `refiled`: earlier findings filed
    again unread because their code moved; `carried`: earlier findings still open;
    `resolved`: how many earlier findings this run closed; `read`/`skipped`: functions a
    model was asked about, and those left at the cap; `cold_lines`: changed lines no test
    ran."""
    parts = [_checks(facts)]
    if new:
        parts.append(_end(f"New this run, {_count(len(new), 'problem', 'problems')}: {_named(new)}"))
    elif read:
        parts.append(f"Nothing new was found in the {_count(read, 'changed function', 'changed functions')} read.")
    if refiled:
        parts.append(f"{_count(len(refiled), 'earlier finding was', 'earlier findings were')} filed again "
                     f"because the code {'it points' if len(refiled) == 1 else 'they point'} at "
                     f"changed, and no one has re-read {'it' if len(refiled) == 1 else 'them'}: "
                     f"{_named(refiled)}")
        parts[-1] = _end(parts[-1])
    if carried:
        parts.append(_end(f"Still open from before: {_named(carried)}"))
    if resolved:
        parts.append(f"{_count(resolved, 'earlier finding', 'earlier findings')} closed this run.")
    cold = (f"{_count(cold_lines, 'changed line is', 'changed lines are')} run by no test"
            if cold_lines else "")
    if read:
        tail = f"a small model read {_count(read, 'changed function', 'changed functions')} one at a time"
        if skipped:
            tail += f" and left {skipped:,} unread"
        parts.append(f"This was a quick automatic check: {tail}" + (f", and {cold}" if cold else "")
                     + ". A full review would read the rest.")
    else:
        parts.append("This was a quick automatic check, and no model read any changed code"
                     + (f"; {cold}" if cold else "") + ".")
    text = " ".join(parts)
    if len(text) > SUMMARY_MAX_CHARS:
        text = text[:SUMMARY_MAX_CHARS - 1].rstrip() + "…"
    if summary_problems({"summary": text}):
        return None
    return text
