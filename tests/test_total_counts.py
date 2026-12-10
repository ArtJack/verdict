"""The run's `tests` block adds up every counting gate; it is not the last gate's numbers.

second-brain has two counting gates, pytest (552 tests) and vitest (40). The counts were merged
with `dict.update`, so its record said "passed 40, collected 40" for months, and on 2026-12-09
the owner's summary put the web gate's 40 passes beside the Python suite's 1 failure and
22 errors: "(suite): 40 passed, 1 failed".
"""
import json
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "src"))
from verdict_mcp.facts_suite import total_counts  # noqa: E402
from verdict_mcp.harness import facts_main  # noqa: E402

PYTEST_RED = "1 failed, 529 passed, 1 warning, 22 errors in 4.77s"
VITEST = " Test Files  6 passed (6)\n      Tests  40 passed (40)\n"


def test_two_counting_gates_are_added_up_and_a_gate_without_counts_is_left_out():
    gates = {
        "suite": {"counts": {"passed": 529, "failed": 1, "errors": 22}, "duration_s": 5.45},
        "web": {"counts": {"collected": 40, "passed": 40}, "duration_s": 0.61},
        "lint": {"counts_unparsed": "no recognised runner summary", "duration_s": 0.07},
    }
    assert total_counts(gates) == {"passed": 569, "failed": 1, "errors": 22,
                                   "collected": 592, "duration_s": 6.06}


def test_one_gate_keeps_the_runners_own_total_over_the_sum_of_its_parts():
    """A test that errors during collection is in the runner's total and in no part."""
    gates = {"suite": {"counts": {"collected": 12, "passed": 10, "failed": 1},
                       "duration_s": 2.0}}
    assert total_counts(gates) == {"passed": 10, "failed": 1, "collected": 12,
                                   "duration_s": 2.0}
    assert total_counts({}) == {}
    assert total_counts({"lint": {"duration_s": 1.0}}) == {}, "no counts, no block"


def _git(repo, *args):
    subprocess.run(["git", "-c", "user.email=t@t", "-c", "user.name=t", "-C", str(repo),
                    *args], capture_output=True, text=True, check=True)


def test_the_facts_of_a_run_with_two_counting_gates_hold_both(tmp_path):
    """Through the harness: two gates that print what second-brain's printed on 2026-12-09."""
    repo = tmp_path / "Proj"
    repo.mkdir()
    (repo / "suite.py").write_text(f"print({PYTEST_RED!r})\nraise SystemExit(1)\n",
                                   encoding="utf-8")
    (repo / "web.py").write_text(f"print({VITEST!r})\n", encoding="utf-8")
    _git(repo, "init", "-qb", "main")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-qm", "base")
    qa = tmp_path / "qa"
    (qa / "reports").mkdir(parents=True)
    py = f'"{sys.executable}"'
    (qa / "profile.md").write_text(
        f"---\ngates:\n  suite: {py} suite.py\n  web: {py} web.py\n---\n\n"
        "# QA Profile — proj\n\nProject-Key: proj\n", encoding="utf-8")
    assert facts_main(["--repo", str(repo), "--qa-root", str(qa)]) == 0
    facts = json.loads((qa / "facts.json").read_text(encoding="utf-8"))
    assert facts["gates"]["suite"]["counts"] == {"passed": 529, "failed": 1, "errors": 22}
    assert facts["gates"]["web"]["counts"]["passed"] == 40
    tests = facts["tests"]
    assert (tests["passed"], tests["failed"], tests["errors"]) == (569, 1, 22)
    assert tests["collected"] == 592, "552 Python tests and 40 web tests"
