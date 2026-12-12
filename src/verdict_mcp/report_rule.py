"""The report's `> Set by the harness` line: the rule that set the verdict, what the judgment
said, and why.

Split out of `report_render.py` as a pure move, so the line can grow without that file growing.
A rule that set the verdict over another keeps the other's record under `after`, and the line
says so: until 2026-12-12 a `fail` the contract dispute rule lowered and the money rule raised
back read as capped by the hygiene scan, which had filed nothing (VERDICT-F-91).
"""
from __future__ import annotations

DISPUTE = "contract dispute"


def _detail(rule: dict) -> str:
    """Why the rule acted: its reason, the findings that raised the verdict, or the ones the
    contract dispute rule capped."""
    if rule.get("reason"):
        return str(rule["reason"])
    if rule.get("raised_by"):
        return ", ".join(str(x) for x in rule["raised_by"])
    if rule.get("capped"):
        return (", ".join(str(x) for x in rule["capped"]) + " filed as a contract dispute, the "
                "fix failing tests that pass at HEAD")
    return ""


def _said(rule: dict) -> str:
    """What the judgment said, and what came between it and this rule."""
    after = rule.get("after") if isinstance(rule.get("after"), dict) else None
    if after:
        return f"{_said(after)}, which the {after.get('rule')} rule made `{rule.get('was')}`"
    said = rule.get("judgment_said")    # the judgment's word when a cap stood between
    if said:
        return (f"`{said}`, capped at `{rule.get('was')}` over an open finding the hygiene scan "
                "filed")
    return f"`{rule.get('was')}`"


def rule_lines(state: dict) -> list[str]:
    """The line and its blank, or [] when no rule of `gate_policy` set the verdict."""
    rule = state.get("verdict_rule") if isinstance(state.get("verdict_rule"), dict) else None
    if not rule:
        return []
    out = [f"> Set by the harness ({rule.get('rule')}): the judgment said {_said(rule)}; "
           f"{_detail(rule)}."]
    after = rule.get("after") if isinstance(rule.get("after"), dict) else None
    if after:
        out.append(f"> The {after.get('rule')} rule, before it: {_detail(after)}.")
    return out + [""]
