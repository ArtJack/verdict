"""A red gate's record says which tests failed and what error came back most often.

On 2026-12-09 second-brain's nightly recorded "1 failed, 529 passed, 1 warning, 22 errors" and
nothing more. The cause, `OSError: [Errno 24] Too many open files`, was found only by running
the suite again by hand.
"""
import json
import os
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "src"))
from verdict_mcp.gate_failures import failure_lines, failures, most_common_error  # noqa: E402
from verdict_mcp.harness import facts_main  # noqa: E402
from verdict_mcp.report_render import render_report  # noqa: E402

HOME = os.path.expanduser("~")
CHECKOUT = f"{HOME}/Projects/second-brain/.claude/worktrees/qa-nightly"

# What pytest -q printed that night, cut down: an error at setup in two tests, each opening a
# different file, one failure, and the short summary whose messages the 80 columns cut.
NIGHT = f"""....E.E..F
==================================== ERRORS ====================================
_____________________ ERROR at setup of test_upsert_keeps ______________________
    def conn(tmp_path):
>       return sqlite3.connect(tmp_path / "kw.db")
E       OSError: [Errno 24] Too many open files: '{CHECKOUT}/data/kw.db'
_____________________ ERROR at setup of test_reingest __________________________
E       OSError: [Errno 24] Too many open files: '/private/var/folders/x/T/pytest-1/b.db'
=================================== FAILURES ===================================
___________________________________ test_ask ___________________________________
E       ConnectionError: gateway at http://100.64.1.7:4000 refused key sk-ant-api03-{"A1b2" * 12}
E       ImportError: cannot import name rate from cost ({HOME}/.venv/lib/cost.py)
=========================== short test summary info ============================
ERROR tests/test_store.py::test_upsert_keeps - OSError: [E...
ERROR tests/test_ingest.py::test_reingest - OSError: [E...
FAILED tests/test_server.py::test_ask - ConnectionError: gateway at http://1...
1 failed, 7 passed, 2 errors in 0.41s
"""


def test_the_tests_and_the_errors_of_a_red_night_are_read_and_cleaned():
    found = failures(NIGHT, CHECKOUT)
    assert found["tests"] == ["tests/test_store.py::test_upsert_keeps",
                              "tests/test_ingest.py::test_reingest", "tests/test_server.py::test_ask"]
    assert found["tests_total"] == 3
    first, *rest = found["errors"]
    assert first == {"error": "OSError: [Errno 24] Too many open files: '…'", "count": 2}, \
        "two errors that differ only in the file they could not open are one error, in full"
    said = {row["error"] for row in rest}
    assert "ImportError: cannot import name rate from cost (~/.venv/lib/cost.py)" in said, \
        "a path outside quotes keeps its shape, with the home directory as ~"
    assert any(e.startswith("ConnectionError: gateway at http://<address>:4000") for e in said)
    held = json.dumps(found)
    for leak in ("100.64.1.7", "A1b2A1b2", HOME, "qa-nightly"):
        assert leak not in held, f"the record a team commits would hold {leak!r}"


def test_go_failures_are_read_and_an_unknown_runner_gives_nothing():
    go = "=== RUN   TestRate\n--- FAIL: TestRate (0.00s)\n    --- FAIL: TestRate/zero (0.00s)\nFAIL\n"
    assert failures(go)["tests"] == ["TestRate", "TestRate/zero"]
    assert failures("npm ERR! code ELIFECYCLE\nsomething broke\n") is None
    assert failures("") is None


# What Django's runtests.py prints for a red suite (unittest's report, Python 3.13), cut down: a
# class that could not set up, a chained error, a failing subtest, an assertion with a diff, one
# test in the format before Python 3.11, and the last line that names no test at all.
UNITTEST = f"""EEFF
======================================================================
ERROR: setUpClass (app.tests.Broken)
----------------------------------------------------------------------
Traceback (most recent call last):
  File "{CHECKOUT}/tests/app/tests.py", line 27, in setUpClass
    raise RuntimeError("no database")
RuntimeError: no database

======================================================================
ERROR: test_crash (app.tests.Rates.test_crash)
----------------------------------------------------------------------
Traceback (most recent call last):
  File "{CHECKOUT}/tests/app/tests.py", line 10, in test_crash
    {{}}["k"]
KeyError: 'k'

During handling of the above exception, another exception occurred:

Traceback (most recent call last):
  File "{CHECKOUT}/tests/app/tests.py", line 12, in test_crash
    raise ValueError("bad rate for 'EUR'")
ValueError: bad rate for 'EUR'

======================================================================
FAIL: test_sub (app.tests.Rates.test_sub) (n=2)
----------------------------------------------------------------------
Traceback (most recent call last):
  File "{CHECKOUT}/tests/app/tests.py", line 17, in test_sub
    self.assertLess(n, 2)
AssertionError: 2 not less than 2

======================================================================
FAIL: test_text (app.tests.Rates.test_text)
----------------------------------------------------------------------
Traceback (most recent call last):
  File "{CHECKOUT}/tests/app/tests.py", line 6, in test_text
    self.assertEqual("first line\\nsecond", "first line\\nsecnd")
AssertionError: 'first line\\nsecond' != 'first line\\nsecnd'
  first line
- second
+ secnd

======================================================================
FAIL: test_old (app.tests.Legacy)
----------------------------------------------------------------------
Traceback (most recent call last):
  File "{CHECKOUT}/tests/app/tests.py", line 40, in test_old
    self.assertTrue(False)
AssertionError: False is not true

----------------------------------------------------------------------
Ran 19913 tests in 99.523s

FAILED (failures=3, errors=2, skipped=1436, expected failures=7)
"""


