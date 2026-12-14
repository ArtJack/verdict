"""A gate over a range asks the code's question of the code it changed, and the suite's question of
the tests it changed, and of nothing else.

Measured 2026-12-10 on 24 Django commits (the replay's after column, #232 at b033d37). Read at its
changed lines, each commit's code left most of the cap of 24 functions unspent, and the tests took
it. The code's question was asked of test functions: 36 claims of a defect in a test, none of them
true. The suite's question was asked of every test in each changed test file: 79 claims, 74 of them
about tests the commit never touched.
"""

import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "src"))
from verdict_mcp import small  # noqa: E402

from test_local_delta import ScriptedModel, git  # noqa: E402
from test_local_gate import gate_run, throwaway_root  # noqa: E402

CODE_Q = "You are a software tester reading one function."
SUITE_Q = "You are a software tester reading one test that currently passes."

MOD = "def kept(x):\n    return x + 1\n\n\ndef other(x):\n    return x - 1\n"
TESTS = ("from mod import kept, other\n\n\n"
         "def test_kept():\n    assert kept(1) == 2\n\n\n"
         "def test_other():\n    assert other(1) == 0\n")


def repo_with(tmp_path, mod=None, tests=None):
    """A base commit with `mod.py` and `test_mod.py`, then one commit with the texts given."""
    repo = tmp_path / "Suite"
    repo.mkdir()
    git(repo, "init", "-qb", "main")
    (repo / "mod.py").write_text(MOD, encoding="utf-8")
    (repo / "test_mod.py").write_text(TESTS, encoding="utf-8")
    git(repo, "add", "-A")
    git(repo, "commit", "-qm", "base")
    base = git(repo, "rev-parse", "HEAD")
    if mod is not None:
        (repo / "mod.py").write_text(mod, encoding="utf-8")
    if tests is not None:
        (repo / "test_mod.py").write_text(tests, encoding="utf-8")
    git(repo, "commit", "-qam", "the change under review")
    return repo, f"{base}..HEAD"


def asked(model, question, name):
    return [p for p in model.prompts if question in p and f"def {name}(" in p]


def run(tmp_path, repo, sha_range):
    model = ScriptedModel()
    assert gate_run(repo, throwaway_root(tmp_path), sha_range, model=model,
                    budget=small.Budget(functions=24)) == 0
    return model


def test_the_code_is_asked_the_codes_question_and_the_changed_test_the_suites(tmp_path):
    repo, sha_range = repo_with(tmp_path, mod=MOD.replace("x + 1", "x + 1  # the change"),
                                tests=TESTS.replace("other(1) == 0", "other(2) == 1"))
    model = run(tmp_path, repo, sha_range)
    assert asked(model, CODE_Q, "kept"), "the changed function is the code's question"
    assert not [p for p in model.prompts if CODE_Q in p and "def test_" in p], \
        "no test is asked the code's question, though the cap had room for it"
    assert asked(model, SUITE_Q, "test_other"), "the changed test is the suite's question"
    assert not asked(model, SUITE_Q, "test_kept"), "a test the range never touched is not asked"


def test_a_change_to_a_test_files_imports_makes_no_test_a_question(tmp_path):
    repo, sha_range = repo_with(tmp_path, tests="import os\n" + TESTS)
    model = run(tmp_path, repo, sha_range)
    assert not [p for p in model.prompts if SUITE_Q in p], "the range touched no test"
    assert not [p for p in model.prompts if CODE_Q in p], "and no code"


def test_a_packages_own_test_helpers_are_its_code_and_its_tests_are_not(tmp_path):
    """`django/test/` is the test client and runner Django ships: a commit that changes it changes
    Django. A folder named test or testing below the top level is read as code, unless a `tests`
    folder sits above it or the file is a test by its own name."""
    shipped = ["django/test/runner.py", "numpy/testing/utils.py"]
    tests = ["tests/test_runner/tests.py", "testing/helpers.py",
             "tests/integration/test/helpers.py", "pkg/test/test_runner.py"]
    for rel in shipped + tests:
        (tmp_path / rel).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / rel).write_text("def f():\n    return 1\n", encoding="utf-8")
    assert sorted(small.delta_candidates({}, tmp_path, shipped + tests)) == sorted(shipped)
