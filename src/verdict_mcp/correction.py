"""A saved run, corrected by the tester that saved it.

`verdict-finalize` folds a run into ledgers that remember every run there was, so a run could be
folded in once. Two of five testers read their own report on 2026-12-24, found something of theirs
to mend, and found no way to: each of the two checks went on record as three runs, the later ones
with nothing new in them. Now the first save keeps the ledgers as it found them, in `facts.json`,
which lives until the next `verdict-facts`. The same command typed again starts from those, and its
version replaces the one on record as if the run had been saved once.

What it may not do is hide that there was another version. A finding that was on record is filed
again or withdrawn with a reason, the version it replaces keeps its line in `runs.jsonl`, and the
report says so, with what that version had said of the findings that are otherwise now
(`last_run.corrected`).
"""
from __future__ import annotations

import json
import sys
from dataclasses import dataclass, field
from pathlib import Path

try:
    from . import questions, run_marker
    from .finalize_ids import next_finding_id
    from .harness_common import HYGIENE_LEDGER_FILE, _atomic_write, _git, _read_json
    from .hygiene import is_hygiene
    from .state import (OUTCOMES_FILE, RUNS_FILE, history_row, load_outcomes, load_runs, norm_status, outcomes_in,
                        sev_rank)
except ImportError:  # executed as a bare script
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import questions
    import run_marker
    from finalize_ids import next_finding_id
    from harness_common import HYGIENE_LEDGER_FILE, _atomic_write, _git, _read_json
    from hygiene import is_hygiene
    from state import (OUTCOMES_FILE, RUNS_FILE, history_row, load_outcomes, load_runs, norm_status, outcomes_in,
                       sev_rank)

#: Where `facts.json` keeps what a correction starts from: which record came before the run, and the
#: files a save folds the run into, as they were. Here, because a file of its own would lie untracked
#: in every team's repository.
KEPT = "before_run"
_LEDGERS = (OUTCOMES_FILE, questions.QUESTIONS_FILE, HYGIENE_LEDGER_FILE)
#: How many of the findings that were something else the report names. The record names them all.
NAMED = 10


@dataclass
class Before:
    """The record as it stood before a run: what a save of it is folded into."""
    previous: dict | None                           # state.json
    outcomes: dict                                  # the rows of outcomes.json
    questions: dict                                 # questions.json
    rows: list                                      # runs.jsonl, the runs before this one
    saved: dict | None = None                       # the version of this run that is on record
    versions: list = field(default_factory=list)    # every version of it there has been, oldest first
    written: bool = False                           # state.json is this run's own already
    keep: dict | None = None                        # what facts.json has to remember from now on
    refused: str | None = None                      # why the version on record stays as it is

    def _new(self) -> list:
        """The findings the version on record added to the record."""
        were = _ids((self.previous or {}).get("findings"))
        return [f for f in (self.saved or {}).get("findings") or [] if str(f.get("id")) not in were]

    def minted(self) -> list[str]:
        """The ids that version gave to findings of the scan, in the order it gave them."""
        known = _ids(self.outcomes.values())
        return [str(f["id"]) for f in self._new() if is_hygiene(f) and str(f.get("id")) not in known]

    def left_out(self, findings, project: str) -> list[str]:
        """What is wrong with a correction that drops a finding without a word, or that files a new one
        under an id the reader of the first version knows as something else."""
        filed, known = _ids(findings), _ids(self.outcomes.values())
        bad = []
        for f in self._new():
            fid, title = str(f.get("id")), f.get("title")
            if is_hygiene(f) and fid in filed:
                free = next_finding_id(project, {"findings": [*self.saved["findings"], *findings]}, self.outcomes)
                bad.append(f"{fid} is the hygiene scan's own finding in the run you are correcting ({title}): "
                           f"yours takes the next free id, {free}")
            elif not is_hygiene(f) and fid not in filed:
                way = ("`status: resolved` if it has not come back after all"
                       if known & {fid, str(f.get("earlier_id"))}
                       else "`status: withdrawn` and the reason in its evidence if it is no defect")
                bad.append(f"{fid} ({f.get('severity')}: {title}) is in the run you are correcting, and nothing "
                           f"says what became of it. File it again: as it is, or with {way}")
        return bad

    def mark(self, state: dict) -> None:
        """A correction keeps the name of the report it replaces, and says that it replaces one: each
        version with the findings that were something else in it. Their titles would be in no file, and
        a Critical could become a typo under the same id."""
        if self.saved is None:
            return
        last, now = self.saved["last_run"], _as_said(state)
        said = {v.get("revision"): v.get("changed") or [] for v in last.get("corrected") or [] if isinstance(v, dict)}
        said[self.versions[-1]["revision"]] = list(_as_said(self.saved).values())
        for version in self.versions:
            if changed := [f for f in said.get(version["revision"], []) if f != now.get(f["id"])]:
                version["changed"] = changed
        state["last_run"]["report"] = last.get("report") or ""
        state["last_run"]["corrected"] = self.versions

    def remember(self, qa_root: Path) -> None:
        """Before the first byte of the record changes. A run is worth saving without it."""
        path = Path(qa_root) / "facts.json"
        facts = _read_json(path) if self.keep else None
        if not isinstance(facts, dict):
            return
        try:
            _atomic_write(path, json.dumps({**facts, KEPT: self.keep}, indent=2) + "\n")
        except OSError as exc:
            print(f"verdict-finalize: facts.json could not be written ({exc.strerror or type(exc).__name__}): this "
                  "run cannot be corrected once it is saved", file=sys.stderr)