def test_unittest_names_its_failing_tests_and_its_last_line_names_none():
    """Measured 2026-12-10 on Django: the record named one failing test, `(failures=1,`."""
    found = failures(UNITTEST, CHECKOUT)
    assert found["tests"] == ["app.tests.Broken.setUpClass", "app.tests.Rates.test_crash",
                              "app.tests.Rates.test_sub", "app.tests.Rates.test_text",
                              "app.tests.Legacy.test_old"], \
        "a dotted id, the method added where an older Python left it out"
    errors = {row["error"]: row["count"] for row in found["errors"]}
    assert errors == {"AssertionError: 2 not less than 2": 1, "RuntimeError: no database": 1,
                      "ValueError: bad rate for '…'": 1}, \
        "the exception a block ends in, the last of a chain; three shown, the commonest first"
    assert found["tests_total"] == 5
    assert failures("----------------------------------------------------------------------\nRan 3 tests in 0.1s\n\nFAILED (failures=1, errors=2)\n") is None, \
        "the summary alone names no test"
    assert failures("FAILED (failures=1)\nERROR (errors=1)\n") is None


def test_the_report_and_the_sentence_name_the_error():
    gates = {"suite": {"result": "fail", "failures": failures(NIGHT, CHECKOUT)},
             "web": {"result": "pass"}}
    assert failure_lines(gates) == [
        "- `suite` failed: 3 failing tests, e.g. `tests/test_store.py::test_upsert_keeps`, "
        "`tests/test_ingest.py::test_reingest`, `tests/test_server.py::test_ask`; most often "
        "(2×) `OSError: [Errno 24] Too many open files: '…'`"]
    assert most_common_error(gates) == "OSError: [Errno 24] Too many open files: '…'"
    assert most_common_error({"web": {"result": "pass"}}) is None


def _git(repo, *args):
    subprocess.run(["git", "-c", "user.email=t@t", "-c", "user.name=t", "-C", str(repo),
                    *args], capture_output=True, text=True, check=True)


def test_a_real_red_suite_leaves_its_failures_in_the_facts_and_the_report(tmp_path):
    """Through the harness and a real pytest: the wiring, not only the reader."""
    repo = tmp_path / "Proj"
    repo.mkdir()
    (repo / "test_files.py").write_text(
        "def test_opens():\n    open('missing/kw.db')\n\n\ndef test_fine():\n    assert True\n",
        encoding="utf-8")
    _git(repo, "init", "-qb", "main")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-qm", "base")
    qa = tmp_path / "qa"
    (qa / "reports").mkdir(parents=True)
    (qa / "profile.md").write_text(
        f'---\ngates:\n  suite: "{sys.executable}" -m pytest -q -p no:cacheprovider\n---\n\n'
        "# QA Profile — proj\n\nProject-Key: proj\n", encoding="utf-8")
    assert facts_main(["--repo", str(repo), "--qa-root", str(qa)]) == 0
    facts = json.loads((qa / "facts.json").read_text(encoding="utf-8"))
    suite = facts["gates"]["suite"]
    assert suite["result"] == "fail"
    assert suite["failures"]["tests"] == ["test_files.py::test_opens"]
    assert suite["failures"]["errors"] == [
        {"error": "FileNotFoundError: [Errno 2] No such file or directory: '…'", "count": 1}]
    state = {"project": "proj", "run_number": 1, "run_type": "baseline", "verdict": "fail",
             "gates": facts["gates"], "findings": [], "last_run": {}}
    report = render_report(state, {})
    assert "- `suite` failed: 1 failing test, e.g. `test_files.py::test_opens`" in report


def test_a_green_gate_carries_no_failures(tmp_path):
    repo = tmp_path / "Proj"
    repo.mkdir()
    (repo / "test_ok.py").write_text("def test_ok():\n    assert True\n", encoding="utf-8")
    _git(repo, "init", "-qb", "main")
    _git(repo, "add", "-A")
    _git(repo, "commit", "-qm", "base")
    qa = tmp_path / "qa"
    (qa / "reports").mkdir(parents=True)
    (qa / "profile.md").write_text(
        f'---\ngates:\n  suite: "{sys.executable}" -m pytest -q -p no:cacheprovider\n---\n\n'
        "# QA Profile — proj\n\nProject-Key: proj\n", encoding="utf-8")
    assert facts_main(["--repo", str(repo), "--qa-root", str(qa)]) == 0
    facts = json.loads((qa / "facts.json").read_text(encoding="utf-8"))
    assert "failures" not in facts["gates"]["suite"]
