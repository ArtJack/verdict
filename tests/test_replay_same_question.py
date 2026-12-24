"""Two readings of a repro are compared only when they asked the same question of the same tests.

An independent review of the rules in `test_replay_earned.py` (2026-12-22) closed a live Critical
four more ways: its `expect` changed while its command did not, its fixture was bent in conftest.py,
its test file was run as a script, and its cited test turned green while its repro still showed the
defect. And a fix the harness could not settle was mentioned for one night only.
"""

import sys

import pytest

from test_replay_earned import (BUG, BY_CODE, BY_TEST, FIX, PY, TEST, commit, filed, finding, run,
                                shop as shop)
from verdict_mcp.replay import same_repro
from verdict_mcp.replay_reading import unfinished

ASSERTS = {"command": f"{PY} -c \"import shop; assert shop.total([2, 3]) == 4\""}


# ── the same question ────────────────────────────────────────────────────────

def test_a_new_expectation_is_a_new_repro(shop, qa_root, capsys):
    """Still wrong, another way: the old reading (`TOTAL 4` is gone) closed the finding its tester
    had just filed again, as a fix the harness watched."""
    filed(shop, qa_root, BY_CODE)
    commit(shop, {"shop.py": BUG.replace("- 1", "+ 1")})
    now = {"command": BY_CODE["command"], "expect": {"stdout_contains": "TOTAL 6"}}
    code, state = run(shop, qa_root, findings=[finding(now)])
    (f,) = state["findings"]
    assert code == 0, capsys.readouterr().err
    assert f["status"] == "open" and "fix_verified" not in f and f["outcome"] == "unknown"
    assert f["replay"]["at_head"] == "reproduced" and f["replay"]["expect"] == now["expect"]


def test_a_new_expectation_that_does_not_hold_is_sent_back(shop, qa_root, capsys):
    """The other direction: the claim is this run's, so its author mends it."""
    filed(shop, qa_root, BY_CODE)
    wrong = {"command": BY_CODE["command"], "expect": {"stdout_contains": "TOTAL 9"}}
    code, _ = run(shop, qa_root, findings=[finding(wrong)])
    assert code == 2 and "claim `proven` on a repro that did not reproduce" in capsys.readouterr().err


def test_what_makes_two_repros_the_same():
    block = {"command": "python p.py", "cwd": "qa_root", "expect": {"exit": 3}}
    assert same_repro(block, dict(block, source="backfill"))
    for key, other in (("command", "python q.py"), ("cwd", "repo"), ("expect", {"exit": 1})):
        assert not same_repro(block, dict(block, **{key: other})), key
    assert same_repro({"command": "x"}, {"command": "x", "cwd": "repo", "expect": {"exit": 0}}), "the defaults"
    assert not same_repro(None, block) and not same_repro(block, None)


# ── the same tests ───────────────────────────────────────────────────────────

WANT = "import pytest\n\n\n@pytest.fixture\ndef want():\n    return 5\n"
USES_WANT = TEST.replace("test_total()", "test_total(want)").replace("== 5", "== want")
AS_A_SCRIPT = ("import unittest\nfrom shop import total\n\n\nclass T(unittest.TestCase):\n"
               "    def test_total(self):\n        self.assertEqual(total([2, 3]), 5)\n\n\n"
               "if __name__ == '__main__':\n    unittest.main()\n")
READS_DATA = ("import pathlib\nfrom shop import total\n\n\ndef test_total():\n"
              "    want = (pathlib.Path(__file__).parent / 'want.txt').read_text()\n"
              "    assert total([2, 3]) == int(want)\n")
SCRIPT = {"command": f"{PY} tests/test_total.py", "expect": {"stderr_contains": "4 != 5"}}


@pytest.mark.parametrize("repro, before, bent", [
    pytest.param(BY_TEST, {"conftest.py": WANT, "tests/test_total.py": USES_WANT},
                 {"conftest.py": WANT.replace("5", "4")}, id="its fixture"),
    pytest.param(BY_TEST, {"tests/test_total.py": READS_DATA, "tests/want.txt": "5"}, {"tests/want.txt": "4"},
                 id="its data"),
    pytest.param(SCRIPT, {"tests/test_total.py": AS_A_SCRIPT},
                 {"tests/test_total.py": AS_A_SCRIPT.replace(", 5)", ", 4)")}, id="a test file run as a script"),
])
def test_a_test_bent_beside_its_own_file_is_left_to_the_tester(repro, before, bent, shop, qa_root):
    commit(shop, before)
    filed(shop, qa_root, repro)
    commit(shop, bent)
    _, state = run(shop, qa_root)
    (f,) = state["findings"]
    assert f["replay"]["at_head"] == "not reproduced" and "shows_fix" not in f["replay"]
    assert f["status"] == "open" and "the code it cites (shop.py) is the same at both commits" in f["fix_suspected"]


def test_a_fix_that_changes_another_test_module_still_closes(shop, qa_root):
    """Another test module, and a data file the old test cannot have read, change nothing it runs."""
    none = "from shop import total\n\n\ndef test_none():\n    assert total([]) == 0\n"
    commit(shop, {"tests/test_none.py": none.replace("== 0", "== -1")})
    filed(shop, qa_root, BY_TEST)
    commit(shop, {"shop.py": FIX, "tests/test_none.py": none, "tests/none.json": "[]"})
    _, state = run(shop, qa_root)
    assert state["findings"][0]["resolved_by"] == "measurement (repro)"


# ── the probe that asserts the defect ────────────────────────────────────────

