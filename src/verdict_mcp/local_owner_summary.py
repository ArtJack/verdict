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
    from .facts_suite import runner_counts
    from .gate_failures import most_common_error
    from .report_summary import SUMMARY_MAX_CHARS, summary_problems, tool_words
except ImportError:  # executed as a bare script
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from facts_suite import runner_counts
    from gate_failures import most_common_error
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


ERROR_CHARS = 90     # the error a red gate printed most, cut for a sentence


def _said(counts) -> str:
    """Passed always, then failed, errors and skipped when there are any."""
    t = counts if isinstance(counts, dict) else {}
    return ", ".join(_count(int(t[k]), one, many)
                     for k, one, many in (("passed", "passed", "passed"),
                                          ("failed", "failed", "failed"),
                                          ("errors", "error", "errors"),
                                          ("skipped", "skipped", "skipped"))
                     if isinstance(t.get(k), int) and (t[k] or k == "passed"))


def _checks(facts: dict) -> str:
    """The project's own checks: red first, each with its own counts and the error it printed
    most, then the run's counts, or that no test ran or was counted. A red gate's sentence never
    borrows another gate's numbers, and errors are never left out of it: on 2026-12-09 it
    said "(suite): 40 passed, 1 failed" over the web gate's 40 passes and 22 errors unsaid."""
    gates = facts.get("gates") if isinstance(facts.get("gates"), dict) else {}
    red = [(name, g) for name, g in gates.items()
           if isinstance(g, dict) and str(g.get("result")) == "fail"]
    said = _said(facts.get("tests"))
    if red:
        named = "; ".join(f"{name}: {own}" if (own := _said(g.get("counts"))) else name
                          for name, g in red)
        error = most_common_error(gates)
        if error and len(error) > ERROR_CHARS:
            error = error[:ERROR_CHARS - 1].rstrip() + "…"
        return (f"The project's own checks failed ({named})"
                + (f", most often with {error}" if error else "") + ". Fix that first.")
    counted = [g for g in gates.values() if isinstance(g, dict) and runner_counts(g)]
    if counted and all(g.get("executed_nothing") for g in counted):
        return f"None of the project's tests ran ({said or 'none were found'}), so this run judged nothing."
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
