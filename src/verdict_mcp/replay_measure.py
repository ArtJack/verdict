"""The replay inside a run: each open finding's `repro` on a fresh checkout of HEAD and of the
previous commit, for `verdict-facts` and `verdict-finalize`, and whether the two readings
together show a fix.

They show one (`shows_fix` on the record) when the defect appeared at the previous commit, did
not at HEAD, the two are different commits, and three runs on each side said the same. One run a side
closed a race that shows every other time: on a branch whose HEAD never moved it was "resolved, fix
verified" within a few nights (2026-12-22). Anything short of that is said (`unsettled`).

That confirms a tester who says the finding is resolved. To close one that nobody named takes the
experiment of `own_file.py`: the previous commit with that one file as HEAD has it no longer shows the
defect (`mended_by`). Without it the reading is left for a run with judgment, with the reason (`waits`).
A repro that runs a test confirms nobody without it (`unsettled`): a test that was skipped, or bent to the
wrong value, goes quiet too, and nothing was mended (2026-12-23).
"""
from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import time
from pathlib import Path

try:
    from . import node_reading, tree_state
    from .changed_places import files_named, unmended
    from .gate_failures import _clean
    from .gitenv import git_env
    from .harness_common import in_checkout
    from .own_file import first_word, named_tests, own_file
    from .replay import (REPLAYS_FILE, TAIL, _fresh_checkout, _remove_checkout, major_first, replay_one,
                         replay_rows, replayable, repro_of, same_repro)
    from .replay_reading import fewer_tests
    from .suite_summary import ran_tests
except ImportError:  # executed as a bare script
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import node_reading
    import tree_state
    from changed_places import files_named, unmended
    from gate_failures import _clean
    from gitenv import git_env
    from harness_common import in_checkout
    from own_file import first_word, named_tests, own_file
    from replay import (REPLAYS_FILE, TAIL, _fresh_checkout, _remove_checkout, major_first, replay_one,
                        replay_rows, replayable, repro_of, same_repro)
    from replay_reading import fewer_tests
    from suite_summary import ran_tests

MEASURE_MAX_FINDINGS = 12
MEASURE_TIMEOUT_S = 180
MEASURE_BUDGET_S = 600
#: How often each side is asked before a change between them may close a finding.
SAMPLES = 3
SHOWN, GONE = "reproduced", "not reproduced"
_OUT_OF_TIME = "the replay's time ran out before the change was confirmed"
_WORD = re.compile(r"[^\s'\"\[\](),;=]+")                 # of a command, and of the code in a `python -c`


def _commit(repo: Path, ref: str) -> str:
    """The sha of a commit, "" when it is not here."""
    return subprocess.run(["git", "-C", str(repo), "rev-parse", "--verify", "--quiet", f"{ref}^{{commit}}"],
                          capture_output=True, text=True, env=git_env()).stdout.strip()


