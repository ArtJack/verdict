"""Branch coverage of the changed lines, and a coverage command where the profile names none.

ISTQB audit, 2026-11-29:
- Branch coverage was never measured, because the coverage run read only executed and missing lines.
- Statement coverage was measured in 4 of 12 eval runs. The other eight profiles named no
  coverage_suite_cmd, though coverage.py was installed.
"""

import sys

from verdict_mcp.facts_branches import branch_lines, suggested_coverage_cmd
from verdict_mcp.harness import collect, merge, render_report

from conftest import judgment
from test_diff_coverage import CMD, base_repo, commit, qa_with_previous


def test_a_changed_if_whose_false_side_no_test_takes_is_counted(tmp_path):
    """Every changed line but one ran, so line coverage looks nearly complete. The branch count shows
    the `if` was only ever true."""
    r, sha_a = base_repo(tmp_path)
    (r / "mod.py").write_text("def a(x):\n    if x > 0:\n        return x + 1\n    return 0\n",
                              encoding="utf-8")
    commit(r, "guard a")
    facts = collect(r, qa_with_previous(tmp_path, sha_a), [], coverage_suite_cmd=CMD)
    br = facts["coverage"]["branches"]
    assert br["status"] == "measured", br
    assert (br["changed_branches"], br["changed_branches_taken"], br["percent"]) == (2, 1, 50), br
    assert br["per_file"]["mod.py"]["not_taken"] == ["2->4"]
    report = render_report(merge(facts, judgment(), None))
    assert "Branch coverage: 1/2 branches leaving changed lines taken (50%)" in report
    assert "mod.py: never taken 2->4" in report


def test_statement_only_data_reads_unmeasured_never_zero():
    br = branch_lines({"mod.py": {"executed_lines": [1, 2], "missing_lines": []}}, {"mod.py": {1, 2}})
    assert br["status"] == "unmeasured" and "--cov-branch" in br["reason"]
    assert "**unmeasured**" in render_report({"coverage": {"status": "measured", "changed_lines": 2,
                                                            "changed_lines_executed": 2, "changed_files": 1,
                                                            "branches": br}, "not_tested": ["x"]})


def test_an_arc_that_leaves_the_function_is_named_exit():
    br = branch_lines({"m.py": {"executed_branches": [[3, 4]], "missing_branches": [[3, -1]]}}, {"m.py": {3}})
    assert br["per_file"]["m.py"] == {"branches": 2, "taken": 1, "not_taken": ["3->exit"]}


def test_arcs_from_unchanged_lines_are_not_the_change_s():
    br = branch_lines({"m.py": {"executed_branches": [[3, 4]], "missing_branches": [[3, 6]]}}, {"m.py": {9}})
    assert br == {"status": "measured", "changed_branches": 0, "changed_branches_taken": 0,
                  "percent": None, "per_file": {}}
    report = render_report({"coverage": {"status": "measured", "changed_lines": 1, "changed_lines_executed": 1,
                                         "changed_files": 1, "branches": br}, "not_tested": ["x"]})
    assert "Branch coverage: no branch leaves a changed line" in report


def test_a_pytest_suite_whose_interpreter_has_coverage_gets_a_suggestion(tmp_path):
    gates = [("lint", "ruff check ."), ("suite", f"{sys.executable} -m pytest -q")]
    assert suggested_coverage_cmd(tmp_path, gates) == f"{sys.executable} -m coverage run -m pytest -q"


def test_a_quoted_interpreter_keeps_its_quotes_in_the_suggestion(tmp_path):
    """How a Windows profile spells its interpreter, and any path with a space in it."""
    gates = [("suite", f'"{sys.executable}" -m pytest -q')]
    assert suggested_coverage_cmd(tmp_path, gates) == f'"{sys.executable}" -m coverage run -m pytest -q'


def test_no_suggestion_for_another_runner_or_an_interpreter_without_coverage(tmp_path):
    assert suggested_coverage_cmd(tmp_path, [("suite", "make test")]) is None
    assert suggested_coverage_cmd(tmp_path, []) is None
    fake = tmp_path / "bin" / "pythonnocov"
    fake.parent.mkdir()
    fake.write_text("#!/bin/sh\nexit 1\n", encoding="utf-8")
    fake.chmod(0o755)
    assert suggested_coverage_cmd(tmp_path, [("suite", f"{fake} -m pytest -q")]) is None


def test_the_facts_carry_the_suggestion_when_the_profile_names_no_coverage_command(tmp_path):
    r, sha_a = base_repo(tmp_path)
    suite = f"{sys.executable} -m pytest -q -p no:cacheprovider"
    facts = collect(r, qa_with_previous(tmp_path, sha_a), [("suite", suite)])
    cov = facts["coverage"]
    assert cov["status"] == "unavailable"
    assert cov["suggested_coverage_suite_cmd"] == f"{sys.executable} -m coverage run -m pytest -q -p no:cacheprovider"
    report = render_report(merge(facts, judgment(), None))
    assert "in the profile measures it next run" in report
    (tmp_path / "named").mkdir()
    named = collect(r, qa_with_previous(tmp_path / "named", sha_a), [("suite", suite)], coverage_suite_cmd=CMD)
    assert "suggested_coverage_suite_cmd" not in named["coverage"], "a named command is never second-guessed"
    (tmp_path / "broken").mkdir()
    broken = collect(r, qa_with_previous(tmp_path / "broken", sha_a), [("suite", suite)],
                     coverage_suite_cmd="exit 3")
    assert broken["coverage"]["status"] == "unavailable"
    assert "suggested_coverage_suite_cmd" not in broken["coverage"], \
        "a named command that failed is the profile's to fix, not replaced by a guess"


def test_a_probe_that_cannot_start_means_no_suggestion_never_a_guess(tmp_path):
    """The probe runs in the checkout; when it cannot even start (here the checkout is
    gone, so the working directory is), the answer is no suggestion."""
    gates = [("suite", f"{sys.executable} -m pytest -q")]
    assert suggested_coverage_cmd(tmp_path / "gone", gates) is None


def test_branch_coverage_says_nothing_it_did_not_measure_and_names_only_files_with_untaken_arcs():
    base = {"status": "measured", "changed_lines": 2, "changed_lines_executed": 2, "changed_files": 2}
    for branches in ({"status": "error"}, {}):
        report = render_report({"coverage": {**base, "branches": branches}, "not_tested": ["x"]})
        assert "Branch coverage" not in report, branches
    br = {"status": "measured", "changed_branches": 4, "changed_branches_taken": 3, "percent": 75,
          "per_file": {"a.py": {"branches": 2, "taken": 2, "not_taken": []},
                       "b.py": {"branches": 2, "taken": 1, "not_taken": ["3->5"]}}}
    report = render_report({"coverage": {**base, "branches": br}, "not_tested": ["x"]})
    assert "Branch coverage: 3/4 branches leaving changed lines taken (75%)" in report
    assert "b.py: never taken 3->5" in report and "a.py: never taken" not in report

