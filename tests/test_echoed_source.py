"""What a program said, and what a traceback repeated of its source.

`python -c "import shop; assert shop.total(2) == 2, 'charged twice'"` is the commonest repro. Since
Python 3.13 a traceback repeats the whole program of a `-c`, so "charged twice" stood on stderr when shop
could not be imported at all. After an honest fix that also renamed the module the harness read the
defect at HEAD and refused the tester's `resolved` (review of 0.97.0, 2026-12-23).
"""

import sys

import pytest

from test_replay_earned import BUG, FIX, PY, commit, filed, run
from verdict_mcp.replay import _verdict
from verdict_mcp.replay_reading import said_on_stderr

SAYS = "charged twice"
TB = "Traceback (most recent call last):\n"
ONE_LINE = '  File "<string>", line 1, in <module>\n    import shop; assert shop.total(2) == 2, \'charged twice\'\n'
IN_A_FILE = '  File "/qa/p.py", line 2, in <module>\n    assert shop.total(2) == 2, \'charged twice\'\n'
CARETS = "           ^^^^^^^^^^^^^^^^^^\n"
WANTS = "assert shop.total(2) == 2"


@pytest.mark.parametrize("text, err, said", [
    pytest.param(SAYS, TB + ONE_LINE + "    ^^^^^^^^^^^\nModuleNotFoundError: No module named 'shop'\n", False,
                 id="3.13 repeats the program, and the import failed"),
    pytest.param(SAYS, TB + ONE_LINE + CARETS + "AssertionError: charged twice\n", True, id="the assertion says it"),
    pytest.param(SAYS, TB + IN_A_FILE + CARETS + "TypeError: total() missing 1 required positional argument\n", False,
                 id="the line of the assertion stopped on something else"),
    pytest.param(SAYS, TB + '  File "<string>", line 1, in <module>\nAssertionError: charged twice\n', True,
                 id="before 3.13 a -c is not repeated"),
    pytest.param(WANTS, TB + IN_A_FILE + CARETS + "AssertionError: charged twice\n", True,
                 id="it names the assertion itself, which failed"),
    pytest.param(WANTS, TB + IN_A_FILE + CARETS + "AssertionError\n\n" + TB + IN_A_FILE + "KeyError: 2\n", True,
                 id="one of two tracebacks is that assertion"),
    pytest.param(WANTS, TB + IN_A_FILE + '  File "/r/shop.py", line 4, in total\n    assert n > 2\nAssertionError\n', False,
                 id="an assertion of the product failed first"),
    pytest.param(WANTS, TB + ONE_LINE + CARETS + "AssertionError: charged twice\n", True,
                 id="it names the one assertion of its line, which failed"),
    pytest.param(WANTS, TB + ONE_LINE.replace("import shop;", "for n in (1, 2):") + CARETS + "AssertionError\n", True,
                 id="the one assertion of a loop on one line"),
    pytest.param(WANTS, TB + ONE_LINE.replace("shop;", "shop; assert shop.READY;") + CARETS + "AssertionError\n",
                 False, id="which of two assertions on a line failed is not said"),
    pytest.param("self.assertEqual(4, 5)", TB + '  File "t.py", line 7, in test_x\n    self.assertEqual(4, 5)\n'
                 "    ~~~~~~~~~~~~~~~~^^^^^^\nAssertionError: 4 != 5\n\nRan 1 test in 0.001s\n\nFAILED (failures=1)\n",
                 True, id="unittest's own assertion"),
    pytest.param("line 2, in <module>", TB + IN_A_FILE + "KeyError: 2\n", True, id="where it stopped is said"),
    pytest.param("    charged twice", "Usage:\n    charged twice\n", True, id="an indented line that is no source"),
    pytest.param(SAYS, "charged twice", True, id="printed"), pytest.param(SAYS, "", False, id="nothing")])
def test_what_a_program_said_is_not_what_its_source_says(text, err, said):
    assert said_on_stderr(text, err) is said


def test_the_check_says_that_the_text_was_only_repeated():
    err = TB + ONE_LINE + "    ^^^^^^^^^^^\nModuleNotFoundError: No module named 'shop'\n"
    expect = {"exit": 1, "stderr_contains": SAYS}
    result, checks = _verdict(expect, 1, "", err)
    assert result == "not reproduced" and checks[1].endswith("(only in a line of code the traceback repeats)")
    assert _verdict(expect, 1, "", "nothing of the kind")[1][1] == "stderr_contains MISSING: 'charged twice'"
    assert _verdict({"exit": 1, "stdout_contains": SAYS}, 1, "    charged twice", "")[0] == "reproduced"


ASSERTS = {"command": f"{PY} -c \"import shop; assert shop.total([2, 3]) == 5, 'one short'\"",
           "expect": {"exit": 1, "stderr_contains": "one short"}}


@pytest.mark.parametrize("change, judged, status", [
    ({"shop.py": None, "store.py": FIX}, {"resolved": ["W-F-1"]}, "resolved"),
    ({"shop.py": None, "store.py": BUG}, {}, "open")], ids=["mended", "still broken"])
def test_a_module_that_was_renamed_is_not_the_defect(change, judged, status, repo, qa_root):
    commit(repo, {"shop.py": BUG})
    filed(repo, qa_root, ASSERTS)
    commit(repo, change)
    _, state = run(repo, qa_root, **judged)
    (f,) = state["findings"]
    assert f["replay"]["at_previous"] == "reproduced" and f["replay"]["at_head"] == "could not run"
    assert "cannot import what it asks about" in f["replay"]["stopped_early"]
    assert f["status"] == status and "resolution_refused" not in f


@pytest.mark.parametrize("text", ["one short", pytest.param("assert shop.total([2, 3]) == 5", marks=pytest.mark.skipif(
    sys.version_info < (3, 13), reason="an older traceback does not repeat a -c"))])
def test_the_probe_a_tester_is_taught_still_shows_its_defect(text, repo, qa_root):
    commit(repo, {"shop.py": BUG})
    filed(repo, qa_root, {**ASSERTS, "expect": {"exit": 1, "stderr_contains": text}})
    commit(repo, {"shop.py": FIX})
    (f,) = run(repo, qa_root, findings=[])[1]["findings"]
    assert f["status"] == "resolved" and f["fix_verified"] is True


@pytest.mark.parametrize("expect", [{"exit": 1, "stderr_contains": "AssertionError: one short"},
                                    {"exit": 1, "stderr_contains": "one short", "stdout_contains": "total 4"}])
def test_colour_is_no_part_of_what_a_program_says(expect, repo, qa_root):
    """Python 3.13 colours a traceback where `FORCE_COLOR` is set, and vitest 4 what it writes to a file too."""
    commit(repo, {"shop.py": BUG})
    say = "print('\\x1b[31mtotal\\x1b[39m 4')"
    filed(repo, qa_root, {"command": f"FORCE_COLOR=1 {PY} -c \"import shop; {say}; "
                                     "assert shop.total([2, 3]) == 5, 'one short'\"", "expect": expect})
    commit(repo, {"shop.py": FIX})
    (f,) = run(repo, qa_root, findings=[])[1]["findings"]
    assert f["status"] == "resolved" and f["fix_verified"] is True


def test_a_proof_about_an_escape_finds_it(repo, qa_root):
    commit(repo, {"shop.py": BUG})
    filed(repo, qa_root, {"command": f"{PY} -c \"print('a' + chr(27) + '[2Jb')\"",
                          "expect": {"stdout_contains": "a\x1b[2Jb"}})
