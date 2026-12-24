"""Whether a failing test was failing before the change under review.

A suite with one test that has been red for months reads as this change's failure. In September's
paired runs such a test cost the tester 4 to 6 of its 40 calls to classify, and it found 3 of 10
known defects; with the test taken out it found 7. The owner approved this on 2026-09-28 (H-26).

So the harness asks the code. Each test a red gate names runs alone twice: on this checkout, and on a
fresh checkout of the commit the change started from. What comes out is written beside the test's
name (`gates.<name>.failures.before`) and changes no verdict: a red gate is a red gate.

"Failing already" is the word that could excuse a real regression, so it is earned. A fresh checkout
has nothing that is not committed, and a test can fail there for that alone. The two failures have to
say the same thing, and it must not be the kind of error a missing file or service gives. Where only
a number or a quoted word differs, that is said: a clock does it, and so does a refund that was a cent
short for a year and is a hundred times too high now.
"""
from __future__ import annotations

import re
import sys
import time
from pathlib import Path

try:
    from .facts_verify import NoWorktree, _drop_bytecode, _remove_scratch, _run_test, _scratch_checkout
    from .harness_common import _git, in_checkout
except ImportError:  # executed as a bare script
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from facts_verify import NoWorktree, _drop_bytecode, _remove_scratch, _run_test, _scratch_checkout
    from harness_common import _git, in_checkout

MAX_SECONDS = 120               # for every test together: a red night is still a night
TEST_TIMEOUT_S = 60

ALREADY, PASSED, ABSENT, ALONE = ("failing already", "passed there", "not there yet",
                                  "passes here when it runs alone")
_NOTHING_TO_RUN = (4, 5)        # pytest: no such test, and nothing collected
_ENVIRONMENT = re.compile(r"^(?:[\w.]+\.)?(?:FileNotFound|ModuleNotFound|Import|Permission|Connection\w*|"
                          r"OS|IO|Timeout|Operational|CalledProcess|NotADirectory)Error\b")


def started_from(repo: Path, sha_range, sha, uncommitted: bool) -> str | None:
    """The commit the change under review started from: where its branch left the other end of the
    range, or the measured commit itself under work nobody has committed. None when nothing
    changed."""
    base = _git(["merge-base", re.split(r"\.{2,3}", str(sha_range))[0], str(sha)], repo) \
        if sha_range and sha else None
    return base if base and base != sha else str(sha) if sha and uncommitted else None


def _plainly(error) -> str:
    """An error without the addresses in it, which no two runs share."""
    return re.sub(r"0x[0-9a-fA-F]+", "0x…", str(error or ""))


def _shape(error) -> str:
    """An error without the numbers in it either."""
    return re.sub(r"\d+", "#", _plainly(error))


def _compare(here: dict, there: dict, known_there: bool) -> str:
    if here["result"] == "pass":
        return ALONE
    if there["result"] == "pass":
        return PASSED
    now, then = here.get("error"), there.get("error")
    if not known_there or (there.get("exit_code") in _NOTHING_TO_RUN and not then):
        return ABSENT
    if not now or not then:
        return f"unclear: it did not pass there, and why is not said ({there.get('summary') or 'no output'})"
    if _shape(now) != _shape(then):
        return f"unclear: it fails there with another error ({then})"
    if _ENVIRONMENT.match(now):
        return (f"unclear: it fails the same way there, with an error that a fresh checkout gives for "
                f"whatever is not committed ({now})")
    same = here.get("error_id", _plainly(now)) == there.get("error_id", _plainly(then))
    return ALREADY if same else f"{ALREADY}, with other values ({then})"


def ask(repo: Path, gates: dict, named: dict, base: str | None, template: str | None,
        run=_run_test, seconds: float = MAX_SECONDS, now=time.monotonic) -> None:
    """Write `failures.before` on every red gate in `gates` that named its failing tests. `named`
    holds those names as the runner printed them, in the order of `failures.tests`, which are
    cleaned for the record. `base` is `started_from`'s answer; with None there is no before."""
    asked = [(gate["failures"], raw, shown) for name, gate in gates.items()
             if gate.get("result") == "fail" and gate.get("failures")
             for raw, shown in zip(named.get(name) or [], gate["failures"]["tests"])]
    if not asked or not base:
        return
    for found, _, _ in asked:
        found["before"] = {"commit": base, "tests": {}}
    if not template or "{id}" not in template:
        for found, _, _ in asked:
            found["before"] = {"commit": base, "not_asked": (
                "no `test_one_cmd` with `{id}` in the profile, so one test cannot be run alone")}
        return
    try:
        scratch = _scratch_checkout(repo, base)
        why = "" if scratch else f"commit {base[:7]} is not in this repository"
    except NoWorktree as exc:
        scratch, why = None, str(exc)
    started, tree = now(), in_checkout(repo, scratch) if scratch else None
    try:
        for found, raw, shown in asked:
            left = seconds - (now() - started)
            found["before"]["tests"][shown] = (
                f"not asked: {why}" if tree is None else "not asked: the time for this ran out"
                if left <= 0 else _one(repo, tree, raw, template, run, min(TEST_TIMEOUT_S, left)))
    finally:
        if scratch is not None:
            _remove_scratch(repo, scratch)


def _one(repo: Path, tree: Path, test: str, template: str, run, timeout: float) -> str:
    here = run(template, test, repo, repo, timeout)
    if here["result"] == "pass":
        return ALONE
    if here.get("exit_code") in _NOTHING_TO_RUN and not here.get("error"):
        return "not asked: the runner finds no test by the name it printed"
    paths = [str(p) for p in (tree / "src", tree) if p.is_dir()]
    _drop_bytecode(tree)
    there = run(template, test, tree, repo, timeout, pythonpath=paths)
    file = test.split("::", 1)[0]
    return _compare(here, there, "::" not in test or (tree / file).exists() or not (repo / file).exists())


def _plain(test_id: str) -> str:
    """One spelling for a test that a report calls `tests.test_a.T::test_x` and pytest
    `tests/test_a.py::T::test_x`."""
    return re.sub(r"\.py(?=::)", "", str(test_id)).replace("\\", "/").replace("/", ".").replace("::", ".")


def of(facts: dict, test_id: str) -> tuple[str, str] | None:
    """`(what became of the question, the commit it was asked of)` for one failing test, or None."""
    for gate in (facts.get("gates") or {}).values():
        before = ((gate or {}).get("failures") or {}).get("before") or {}
        for name, said in (before.get("tests") or {}).items():
            if _plain(name) == _plain(test_id):
                return said, str(before.get("commit") or "")
    return None


def evidence(facts: dict, test_id: str) -> list[str]:
    """What a finding filed from this failing test says about the time before the change."""
    said, at = of(facts, test_id) or ("", "")
    return [f"{test_id} was failing already at {at[:7]}, before this change{said[len(ALREADY):]}: the "
            "harness ran it there"] if said.startswith(ALREADY) else []
