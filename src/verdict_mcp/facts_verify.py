"""Re-running the tests a finding cites, in a scratch checkout, to see whether the
finding still reproduces: which test, which command, and what its exit means.

Split out of harness.py by the structure pass (2026-11-15) as a pure move: every block below
is byte-identical to what it was there, and harness.py imports back what its callers use.
"""
from __future__ import annotations

import os
import re
import shlex
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

try:
    from . import sandbox, tree_state
    from .changed_places import unmended
    from .state import is_open
    from .harness_common import _chosen, _run, in_checkout
    from .replay import _rewrite_paths, guard_env
    from .replay_measure import SAMPLES
    from .replay_reading import fewer_tests
    from .facts_suite import _counts, _summary_line
    from .fresh_tree import check_out, drop
    from .gate_command import ends_on_its_word
    from .gate_failures import why_it_failed
    from .gitenv import git_env
    from .own_file import file_of, first_word, own_file
    from .suite_summary import _bad, said_of_tests
except ImportError:  # executed as a bare script
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import sandbox
    import tree_state
    from changed_places import unmended
    from state import is_open
    from harness_common import _chosen, _run, in_checkout
    from replay import _rewrite_paths, guard_env
    from replay_measure import SAMPLES
    from replay_reading import fewer_tests
    from facts_suite import _counts, _summary_line
    from fresh_tree import check_out, drop
    from gate_command import ends_on_its_word
    from gate_failures import why_it_failed
    from gitenv import git_env
    from own_file import file_of, first_word, own_file
    from suite_summary import _bad, said_of_tests


# ── fix verification ───────────────────────────────────────────────────────
#
# `fix_verified` is the one judgment field that feeds the track record, and it
# was almost never set: re-injecting a defect by hand is the step every run
# skipped, so resolutions stayed `unknown` and the calibration ledger starved —
# 95 of 110 Sales findings undecided, no precision rate publishable. The
# harness does the re-injection now, the way the contract asks the tester to:
# run the test that demonstrates the defect at the commit before the fix and at
# HEAD. Measured, bounded, and honest about what it could not tell.


_TEST_ID = re.compile(r"([\w./\\-]+\.py::[\w.:]+(?:\[[^\]\n]*\])?)")


VERIFY_MAX_FINDINGS = 25


VERIFY_TIMEOUT_S = 120


#: After this many seconds of confirming changes no other is begun: each takes up to fifteen runs of its test.
VERIFY_BUDGET_S = 600


# A runner that ends 0 where no test has the name it was given, and says so: Go (on each package's line),
# PHPUnit, .NET, Mocha. Or a pipe ended 0 for it, behind pytest.
_RAN_NOTHING = re.compile(r"\[no tests to run\]|\[no test files\]|^No tests executed!|^No test matches|"
                          r"^\s*0 passing\b|^=* ?no tests ran in [\d.]+s", re.M)
_GO_RAN = re.compile(r"^ok\s+\S+\s(?!.*\[no tests to run\])", re.M)
# A runner whose tests all passed ends on another code when a threshold of its coverage is not met.
_ONLY_COVERAGE = re.compile(r"(?im)^.*\bcoverage\b.*\b(?:threshold|not reached|below|less than|under)\b")

VERIFY_CANDIDATES_SHOWN = 5
BOTH_WAYS = "both ways"


def resolve_test_id(candidate: str, known) -> str | None:
    """The collected test id a citation names, or None.

    Evidence is prose, not an index. `_TEST_ID` matches a node id anywhere in
    it — including inside a quoted source snippet — and running a scraped id
    measures nothing: it errors at both commits, and an error is not a
    verification. Live on run 5 of this repository, VERDICT-F-20's record read
    `t.py::new`, a test that exists in no file here (VERDICT-F-26). So a
    citation is checked against the ids the collector actually reported, and
    only a resolved one is ever run.

    Without a ledger (`test_ids_cmd` unset, or collection failed) there is
    nothing to check against and every citation is tried, as before.
    """
    if not known:
        return candidate
    cand = candidate.replace("\\", "/").strip()
    if cand in known:
        return cand
    tail = [k for k in known if k.endswith("/" + cand)]
    if len(tail) == 1:
        return tail[0]
    base = cand.split("[", 1)[0]
    if any(k.split("[", 1)[0] == base for k in known):
        return base  # pytest expands a base id to its parametrizations
    fam = {k.split("[", 1)[0] for k in known if k.split("[", 1)[0].endswith("/" + base)}
    return fam.pop() if len(fam) == 1 else None


