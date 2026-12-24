"""The gate's policy: which changed lines a finding sits on, what blocks a merge, the
severity cap, and a contract dispute the tester raised.

Split out of harness.py by the structure pass (2026-11-15) as a pure move: every block below
is byte-identical to what it was there, and harness.py imports back what its callers use.
"""
from __future__ import annotations

import posixpath
import sys
from pathlib import Path

try:
    from .finalize_blockers import about, cap_outgrown, hold_blockers, still_blocking
    from .finalize_if_green import hold_if_green
    from .finalize_unstarted import after, block_unstarted
    from .green_pass import cap_unjudged
    from .hygiene import is_hygiene
    from .anchors import file_bytes, line_sha
    from .profile import RISK_CLASSES
    from .state import is_open
    from .harness_common import _git
except ImportError:  # executed as a bare script
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from finalize_blockers import about, cap_outgrown, hold_blockers, still_blocking
    from finalize_if_green import hold_if_green
    from finalize_unstarted import after, block_unstarted
    from green_pass import cap_unjudged
    from hygiene import is_hygiene
    from anchors import file_bytes, line_sha
    from profile import RISK_CLASSES
    from state import is_open
    from harness_common import _git


_MINOR_OR_WORSE = ("Blocker", "Critical", "Major", "Minor")


def change_lines(repo, sha_range, at: str = "HEAD", work: dict | None = None):
    """`(path, line) -> bool`: whether `git blame` at `at`, the commit that was measured,
    attributes the line to a commit in `sha_range` — the change under review, told from the
    tree. `work` is the uncommitted work that was measured with it (`tree_state.work`): it is the
    change's too, and so is a commit that has got it since. None when there is neither a commit in
    the range nor such work, because then nothing can be told apart."""
    if not repo:
        return None
    commits = set((_git(["rev-list", str(sha_range)], repo) or "").split()) if sha_range else set()
    if not commits and not work:
        return None
    if work:
        commits |= {_NOBODYS, *(_git(["rev-list", f"{work['since']}..HEAD"], repo) or "").split()}
    return _ChangeLines(Path(repo), at, commits, set(work["files"] if work else ()))


_NOBODYS = "0" * 40             # the commit `git blame` gives a line nobody has committed


def _name(path) -> str:
    """A path as git spells it: evidence may say `./src/pay.py`."""
    return posixpath.normpath(str(path).replace("\\", "/"))


class _ChangeLines:
    """Which lines the change under review wrote, and where a line a finding cited earlier is now.

    A file that held uncommitted work is read as it stands in the checkout, every other one at the
    commit that was measured. Asked of the commit, a new line that reads like an old one,
    `    return n`, was the old one; and an old finding whose line was rewritten long ago counted
    as the change's, for a comment somebody had not committed (2026-12-22)."""

    def __init__(self, repo: Path, at: str, commits: set, loose: set):
        self.repo, self.at, self.commits, self.loose = repo, at, commits, loose
        self.owners: dict = {}
        self.texts: dict = {}

    def __call__(self, path, line) -> bool:
        key = _name(path)
        if key not in self.owners:
            out = _git(["blame", "-w", "-M", "-C", "--line-porcelain", *([] if key in self.loose else [self.at]),
                        "--", key], self.repo)
            lines = {}
            for row in (out or "").splitlines():
                parts = row.split(" ")
                if len(parts) >= 3 and len(parts[0]) == 40 and parts[2].isdigit():
                    lines[int(parts[2])] = parts[0]
            self.owners[key] = lines
        # No commit knows a new file, so blame says nothing of it: all of it is the change's.
        unknown = _NOBODYS if key in self.loose and not self.owners[key] else None
        try:
            return self.owners[key].get(int(line), unknown) in self.commits
        except (TypeError, ValueError):
            return False

    def now(self, anchor: dict):
        """The line an anchor stands on now: the number it was filed with while the same text is
        still there, else the nearest line that has it, else None."""
        path, want = _name(anchor["path"]), anchor.get("line_sha")
        if path not in self.texts:
            data = file_bytes(self.repo, path, None if path in self.loose else self.at)
            self.texts[path] = [line_sha(t) for t in (data or b"").splitlines()]
        try:
            n = int(anchor["line"])
        except (TypeError, ValueError):
            return None
        have = self.texts[path]
        if not want or (1 <= n <= len(have) and have[n - 1] == want):
            return n
        return min((i + 1 for i, sha in enumerate(have) if sha == want), key=lambda i: abs(i - n),
                   default=None)


