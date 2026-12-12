"""A gate that never started: the run is `blocked`, whatever the judgment said.

A gate whose command could not start measured the environment, not the code
(`facts_suite.start_failure`): a missing interpreter, a tool not on the path, a resolver that
could not reach the network. Recording it as `unavailable` instead of `fail` stopped it reading
as a red suite (2026-10-15), but nothing stopped the verdict reading as a measured one. On
2026-12-10 a branch gate's suite never started inside the box, and the run went on to a verdict
over a suite nobody had run (VERDICT-F-93). The contract already says it: a gate the
environment kept from running is `blocked`, never green or red on that basis.

So a `pass` or `pass with risks` over a gate that never started becomes `blocked`. A `fail` is
left alone: it rests on a defect a finding names, or on a gate that ran and went red, and
neither needs the missing gate. A `blocked` already says it.

Kept out of `finalize_policy.py` because it is a rule of its own, read by the local tier too:
the next local run lifts this block when the gate starts (`local_verdict.standing_verdict`),
because a gate that could not start is a measurement, and a measurement can be taken again.
It also holds `after`, with which every rule that sets the verdict keeps the record of a rule
that set it first (VERDICT-F-91).
"""
from __future__ import annotations

#: The `verdict_rule.rule` this module writes, and the one `standing_verdict` lifts.
RULE = "a gate that never started"


def after(state: dict) -> dict:
    """`{"after": <the rule that set the verdict first>}`, or {} when none did: a rule that sets
    the verdict over another keeps the other's record. Before, the money rule replaced the
    contract dispute's, and the report blamed the hygiene scan for the verdict the dispute had
    lowered (VERDICT-F-91)."""
    earlier = state.get("verdict_rule")
    return {"after": earlier} if isinstance(earlier, dict) else {}


def never_started(state: dict) -> list[tuple[str, str]]:
    """`(name, why)` for every gate in the state that could not start."""
    gates = state.get("gates") if isinstance(state.get("gates"), dict) else {}
    return [(name, str(g.get("unavailable") or "the command could not start").split(" — ")[0])
            for name, g in sorted(gates.items())
            if isinstance(g, dict) and g.get("result") == "unavailable"]


def block_unstarted(state: dict, overruled: dict) -> list[str]:
    """Rule 4 of `gate_policy`: a `pass` or `pass with risks` over a gate that never started is
    `blocked`. `overruled` is `_overruled(state, judgment)`, taken by the caller."""
    idle = never_started(state)
    if not idle or state.get("verdict") not in ("pass", "pass with risks"):
        return []
    was = overruled.get("was")
    reason = ("; ".join(f"gate {name} never started: {why}" for name, why in idle)
              + f" — nothing {'it checks' if len(idle) == 1 else 'they check'} was measured")
    state["verdict"] = "blocked"
    state["verdict_rule"] = {"rule": RULE, **overruled, "reason": reason, **after(state)}
    return [f"verdict lowered from {was!r} to 'blocked': {reason}"]