def cited_tests(finding: dict, known=None, preferred=None) -> list[str]:
    """The tests a finding names — an explicit `verification_test`, or pytest
    node ids inside its evidence. `test_x.py:12` is a line reference, not a
    test, and does not count. With `known`, only ids the collector reported
    survive, resolved to their collected form.

    Order is the choice. Evidence order is not relevance, and taking the first
    match meant the harness ran a non-guarding test for every finding it
    verified on run 7 (VERDICT-F-26). An explicit `verification_test` is the
    tester's own citation and leads. Then anything in `preferred` — the ids the
    collector saw for the first time this run, which is what a fix's own
    regression test looks like. Whatever is left is prose, kept last and
    labelled as such by `select_test`.
    """
    explicit = finding.get("verification_test")
    named = [explicit] if isinstance(explicit, str) else [str(x) for x in (explicit or []) if x]
    scraped = []
    for line in finding.get("evidence") or []:
        scraped += _TEST_ID.findall(str(line))
    seen, first, rest = set(), [], []
    for i, raw in [("explicit", x) for x in named] + [("prose", x) for x in scraped]:
        candidate = str(raw).strip().rstrip(".,;:")
        if not candidate:
            continue
        resolved = resolve_test_id(candidate, known)
        if not resolved or resolved in seen:
            continue
        seen.add(resolved)
        (first if i == "explicit" else rest).append(resolved)
    if preferred:
        pref = {str(x).replace("\\", "/") for x in preferred}
        rest = [x for x in rest if x in pref] + [x for x in rest if x not in pref]
    return first + rest


def select_test(finding: dict, tests: list, preferred=None) -> tuple:
    """(test id, how it was chosen). `explicit` and `added_this_run` are
    reasons to believe this test guards this finding; `first_cited` is only a
    reason to believe the tester mentioned it, and the caller weighs it as
    such."""
    if not tests:
        return None, None
    explicit = finding.get("verification_test")
    named = {explicit} if isinstance(explicit, str) else {str(x) for x in (explicit or []) if x}
    pref = {str(x).replace("\\", "/") for x in (preferred or ())}
    chosen = tests[0]
    if any(resolve_test_id(str(n), {chosen}) == chosen for n in named) or chosen in named:
        return chosen, "explicit"
    if chosen in pref:
        return chosen, "added_this_run"
    return chosen, "first_cited"


def _conftest_chain(repo: Path, test_file: str) -> list[str]:
    """Every `conftest.py` from the repository root down to the test's own
    directory. pytest's helper mechanism, and the commonest thing a regression
    test lands beside: the test travels back to the old commit, and without
    its fixtures it errors there and verifies nothing (VERDICT-F-33)."""
    parts = Path(test_file).parent.parts
    out = []
    for i in range(len(parts) + 1):
        rel = (Path(*parts[:i]) / "conftest.py") if i else Path("conftest.py")
        if (Path(repo) / rel).is_file():
            out.append(rel.as_posix())
    return out


def _one_test_cmd(template: str, test_id: str, repo: Path) -> str:
    """Fill `{id}` in, quoted for the shell, and pin a relative interpreter to
    the repository it was written for: `.venv/bin/python` means nothing inside
    a scratch checkout, and the point of the scratch checkout is the source."""
    quoted = ('"' + test_id.replace('"', '') + '"') if os.name == "nt" else shlex.quote(test_id)
    cmd = template.replace("{id}", quoted)
    head, sep, rest = cmd.partition(" ")
    first = head.strip("\"'")
    if first and not os.path.isabs(first) and ("/" in first or "\\" in first) \
            and (Path(repo) / first).exists():
        # Not `resolve()`: a venv's python is a link, and followed, it is the bare interpreter
        # with none of the project's packages.
        cmd = os.path.abspath(Path(repo) / first) + sep + rest
    return cmd