def _cited_lines(finding: dict, in_change) -> list[tuple]:
    """`(path, line)` for every line a finding cites that is still there, as it is numbered
    now. The rules below asked blame about the number the finding was *filed* with: a helper
    added at the top of a file made a year-old defect "proven in the change" (2026-12-22; on one
    real record 47 of 71 cited lines had moved)."""
    out = []
    for a in finding.get("anchors") or []:
        if isinstance(a, dict) and a.get("path") and a.get("line"):
            line = in_change.now(a) if hasattr(in_change, "now") else a["line"]
            if line is not None:
                out.append((a["path"], line))
    return out


def _overruled(state: dict, judgment: dict | None) -> dict:
    """What a rule overrules, for `verdict_rule`: the verdict it found (`was`) and, when that is
    not the judgment's own word, the judgment's (`judgment_said`). Before these rules run,
    `merge_judgment` caps a judged `pass` at `pass with risks` over an open Critical the hygiene
    scan filed, and the report quoted that capped value as what the judgment said."""
    was = state.get("verdict")
    said = judgment.get("verdict") if isinstance(judgment, dict) else None
    return {"was": was, "judgment_said": said} if said and said != was else {"was": was}


def gate_policy(state: dict, bill: dict | None, risk_class: str | None = None,
                in_change=None, judgment: dict | None = None,
                contract_rule: bool = True, previous: dict | None = None,
                rows: list | None = None) -> list[str]:
    """The verdict rules a judgment cannot talk its way past → what each did, for the run.

    1. **One model.** A tester whose own transcript answers on more than one model did not
       run on the model it was launched on, and its verdict is nobody's: `blocked`, with the
       models named. On 2026-10-12 the provider's safety filter stopped two responses of a
       security gate, the CLI carried on with another model and said nothing, and only the
       eval's watcher noticed.
    2. **A proven defect the change made blocks a money or security gate.** Under
       `risk_class: money` or `security`, an open, tester-filed finding that is `proven`, a
       `REAL_DEFECT`, Minor or worse, *and* cites a line `git blame` attributes to the gate's
       range (`in_change`), or uncommitted work measured with it, makes the verdict `fail` and
       joins the release blockers. Measured
       on the 2026-10 money key: the tester located the right defect, proved it and returned
       `pass with risks` five times in nineteen, and three times in six on fresh positives.
       Unscoped, the rule also blocked three of eight clean changes for defects that were
       already there; scoped to the change it is what Phase 2b measures. No range and no
       uncommitted work, no rule: a defect the change made cannot be told from one it found.
        3. **A fix that fails the project's own green tests is a contract dispute, not a
       blocker.** A finding whose counterfactual broke tests that pass at HEAD
       (`fix_breaks_tests` > 0) is marked `contract_dispute`, capped at Major, taken out of
       the release blockers, and a question is parked for the maintainer: the tests are
       evidence of intent, and a documented-versus-tested disagreement is theirs to settle.
       If the judgment's `fail` rested on it alone, the verdict becomes `pass with risks`; never
       over a gate that went red, which is a cause of its own (VERDICT-F-95).
       Inside a money or security gate's own range the money rule keeps precedence: a defect
       the change made is judged as the change, not as the project's contract. On
       2026-10-17 django-oscar's baseline said `fail` on a Critical that 22 green tests
       assert the other way and the tracker had tuned on purpose; `profile.md` turns the rule
       off with `contract_rule: off`.
    4. **A gate that never started blocks a green verdict** (`finalize_unstarted.py`): a
       `pass` or `pass with risks` over a gate the environment kept from running is
       `blocked`. After the money rule, so a `fail` it raised stands.
    5. **A `pass` nobody judged has nothing against it** (`green_pass.py`): over a red gate, a
       suite that ran no test or a release blocker, a local night's `pass` or a sweep's is
       `pass with risks`. A tester's is refused by the validator instead: it can mend its own.

    6. **A release blocker nobody re-read still blocks** (`finalize_blockers.py`): the last run's
       blocker, when its finding is open and this run never named it, is carried with the
       `fail` it stood behind, also when a `blocked` run came between. And a `pass` over a
       Critical whose acceptance no longer holds is `pass with risks`. Read before the others,
       so they see it.

    Between rules 2 and 4 the money rule also reads the verdict a red-gates `fail` recorded for
    green gates (`finalize_if_green.py`, VERDICT-F-94). A rule that sets the verdict over one
    that set it first keeps that one's record under `after` (VERDICT-F-91).
    """
    # Before the rule that returns: a run nobody signs still carries what blocked the last one.
    notes = hold_blockers(state, previous, _overruled(state, judgment), rows)
    models = {str(m): int(n) for m, n in ((bill or {}).get("models") or {}).items() if m}
    if len(models) > 1:
        reason = ("the tester answered on more than one model ("
                  + ", ".join(f"{m} ×{n}" for m, n in sorted(models.items())) + ")")
        state["verdict_rule"] = {"rule": "one model", **_overruled(state, judgment),
                                 "reason": reason, **after(state)}
        state["verdict"] = "blocked"
        return [*notes, f"verdict blocked: {reason} — no verdict is signed by a model nobody chose"]
    notes += cap_outgrown(state, _overruled(state, judgment))
    if contract_rule:
        notes.extend(_contract_dispute(state, in_change, judgment))
    notes.extend(_money_rule(state, risk_class, in_change, judgment))
    notes.extend(hold_if_green(state, lambda green: _money_rule(green, risk_class, in_change,
                                                                None)))
    notes.extend(block_unstarted(state, _overruled(state, judgment)))
    notes.extend(cap_unjudged(state, _overruled(state, judgment)))
    return notes


