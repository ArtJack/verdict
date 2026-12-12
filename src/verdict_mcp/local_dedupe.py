"""One defect, one finding: a second claim at the line a finding of this run already cites.

The harness knows a finding by its cited path and its title (`finalize_ids.finding_hash`), so two
readings of one defect under two titles were two findings. On 2026-12-11 a local gate filed F-1
and F-2 on one web project, both at the same line of one route file: the same off-by-one in a
length check, read once in the function and once more in the markup excerpt beside it. A reader
of the report counts two defects where the code has one.

So a claim this run makes at a line it already filed a finding for, with the same
classification, is folded into that finding: its evidence is added there, with the second
title, and no second file is written. A proven claim is never folded into an unproven finding:
the proof would be lost under a hypothesis, so it is filed on its own.
"""
from __future__ import annotations

import re

try:
    from .finalize_ids import finding_hash
except ImportError:  # executed as a bare script
    from finalize_ids import finding_hash

# `path:line` at the start of an evidence line: how every finding this engine files cites its
# site (the counterfactual's own line, when there is one, comes first and says COUNTERFACTUAL).
_SITE = re.compile(r"^(?P<path>[^\s:]+\.[A-Za-z0-9]{1,6}):(?P<line>\d+)\b")


def cited_site(finding: dict) -> tuple | None:
    """(path, line) of the first evidence line that starts with one, or None."""
    for line in finding.get("evidence") or []:
        m = _SITE.match(str(line))
        if m:
            return m.group("path"), int(m.group("line"))
    return None


def same_defect(entry: dict, filed: list, keep_id: bool = False) -> dict | None:
    """The finding this run already filed at `entry`'s cited line, with its classification, or
    None. A finding that keeps an earlier id (a regression) is never folded into a new one."""
    site = cited_site(entry)
    if keep_id or site is None:
        return None
    for f in filed:
        if cited_site(f) != site or f.get("failure_classification") != entry.get(
                "failure_classification"):
            continue
        if entry.get("confidence") == "proven" and f.get("confidence") != "proven":
            return None
        return f
    return None


def also_claimed(twin: dict, entry: dict) -> list:
    """The twin's evidence with what a folded claim adds: its own lines the twin does not carry
    yet, after its title when that is not the twin's (the same identity adds no title)."""
    have = list(twin.get("evidence") or [])
    extra = ([f"the same line, read again: {entry.get('title')}"]
             if finding_hash(entry) != finding_hash(twin) else [])
    extra += [e for e in entry.get("evidence") or [] if e not in have]
    return have + extra


def add_lead(leads: list, lead: dict) -> bool:
    """Add a lead unless one of this run already names its line: in a project with a record, an
    unproven claim is a lead rather than a finding, and one defect is one lead too. True when
    added."""
    site = (lead.get("path"), lead.get("line"))
    if any((have.get("path"), have.get("line")) == site for have in leads):
        return False
    leads.append(lead)
    return True