def _classify(proc, output: str, its_own: bool = True) -> str:
    """pass / fail / error, read from the runner's parsed summary, never from
    the exit code alone. A setup error exits 1 exactly like a failing assertion
    does, and reading it as `fail` at the old commit would mint a verification
    the code never earned. `fail` is only ever a parsed failure count with no
    errors beside it; an unparsed non-zero exit is `error`. Where the runner's own
    closing line is known (`suite_closes.py`), the last red one says which it is.

    A run that passed also ended 0, on the runner's own word (`its_own`, by `gate_command.py`): behind a
    pipe the exit code is somebody else's. One summary of several can be green: a test that
    still failed in one browser, one binary or one assembly read as passing, and its
    live Critical was closed as a verified fix (2026-12-23)."""
    code = proc.returncode if proc is not None else None
    if red := [row for _, row in said_of_tests(output)[0] if _bad(row)] if code != 0 or not its_own else []:
        return "fail" if _bad(red[-1]) == red[-1].get("failed") else "error"
    counts, _ = _counts(output, code)
    if counts.get("errors"):
        return "error"
    if counts.get("failed"):
        return "fail"
    if code != 0:
        return "pass" if counts.get("passed") and _ONLY_COVERAGE.search(output) else "error"
    if counts:
        return "pass" if counts.get("passed") else "error"  # collected but ran nothing — skipped is not a pass
    return "error" if _RAN_NOTHING.search(output) and not _GO_RAN.search(output) else "pass"


def _run_test(template: str, test_id: str, cwd, repo: Path, timeout: float,
              pythonpath: list | None = None) -> dict:
    cmd = _one_test_cmd(template, test_id, repo)
    # Never let a cached module decide what ran. CPython validates bytecode on
    # the source's modification time in WHOLE SECONDS plus its size, so two
    # same-size writes inside one second are indistinguishable and the second
    # silently executes the first's bytecode. Fix verification is exactly that
    # shape: the same test id is run against two versions of a tree, and this
    # scratch has files copied into it from HEAD (VERDICT-F-50).
    extra, guard = {"PYTHONDONTWRITEBYTECODE": "1"}, None
    if pythonpath:
        # Another commit's checkout, and its code is what has to run: a package installed editable
        # from a folder of this checkout, or a command that names it by its full path, ran today's
        # code there, and a test that had been red read as green before the fix.
        guard = Path(tempfile.mkdtemp(prefix="verdict-guard-"))
        cmd = _rewrite_paths(cmd, Path(repo), Path(cwd))
        extra.update(guard_env(guard, Path(repo), Path(cwd), pythonpath))
    try:
        # The project's test is target code: it runs in the box (`sandbox.py`).
        proc = sandbox.run(cmd, cwd=str(cwd), shell=True, writable=[cwd], extra_env=extra,
                           timeout=timeout)
    except subprocess.TimeoutExpired:
        return {"result": "error", "summary": f"timed out after {timeout:.0f}s"}
    except OSError as exc:
        return {"result": "error", "summary": str(exc)}
    finally:
        if guard is not None:
            shutil.rmtree(guard, ignore_errors=True)
    output = proc.stdout + proc.stderr
    said, exactly = why_it_failed(output, cwd)
    return {"result": _classify(proc, output, ends_on_its_word(cmd, cwd)), "summary": _summary_line(output),
            "exit_code": proc.returncode, "tests": _counts(output, proc.returncode)[0],
            **({"error": said, "error_id": exactly} if said else {})}


class NoWorktree(RuntimeError):
    """The commit is in the repository and git still would not check it out anywhere; the
    message is git's reason."""


def _scratch_checkout(repo: Path, sha: str):
    """A checkout of `sha` in a temp dir (`fresh_tree.py`), or None when the commit is not
    here. The checkout under test is never touched, and this one is removed when
    verification ends. A commit that is here and still gets no tree raises `NoWorktree`:
    until 2026-12-12 that read as a commit missing from the repository."""
    known = _run(["git", "-C", str(repo), "rev-parse", "--verify", "-q", f"{sha}^{{commit}}"],
                 env=git_env())
    if known.returncode != 0:
        return None
    tmp = Path(tempfile.mkdtemp(prefix="verdict-verify-"))
    problem = check_out(repo, known.stdout.strip(), tmp)
    if problem:
        shutil.rmtree(tmp, ignore_errors=True)
        raise NoWorktree(problem)
    return tmp