def _money_rule(state: dict, risk_class: str | None, in_change, judgment: dict | None) -> list[str]:
    """Rule 2 of `gate_policy`: a proven defect the change made blocks a money or security gate."""
    if risk_class not in RISK_CLASSES or state.get("verdict") not in ("pass", "pass with risks"):
        return []
    if in_change is None:
        return [f"risk_class {risk_class}: no gate range, so a defect the change made "
                "cannot be told from one it found — the judgment's verdict stands"]
    proven, gone = [], []
    for f in state.get("findings") or []:
        if not (is_open(f) and not is_hygiene(f)
                and str(f.get("confidence") or "") == "proven"
                and str(f.get("failure_classification") or "") == "REAL_DEFECT"
                and str(f.get("severity") or "") in _MINOR_OR_WORSE):
            continue
        cited = _cited_lines(f, in_change)
        if any(in_change(path, line) for path, line in cited):
            proven.append(f)
        elif not cited and any(isinstance(a, dict) and a.get("line") for a in f.get("anchors") or []):
            gone.append(str(f.get("id")))
    unplaced = [f"risk_class {risk_class}: the code {', '.join(gone)} cite{'s' if len(gone) == 1 else ''} "
                "is not in this commit any more, so the rule cannot say whether the change made "
                "it"] if gone else []
    if not proven:
        return unplaced
    overruled = _overruled(state, judgment)
    was = overruled["was"]
    blockers = list(state.get("release_blockers") or [])
    for f in proven:
        fid = str(f.get("id"))
        if not any(f in about(b, state.get("findings") or []) for b in blockers):
            blockers.append(f"{fid}: {f.get('title') or ''} ({f.get('severity')}, proven, in "
                            f"the change; risk_class {risk_class}: a proven defect blocks)")
    state["release_blockers"] = blockers
    state["verdict"] = "fail"
    state["verdict_rule"] = {"rule": f"risk_class {risk_class}: a proven defect the change made "
                                     "blocks",
                             **overruled, "raised_by": [str(f.get("id")) for f in proven],
                             **after(state)}
    return [f"verdict raised from '{was}' to 'fail': risk_class {risk_class}, and "
            f"{', '.join(str(f.get('id')) for f in proven)} proven in the change", *unplaced]