@pytest.mark.parametrize("judged", [{"resolved": ["W-F-1"]}, {}], ids=["a tester says so", "nobody does"])
def test_the_first_repro_a_tester_is_taught_confirms_the_word_that_it_is_gone(judged, shop, qa_root):
    """`python -c "…; assert …"` holds while the defect is there. Fixed, it ends in its own
    AssertionError, which read as "stopped on another error" on every night after. By itself it closes
    nothing: it holds over one wrong total, and another one is as quiet as the right one."""
    filed(shop, qa_root, ASSERTS)
    commit(shop, {"shop.py": FIX})
    _, state = run(shop, qa_root, **judged)
    (f,) = state["findings"]
    assert f["replay"]["at_head"] == "not reproduced" and f["replay"]["shows_fix"] is True
    assert (f["status"], f.get("fix_verified")) == (("resolved", True) if judged else ("open", None))
    assert judged or "it tells what is wrong and not what is right: at HEAD it ended 1 and said 'AssertionError'" \
        in f["fix_suspected"]


def said(code_or_file, err, expect=None, flag="-c"):
    argv = [sys.executable, flag, code_or_file] if flag else [sys.executable, str(code_or_file)]
    return unfinished(argv, expect or {"exit": 0}, 1, "", err)


def frames(*files, last="AssertionError"):
    return "Traceback (most recent call last):\n" + "".join(
        f'  File "{name}", line 1, in <module>\n' for name in files) + last + "\n"


def test_which_assertion_is_the_probes_own(tmp_path):
    one = "import shop; assert shop.total([2, 3]) == 4"
    assert said(one, frames("<string>")) == "" == said(one, frames("<string>", last="AssertionError: got 5"))
    stopped = "it stopped on another error (AssertionError"
    assert said(one, frames("<string>", "/x/shop.py")).startswith(stopped), "raised in the project's code"
    assert said("assert a; " + one, frames("<string>")).startswith(stopped), "which of the two?"
    assert said(one, frames("<string>", last="TypeError: x")).startswith("it stopped on another error (TypeError")
    assert said(one, frames("<string>"), {"exit": 0, "stdout_contains": "DEFECT"}).startswith(stopped), \
        "it says the defect by printing, so the assertion is on the way there"
    probe = tmp_path / "probe.py"
    probe.write_text(one, encoding="utf-8")
    assert said(probe, frames(probe), flag=None) == ""
    assert said(tmp_path / "gone.py", frames(tmp_path / "gone.py"), flag=None).startswith(stopped)


# ── what an earlier night saw ────────────────────────────────────────────────

def test_a_fix_nobody_confirmed_is_said_until_somebody_does(shop, qa_root):
    filed(shop, qa_root, BY_TEST)
    commit(shop, {"shop.py": "from sums import total\n\n__all__ = ['total']\n", "sums.py": FIX})
    _, state = run(shop, qa_root)
    first = state["findings"][0]["fix_suspected"]
    assert "with only shop.py as at HEAD, the previous commit cannot run it, so something else changed too" in first
    for judged in ({}, {"still_open": ["W-F-1"]}):
        commit(shop, {"n.md": repr(judged)})
        _, state = run(shop, qa_root, **judged)
        assert state["findings"][0]["fix_suspected"] == first, "both commits hold the fix by now"
    commit(shop, {"shop.py": BUG})                                 # and it is back
    _, state = run(shop, qa_root)
    assert "fix_suspected" not in state["findings"][0]


def test_a_stopped_repro_is_said_until_it_runs_or_is_replaced(shop, qa_root):
    filed(shop, qa_root, BY_CODE)
    commit(shop, {"shop.py": BUG.replace("total", "order_total")})
    _, state = run(shop, qa_root)
    first = state["findings"][0]["repro_stopped"]
    commit(shop, {"n.md": "x"})
    _, state = run(shop, qa_root)
    assert state["findings"][0]["repro_stopped"] == first
    new = {"command": BY_CODE["command"].replace("shop.total", "shop.order_total"), "expect": BY_CODE["expect"]}
    _, state = run(shop, qa_root, findings=[finding(new)])
    assert "repro_stopped" not in state["findings"][0]


def test_a_cited_test_that_turned_green_does_not_outvote_a_repro_that_still_shows_it(shop, qa_root):
    """The report of an open finding said "resolved by measurement"."""
    half = BUG.replace("- 1", "- (0 if len(items) > 1 else 1)")
    one = f"{PY} -m pytest -q -p no:cacheprovider {{id}}"
    alone = {"command": f"{PY} -c \"import shop; print('ONE', shop.total([7]))\"", "expect": {"stdout_contains": "ONE 6"}}
    run(shop, qa_root, "--test-one-cmd", one,
        findings=[finding(alone, verification_test="tests/test_total.py::test_total")])
    commit(shop, {"shop.py": half})
    _, state = run(shop, qa_root, "--test-one-cmd", one)
    (f,) = state["findings"]
    assert f["verification"]["at_previous"] == "fail" and f["verification"]["at_head"] == "pass"
    assert (f["status"], f["delta"]) == ("open", "STILL_OPEN") and f["outcome"] == "unknown"
    assert not {"fix_verified", "fixed_at", "resolved_by"} & set(f)
    assert "its repro still reproduces at HEAD — held open by measurement" in f["carried_forward"]
    assert "its repro still reproduces" in f["resolution_refused"]
    commit(shop, {"n.md": "x"})
    _, state = run(shop, qa_root, "--test-one-cmd", one)
    assert "resolution_refused" not in state["findings"][0], "that was said of one run"