def worktree_note(reason, nested: bool) -> str:
    """The note for a commit that is here and still got no checkout: what git said, and
    where, so it never reads as a missing commit."""
    where = " inside the box" if nested else ""
    return f"could not check out the previous commit{where}: {reason} — verification ran at HEAD only"


def _paths(tree: Path) -> list[str]:
    """The folders of a checkout whose code has to be what runs. An editable install points at this checkout
    whatever the folder a test starts in, and PYTHONPATH outranks it."""
    return [str(p) for p in (tree / "src", tree) if p.is_dir()]


def _raced(side: str) -> dict:
    return {"unsettled": f"it did not answer the same way three times at {side}, so it may be green by chance",
            "races": True}


def _ask_again(ask, tree: Path, repo: Path) -> dict:
    """What two more runs a side say of a test that failed at the previous commit and passed at
    HEAD: {} when they agree, else why it shows no fix (`unsettled`), and `races` when it was the
    test that answered both ways and not a run that broke. One run a side closed a finding for good
    on a test that fails every other time (2026-12-22); a repro is asked as often
    (`replay_measure.SAMPLES`)."""
    for side, cwd, paths, want in (("the previous commit", tree, _paths(tree), "fail"),
                                   ("HEAD", repo, None, "pass")):
        odd = [said for said in (ask(cwd, paths)["result"] for _ in range(SAMPLES - 1)) if said != want]
        if {"pass", "fail"} & set(odd):
            return _raced(side)
        if odd:
            return {"unsettled": f"it broke in one of three runs at {side}"}
    return {}


def _remember(rec: dict, was, over_work: bool = False) -> None:
    """What a finding's last record says of the same test, which carried from night to night is the memory.
    A test that has answered both ways on one commit is never proof again, as a repro is not
    (`replay_measure._answered_both_ways`): three runs a side agree by chance too, one night in
    fifty."""
    was = was if isinstance(was, dict) and was.get("test") == rec["test"] else {}
    if was.get("races"):
        rec.update(races=True, unsettled=was.get("unsettled") or "it has answered both ways before")
    elif rec.get("head_sha") and was.get("head_sha") == rec["head_sha"] \
            and {was.get("at_head"), rec["at_head"]} == {"pass", "fail"}:
        rec.update(races=True, unsettled="it has failed and passed on one commit, so it may be green "
                                         "by chance")
    # Today's test over the older code has no word on what that commit's own test said there.
    todays = {"test_copied_from_head", "support_copied_from_head"} & set(rec)
    rec.update(first_word(was, {} if todays else rec, "fail", "pass", over_work))


def _bring_test(repo: Path, tree: Path, test_file: str) -> dict:
    """Put a cited test as this checkout has it, and every conftest.py above it, into another tree
    → what differed there, for the record."""
    # The counterfactual is the NEW test against the OLD source, so the test file always comes from
    # HEAD. Copying only when the file was absent read presence of the file as presence of the
    # test: a regression test appended to an existing test file left the old file in place, which
    # does not contain that test at all, so at_previous read `error` and nothing could ever verify
    # (VERDICT-F-25). A test is not only its file, either. A regression test that lands with the
    # fixture it needs left that fixture at HEAD, so the old commit met a test whose conftest it had
    # never seen and errored — which is not a measurement (VERDICT-F-33).
    brought: dict = {}
    for rel in (test_file, *_conftest_chain(repo, test_file)):
        src, dst = Path(repo) / rel, tree / rel
        if not src.is_file() or (dst.exists() and dst.read_bytes() == src.read_bytes()):
            continue
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(src, dst)
        if rel == test_file:
            brought["test_copied_from_head"] = True
        else:
            brought.setdefault("support_copied_from_head", []).append(rel)
    return brought


