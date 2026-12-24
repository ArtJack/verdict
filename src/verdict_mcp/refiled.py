"""A finding filed again with a new repro, over an old one that still shows the defect.

A fix can go in at the entrance: the API refuses a negative line now. The repro calls the function behind it
and shows the defect for ever, so an honest `resolved` was refused on every run, and no message named a way out
that worked (review of 2026-12-24). The tester writes a repro of what a caller meets, and it takes the old one's
place when it earns it as any repro does (`replay_measure`): it shows the defect at the commit where the old one
first did, not at HEAD, and three times out of three on each, and it has a word on what is right. One that waits
for the wrong total alone closed a live Critical: a fee charged twice went from 2 to 3, and the total was another
wrong one. Otherwise the old reading stands, and the finding keeps the repro that has shown it.

One filed again as open keeps it too, when the new repro does not show the defect at HEAD and the old one does.
The new one took its place there, and the run after that called the live defect resolved with nothing against it.
"""
from __future__ import annotations

import sys
from pathlib import Path

try:
    from .replay import replay_one, repro_of, same_repro
    from .replay_measure import GONE, SHOWN, _no_word_on_right, measure_findings
    from .state import norm_status
except ImportError:  # executed as a bare script
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from replay import replay_one, repro_of, same_repro
    from replay_measure import GONE, SHOWN, _no_word_on_right, measure_findings
    from state import norm_status


def _why_not(rec: dict, at: str, rows: list[dict], repo: Path) -> str:
    """What a new repro shows instead of the fix, or "". `rows` holds what each of its runs did."""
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
    if not rec.get("shows_fix"):
        return f"settles nothing: {rec.get('unsettled')}"
    was, now = (next((row for row in rows if row.get("ref") == side), {}) for side in ("previous", "HEAD"))
    only_wrong = _no_word_on_right(was, now, repo).removeprefix("it ")
    return only_wrong and f"{only_wrong}. Write one that fails where the defect is and ends 0 where it is not"


def keep_what_shows_it(finding: dict, new: dict, held: dict | None, old: dict | None) -> str:
    """Put the repro that was `held`, and its `old` reading, back on an open finding whose `new` one does not show
    the defect at HEAD where that one does → what to say of it, or ""."""
    old = old or {}
    if new.get("at_head") == SHOWN or old.get("at_head") != SHOWN or old.get("isolated") is False \
            or not same_repro(held, old):
        return ""
    finding.update(repro=held, replay=old)
    return (f"{finding.get('id')}: the repro it was filed again with does not show the defect at HEAD, and its old one "
            "does, so the old one is kept")


def measure_refiled(facts: dict, judgment: dict, previous: dict | None, qa_root: Path,
                    measure=measure_findings, ask=replay_one) -> list[str]:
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
        its_own, rows = f"{fid} (refiled)", []

        def run(*args, rows=rows, **kwargs):
            rows.append(ask(*args, **kwargs))
            return rows[-1]
        records, _notes = measure(
            repo, [{**f, "id": its_own, "status": "open", "replay": None}], at, qa_root,
            str(facts.get("measured_at") or ""), source="finalize", tree=facts.get("tree"),
            head=str((facts.get("last_run") or {}).get("git_sha") or "HEAD"), run=run)
        new = records.get(its_own) or {}
        if why := _why_not(new, at, rows, repo):
            f["repro"], old["refiled"] = prior["repro"], why
            said.append(f"{fid}: the repro filed with its resolution {why}. Its old one still shows the defect at "
                        "HEAD, so the finding stays open")
        else:
            measured[fid] = new
    return said
