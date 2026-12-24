"""A gate that writes a report file and tries its tests again.

`pytest --junitxml={report} || pytest --lf --junitxml={report}` over five tests, one of them flaky, was recorded as one
test, and the other four were gone from the list of the suite's tests that night (fifth review of 0.97.0, 2026-12-24).
"""

import sys

import pytest

from verdict_mcp.gate_reports import own_files
from verdict_mcp.gates_run import run_gates

RUN = f'"{sys.executable}" -m pytest -q'
FLAKY = "import pathlib\nSEEN = pathlib.Path(__file__).with_name('seen')\n\n\ndef test_flaky():\n" \
        "    first = not SEEN.exists()\n    SEEN.write_text('')\n    assert not first\n"
BROKEN = "def test_broken():\n    assert 1 == 2\n"
FOUR = "".join(f"\n\ndef test_{n}():\n    pass\n" for n in range(4))


def gate(tmp_path, body, command):
    """The gate's record and the ids of its tests, for a suite of `body` and four tests that pass."""
    (tmp_path / "test_shop.py").write_text(body + FOUR, encoding="utf-8")
    results, ids = run_gates(tmp_path, [("suite", command.replace("pytest", RUN))])
    return results["suite"], ids


@pytest.mark.parametrize("command, dialect, named, last", [
    ("pytest --junitxml={report} || pytest --lf --junitxml={report}", "report/junit", 5, 1),
    ("pytest --junitxml={report} || pytest --junitxml={report}", "report/junit", 5, 5),
    ("pytest --junitxml={report} || pytest --lf", "report/junit", 5, None),
    ("pytest --junitxml={report} || pytest", "pytest", 5, None),
    ("pytest || pytest --lf --junitxml={report}", "pytest", 0, 1)])
def test_a_flaky_test_leaves_the_whole_suite_on_the_record(command, dialect, named, last, tmp_path):
    suite, ids = gate(tmp_path, FLAKY, command)
    assert suite["result"] == "pass" and "failed_first" in suite and "exit_hidden" not in suite
    assert suite["counts"]["passed"] == 5 and not suite["counts"].get("failed") and suite["counts_dialect"] == dialect
    assert len(ids) == named, "a second try of one test names no other"
    # What stands beside a green gate is its last try's: the first one's holds a failure that is gone.
    assert (suite.get("report") or {"counts": {}})["counts"].get("collected") == last
    assert not (suite.get("report") or {}).get("failures")


@pytest.mark.parametrize("command, collected", [
    ("pytest --junitxml={report} || pytest --lf --junitxml={report}", 1),
    ("pytest --junitxml={report} || pytest --lf", 5)])
def test_a_suite_that_stays_red_keeps_the_failures_of_a_file(command, collected, tmp_path):
    suite, ids = gate(tmp_path, BROKEN, command)
    assert suite["result"] == "fail" and [f["id"] for f in suite["report"]["failures"]] == ["test_shop::test_broken"]
    assert suite["counts"]["failed"] == 1 and suite["counts"]["collected"] == collected and len(ids) == 5


def test_a_file_that_only_the_second_try_writes_is_not_missing_without_one(tmp_path):
    suite, _ = gate(tmp_path, "", "pytest || pytest --lf --junitxml={report}")
    assert suite["result"] == "pass" and suite["counts"] == {"passed": 4} and "report" not in suite


def test_the_files_of_a_command(tmp_path):
    both = "pytest -k 'a || b' --junitxml={report} || pytest --lf --junitxml={report}"
    files = [tmp_path / "suite.1.report", tmp_path / "suite.2.report"]
    assert own_files(both, "failed", tmp_path, "suite") == (
        f"pytest -k 'a || b' --junitxml={files[0]} || pytest --lf --junitxml={files[1]}", files)
    assert own_files(both, "", tmp_path, "suite") == (both.replace("{report}", str(files[0])), files[:1])
    assert own_files("pytest || pytest --lf", "failed", None, "suite") == ("pytest || pytest --lf", [None, None])