def _afresh(repo: Path, sha: str, ask, want: str, lay=None) -> dict:
    """What a test says three times over on a fresh checkout of `sha`, where `lay` may put files first: the
    first answer that is not `want`, or the last that is. `BOTH_WAYS` when it failed and passed there, and
    `unavailable` when there is no such tree."""
    try:
        fresh = _scratch_checkout(repo, sha)
    except NoWorktree:
        fresh = None
    if fresh is None:
        return {"result": "unavailable"}
    try:
        if lay is not None and lay(fresh):
            return {"result": "unavailable"}
        tree = in_checkout(repo, fresh)
        _drop_bytecode(tree)
        for run in range(SAMPLES):
            said = ask(tree, _paths(tree))
            if said["result"] != want:
                return {**said, "result": BOTH_WAYS} if run and said["result"] in ("pass", "fail") else said
        return said
    finally:
        _remove_scratch(repo, fresh)


def _shown_on_a_fresh_head(repo: Path, sha: str, work: dict | None, test_id: str, ask) -> dict:
    """What a fresh checkout of HEAD says of a test that failed on one of the previous commit and passes
    in this one: {} when it passes there too, three times over. A fresh checkout lacks what git does
    not hold, an ignored settings file or an installed package, and this one has it: a test that needs
    such a file failed before, passed today and closed a live Critical as a verified fix (VERDICT-F-96).
    So where HEAD's is red too it is `unsettled`, unless the uncommitted `work` laid over it turns it
    green: then what mends the finding is not committed yet (`uncommitted`)."""
    def todays_test(fresh) -> None:
        # The commit may hold an older test of that name, which asked less and was green over the defect:
        # by it a fix nobody had committed was called committed.
        _bring_test(repo, in_checkout(repo, fresh), file_of(repo, test_id))

    def and_the_work(fresh) -> str:
        todays_test(fresh)
        return tree_state.lay(repo, work, fresh)

    for lay in (todays_test, *([and_the_work] if tree_state.dirty(work) else [])):
        said = _afresh(repo, sha, ask, "pass", lay)["result"]
        if said == "pass":
            return {"uncommitted": True} if lay is and_the_work else {}
        if said == BOTH_WAYS:
            return _raced("a fresh checkout of HEAD")
        if said == "unavailable":
            return {"unsettled": "it could not be asked on a fresh checkout of HEAD, as it was at the previous commit"}
    return {"unsettled": "it does not pass on a fresh checkout of HEAD either, so what it lacked at the "
                         "previous commit may be a file git does not hold"}


def _by_its_own_file(repo: Path, finding: dict, rec: dict, sha: str, ask) -> dict:
    """`mended_by`, the one file whose change turns a cited test green, or why nothing says so (`waits`). On
    the previous commit, its own test and all, the test fails; there, with only the finding's own file
    (`own_file.py`) as HEAD has it, it passes."""
    if rec.get("quiet_at"):
        return {"waits": f"it passed at {rec['quiet_at'][:7]}, where this finding stood open, and no earlier run saw "
                         "it fail, so it may show something else"}
    before, stands_in = str(rec["previous_sha"]), file_of(repo, rec["test"])
    path, held, why = own_file(repo, finding.get("evidence"), before, sha,
                               [stands_in] if stands_in and (repo / stands_in).is_file() else [])
    if why := why or unmended(repo, finding, path, before, sha):
        return {"waits": why}

    def with_it(fresh) -> None:
        (in_checkout(repo, fresh) / path).write_bytes(held)

    was = _afresh(repo, before, ask, "fail")
    now = _afresh(repo, before, ask, "pass", with_it) if was["result"] == "fail" else {"result": "not asked"}
    said = {was["result"], now["result"]}
    if BOTH_WAYS in said:
        return _raced("the previous commit")
    if "unavailable" in said:
        return {"waits": "the previous commit could not be checked out again"}
    if "not asked" in said:
        return {"waits": f"as the previous commit had it, the test {'passes' if 'pass' in said else 'cannot run'} "
                         "there, so what shows the defect came with the change"}
    if "pass" not in said:
        return {"waits": f"with only {path} as at HEAD, the previous commit "
                         f"{'cannot run it' if 'error' in said else 'still fails it'}, so something else changed too"}
    fewer = fewer_tests(was.get("tests") or {}, now.get("tests") or {})
    return {"waits": f"with only {path} as at HEAD, {fewer}"} if fewer else {"mended_by": path}


