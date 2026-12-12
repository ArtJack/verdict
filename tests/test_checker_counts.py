"""A type checker's error count is never a test count (VRD-F8).

The pytest dialect read any `N error` as pytest's, so mypy's `Found 36 errors in 27 files`, and a
ratchet over mypy that prints the same total on a passing run, were recorded as 36 test errors.
Since the run's `tests` block adds up every counting gate (0.96.3), a green night's owner summary
counted them beside the passes, over a suite in which nothing had errored.

The checker's count is still read, as `counts_dialect: checker`: a red type gate says
`fail (40 errors)`, and a gate that was parsed before is not left `counts_unparsed` now, which
would refuse every sweep over it. It is kept out of everything that asks whether a test ran.
"""

import json
import subprocess
import sys

import pytest

from verdict_mcp.facts_suite import CHECKER, _counts, runner_counts, total_counts
from verdict_mcp.gate_outcome import describe
from verdict_mcp.harness import facts_main
from verdict_mcp.local_owner_summary import owner_summary
from verdict_mcp.local_verdict import counts_measured
from verdict_mcp.runner_sweep import sweep_blockers
from verdict_mcp.validate import _unmeasured_suite

MYPY = "Found 36 errors in 27 files (checked 300 source files)\n"
RATCHET = "typecheck ratchet: 36 errors in 27 files, none above the recorded count\n"
PYTEST = "3 passed, 1 skipped in 0.42s\n"


@pytest.mark.parametrize("output,errors", [
    (MYPY, 36),
    (RATCHET, 36),
    ("a.py:3: error: Incompatible return value\nFound 1 error in 1 file (checked 2 source files)\n",
     1),
    ("Found 36 errors.\n[*] 12 fixable with the `--fix` option.\n", 36),
    ("✖ 36 problems (30 errors, 6 warnings)\n", 30),
    ("36 errors, 2 warnings, 0 informations \n", 36),
])
def test_a_checkers_errors_are_read_as_a_checkers(output, errors):
    assert _counts(output) == ({"errors": errors}, CHECKER)


@pytest.mark.parametrize("output,counts", [
    ("==== 3 failed, 10 passed, 2 skipped in 1.23s ====\n",
     {"failed": 3, "passed": 10, "skipped": 2}),
    ("1 failed, 1 passed, 2 errors in 0.51s\n", {"failed": 1, "passed": 1, "errors": 2}),
    ("ERROR test_a.py\n!!! Interrupted: 2 errors during collection !!!\n==== 2 errors in 0.31s ====\n",
     {"errors": 2}),
    ("5 passed\n", {"passed": 5}),
])
def test_a_test_runners_summary_is_still_pytests(output, counts):
    assert _counts(output) == (counts, "pytest")


def test_the_last_summary_is_the_runs_not_one_a_failing_test_printed():
    output = ("---- Captured stdout call ----\n5 passed in 0.10s\n"
              "FAILED test_x.py::test_nested\n1 failed, 3 passed in 2.04s\n")
    assert _counts(output) == ({"failed": 1, "passed": 3}, "pytest")


def _gates():
    return {"suite": {"result": "pass", "counts": {"passed": 3, "skipped": 1},
                      "counts_dialect": "pytest", "duration_s": 0.5},
            "types": {"result": "pass", "counts": {"errors": 36}, "counts_dialect": CHECKER,
                      "duration_s": 2.0}}


def test_a_checkers_errors_never_add_to_the_tests():
    gates = _gates()
    assert total_counts(gates) == {"passed": 3, "skipped": 1, "collected": 4, "duration_s": 0.5}
    assert runner_counts(gates["types"]) == {} and runner_counts(gates["suite"])
    assert describe({**gates["types"], "result": "fail", "counts": {"errors": 40}}) \
        == "fail (40 errors)", "a red checker still says how it ended"


def test_a_checker_alone_measures_no_test():
    only = {"types": _gates()["types"]}
    assert counts_measured({"gates": only}) is False
    assert counts_measured({"gates": _gates()}) is True
    assert _unmeasured_suite({"verdict": "pass", "gates": only}), "a pass needs a test that ran"
    assert "no gate produced test counts" in sweep_blockers({"gates": only}, {}, [], None)


def test_a_night_with_a_type_gate_counts_only_its_tests(tmp_path):
    """Through the harness: the suite and a type gate at its baseline, both green."""
    repo = tmp_path / "Proj"
    repo.mkdir()
    (repo / "suite.py").write_text(f"print({PYTEST!r})\n", encoding="utf-8")
    (repo / "types.py").write_text(f"print({MYPY!r})\n", encoding="utf-8")
    for args in (["init", "-qb", "main"], ["add", "-A"], ["commit", "-qm", "base"]):
        subprocess.run(["git", "-c", "user.email=t@t", "-c", "user.name=t", "-C", str(repo),
                        *args], capture_output=True, text=True, check=True)
    qa = tmp_path / "qa"
    (qa / "reports").mkdir(parents=True)
    py = f'"{sys.executable}"'
    (qa / "profile.md").write_text(
        f"---\ngates:\n  suite: {py} suite.py\n  types: {py} types.py\n---\n\n"
        "# QA Profile — proj\n\nProject-Key: proj\n", encoding="utf-8")
    assert facts_main(["--repo", str(repo), "--qa-root", str(qa)]) == 0
    facts = json.loads((qa / "facts.json").read_text(encoding="utf-8"))
    types = facts["gates"]["types"]
    assert (types["counts"], types["counts_dialect"]) == ({"errors": 36}, CHECKER)
    assert "counts_unparsed" not in types, "parsed before, parsed now: no sweep is refused"
    assert facts["tests"].get("errors", 0) == 0
    assert facts["tests"]["collected"] == 4, "three passed and one skipped, no type error"
    summary = owner_summary(facts, [], [], [], 0, 0, 0, 0)
    assert summary.startswith("The project's tests ran: 3 passed, 1 skipped.")
    assert "error" not in summary
