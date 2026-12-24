"""A finding called resolved with a new repro, over an old one that still shows the defect.

A fix can go in at the entrance: the API refuses a negative line now. The repro calls the function behind it
and shows the defect for ever, so an honest `resolved` was refused on every run, and no message named a way out
that worked (review of 2026-12-24). The tester writes a repro of what a caller meets, and it takes the old one's
place when it earns it as any repro does (`replay_measure`): it shows the defect at the commit where the old one
first did, not at HEAD, and three times out of three on each. Otherwise the old reading stands, and the finding
keeps the repro that has shown it.
"""
from __future__ import annotations

import sys
from pathlib import Path

try:
    from .replay import repro_of, same_repro
    from .replay_measure import GONE, SHOWN, measure_findings
    from .state import norm_status
except ImportError:  # executed as a bare script
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from replay import repro_of, same_repro
    from replay_measure import GONE, SHOWN, measure_findings
    from state import norm_status


def _why_not(rec: dict, at: str) -> str:
    """What a new repro shows instead of the fix, or ""."""
    then, now = rec.get("at_previous"), rec.get("at_head")
    if not at or then is None:
        return "has no earlier commit to be asked at"
    if then != SHOWN:
        return f"{'does not show the defect' if then == GONE else 'could not run'} at {at[:7]}, where this finding " \
               "stood open"
    if now != GONE:
        return "shows the defect at HEAD too" if now == SHOWN else "could not run at HEAD"
    if rec.get("isolated") is False:
        return "ran the checkout it was taken from, and not the fresh one"
    return "" if rec.get("shows_fix") else f"settles nothing: {rec.get('unsettled')}"


def measure_refiled(facts: dict, judgment: dict, previous: dict | None, qa_root: Path,
                    measure=measure_findings) -> list[str]:
    """Ask each new repro that came with such a resolution, and put its reading in the old one's place in `facts`,
    or the old repro back on the finding → what to say of those that did not earn it. Its rows in the ledger carry
    an id of their own: the gate shows the last one of a finding, and that is the old repro's while it stays open."""
    repo, measured = Path(str(facts.get("repo") or "/nowhere")), facts.get("replay")
    held = {str(f.get("id")): f for f in (previous or {}).get("findings") or [] if isinstance(f, dict)}
    said = []
    for f in judgment.get("findings") or [] if isinstance(measured, dict) and repo.is_dir() else []:
        fid = str(f.get("id"))
        old, prior = measured.get(fid) or {}, held.get(fid) or {}
        if norm_status(f.get("status")) != "resolved" or old.get("at_head") != SHOWN or old.get("isolated") is False \
                or not repro_of(f) or same_repro(f["repro"], old) or not same_repro(prior.get("repro"), old):
            continue
        at = str(old.get("showed_at") or old.get("previous_sha") or "")
        its_own = f"{fid} (refiled)"
        records, _notes = measure(
            repo, [{**f, "id": its_own, "status": "open", "replay": None}], at, qa_root,
            str(facts.get("measured_at") or ""), source="finalize", tree=facts.get("tree"),
            head=str((facts.get("last_run") or {}).get("git_sha") or "HEAD"))
        new = records.get(its_own) or {}
        if why := _why_not(new, at):
            f["repro"], old["refiled"] = prior["repro"], why
            said.append(f"{fid}: the repro filed with its resolution {why}. Its old one still shows the defect at "
                        "HEAD, so the finding stays open")
        else:
            measured[fid] = new
    return said
