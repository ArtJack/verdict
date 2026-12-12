"""A night on an unchanged head: the gates run again before the standing verdict is repeated.

The exact-sha skip repeated the last verdict and ran nothing, so it could not see what changes
without a commit: a test that fails after a date, a fixture's certificate that expires, a
dependency resolved afresh. Measured on the nightly logs, 2026-12-05 to 12-07: Sales, IFTA and
second-brain each repeated a standing `fail` three nights running, "no news — HEAD unchanged,
nothing ran", and no night could have told a suite that broke on its own from one that stayed
as it was. A night under the sweep (`--skip-unless-drift`, which every `--on-drift` night is)
already runs the suite whenever HEAD moves; on an unchanged head it now runs the profile's gates
too, with the same code and in the same box (`verdict-facts --gates-only`), and repeats the
standing verdict only when every gate ended as the record says. Any difference runs the night
the way a moved head does.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

try:
    from .gate_outcome import changes, describe
    from .runner_sweep import _harness
    from .standing_lift import lift_due
except ImportError:  # executed as a bare script
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from gate_outcome import changes, describe
    from runner_sweep import _harness
    from standing_lift import lift_due


def recheck(repo, qa_root) -> tuple[list[str] | None, str]:
    """(differences, detail). [] = every gate ended as the record says, and `detail` lists
    them; a list = what differs; None = no re-check was made, and `detail` says why."""
    try:
        state = json.loads((Path(qa_root) / "state.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None, "the record could not be read"
    proc = _harness("facts", "--gates-only", "--repo", str(repo), "--qa-root", str(qa_root))
    if proc.returncode != 0:
        tail = (proc.stderr or "").strip().splitlines()[-1:]
        return None, (f"verdict-facts --gates-only exited {proc.returncode}"
                      + (f": {tail[0][:200]}" if tail else ""))
    try:
        fresh = json.loads(proc.stdout).get("gates")
    except (ValueError, AttributeError):
        return None, "verdict-facts --gates-only printed no result this runner could read"
    if not isinstance(fresh, dict) or not fresh:
        return None, "the profile names no gate, so there was nothing to run again"
    recorded = state.get("gates") if isinstance(state, dict) and isinstance(
        state.get("gates"), dict) else {}
    detail = " · ".join(f"{name} {describe(g)}" for name, g in sorted(fresh.items()))
    unrun = sorted(set(recorded) - set(fresh))
    if unrun:
        detail += (f" · not run again: {', '.join(unrun)} (the record has it and the profile "
                   "does not name it)")
    # Ended as recorded, and still news: a `fail` red gates alone made, which the record could
    # not say, is not repeated over gates that pass (standing_lift.py, SB-F1).
    due = lift_due(state, qa_root, repo, fresh)
    return changes(recorded, fresh) or ([due] if due else []), detail


def settle(repo, qa_root, run_number) -> tuple[bool, str]:
    """Whether an unchanged night may repeat the standing verdict, and how its `no news` line
    ends. A gate that did not end as recorded is news, said on stdout where the nightly reads
    it, and the night then runs the way a moved HEAD does."""
    differences, detail = recheck(repo, qa_root)
    if differences:
        said = "; ".join(differences)
        print(f"verdict-run: HEAD unchanged, but the gates did not end as run {run_number} "
              f"recorded — {said} — so the night runs as it would on a moved HEAD",
              file=sys.stderr)
        print(f"verdict-run: news — HEAD unchanged since run {run_number}, and {said}")
        return False, said
    if differences is None:
        print(f"verdict-run: the gates were NOT run again — {detail}", file=sys.stderr)
        return True, (f"the gates were NOT run again ({detail}): the standing verdict is "
                      "repeated unmeasured")
    return True, f"the gates ran again and ended as run {run_number} recorded ({detail})"