def _drop_bytecode(root: Path) -> None:
    """Remove every `__pycache__` under `root`.

    Belt to `PYTHONDONTWRITEBYTECODE`'s braces: the variable stops this run
    writing a cache, and this stops it reading one an earlier run left. The
    measurement that named the cost: a re-injection campaign against this
    project killed 4 of 5 mutants with the cache in place and 5 of 5 with it
    swept, while the check the contract prescribed — printing the loaded
    module's `__file__` — was correct in both cases, because the path was never
    what was wrong (VERDICT-F-50).
    """
    for cache in Path(root).rglob("__pycache__"):
        shutil.rmtree(cache, ignore_errors=True)


def _remove_scratch(repo: Path, tmp: Path) -> None:
    drop(repo, tmp)


def verify_findings(repo: Path, previous: dict | None, test_one_cmd: str | None,
                    previous_sha: str | None, known_ids=None,
                    added_ids=None, run=None, work: dict | None = None) -> tuple[dict, list[str]]:
    """Re-run each open finding's cited test at HEAD and at the previous
    commit → ({finding id: record}, notes).

    A record's `at_previous`/`at_head` are `pass`, `fail`, `error` or
    `unavailable`. `merge` turns fail→pass into `fix_verified`, refuses a
    resolution whose test still fails at HEAD, and leaves everything else
    alone: pass at both commits means the test did not demonstrate the defect
    — or the old source was not what ran — and the harness cannot tell which.
    `work` is what this checkout holds and HEAD does not (`tree_state.read`).
    """
    notes: list[str] = []
    uncommitted = tree_state.dirty(work)
    run = run or _run_test
    open_prior = [f for f in ((previous or {}).get("findings") or [])
                  if isinstance(f, dict) and is_open(f)]
    if not open_prior:
        return {}, notes
    if not test_one_cmd:
        notes.append("fix verification off: set `test_one_cmd` in the profile (with `{id}` "
                     "where the test id goes) to re-run each resolved finding's cited test "
                     "at the previous commit and at HEAD")
        return {}, notes
    known = {str(k).replace("\\", "/") for k in known_ids} if known_ids else None
    preferred = {str(k).replace("\\", "/") for k in (added_ids or ())}
    cited, unresolved, uncited = [], [], 0
    for f in open_prior:
        resolved = cited_tests(f, known, preferred)
        if resolved:
            cited.append((f, resolved))
        elif cited_tests(f):
            unresolved.append((str(f.get("id") or "?"), cited_tests(f)[0]))
        else:
            uncited += 1
    if uncited:
        notes.append(f"{uncited} open finding(s) cite no test id, so the harness cannot "
                     "fix-verify them")
    if unresolved:
        shown = ", ".join(f"{fid} ({tid})" for fid, tid in unresolved[:5])
        more = f" and {len(unresolved) - 5} more" if len(unresolved) > 5 else ""
        notes.append("cited test is not in the collected id ledger, so nothing was run for "
                     f"{shown}{more} — a node id in prose is text, not a citation")
    if len(cited) > VERIFY_MAX_FINDINGS:
        notes.append(f"fix verification capped at {VERIFY_MAX_FINDINGS} of {len(cited)} "
                     "findings with a cited test")
        cited = cited[:VERIFY_MAX_FINDINGS]
    if not cited:
        return {}, notes

    # Which test, decided before anything runs. A node id in prose is text,
    # not a citation, however many there are. Several with none declared was
    # refused first (run 12 verified VERDICT-F-26 against an id quoted inside
    # another finding's evidence); a single one was kept as "the conservative
    # direction" in 0.79.0 — it could only hold a finding open — and then
    # mis-selected on six consecutive runs, never once refusing anything, while
    # stamping a measurement of an unrelated test on the finding every time.
    # So a prose citation, one or several, gets a record that says so and no
    # run at all. `verification_test` is how a test becomes somebody's choice.
    results: dict = {}
    runnable, unselectable = [], []
    for finding, tests in cited:
        test_id, how = select_test(finding, tests, preferred)
        if how == "first_cited":
            n = len(tests)
            results[str(finding.get("id"))] = {
                "test": None, "selected_by": "unselectable", "candidates": n,
                "candidate_tests": tests[:VERIFY_CANDIDATES_SHOWN],
                "previous_sha": previous_sha,
                "at_previous": "unavailable", "at_head": "unavailable",
                "summary": (f"not run: {n} test{'s' if n != 1 else ''} cited in prose, "
                            "none declared as verification_test")}
            unselectable.append(str(finding.get("id") or "?"))
        else:
            runnable.append((finding, tests, test_id, how))
    if unselectable:
        shown = ", ".join(unselectable[:5])
        more = f" and {len(unselectable) - 5} more" if len(unselectable) > 5 else ""
        notes.append(f"nothing was run for {shown}{more}: each cites tests only in prose "
                     "and declares none as `verification_test` — a node id in prose is "
                     "text, not a citation; declare it to make the measurement count")
    if not runnable:
        return results, notes

    scratch = None
    head_sha = _run(["git", "-C", str(repo), "rev-parse", "HEAD"], env=git_env()).stdout.strip()
    if previous_sha and str(previous_sha) == head_sha and not uncommitted:
        # One commit is no fix, whatever a racing test says of it on two tries (2026-12-22).
        notes.append("HEAD has not moved since the previous run — verification ran at HEAD only")
    elif previous_sha:
        try:
            scratch = _scratch_checkout(repo, str(previous_sha))
        except NoWorktree as exc:
            notes.append(worktree_note(exc, sandbox.nested()))
        else:
            if scratch is None:
                notes.append(f"previous commit {str(previous_sha)[:7]} is not in this "
                             "repository — verification ran at HEAD only")
    else:
        notes.append("no previous commit recorded — verification ran at HEAD only")

    tree, turned = in_checkout(repo, scratch) if scratch is not None else None, []
    try:
        # The new test against the old source: today's version of each cited test, and of its conftest.
        brought = {name: _bring_test(repo, tree, name)
                   for name in sorted({file_of(repo, test_id) for _, _, test_id, _ in runnable})} if tree else {}
        for finding, tests, test_id, how in runnable:
            rec = {"test": test_id, "selected_by": how, "candidates": len(tests),
                   "previous_sha": previous_sha,
                   **({"head_sha": head_sha} if head_sha and not uncommitted else {}),
                   "at_previous": "unavailable", "at_head": None}
            head, said = run(test_one_cmd, test_id, repo, repo, VERIFY_TIMEOUT_S), {}
            rec["at_head"] = head["result"]
            if tree is not None:
                rec.update(brought[file_of(repo, test_id)])
                _drop_bytecode(tree)
                rec["pythonpath"] = _paths(tree)
                said = run(test_one_cmd, test_id, tree, repo, VERIFY_TIMEOUT_S, pythonpath=rec["pythonpath"])
                rec["at_previous"] = said["result"]
            rec["summary"] = " → ".join(p for p in (said.get("summary"), head.get("summary")) if p)
            _remember(rec, finding.get("verification"), tree_state.stood_on_work(previous))
            results[str(finding.get("id"))] = rec
            if (rec["at_previous"], rec["at_head"]) == ("fail", "pass") and "unsettled" not in rec:
                turned.append((finding, rec))
        started = time.monotonic()
        for finding, rec in turned:
            if time.monotonic() - started > VERIFY_BUDGET_S:
                rec["unsettled"] = "the time for it ran out before the change was confirmed"
                continue

            def ask(cwd, paths, test_id=rec["test"]):
                return run(test_one_cmd, test_id, cwd, repo, VERIFY_TIMEOUT_S, pythonpath=paths)

            # HEAD was this checkout, with all git does not hold. The other side had none of it.
            rec.update(_ask_again(ask, tree, repo) or _shown_on_a_fresh_head(repo, head_sha, work, rec["test"], ask)
                       or _by_its_own_file(repo, finding, rec, head_sha, ask))
    finally:
        if scratch is not None:
            _remove_scratch(repo, scratch)
    return results, notes


