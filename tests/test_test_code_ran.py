"""A test file's line counts as run when the suite ran it at all (F-44, finished 2026-12-02).

Its imports, its `def test_*` lines and its fixtures' bodies never carry a test's
context, and the executed-by-a-test rule charged them to every new test as unexercised.
The 0.96.0 release gate listed 192 such lines across nine test files, and the local
tier counted every one of them toward "needs a model run". Production code keeps the
strict rule; a test file nothing collected still counts as never run.
"""

import sys

from verdict_mcp.harness import collect
from verdict_mcp.local_verdict import unexercised_diff

from test_diff_coverage import CMD, commit, git, qa_with_previous

MOD = "def a(x):\n    return x + 1\n"
FIRST = "import sys\nsys.path.insert(0, '.')\nfrom mod import a\n\n\ndef test_a():\n    assert a(1) == 2\n"
MORE = ("import sys\n"
        "sys.path.insert(0, '.')\n"
        "import pytest\n"
        "from mod import a\n"
        "\n\n"
        "@pytest.fixture\n"
        "def two():\n"
        "    return 2\n"
        "\n\n"
        "def test_b(two):\n"
        "    assert a(two) == 3\n")
HELPER = "def unused_helper():\n    return 'nothing imports me'\n"


def test_a_new_test_file_that_ran_is_all_run_and_only_real_gaps_are_counted(tmp_path):
    r = tmp_path / "proj"
    r.mkdir()
    git(r, "init", "-qb", "main")
    (r / "mod.py").write_text(MOD, encoding="utf-8")
    (r / "tests").mkdir()
    (r / "tests" / "test_first.py").write_text(FIRST, encoding="utf-8")
    sha = commit(r, "base")

    (r / "mod.py").write_text(MOD + "\n\ndef never_called():\n    return 0\n", encoding="utf-8")
    (r / "tests" / "test_more.py").write_text(MORE, encoding="utf-8")
    (r / "tests" / "unused_helper.py").write_text(HELPER, encoding="utf-8")
    commit(r, "a dead function, a test with a fixture, and a helper nothing imports")

    facts = collect(r, qa_with_previous(tmp_path, sha), [], coverage_suite_cmd=CMD)
    cov = facts["coverage"]
    assert cov["status"] == "measured", cov.get("reason")
    more = cov["per_file"]["tests/test_more.py"]
    assert more["executed"] == more["measured"] == 9 and more["unexercised_ranges"] == [], more
    helper = cov["per_file"]["tests/unused_helper.py"]
    assert helper["executed"] == 0 and helper["unexercised_ranges"] == [[1, 2]], helper
    mod = cov["per_file"]["mod.py"]
    assert mod["unexercised_ranges"] == [[5, 6]], "production keeps the strict rule: the def line too"
    assert unexercised_diff(facts) == 4, "the dead function's two lines and the helper's two"


def test_the_suite_interpreter_is_the_one_running_these_tests():
    """The repository above runs its suite with this interpreter (CMD); a coverage.py
    missing here would make the test above unmeasured, not green."""
    import coverage  # noqa: F401
    assert sys.executable in CMD
