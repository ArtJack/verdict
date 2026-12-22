"""The replay inside a run: each open finding's `repro` on a fresh checkout of HEAD and of the
previous commit, for `verdict-facts` and `verdict-finalize`.

Split out of replay.py as a pure move: the block below is byte-identical to what it was there.
"""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path

try:
    from .replay import (REPLAYS_FILE, _fresh_checkout, _remove_checkout, major_first, replay_one,
                         replayable, repro_of)
except ImportError:  # executed as a bare script
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from replay import (REPLAYS_FILE, _fresh_checkout, _remove_checkout, major_first, replay_one,
                        replayable, repro_of)

MEASURE_MAX_FINDINGS = 12
MEASURE_TIMEOUT_S = 180
MEASURE_BUDGET_S = 600


def measure_findings(repo: Path, findings, previous_sha: str | None, qa_root: Path,
                     measured_at: str, timeout: int = MEASURE_TIMEOUT_S,
                     cap: int = MEASURE_MAX_FINDINGS, source: str = "facts",
                     refs: tuple = ("HEAD", "previous"),
                     budget: int = MEASURE_BUDGET_S) -> tuple[dict, list[str]]:
    """Run each open finding's `repro` (Major+ first, 0.93.0) on a fresh worktree at HEAD and,
    when the record names one, at the previous commit → ({finding id: record}, notes).

    The `verification_test` shape, applied to the command a finding carries: a
    reproduction at the previous commit and none at HEAD is a fix the harness watched;
    a reproduction at HEAD is a defect still there, whatever a judgment says. Every row
    also goes to `replays.jsonl`, so the gate shows the latest reading per finding.
    """
    notes: list[str] = []
    todo = major_first(f for f in findings or [] if replayable(f))
    if not todo:
        return {}, notes
    if len(todo) > cap:
        notes.append(f"replay capped at {cap} of {len(todo)} open findings with a repro (Major+ first)")
        todo = todo[:cap]
    want_previous = "previous" in refs and bool(previous_sha)
    records: dict = {str(f.get("id")): {"command": repro_of(f)["command"],
                                         "previous_sha": previous_sha if want_previous else None,
                                         "at_head": "unavailable",
                                         "at_previous": "unavailable" if want_previous else None}
                     for f in todo}
    rows, started, over_budget = [], time.monotonic(), set()
    # The previous commit first, HEAD last: the gate reads the latest row per finding.
    for ref, key in ((previous_sha, "at_previous"), ("HEAD", "at_head")):
        if key == "at_previous" and not want_previous:
            continue
        scratch, sha, problem = _fresh_checkout(repo, ref)
        if scratch is None:
            notes.append(f"replay at {'HEAD' if ref == 'HEAD' else ref[:7]}: {problem}")
            continue
        try:
            for f in todo:
                if time.monotonic() - started > budget:
                    over_budget.add(str(f.get("id")))
                    continue
                row = replay_one(f, repo, scratch, qa_root, timeout, unattended=True)
                row.update(at=measured_at, checkout=sha, scratch=str(scratch), source=source,
                           ref="HEAD" if ref == "HEAD" else "previous")
                rows.append(row)
                rec = records[str(f.get("id"))]
                rec[key] = row["result"]
                rec[f"checks_{'head' if key == 'at_head' else 'previous'}"] = row["checks"]
                if row.get("isolated") is False:
                    rec["isolated"] = False
        finally:
            _remove_checkout(repo, scratch)
    if rows:
        with (Path(qa_root) / REPLAYS_FILE).open("a", encoding="utf-8") as handle:
            for row in rows:      # the previous commit's row first: the gate reads the last
                handle.write(json.dumps(row, sort_keys=True) + "\n")
    if over_budget:
        notes.append(f"replay stopped at its {budget}s budget: {len(over_budget)} finding(s) "
                     f"not measured at every commit ({', '.join(sorted(over_budget)[:5])})")
    heads = [r["at_head"] for r in records.values()]
    notes.append(f"replay: {len(records)} open finding(s) measured at HEAD"
                 + (f" and {previous_sha[:7]}" if want_previous else "")
                 + f" — {heads.count('reproduced')} reproduced, "
                 f"{heads.count('not reproduced')} not reproduced, "
                 f"{heads.count('could not run')} could not run")
    return records, notes
