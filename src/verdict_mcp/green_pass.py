"""What an unqualified `pass` cannot stand over: a gate that ran and went red, now or before it was
tried again, one that may hide failed tests, a suite that ran no test, a release blocker.

A gate that never *started* has made the run `blocked` since 0.96.4 (`finalize_unstarted.py`). One
that ran and failed did nothing to a `pass`: a judgment said `pass` over "1 failed, 1 passed", the
state was written and the gate exited 0, and it did the same beside the release blocker "refunds
are sent twice, do not ship" (2026-12-22). `pass with risks` and `fail` stay the author's to
choose; this only takes the word that says there is nothing to weigh.

A judging tester is told and mends its own judgment (`validate`). A run nobody judges, a local
night or a sweep, cannot, and a refused night is a lost one: its `pass` becomes `pass with risks`
(`cap_unjudged`).
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

try:
    from .facts_suite import runner_counts
    from .finalize_unstarted import after
    from .gate_outcome import describe
except ImportError:  # executed as a bare script
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from facts_suite import runner_counts
    from finalize_unstarted import after
    from gate_outcome import describe

RULE = "a pass has nothing against it"
# `["none"]` is how a tester says the list is empty.
_NOTHING = re.compile(r"^\W*(?:none|n/?a|no (?:release )?blockers?)?\W*$", re.IGNORECASE)


def against_pass(state: dict) -> list[str]:
    """Every measured or written fact in this state that an unqualified `pass` contradicts."""
    gates = {name: g for name, g in (state.get("gates") or {}).items() if isinstance(g, dict)} \
        if isinstance(state.get("gates"), dict) else {}
    out = [f"gate {name} went red: {describe(g)}" for name, g in sorted(gates.items())
           if g.get("result") == "fail"]
    out += [f"gate {name} was red at first: {g['failed_first']}" for name, g in sorted(gates.items())
            if g.get("failed_first")]
    out += [f"gate {name} may hide failed tests: {g['exit_unsure']}" for name, g in sorted(gates.items())
            if g.get("exit_unsure")]
    counted = {name: g for name, g in gates.items() if runner_counts(g)}
    if counted and all(g.get("executed_nothing") for g in counted.values()):
        out += [f"gate {name} ran no test: {g['executed_nothing']}" for name, g in sorted(counted.items())]
    blockers = [str(b) for b in state.get("release_blockers") or [] if not _NOTHING.match(str(b))]
    if blockers:
        out.append(f"release_blockers names {len(blockers)}: {'; '.join(blockers)[:200]}")
    return out


def refused_pass(state: dict) -> list[str]:
    """What the validator tells the author of a `pass` that something stands against."""
    against = against_pass(state) if state.get("verdict") == "pass" else []
    return ["verdict is `pass`, but " + "; ".join(against) + " — say `fail`, or `pass with risks` "
            "with the reason it does not block, or take the blocker off the list"] if against else []


def cap_unjudged(state: dict, overruled: dict) -> list[str]:
    """`gate_policy`'s last rule: a `pass` no tester signed, over any of these, is `pass with
    risks`. `overruled` is `_overruled(state, judgment)`, taken by the caller."""
    unjudged = state.get("run_type") == "sweep" \
        or str((state.get("last_run") or {}).get("engine") or "") == "verdict-local"
    if state.get("verdict") != "pass" or not unjudged or not (against := against_pass(state)):
        return []
    state["verdict"] = "pass with risks"
    state["verdict_rule"] = {"rule": RULE, **overruled, "reason": "; ".join(against), **after(state)}
    return [f"verdict lowered from 'pass' to 'pass with risks': {'; '.join(against)}"]