def before(qa_root: Path, facts: dict, own: bool) -> Before:
    """What this save is folded into. For a run that is on record already that is the record without
    it. `own` is False for a sweep, for `verdict-local` and for a measurement from elsewhere: nobody
    reads what those wrote and thinks again, and a second one is a mistake the validator names."""
    root, kept = Path(qa_root), facts.pop(KEPT, None)
    state, run = _read_json(root / "state.json"), facts.get("run_number")
    rows = [r for r in load_runs(root)[0] if not isinstance(run, int) or r["run_number"] < run]
    found = Before(state, load_outcomes(root), questions.load_questions(root), rows)
    if not own:
        return found
    found.written = _written_from(state, facts)
    if found.written and (why := _past(root, facts, kept)):
        found.refused = (f"run {run} is saved already, and can no longer be corrected: {why}. Nothing was written. "
                         "To put what you know now on record, run verdict-facts, which measures the code again and "
                         f"starts run {run + 1}")
    elif not found.written and not (isinstance(kept, dict) and kept.get("previous") == _which(state)):
        found.keep = {"previous": _which(state), **{name: _read_json(root / name) for name in _LEDGERS}}
    else:       # on record, or cut short on the way there: either way the files may hold this run
        was = _read_json(root / "state.json.prev") if found.written else state
        found.previous = _with_rows(was if kept.get("previous") else None, kept.get(HYGIENE_LEDGER_FILE))
        found.outcomes = outcomes_in(kept.get(OUTCOMES_FILE))
        found.questions = questions.questions_in(kept.get(questions.QUESTIONS_FILE))
        found.versions = _versions(root, facts) if found.written else []
        found.saved = state if found.versions else None
    return found


def _ids(findings) -> set:
    return {str(f["id"]) for f in findings or [] if isinstance(f, dict) and f.get("id")}


def _as_said(state: dict) -> dict:
    """What a version says of each finding: enough to know which one it was, and how bad."""
    return {str(f["id"]): {"id": str(f["id"]), "severity": f.get("severity"), "title": f.get("title"),
                           "status": norm_status(f.get("status")) or "open"}
            for f in state.get("findings") or [] if isinstance(f, dict) and f.get("id")}


def _which(state) -> dict | None:
    """Which save a state is: its run, when that was measured, and its line of history."""
    if not isinstance(state, dict):
        return None
    last = state.get("last_run") if isinstance(state.get("last_run"), dict) else {}
    return {"run_number": state.get("run_number"), "timestamp_utc": last.get("timestamp_utc"),
            "chain": last.get("chain")}


def _written_from(state, facts: dict) -> bool:
    """Whether `state` is a save of the run that `facts` measured."""
    was, stamp = _which(state), (facts.get("last_run") or {}).get("timestamp_utc")
    return bool(was and stamp) and (was["run_number"], was["timestamp_utc"]) == (facts.get("run_number"), stamp)


def _past(root: Path, facts: dict, kept) -> str | None:
    """Why the run saved from `facts` is not this one's to correct, or history by now, or None. Once the
    code has moved on, somebody may have acted on what the record said."""
    last, whose = facts.get("last_run") or {}, facts.get("staked") or {}
    if not run_marker.mine(whose):               # the other way round, `run_marker.another_run` has refused it
        return (f"it was measured in {'a verdict-run' if whose.get('launch') else 'a Claude Code session'}, and this "
                "command was typed outside one")
    if not isinstance(kept, dict):
        return "the save kept nothing to correct it from"
    hours = run_marker.age_hours({"started_utc": last.get("timestamp_utc")})
    if hours is not None and hours > run_marker.AT_WORK_HOURS:
        return f"it was measured {hours:.0f} hours ago"
    sha, repo = last.get("git_sha"), facts.get("repo")
    there = not repo or Path(repo).is_dir()
    head = _git(["rev-parse", "HEAD"], repo) if sha and repo and there else None
    if not there or (sha and repo and not head):     # its cited lines could not be found again
        return f"the checkout it measured is gone, or git cannot read it: {repo}"
    if head and head != sha:
        return f"HEAD has moved since, from {sha[:7]} to {head[:7]}"
    if kept.get("previous") and _which(_read_json(root / "state.json.prev")) != kept["previous"]:
        return f"state.json.prev is not the record run {facts.get('run_number')} started from"
    return None


