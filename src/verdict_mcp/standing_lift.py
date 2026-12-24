"""A standing `fail` that red gates alone made, before the record could say so (SB-F1).

Since 2026-12-09 a local run whose `fail` red gates alone made records what it would have said
with green gates (`last_run.local.verdict_if_green`), and the next run starts from that verdict
once the gates pass again (`standing.standing_verdict`). A record written before then
carries no such marker, and its `fail` stayed for good: a local run keeps a standing `fail`, a
sweep carries it, and a night on an unchanged head repeats it. Measured on a nightly record: a
paid run said `pass with risks`, the next local night went red on a suite an environment limit
broke, the night after measured the same suite green and still wrote `fail`, and every night
since repeated it over green gates. Twice before, only a paid re-baseline had cleared it.

The run history (`runs.jsonl`) says what the marker would have, and this reads it there, only:

- the record's `fail` names no release blocker and no open Blocker, and no run said what it
  would have been with green gates, or that the money rule held it (`held_if_green`);
- the history ends at this record, in a run of `fail` rows that local runs wrote, or sweeps
  carried; a run a model judged in it, or an open Blocker on any of its rows, ends the search;
- the row that turned the record red is a local run that counted failing tests;
- the row before it said `pass`, `pass with risks` or `blocked`, and no `fail` stood behind the
  `blocked`.

The standing verdict is then that one, never above `pass with risks`, because what the local
tier would have added to a `pass` cannot be read back. Under `risk_class: money` or `security`
the money rule first reads the runs that row's commit led to (`lift_standing`): a red night
never ran it, so a proven defect those runs made holds the `fail` and joins the release
blockers, as it does since `finalize_if_green` (VERDICT-F-94).
"""
from __future__ import annotations

import sys
from pathlib import Path

try:
    from .finalize_blockers import stood
    from .finalize_policy import _money_rule, change_lines
    from .hygiene import is_hygiene
    from .local_verdict import counts_measured
    from .profile import ProfileError, risk_class_from
    from .profile import load as load_profile
    from .standing import LIFTABLE
    from .state import is_open, load_runs
except ImportError:  # executed as a bare script
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from finalize_blockers import stood
    from finalize_policy import _money_rule, change_lines
    from hygiene import is_hygiene
    from local_verdict import counts_measured
    from profile import ProfileError, risk_class_from
    from profile import load as load_profile
    from standing import LIFTABLE
    from state import is_open, load_runs

LOCAL = "local:"            # a local run's `model` in its history row


def _blockers_open(row: dict) -> int:
    seen = ((row.get("findings") or {}).get("open_by_severity") or {}) \
        if isinstance(row.get("findings"), dict) else {}
    return int(seen.get("Blocker") or 0) if isinstance(seen, dict) else 0


def gates_only_fail(state: dict | None, rows: list[dict]) -> dict | None:
    """`{verdict, run, after, failed, range}` when the history shows red gates alone made the
    record's standing `fail` and nothing has blocked it since; None when it does not show that."""
    if not isinstance(state, dict) or state.get("verdict") != "fail":
        return None
    last = state.get("last_run") if isinstance(state.get("last_run"), dict) else {}
    local = last.get("local") if isinstance(last.get("local"), dict) else {}
    if "verdict_if_green" in local or "held_if_green" in local or state.get("release_blockers"):
        return None
    if any(is_open(f) and not is_hygiene(f) and str(f.get("severity")) == "Blocker"
           for f in state.get("findings") or [] if isinstance(f, dict)):
        return None
    ordered = sorted((r for r in rows if isinstance(r, dict)), key=lambda r: r["run_number"])
    if not ordered or ordered[-1].get("run_number") != state.get("run_number"):
        return None             # the history does not describe this record
    streak = []
    for row in reversed(ordered):
        if row.get("verdict") != "fail":
            break
        streak.insert(0, row)
    if not streak or len(streak) == len(ordered):
        return None             # never anything but `fail`: no verdict to go back to
    before, first = ordered[-len(streak) - 1], streak[0]
    if stood(before, ordered[:-len(streak) - 1]) == "fail":
        return None             # a run that measured nothing stood between two that are one `fail`
    local_rows = all(str(r.get("model") or "").startswith(LOCAL) or r.get("run_type") == "sweep"
                     for r in streak[1:])
    failed = (first.get("tests") or {}).get("failed") if isinstance(first.get("tests"), dict) else 0
    if not (str(first.get("model") or "").startswith(LOCAL) and local_rows
            and isinstance(failed, int) and failed > 0
            and not any(_blockers_open(r) for r in streak)
            and before.get("verdict") in LIFTABLE):
        return None
    was = str(before["verdict"])
    head, base = last.get("git_sha"), before.get("git_sha")
    return {"verdict": "pass with risks" if was == "pass" else was,
            "run": first["run_number"], "after": before["run_number"], "failed": failed,
            "range": f"{base}..{head}" if base and head else None}


