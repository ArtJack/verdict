"""The replay inside a run: each open finding's `repro` on a fresh checkout of HEAD and of the
previous commit, for `verdict-facts` and `verdict-finalize`, and whether the two readings
together show a fix.

They show one (`shows_fix` on the record) when the defect appeared at the previous commit, did
not at HEAD, the two are different commits, the same tests ran, and three runs on each side said
the same. One run a side closed a race that shows every other time: on a branch whose HEAD never
moved it was "resolved, fix verified" within a few nights (2026-12-22). And the previous commit has
to show the defect once more with today's tests (`stands_on.py`), whatever the command calls them:
a test somebody skipped, started from a script nothing here can read, closed a live Critical
(2026-12-23). Anything short of that is said (`unsettled`) and left for a run with judgment.
"""
from __future__ import annotations

import json
import re
import subprocess
import sys
import time
from pathlib import Path

try:
    from . import tree_state
    from .facts_reading import is_test_file
    from .gitenv import git_env
    from .replay import (REPLAYS_FILE, _fresh_checkout, _remove_checkout, major_first, replay_one,
                         replay_rows, replayable, repro_of, same_repro)
    from .replay_reading import DJANGO, fewer_tests, past_the_environment, test_runner
    from .repro_shape import _program, _split
    from .stands_on import file_of, not_the_code, of_the_tests, files_named_in
except ImportError:  # executed as a bare script
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import tree_state
    from facts_reading import is_test_file
    from gitenv import git_env
    from replay import (REPLAYS_FILE, _fresh_checkout, _remove_checkout, major_first, replay_one,
                        replay_rows, replayable, repro_of, same_repro)
    from replay_reading import DJANGO, fewer_tests, past_the_environment, test_runner
    from repro_shape import _program, _split
    from stands_on import file_of, not_the_code, of_the_tests, files_named_in

MEASURE_MAX_FINDINGS = 12
MEASURE_TIMEOUT_S = 180
MEASURE_BUDGET_S = 600
#: How often each side is asked before a change between them may close a finding.
SAMPLES = 3
SHOWN, GONE = "reproduced", "not reproduced"
_TEST_MODULE = re.compile(r"test_.*\.py$|.*_test\.py$")
#: Options of a test runner whose next word is no test: a folder there is not what it runs.
_TAKES_A_WORD = ("-c", "-k", "-m", "-n", "-o", "-p", "-W", "--basetemp", "--confcutdir", "--rootdir", "--settings")


def _git_lines(repo: Path, *args) -> list | None:
    proc = subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True,
                          env=git_env())
    return proc.stdout.splitlines() if proc.returncode == 0 else None


def _commit(repo: Path, ref: str) -> str:
    return "".join(_git_lines(repo, "rev-parse", "--verify", "--quiet", f"{ref}^{{commit}}") or [])


