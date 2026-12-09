"""How a gate ended, said in words, and whether it ended as the record says.

Two readers need the same answer. A night on an unchanged head re-runs the gates and repeats the
standing verdict only when every gate ends as the last run recorded (`runner_recheck.py`). The
session banner opens with the gates that did not pass, because a `fail` whose only cause is a
red suite named no blocker and no finding, and so the banner said nothing about why
(second-brain's record, 2026-12-07: verdict `fail`, no release blocker, suite 1 failed, 22
errors).

Kept free of every other Verdict module: the banner hook imports it under the system Python.
"""
from __future__ import annotations

import re

_ANSI = re.compile(r"\x1b\[[0-9;]*[A-Za-z]")
#: The counts that say a test did not pass, in every dialect facts_suite reads.
BAD = ("failed", "errors")


def _bad(gate: dict) -> int:
    counts = gate.get("counts") if isinstance(gate.get("counts"), dict) else {}
    total = 0
    for key in BAD:
        try:
            total += int(counts.get(key) or 0)
        except (TypeError, ValueError):
            continue
    return total


def plain(text) -> str:
    """A runner's summary line without its colours, on one line."""
    return " ".join(_ANSI.sub("", str(text or "")).split())


def describe(gate: dict) -> str:
    """`pass`, `fail (1 failed, 22 errors)`, `fail (exit 2)` or `could not start (exit 127)`."""
    result = gate.get("result")
    if result == "pass":
        return "pass"
    if result == "unavailable":
        return f"could not start (exit {gate.get('exit_code')})"
    counts = gate.get("counts") if isinstance(gate.get("counts"), dict) else {}
    named = [f"{counts[k]} {k}" for k in BAD if counts.get(k)]
    return f"fail ({', '.join(named)})" if named else f"fail (exit {gate.get('exit_code')})"


def changes(recorded: dict, fresh: dict) -> list[str]:
    """Each gate in `fresh` that did not end as `recorded` says, in words; [] when all did.

    Ended the same: the same result, and, for a gate that did not pass, the same number of
    failed and erroring tests. Counts of a gate that passed both times are not compared: a
    type checker at its baseline passes with 36 errors one night and 35 the next. A gate the
    record has and `fresh` lacks was not re-run, which the caller says; it is not a change.
    """
    recorded = recorded if isinstance(recorded, dict) else {}
    out = []
    for name in sorted(fresh or {}):
        now, before = fresh[name], recorded.get(name)
        if not isinstance(now, dict):
            continue
        if not isinstance(before, dict):
            out.append(f"gate {name} was not in the record and ended {describe(now)}")
            continue
        if before.get("result") != now.get("result") \
                or (now.get("result") != "pass" and _bad(before) != _bad(now)):
            out.append(f"gate {name}: {describe(before)} → {describe(now)}")
    return out


def failing(gates: dict) -> list[str]:
    """`name: summary` for each gate that did not pass: the runner's own summary line, or, with
    none, how the gate ended. A gate that could not start says so before what it printed."""
    out = []
    for name, gate in sorted((gates or {}).items()):
        if not isinstance(gate, dict) or gate.get("result") == "pass":
            continue
        summary = plain(gate.get("summary"))[:120]
        lead = describe(gate) if gate.get("result") == "unavailable" or not summary else ""
        out.append(f"{name}: " + " — ".join(part for part in (lead, summary) if part))
    return out