class _Trees:
    """Runs repros on fresh checkouts of one repository, inside one budget of seconds. HEAD's is
    laid over with the uncommitted work that was measured with it (`tree_state.lay`)."""

    def __init__(self, repo, qa_root, stamp: dict, timeout: int, budget: int, run, tree=None):
        self.repo, self.qa_root, self.stamp, self.run = repo, qa_root, stamp, run
        self.tree = tree if tree_state.dirty(tree) else None
        self.timeout, self.budget, self.started = timeout, budget, time.monotonic()
        self.notes: list[str] = []
        self.over: set[str] = set()

    def look(self, ref: str, side: str, wanted: list, times: int = 1, bare: bool = False,
             with_file: tuple[str, bytes] | None = None) -> dict:
        """Run each wanted finding's repro `times` over on a fresh checkout of `ref`
        → {finding id: its rows}. `bare`: of the commit alone, with no uncommitted work. `with_file`: the path
        and the content of the one file that is not as the commit has it."""
        rows: dict = {}
        if not wanted:
            return rows
        scratch, sha, problem = _fresh_checkout(self.repo, ref)
        tree = self.tree if side == "HEAD" and not bare else None
        if scratch is not None and (problem := tree_state.lay(self.repo, tree, scratch)):
            _remove_checkout(self.repo, scratch)
            scratch = None
        if scratch is None:
            self.notes.append(f"replay at {'HEAD' if side == 'HEAD' else ref[:7]}: {problem}")
            return rows
        try:
            if with_file:
                (in_checkout(self.repo, scratch) / with_file[0]).write_bytes(with_file[1])
            for f in wanted * times:
                fid = str(f.get("id"))
                if time.monotonic() - self.started > self.budget:
                    self.over.add(fid)
                    continue
                row = self.run(f, self.repo, scratch, self.qa_root, self.timeout, unattended=True)
                row.update(self.stamp, checkout=sha, scratch=str(scratch), ref=side,
                           **({"uncommitted": tree_state.digest(tree)} if tree else {}))
                rows.setdefault(fid, []).append(row)
        finally:
            _remove_checkout(self.repo, scratch)
        return rows

    def by_its_own_file(self, finding: dict, before: list, after: list, rec: dict) -> dict:
        """`mended_by`, the one file whose change alone makes the repro quiet on the previous commit, or why
        nothing says so: `waits`, or `unsettled` for a repro that runs a test."""
        fid, was, now = str(finding.get("id")), before[0]["checkout"], after[0]["checkout"]
        ran, tests, said = before[0].get("tests") or {}, None, "waits"
        if any(row.get("tests") or ran_tests(row.get("output_tail") or "") for row in (before[0], after[0])):
            asked, said = repro_of(finding), "unsettled"          # its own script may print a line after the summary
            words = [word.replace("{repo}", str(self.repo)) for word in _WORD.findall(str(asked["command"]))]
            tests = named_tests(self.repo, [*words, *(f"{asked.get('cwd')}/{word}" for word in words)])
        work = self.tree if rec.get("uncommitted") else None
        path, held, why = own_file(self.repo, finding.get("evidence"), was, now, tests, work)
        if quiet_at := rec.get("quiet_at"):
            why = (f"it did not show the defect at {quiet_at[:7]}, where this finding stood open, and no earlier run "
                   "saw it do so, so it may show something else")
        if why:
            return {said: why}
        alone = _no_word_on_right(before[0], after[0], self.repo) \
            or unmended(self.repo, finding, path, was, now, work)
        if alone and said == "waits":
            return {said: alone}
        rows = self.look(was, "previous", [finding], SAMPLES, with_file=(path, held)).get(fid, [])
        if len(rows) < SAMPLES:
            return {said: _OUT_OF_TIME if fid in self.over else "the previous commit could not be checked out again"}
        if odd := next((row["result"] for row in rows if row["result"] != GONE), ""):
            return {said: f"with only {path} as at HEAD, the previous commit "
                          f"{'still shows it' if odd == SHOWN else 'cannot run it'}, so something else changed too"}
        fewer = fewer_tests(ran, rows[0].get("tests") or {})
        if fewer:
            return {said: f"with only {path} as at HEAD, {fewer}"}
        return {"waits": alone} if alone else {"mended_by": path}


def _said(row: dict) -> str:
    """What a run printed, without the name of its fresh tree, which no other run has."""
    said, fresh = str(row.get("output_tail") or ""), str(row.get("scratch") or "")
    for place in (os.path.realpath(fresh), fresh) if fresh else ():
        said = said.replace(place, "")
    return said


def _no_word_on_right(was: dict, now: dict, repo: Path) -> str:
    """Why a repro that went quiet says only that the wrong answer it knows is gone, or "". One that prints a
    total and ends 0 whatever it is waits for `TOTAL 14`: a fee that is still charged twice was raised from
    2 to 3, the total was 16, and a live Critical closed (2026-12-24). A repro that ends in an error where
    the defect is, and in none at HEAD, has a word on both."""
    if now.get("exit") == 0 and (was.get("exit") or (was.get("tests") or {}).get("failed")):
        return ""
    last = next((line for line in reversed((now.get("output_tail") or "").splitlines()) if line.strip()), "")
    fresh = str(now.get("scratch") or repo)
    for place in (os.path.realpath(fresh), fresh, str(repo)):       # the record may be public
        last = last.replace(f"{place}/", "").replace(place, ".")
    last = _clean(last.strip(), None, None)                         # once, for it alters the names of folders
    return ("it tells what is wrong and not what is right: at HEAD it ended "
            f"{now.get('exit')}{f' and said {last[:80]!r}' if last else ''}")


def _reading(rows: list) -> dict | None:
    """The one row that stands for every run on a side: a run that showed the defect, when any
    did, because a defect that shows once in three is there."""
    if not rows:
        return None
    row = dict(next((r for r in rows if r["result"] == SHOWN), rows[0]))
    showed = sum(r["result"] == SHOWN for r in rows)
    if len(rows) > 1:
        row["samples"] = len(rows)
    if any(r["result"] == GONE for r in rows) and showed:
        row["both_ways"] = True
        row["checks"] = [*row["checks"], f"it showed the defect in {showed} of {len(rows)} runs"]
    return row


