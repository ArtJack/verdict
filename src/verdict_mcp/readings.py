"""A database reading is this run's measurement, or it says it was carried.

`verdict-local` and the model-free sweep read code and run the gates. Neither takes a database
reading or calls an MCP tool. A finding an earlier judging run filed keeps that run's readings in
its evidence: a query and what it returned, and sometimes a title that counts the nights the number
held. A local night carries the finding by id and printed all of it as written. So its report said
"TWELFTH CONSECUTIVE UNCHANGED READING" over a Critical whose fix had shipped weeks before, and
quoted a query result that production no longer gave (audit 2026-12-10, SAL-F3; P-64).

The record does not say which run took a reading, so the report cannot name that run. In a run
that took none it says so on each reading line, and it never counts readings: "the Nth consecutive
reading" becomes "a reading carried from an earlier run".
"""
from __future__ import annotations

import re

CARRIED = "carried from an earlier run, not measured this run"
_COUNT_SAYS = "a reading carried from an earlier run"

# A query or a tool call, followed somewhere later on the line by what it gave back.
_QUERY = re.compile(r"\bSELECT\b.{0,300}?\bFROM\b|\bCOUNT\s*\(|\bINSERT\s+INTO\b"
                    r"|\bUPDATE\s+\S+\s+SET\b|\bDELETE\s+FROM\b|\bquery_db\b|\bmcp__\w+", re.I)
_RESULT = re.compile(r"->|→|=>|\breturn(?:s|ed)\b|\b\d+\s+rows?\b", re.I)
# "TWELFTH CONSECUTIVE UNCHANGED READING", "3rd consecutive reading", "second consecutive re-read".
_COUNTED = re.compile(r"\b[\w-]+\s+consecutive\s+(?:unchanged\s+)?(?:readings?|re-?reads?)\b", re.I)


def is_reading(line) -> bool:
    """Does this evidence line state what a query or a tool returned? A code excerpt that quotes
    a query is not a reading: nothing ran it."""
    text = str(line)
    if text.startswith("excerpt:") or "\n" in text:
        return False
    query = _QUERY.search(text)
    return bool(query and _RESULT.search(text, query.end()))


def as_printed(text, took_none: bool, title: bool = False) -> str:
    """How a run prints a carried finding's title or evidence line. `took_none`: the run took no
    reading (a local night, a sweep); otherwise the text is printed as written."""
    text = str(text)
    if not took_none:
        return text
    text = _COUNTED.sub(_COUNT_SAYS, text)
    return text if title or not is_reading(text) else f"_({CARRIED})_ {text}"


def readings_note(findings) -> list:
    """The `not_tested` line naming the open findings whose evidence quotes a reading an earlier
    run took; [] when there are none."""
    ids = [str(f.get("id")) for f in findings or []
           if isinstance(f, dict) and any(is_reading(e) for e in f.get("evidence") or [])]
    if not ids:
        return []
    return [f"{len(ids)} open finding(s) quote database or tool readings an earlier run took "
            f"({', '.join(ids)}); this run took none, so each reading is as that run left it"]