def _why_not_closed(rec: dict) -> str:
    """Why a cited test that failed at the previous commit and passes on this checkout closes no finding by
    itself, or "". The word of an experiment that ran, and nothing less: a record without one, an older
    `facts.json`'s among them, closes nothing."""
    if rec.get("unsettled") or rec.get("uncommitted"):
        return str(rec.get("unsettled") or "what mends it is not committed yet")
    return "" if rec.get("mended_by") else str(rec.get("waits") or "nothing says which change mends it")


def _apply_verification(entry: dict, prior: dict | None, verification: dict,
                        measured_at: str | None = None) -> None:
    """Stamp the measurement on a finding, and refuse a resolution it contradicts.

    Runs before the outcome is derived, so a verified fix reaches the ledger as
    `confirmed` and a refused one stays undecided. A cited test that still
    fails at HEAD overrides both an explicit `resolved` and silence: neither a
    claim nor an absence can close a finding whose demonstrating test fails on
    the code being judged.
    """
    key = str(entry.get("id") or (prior or {}).get("id") or "")
    # The last time the harness ran this finding's test is a date the finding
    # keeps: "STILL_OPEN 12d, measured yesterday" and "STILL_OPEN 12d, never
    # measured" are two different sentences, and only one of them is a reason
    # to declare a `verification_test`.
    if prior and prior.get("last_verified_at") and not entry.get("last_verified_at"):
        entry["last_verified_at"] = prior["last_verified_at"]
    rec = verification.get(key) if verification else None
    if not rec:
        return
    entry["verification"] = rec
    if rec.get("at_head") in ("pass", "fail") and measured_at:
        # A measurement is a test that ran on the code under judgment. An
        # `error` or an `unavailable` did not run it, and dates nothing.
        entry["last_verified_at"] = measured_at
    resolving = entry.get("delta") == "RESOLVED"
    # Nobody named it this run (`finalize_carry.hold_unmentioned`): silence closes nothing, and
    # the finding's own test still may.
    unnamed = "carried_forward" in entry and not resolving
    # Two directions, two bars. A prose citation, one or several, no longer
    # reaches here from `verify_findings` at all — it is reported
    # `unselectable` and nothing runs (VERDICT-F-26) — so a record here rests
    # on a chosen test, or arrived by hand. Refusing is the conservative
    # direction: a finding held open costs a re-read, so a test that fails on
    # the code under judgment may refuse, whatever chose it.
    if rec.get("at_head") == "fail":
        if resolving:
            entry["status"] = "open"
            entry["delta"] = "STILL_OPEN"
            entry.pop("fix_verified", None)
            entry["resolution_refused"] = (
                f"{rec['test']} still fails at HEAD — measured by verdict-facts, so the "
                "resolution is not accepted")
        elif unnamed:
            entry["carried_forward"] = ("not named in this run's judgment, and its cited test "
                                        "still fails at HEAD — held open by measurement")
        return
    if (resolving or unnamed) and rec.get("at_previous") == "fail" and rec.get("at_head") == "pass":
        if not _chosen(rec):
            # The flattering direction needs a chosen test. A pytest id merely
            # quoted in a finding's prose wrote `fix_verified: true`, a
            # "verification (measured)" evidence line and a confirmed row into
            # the track record that grades the tester — the same pick that was
            # already too weak to refuse with (VERDICT-F-72). Recorded, not
            # weighed; `_stamp_outcome` reads the same mark.
            rec["not_weighed"] = ("measured fail→pass on a test cited only in prose — a "
                                  "confirmation must rest on a test somebody chose; declare "
                                  "`verification_test` to make it count")
            return
        if unnamed and (why := _why_not_closed(rec)):
            # Left for a run with judgment, and said where a reader looks (`gate.py`, the report).
            entry["fix_suspected"] = (f"its cited test {rec['test']} fails at the previous commit and "
                                      f"passes on this checkout, and that settles nothing: {why}")
            return
        if rec.get("unsettled"):
            return
        if unnamed:
            entry.update(status="resolved", delta="RESOLVED",
                         resolved_by="measurement (verification_test)",
                         carried_forward=("not named in this run's judgment; its cited test fails "
                                          "at the previous commit, and passes there with only "
                                          f"{rec['mended_by']} as at HEAD — resolved by measurement"))
        entry["fix_verified"] = True
        if measured_at:
            # The verified-fix date — when the harness watched the guard fail
            # at the old commit and pass at HEAD — not the fix commit's own
            # date, which nobody bisected. Fix latency is measured from here.
            entry["fixed_at"] = measured_at[:10]
        sha7 = str(rec.get("previous_sha") or "")[:7]
        entry["evidence"] = [*(str(e) for e in (entry.get("evidence") or [])),
                             f"verification (measured): {rec['test']} fails at {sha7} "
                             "and passes at HEAD"]