class _Trees:
    """Runs repros on fresh checkouts of one repository, inside one budget of seconds. HEAD's is
    laid over with the uncommitted work that was measured with it (`tree_state.lay`)."""

    def __init__(self, repo, qa_root, stamp: dict, timeout: int, budget: int, run, tree=None):
        self.repo, self.qa_root, self.stamp, self.run = repo, qa_root, stamp, run
        self.tree = tree if tree_state.dirty(tree) else None
        self.timeout, self.budget, self.started = timeout, budget, time.monotonic()
        self.notes: list[str] = []
        self.over: set[str] = set()

    def look(self, ref: str, side: str, wanted: list, times: int = 1, bare: bool = False, over=None) -> dict:
        """Run each wanted finding's repro `times` over on a fresh checkout of `ref`
        → {finding id: its rows}. `bare`: of the commit alone, with no uncommitted work. `over`: files
        of this checkout to lay over it instead."""
        rows: dict = {}
        if not wanted:
            return rows
        scratch, sha, problem = _fresh_checkout(self.repo, ref)
        tree = over or (self.tree if side == "HEAD" and not bare else None)
        if scratch is not None and (problem := tree_state.lay(self.repo, tree, scratch)):
            _remove_checkout(self.repo, scratch)
            scratch = None
        if scratch is None:
            self.notes.append(f"replay at {'HEAD' if side == 'HEAD' else ref[:7]}: {problem}")
            return rows
        try:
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

    def by_the_tests(self, finding: dict, before: str, after: str, counted: bool) -> str:
        """Why it may be the tests that changed and not the code, or "": with today's tests in place the
        previous commit still has to show the defect. For a repro that runs tests (`counted`) their data
        may stand in any file that is no program source; another asks the product itself, and a changed
        setting may well be the fix."""
        files = not_the_code(self.repo, before, [finding], counted)
        if files is None:
            return "git could not say what changed beside the code between the two commits"
        if not any(files.values()):
            return ""
        rows = self.look(before, "previous", [finding], over=files).get(str(finding.get("id")))
        said = rows[0]["result"] if rows else "unavailable"
        if said == SHOWN:
            return ""
        # A file nobody committed can be called anything, and the record may be public.
        known = [p for p in _git_lines(self.repo, "diff", "--name-only", "--relative", before, after) or []
                 if p in {**files["changed"], **files["new"]}]
        what = ", ".join(known[:3]) or "its tests"
        return f"with {what} as at HEAD the previous commit " + (
            "does not show it either, so it may be the test that changed" if said == GONE else
            "could not be asked, so nothing says that it is the code that changed")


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


def _changed(repo: Path, before: str, after: str, paths: list, *how) -> list | None:
    """The paths, of those given, that differ between two commits; None when git could not say."""
    return _git_lines(repo, "--literal-pathspecs", "diff", "--name-only", *how, before, after, "--",
                      *paths) if paths else []


def _beside(repo: Path, tests: list, before: str, after: str, tree=None) -> list | None:
    """What stands beside the tests a repro names and changed between the two commits: every
    conftest.py above them, and the helpers and data of a folder of tests (another test module
    there is not theirs to read). None when git could not say."""
    chain = sorted({(folder / "conftest.py").as_posix() for t in tests for folder in Path(t).parents})
    folders = sorted({Path(t).parent.as_posix() for t in tests if is_test_file(f"{Path(t).parent.as_posix()}/x")})
    found = _changed(repo, before, after, chain)
    held = _changed(repo, before, after, folders, "--diff-filter=a")
    if found is None or held is None:
        return None
    # Uncommitted work is in the second checkout and in neither commit.
    laid, new = list((tree or {}).get("changed", ())), list((tree or {}).get("new", ()))
    held += [p for p in laid if Path(p).parent.as_posix() in folders]
    return list(dict.fromkeys([*found, *(p for p in laid + new if p in chain),
                               *(p for p in held if not _TEST_MODULE.match(Path(p).name))]))


def _named_tests(finding: dict, repo: Path, qa_root: Path, counted: bool) -> tuple[list, bool, str]:
    """The files and folders of tests a repro names, by path, as a module, or in the code it runs; whether
    it runs a file of the tester's own, the same at both commits; and the test runner it starts, or ""."""
    repro = repro_of(finding)
    words = past_the_environment([word.replace("{repo}", str(repo)).replace("{qa_root}", str(qa_root))
                                  for word in _split(repro["command"])])      # a path may hold a space
    where = str(repro.get("cwd") or "repo")
    base = qa_root if where == "qa_root" else repo / ("" if where == "repo" else where)
    runner = test_runner(words)
    kind, code = _program(words) if words and runner != "pytest" else (None, "")
    named, own = [], False
    for option, word in zip(words, words[1:]):
        if word.startswith("-") or option in _TAKES_A_WORD or Path(option).name == "manage.py":
            continue
        whole = next((at / path for at in (base, repo) if (path := file_of(at, word))),
                     base / word.split("::", 1)[0])
        if qa_root in whole.parents or repo not in whole.parents:
            own = own or whole.suffix == ".py"           # both commits ran the same file
            continue
        name = whole.relative_to(repo).as_posix()
        if whole.is_dir():                               # `manage.py test shop`, not `pytest --cov shop`
            found = (runner or counted) and (of_the_tests(f"{name}/x") or not option.startswith("--"))
        else:                                            # `manage.py` is the runner, not the test
            found = whole.is_file() and (of_the_tests(name) or runner not in ("", DJANGO))
        if found and ".." not in whole.parts:
            named.append(name)
    if kind == "script" and not runner:
        try:
            code = (base / code).read_text(encoding="utf-8")
        except (OSError, ValueError):
            code = ""
    if kind and not runner:
        named += files_named_in(repo, code, counted)
    return list(dict.fromkeys(named)), own, runner


