"""The report's `> Set by the harness` line: the rule that set the verdict, what the judgment
said, and why.

Split out of `report_render.py` as a pure move, so the line can grow without that file growing.
"""
from __future__ import annotations


def rule_lines(state: dict) -> list[str]:
    """The line and its blank, or [] when no rule of `gate_policy` set the verdict."""
    rule = state.get("verdict_rule") if isinstance(state.get("verdict_rule"), dict) else None
    if not rule:
        return []
    detail = rule.get("reason") or ", ".join(rule.get("raised_by") or [])
    said = rule.get("judgment_said")    # the judgment's word when a cap stood between
    quoted = (f"`{said}`, capped at `{rule.get('was')}` over an open finding the hygiene "
              "scan filed" if said else f"`{rule.get('was')}`")
    return [f"> Set by the harness ({rule.get('rule')}): the judgment said {quoted}; "
            f"{detail}.", ""]