def _with_rows(previous: dict | None, doc) -> dict | None:
    """The state with its rows of junk back in it (`finalize_write._write_hygiene_rows` moved them to a
    file, and that file may hold this run's by now)."""
    block = (previous or {}).get("hygiene")
    if isinstance(block, dict) and isinstance(doc, dict) and isinstance(doc.get("rows"), list) \
            and doc.get("run_number") == previous.get("run_number"):
        previous["hygiene"] = {**block, "rows": doc["rows"]}
    return previous


def _versions(root: Path, facts: dict) -> list[dict]:
    """What this run has been saved as, by its lines of history. With none, a save was cut short before
    anybody could read it."""
    try:
        lines = (root / RUNS_FILE).read_text(encoding="utf-8", errors="replace").splitlines()
    except OSError:
        return []
    out, stamp = [], (facts.get("last_run") or {}).get("timestamp_utc")
    for line in lines:
        try:
            row = json.loads(line)
        except ValueError:
            continue
        if isinstance(row, dict) and (row.get("run_number"), row.get("timestamp_utc")) == (facts["run_number"], stamp):
            out.append({"revision": row.get("revision") or 0, "verdict": row.get("verdict"),
                        "open_by_severity": (row.get("findings") or {}).get("open_by_severity") or {}})
    return out


def _the_same(state: dict) -> bool:
    """Whether every version this one replaces had its verdict and its findings: the command was only
    typed again, or an evidence line mended."""
    row = history_row(state)
    now = {"verdict": row["verdict"], "open_by_severity": row["findings"]["open_by_severity"]}
    return all({k: v for k, v in was.items() if k != "revision"} == now for was in state["last_run"]["corrected"])


def done(state: dict) -> str:
    """What a save that replaces another one has done."""
    run = state.get("run_number")
    return f"saved run {run} again" if _the_same(state) else f"corrected run {run}"


def report_lines(state: dict) -> list[str]:
    """The report's lines about the versions this one replaces, or []."""
    versions = (state.get("last_run") or {}).get("corrected") or []
    if not versions:
        return []
    n = len(versions)
    if _the_same(state):
        return ["- **Saved again.** The " + ("version before it" if n == 1 else f"{n} versions before it")
                + " had the same verdict and the same findings."]
    was = []
    for v in versions:
        counts = sorted((v.get("open_by_severity") or {}).items(), key=lambda c: sev_rank(c[0]))
        was.append(f"`{v.get('verdict')}` ({', '.join(f'{k} {sev}' for sev, k in counts) or 'nothing'} open)")
    said = list(dict.fromkeys(
        f"  - {f['id']} was {f.get('severity')}{'' if f.get('status') == 'open' else ', ' + str(f.get('status'))}: "
        f"{' '.join(str(f.get('title')).split())}"
        for f in sorted((f for v in versions for f in v.get("changed") or []), key=lambda f: sev_rank(f.get("severity")))))
    return ["- **Corrected.** " + (f"Saved before as {was[0]}; this version replaces it." if n == 1 else
                                   f"Saved {n} times before: {', then '.join(was)}; this version replaces them."),
            *said[:NAMED], *([f"  - and {len(said) - NAMED} more, all in `last_run.corrected`"] if said[NAMED:] else [])]


def how(run, command: str) -> str:
    """How a saved run is corrected, for whoever has just saved it or measures again to get there."""
    return f"To correct it, edit the finding files or judgment.json and type {command} again: it replaces run {run}"


def saved_by_me(qa_root: Path, facts: dict) -> bool:
    """Whether the run on record was saved from `facts` by the run this process belongs to, and can be
    corrected: a tester who asks for those facts once more means that run, and got another one."""
    root, kept = Path(qa_root), facts.get(KEPT)
    return isinstance(kept, dict) and run_marker.staked_by_me(facts.get("staked")) \
        and not (root / run_marker.MARKER).exists() \
        and _written_from(_read_json(root / "state.json"), facts) and _past(root, facts, kept) is None


def next_id(qa_root: Path, facts: dict) -> str:
    """The id a new finding takes in a correction: the one in `facts` went to the first one filed."""
    return next_finding_id(facts.get("project"), _read_json(Path(qa_root) / "state.json"), load_outcomes(qa_root))