def _changed_tests(finding: dict, repo: Path, qa_root: Path, before: str, after: str, tree=None,
                   counted=False) -> str:
    """Why the test a repro runs is not the same test at both commits, or "". A test that was
    skipped, or made to expect the wrong value, goes quiet with the defect still there; so does
    one whose fixture was. `counted` says that a runner's summary was read, whatever ran it."""
    named, own, runner = _named_tests(finding, repo, qa_root, counted)
    if not named and not runner and not counted:
        return ""
    if not named:
        return "" if own else ("its command names no test file, so nothing says the same tests "
                               "ran at both commits")
    folders = [n for n in named if (repo / n).is_dir()]
    files = [n for n in named if n not in folders]
    changed, within = (_changed(repo, before, after, files),
                       _changed(repo, before, after, folders, "--diff-filter=a"))   # a new test took none away
    beside = _beside(repo, named, before, after, tree)
    if changed is None or within is None or beside is None:
        return f"git could not compare {', '.join(named[:3])} between the two commits"
    held = [p for p in (tree or {}).get("changed", ())
            if p in files or (of_the_tests(p) and p.startswith(tuple(f"{n}/" for n in folders)))]
    changed = list(dict.fromkeys([*changed, *(p for p in within if of_the_tests(p)), *held]))
    if changed:
        return f"the test it runs changed too ({', '.join(changed[:3])})"
    return f"what the test it runs stands on changed too ({', '.join(beside[:3])})" if beside else ""


def _unsettled(finding: dict, repo: Path, qa_root: Path, before: list, after: list, ledger: list, tree=None) -> str:
    """Why a repro that showed the defect at the previous commit and not at HEAD is no proof of
    a fix, or "" when it is."""
    if min(len(before), len(after)) < SAMPLES:
        return "the replay's time ran out before the change was confirmed"
    if _answered_both_ways(finding, ledger, before + after):
        return "it has shown the defect and not shown it on one commit, so it may be quiet by chance"
    if {r["result"] for r in before} != {SHOWN} or {r["result"] for r in after} != {GONE}:
        return "its runs did not all end the same way"
    return (fewer_tests(before[0].get("tests") or {}, after[0].get("tests") or {})
            or _changed_tests(finding, repo, qa_root, before[0]["checkout"], after[0]["checkout"], tree,
                              bool(before[0].get("tests") or after[0].get("tests"))))


def measure_findings(repo: Path, findings, previous_sha: str | None, qa_root: Path,
                     measured_at: str, timeout: int = MEASURE_TIMEOUT_S,
                     cap: int = MEASURE_MAX_FINDINGS, source: str = "facts",
                     refs: tuple = ("HEAD", "previous"), budget: int = MEASURE_BUDGET_S,
                     head: str = "HEAD", run=replay_one, tree=None) -> tuple[dict, list[str]]:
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
        trees.notes.append(f"replay capped at {cap} of {len(todo)} open findings with a repro "
                           "(Major+ first)")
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
        if (rec["at_previous"], rec["at_head"]) == (SHOWN, GONE):
            why = (_unsettled(f, repo, Path(qa_root), before[fid], after[fid], ledger, trees.tree)
                   or trees.by_the_tests(f, before[fid][0]["checkout"], after[fid][0]["checkout"],
                                         bool(before[fid][0].get("tests") or after[fid][0].get("tests"))))
            rec.update({"unsettled": why} if why else {"shows_fix": True})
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