_SEVERITY_CAP = "Major"


def _contract_dispute(state: dict, in_change, judgment: dict | None) -> list[str]:
    """Rule 3 of `gate_policy`: the findings whose fix fails the project's own green tests."""
    capped = []
    for f in state.get("findings") or []:
        n = f.get("fix_breaks_tests")
        if not (is_open(f) and not is_hygiene(f) and isinstance(n, int)
                and not isinstance(n, bool) and n > 0):
            continue
        if in_change is not None and any(in_change(path, line)
                                         for path, line in _cited_lines(f, in_change)):
            continue            # the change's own defect: the money rule judges it
        f["contract_dispute"] = True
        if str(f.get("severity") or "") in ("Blocker", "Critical"):
            f["severity_was"] = f["severity"]
            f["severity"] = _SEVERITY_CAP
        capped.append(f)
    if not capped:
        return []
    ids = [str(f.get("id")) for f in capped]
    blockers = still_blocking(state.get("release_blockers"), state.get("findings") or [], ids)
    state["release_blockers"] = blockers
    if judgment is not None:
        for f in capped:
            judgment.setdefault("questions", []).append({
                "question": (f"{f['fix_breaks_tests']} test(s) that pass at HEAD assert the "
                             f"behaviour {f.get('id')} calls a defect, and the fix would fail "
                             f"them. Which is the contract — the tests, or what {f.get('id')} "
                             "expects?"),
                "finding": str(f.get("id")),
                "context": (f"{f.get('id')} is filed as a contract dispute: capped at "
                            f"{_SEVERITY_CAP}, not a release blocker on its own. "
                            "Verdict does not settle a documented-versus-tested disagreement."),
                "options": ["The tests are the contract: close the finding as intended behaviour",
                            "The documented behaviour is the contract: fix the code and the tests",
                            "Neither yet: decide the contract first"]})
    overruled = _overruled(state, judgment)
    was = overruled["was"]
    still = [f for f in state.get("findings") or []
             if is_open(f) and not is_hygiene(f)
             and str(f.get("severity") or "") in ("Blocker", "Critical")]
    # A red gate names no blocker and no finding, and it is a cause of its own (VERDICT-F-95).
    red = sorted(name for name, g in (state.get("gates") or {}).items()
                 if isinstance(g, dict) and g.get("result") == "fail")
    if was == "fail" and red:
        return [f"contract dispute: {', '.join(ids)} capped at {_SEVERITY_CAP} and taken out of "
                f"the blockers; the verdict stays 'fail': gate {', '.join(red)} went red"]
    if was == "fail" and not blockers and not still:
        state["verdict"] = "pass with risks"
        state["verdict_rule"] = {"rule": "contract dispute", **overruled, "capped": ids}
        return [f"verdict lowered from 'fail' to 'pass with risks': {', '.join(ids)} filed as a "
                "contract dispute (the fix fails tests that pass at HEAD), and nothing else blocks"]
    return [f"contract dispute: {', '.join(ids)} capped at {_SEVERITY_CAP} and taken out of the "
            f"blockers; the verdict stands at {was!r}"]
