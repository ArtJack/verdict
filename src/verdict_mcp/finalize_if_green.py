"""The verdict a red night's `fail` would have had with green gates, read by the money rule
before the next night may start from it (VERDICT-F-94).

When red gates alone made a local run's `fail`, the local tier records what the run would have
said with green gates (`last_run.local.verdict_if_green`), and the next run starts from that
verdict if its own gates pass (`local_verdict.standing_verdict`). The local tier counts it
before finalize's rules run, and over a `fail` the money rule does not run at all. So under
`risk_class: money` a proven defect the change made, on a night the suite went red, never
blocked: the next night's range no longer held the defect, and the fail was lifted away.

A local run over a suite that ran no test is `blocked`, and keeps the verdict beneath the block the
same way (`last_run.local.verdict_if_measured`). It is read here for the same reason.
"""
from __future__ import annotations

FLIPPED_BY = ("pass", "pass with risks")    # what the money rule reads; it never acts on `blocked`
UNDER = {"fail": "verdict_if_green", "blocked": "verdict_if_measured"}


def hold_if_green(state: dict, money) -> list[str]:
    """Run `money` — the money rule, bound to this run's range — on the green verdict as if it
    were the run's. If it would fail, the green verdict goes from the record and the proven
    defects join the release blockers now, so the next run starts from the `fail`. Under
    `held_if_green` the record keeps which verdict went and which findings held it.

    `money(green_state) -> notes` may set the copy's verdict, blockers and rule; it changes
    nothing else in it, so a shallow copy keeps the run's own record as it was."""
    last_run = state.get("last_run") if isinstance(state.get("last_run"), dict) else {}
    local = last_run.get("local") if isinstance(last_run.get("local"), dict) else None
    verdict = str(state.get("verdict"))
    key = UNDER.get(verdict)
    if_green = (local or {}).get(key)
    if if_green not in FLIPPED_BY:
        return []
    green = {**state, "verdict": if_green,
             "release_blockers": list(state.get("release_blockers") or [])}
    green.pop("verdict_rule", None)
    money(green)
    if green.get("verdict") != "fail":
        return []
    rule = green.get("verdict_rule") if isinstance(green.get("verdict_rule"), dict) else {}
    raised = [str(x) for x in rule.get("raised_by") or []]
    state["release_blockers"] = green["release_blockers"]
    kept = {k: v for k, v in local.items() if k != key}
    if verdict == "blocked":
        kept[key] = "fail"              # the block goes when a suite runs, and this is under it
    state["last_run"] = {**last_run, "local": {**kept, "held_if_green": {
        "was": if_green, "rule": rule.get("rule"), "raised_by": raised}}}
    return [("verdict stays 'fail' with green gates too" if verdict == "fail" else
             "verdict under the 'blocked' is 'fail'") + f": {rule.get('rule')}, and "
            f"{', '.join(raised)} proven in the change — the next run starts from the fail, "
            f"not from {if_green!r}"]