def _answered_both_ways(finding: dict, ledger: list, now: list) -> bool:
    """Whether this repro has shown the defect and not shown it on one and the same commit, in
    this measurement or an earlier one. Such a repro can be quiet by chance."""
    asked = repro_of(finding)
    seen: dict = {}
    for row in [r for r in ledger if str(r.get("id")) == str(finding.get("id"))] + now:
        if not same_repro({"command": asked["command"], "expect": asked.get("expect")},
                          {"command": row.get("repro"), "expect": row.get("expect")}):
            continue
        if row.get("both_ways"):
            return True
        seen.setdefault((row.get("checkout"), row.get("uncommitted")), set()).add(row.get("result"))
    return any({SHOWN, GONE} <= results for results in seen.values())


def _unsettled(finding: dict, before: list, after: list, ledger: list) -> str:
    """Why a repro that showed the defect at the previous commit and not at HEAD is no proof of
    a change between them, or "" when it is."""
    if min(len(before), len(after)) < SAMPLES:
        return _OUT_OF_TIME
    if _answered_both_ways(finding, ledger, before + after):
        return "it has shown the defect and not shown it on one commit, so it may be quiet by chance"
    if {r["result"] for r in before} != {SHOWN} or {r["result"] for r in after} != {GONE}:
        return "its runs did not all end the same way"
    return _stopped_waiting(before, after)


def _stopped_waiting(before: list, after: list) -> str:
    """Why a script on Node that ended with 0 at HEAD may never have got to its answer, or "": what it said there it
    had said where the defect is, too, on its way to it."""
    if after[0].get("exit") != 0 or not node_reading.own_script(str(after[0].get("command") or "")):
        return ""
    whole = all(len(row.get("output_tail") or "") < TAIL for row in before)
    if not node_reading.nothing_new([_said(row) for row in before], [_said(row) for row in after], whole):
        return ""
    return ("at HEAD it said nothing that it had not said where the defect is, and ended with 0, as Node also does when "
            "what a script waits for never comes: print what was measured, right or wrong")


def _changed_first(repo: Path, todo: list, was: str | None, now: str, tree) -> list:
    """Major+ first, and among those the ones that name a file which changed: the rest read the same on both
    sides. Beyond the cap nothing is asked, and the one of 14 that had been fixed was the last (2026-12-24)."""
    names = tree_state._git(repo, "diff", "--name-only", "--no-renames", "--relative", "-z", was, now) if was else None
    changed = {os.fsdecode(name) for name in (names or b"").split(b"\0")} | set((tree or {}).get("changed") or {})
    return major_first(sorted(todo, key=lambda f: not files_named(f) & changed))