def lift_due(state: dict | None, qa_root, repo, gates: dict) -> str | None:
    """Why a night may not repeat, or a sweep carry, the standing verdict. A `fail`: red gates alone
    made it, every gate passes now, and the local run would lift it (`lift_standing`, the money rule
    included, so a `fail` it holds is not news every night). A `blocked`: a local run counted no
    test, and tests were counted now. None when neither is so."""
    if not isinstance(state, dict) or not gates \
            or any(not isinstance(g, dict) or g.get("result") != "pass" for g in gates.values()):
        return None
    local = (state.get("last_run") or {}).get("local") or {}
    if state.get("verdict") == "blocked" and "verdict_if_measured" in local and counts_measured({"gates": gates}):
        return (f"run {state.get('run_number')} was `blocked` because no test was counted, and tests were "
                "counted now")
    if state.get("verdict") != "fail":
        return None
    try:
        config, _notes = load_profile(qa_root)
    except ProfileError:
        return None             # the money rule cannot be read: the standing verdict stays
    lifted = lift_standing(state, qa_root, repo, config)
    if not lifted or not lifted.get("verdict"):
        return None
    return (f"run {lifted['record']['from_run']}'s `fail` was made by red gates alone, before "
            "the record could say so, and every gate passes now")


def lift_standing(previous: dict | None, qa_root, repo, config: dict) -> dict | None:
    """For a local run whose standing verdict is `fail`: None when the history does not show
    red gates alone made it. Else `{verdict, record, note}` to start from that verdict, or
    `{verdict: None, held, note}` when the money rule holds it (`held`: the release blockers
    it adds)."""
    found = gates_only_fail(previous, load_runs(qa_root)[0])
    if not found:
        return None
    since = f"run {found['after']}'s `{found['verdict']}`"
    record = {"from_run": found["run"], "after_run": found["after"], "to": found["verdict"]}
    risk_class = risk_class_from(config or {}, [])
    base, _, head = str(found["range"] or "").partition("..")
    if risk_class and not (base and base == head):  # at one commit, the runs changed nothing
        in_change = change_lines(repo, found["range"])
        if in_change is None:
            return {"verdict": None, "held": [], "note": (
                f"Run {found['run']}'s `fail` was made by red gates alone, but under risk_class "
                f"{risk_class} a proven defect the runs since {since} made would hold it, and "
                "their range cannot be read here: the `fail` stands.")}
        green = {**previous, "verdict": found["verdict"],
                 "release_blockers": list(previous.get("release_blockers") or [])}
        green.pop("verdict_rule", None)
        _money_rule(green, risk_class, in_change, None)
        if green.get("verdict") == "fail":
            raised = ", ".join(green["verdict_rule"].get("raised_by") or [])
            return {"verdict": None, "held": list(green["release_blockers"]), "note": (
                f"Run {found['run']}'s `fail` was made by red gates alone, and the money rule "
                f"holds it: {raised} proven in the change the runs since {since} made "
                f"(risk_class {risk_class}).")}
    return {"verdict": found["verdict"], "record": record, "note": (
        f"Run {found['run']}'s `fail` was made by red gates alone ({found['failed']} failing "
        f"test(s)), before the record could say so: this run starts from {since}, and its own "
        "gates decide.")}