def measure_findings(repo: Path, findings, previous_sha: str | None, qa_root: Path,
                     measured_at: str, timeout: int = MEASURE_TIMEOUT_S,
                     cap: int = MEASURE_MAX_FINDINGS, source: str = "facts",
                     refs: tuple = ("HEAD", "previous"), budget: int = MEASURE_BUDGET_S,
                     head: str = "HEAD", run=replay_one, tree=None,
                     over_work: bool = False) -> tuple[dict, list[str]]:
    """Run each open finding's `repro` (Major+ first, 0.93.0) on a fresh worktree at HEAD and,
    when the record names another commit, at the previous one → ({finding id: record}, notes).

    The `verification_test` shape, applied to the command a finding carries: a
    reproduction at the previous commit and none at HEAD is a fix the harness watched
    (`shows_fix`, above); a reproduction at HEAD is a defect still there, whatever a judgment
    says. `head` is the commit this run measured, by its sha: HEAD can move while the tester
    works. `tree` is the uncommitted work it measured with it (`tree_state.read`), laid over that
    side's checkout: a true proof about code nobody had committed was refused, because a fresh
    checkout has none of it. One row a side also goes to `replays.jsonl`, so the gate shows the
    latest reading.
    """
    todo = major_first(f for f in findings or [] if replayable(f))
    if not todo:
        return {}, []
    trees = _Trees(repo, qa_root, {"at": measured_at, "source": source}, timeout, budget, run, tree)
    if len(todo) > cap:
        todo = _changed_first(repo, todo, previous_sha, head, trees.tree)
        left = [str(f.get("id")) for f in todo[cap:]]
        trees.notes.append(f"replay capped at {cap} of {len(todo)} open findings with a repro (Major+ first); not "
                           f"asked: {', '.join(left[:20])}{f' and {len(left) - 20} more' if len(left) > 20 else ''}")
        todo = todo[:cap]
    head_sha = _commit(repo, head)
    two = "previous" in refs and bool(previous_sha) and (previous_sha != head_sha or bool(trees.tree))
    before = trees.look(previous_sha, "previous", todo) if two else {}
    after = trees.look(head, "HEAD", todo)
    first = {key: {fid: rows[0]["result"] for fid, rows in side.items()}
             for key, side in (("before", before), ("after", after))}
    turned = [f for f in todo if first["before"].get(str(f.get("id"))) == SHOWN
              and first["after"].get(str(f.get("id"))) == GONE]
    for side, ref, rows in (("HEAD", head, after), ("previous", previous_sha, before)):
        for fid, more in trees.look(ref, side, turned, SAMPLES - 1).items():
            rows[fid].extend(more)

    # Uncommitted work beside a fix is not the fix: what mends it may well be in the commit.
    mended = {fid for fid, rows in (trees.look(head, "HEAD", turned, bare=True) if trees.tree else {}).items()
              if rows[0]["result"] == GONE}
    ledger = replay_rows(qa_root) if turned else []
    records: dict = {}
    written = []
    for f in todo:
        fid = str(f.get("id"))
        was, now = _reading(before.get(fid) or []), _reading(after.get(fid) or [])
        asked = repro_of(f)
        rec = {"command": asked["command"],
               **{key: asked[key] for key in ("cwd", "expect") if asked.get(key)},
               "previous_sha": previous_sha if two else None,
               "head_sha": head_sha or None, "at_head": now["result"] if now else "unavailable",
               "at_previous": (was["result"] if was else "unavailable") if two else None}
        for key, row in (("previous", was), ("head", now)):
            if row:
                rec[f"checks_{key}"] = row["checks"]
                if row.get("isolated") is False:
                    rec["isolated"] = False
        if now and now.get("stopped_early"):
            rec["stopped_early"] = now["stopped_early"]
        elif now and now.get("not_imported") and rec["at_previous"] == SHOWN:
            # The commit before could be imported here, so it is the code that moved. Without one that
            # was, a package may only lack its build, which is no word against a new claim.
            rec["stopped_early"] = f"it cannot import what it asks about ({now['not_imported']})"
        if trees.tree and fid not in mended:
            rec["uncommitted"] = True
        last = f.get("replay")
        rec.update(first_word(last if same_repro(f.get("repro"), last) else {}, rec, SHOWN, GONE, over_work))
        if (rec["at_previous"], rec["at_head"]) == (SHOWN, GONE):
            why = _unsettled(f, before[fid], after[fid], ledger)
            rec.update({"unsettled": why} if why else trees.by_its_own_file(f, before[fid], after[fid], rec))
            if "unsettled" not in rec:
                rec["shows_fix"] = True
        records[fid] = rec
        written += [row for row in (was, now) if row]
    if written:
        with (Path(qa_root) / REPLAYS_FILE).open("a", encoding="utf-8") as handle:
            for row in sorted(written, key=lambda r: r["ref"] == "HEAD"):   # HEAD last: the gate reads it
                handle.write(json.dumps(row, sort_keys=True) + "\n")
    if trees.over:
        trees.notes.append(f"replay stopped at its {budget}s budget: {len(trees.over)} finding(s) "
                           f"not measured at every commit ({', '.join(sorted(trees.over)[:5])})")
    heads = [r["at_head"] for r in records.values()]
    idle = heads.count("unavailable")
    trees.notes.append(f"replay: {len(records) - idle} open finding(s) measured at HEAD"
                       + (" with its uncommitted work" if trees.tree else "")
                       + (f" ({cut} new files more than a run carries)" if trees.tree and (
                           cut := (trees.tree.get("left_out") or {}).get("new")) else "")
                       + (f" and {previous_sha[:7]}" if two else "")
                       + f" — {heads.count(SHOWN)} reproduced, {heads.count(GONE)} not reproduced, "
                       f"{heads.count('could not run')} could not run"
                       + (f"; {idle} NOT measured" if idle else ""))
    return records, trees.notes
