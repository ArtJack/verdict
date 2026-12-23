"""Which failing tests were failing before the change (H-26, approved 2026-09-28, built 2026-12-22)."""

import json
import sys

import pytest

from conftest import git, judgment
from test_local_delta import GATE, ScriptedModel
from test_replay_earned import commit, sha
from verdict_mcp import known_failures as kf
from verdict_mcp import small
from verdict_mcp.gate import evaluate, news_line
from verdict_mcp.gate_failures import failing_ids, failure_lines, why_it_failed
from verdict_mcp.gate_outcome import known
from verdict_mcp.harness import facts_main, finalize_main

PY = sys.executable
SUITE = f"suite={PY} -m pytest -q -p no:cacheprovider"
ONE = f"{PY} -m pytest -q -p no:cacheprovider {{id}}"
OLD_RED = "def test_old_red():\n    assert 2 + 2 == 5\n"
RIGHT = "from shop import total\n\n\ndef test_total():\n    assert total([2, 3]) == 5\n"


@pytest.fixture()
def shop(repo):
    """One test nobody has fixed for months, and one that is green."""
    commit(repo, {"shop.py": "def total(xs):\n    return sum(xs)\n", "conftest.py": "",
                  "tests/test_old.py": OLD_RED, "tests/test_total.py": RIGHT})
    return repo


def measure(repo, qa_root, *args, one=ONE):
    assert facts_main(["--repo", str(repo), "--qa-root", str(qa_root), "--gate", SUITE,
                       *(["--test-one-cmd", one] if one else []), *args]) == 0
    return json.loads((qa_root / "facts.json").read_text(encoding="utf-8"))


def before(facts):
    return facts["gates"]["suite"]["failures"]["before"]


# ── on a real suite ──────────────────────────────────────────────────────────

def test_an_old_failure_is_told_from_the_changes_own(shop, qa_root, capsys):
    base = sha(shop)
    commit(shop, {"shop.py": "def total(xs):\n    return sum(xs) - 1\n",
                  "tests/test_new.py": "def test_new():\n    assert 'a' == 'b'\n"})
    facts = measure(shop, qa_root, "--range", f"{base}..HEAD")
    assert before(facts) == {"commit": base, "tests": {
        "tests/test_old.py::test_old_red": "failing already",
        "tests/test_total.py::test_total": "passed there",
        "tests/test_new.py::test_new": "not there yet"}}
    assert facts["gates"]["suite"]["result"] == "fail", "a red gate is a red gate"
    line = f"1 of 3 (tests/test_old.py::test_old_red) was failing already at {base[:7]}, before this change"
    assert f"verdict-facts: gate suite: fail (3 failed); {line}" in capsys.readouterr().err
    assert line in failure_lines(facts["gates"])[0]
    git(["worktree", "prune"], shop)
    assert not list(shop.glob("**/verdict-verify-*"))


@pytest.mark.parametrize("change", ["uncommitted", "a commit"])
def test_a_suite_whose_only_failure_is_old_says_so_everywhere(change, shop, qa_root):
    base = sha(shop)
    (shop / "shop.py").write_text("def total(xs):\n    return sum(list(xs))\n", encoding="utf-8")
    if change == "a commit":
        commit(shop, {})
    facts = measure(shop, qa_root, *(["--range", f"{base}..HEAD"] if change == "a commit" else []))
    said = f"it was failing already at {base[:7]}, before this change"
    assert known(facts["gates"]["suite"]) == said
    (qa_root / "judgment.json").write_text(json.dumps(judgment(verdict="fail", findings=[])), encoding="utf-8")
    assert finalize_main(["--qa-root", str(qa_root), "--judgment", str(qa_root / "judgment.json")]) == 0
    state = json.loads((qa_root / "state.json").read_text(encoding="utf-8"))
    r = evaluate(str(qa_root), fail_on="fail", max_age_hours=None, min_run_number=None)
    assert r["exit_code"] == 1 and said in news_line(r)
    assert said in (qa_root / state["last_run"]["report"]).read_text(encoding="utf-8")


def test_there_is_no_before_without_a_change(shop, qa_root):
    assert "before" not in measure(shop, qa_root)["gates"]["suite"]["failures"]


def test_a_profile_that_cannot_run_one_test_is_told(shop, qa_root):
    base = sha(shop)
    commit(shop, {"n.md": "n"})
    out = before(measure(shop, qa_root, "--range", f"{base}..HEAD", one=None))
    assert "no `test_one_cmd`" in out["not_asked"] and "tests" not in out
    assert known({"failures": {"tests_total": 1, "before": out}}) == ""


def test_the_free_checker_says_it_on_the_finding_it_files(shop, tmp_path):
    base = sha(shop)
    commit(shop, {"shop.py": "def total(xs):\n    return sum(xs) - 1\n"})
    root = tmp_path / "branch-qa"
    root.mkdir()
    (root / "profile.md").write_text(f"---\ngates:\n  suite: {GATE}\ntest_one_cmd: {ONE}\n---\n\n# QA Profile\n",
                                     encoding="utf-8")
    model = ScriptedModel([{"classification": "REAL_DEFECT", "severity": "Major", "title": title,
                            "mechanism": "m"} for title in ("two and two", "the total is short")])
    assert small.run(shop, root, model, 4, None, 0, prove=False, sha_range=f"{base}..HEAD") == 0
    state = json.loads((root / "state.json").read_text(encoding="utf-8"))
    evidence = {f["evidence"][0].split(" fails at HEAD")[0].rsplit("::", 1)[-1]: " ".join(f["evidence"])
                for f in state["findings"] if "fails at HEAD" in f["evidence"][0]}
    assert set(evidence) == {"test_old_red", "test_total"} and state["verdict"] == "fail"
    said = f"was failing already at {base[:7]}, before this change: the harness ran it there"
    assert said in evidence["test_old_red"] and "failing already" not in evidence["test_total"]


# ── the word that could excuse a regression is earned ────────────────────────

class Scripted:
    """Answers each run of a test: `here` on the checkout, `there` on the fresh one."""

    def __init__(self, here, there):
        self.answers, self.asked = {"here": here, "there": there}, []

    def __call__(self, template, test_id, cwd, repo, timeout, pythonpath=None):
        side = "there" if pythonpath else "here"
        self.asked.append((side, test_id, timeout))
        return self.answers[side]


def fails(error="AssertionError: assert 3 == 4", **over):
    return {"result": "fail", "summary": "1 failed", "exit_code": 1, "error": error, **over}


GREEN = {"result": "pass", "summary": "1 passed", "exit_code": 0}
AWAY = {"result": "error", "summary": "no tests ran", "exit_code": 4}
MISSING = "FileNotFoundError: [Errno 2] No such file or directory: '…'"


@pytest.mark.parametrize("here, there, said", [
    (fails(), fails(), "failing already"),
    (fails("AssertionError: assert 1766448000.25 < 17"), fails("AssertionError: assert 1766448007.5 < 17"),
     "failing already, with other values (AssertionError: assert 1766448007.5 < 17)"),
    (fails("KeyError: '…'", error_id="the rate"), fails("KeyError: '…'", error_id="the currency"),
     "failing already, with other values (KeyError: '…')"),
    (fails("KeyError: '…'", error_id="the rate"), fails("KeyError: '…'", error_id="the rate"), "failing already"),
    (fails("assert <Fee at 0x10f3a> is None"), fails("assert <Fee at 0x20b11> is None"), "failing already"),
    (fails(), GREEN, "passed there"),
    (GREEN, fails(), "passes here when it runs alone"),
    (fails(), AWAY, "not there yet"),
    (fails(), {**AWAY, "error": "ModuleNotFoundError: No module named '…'"}, "unclear: it fails there with another error"),
    (fails(), fails("TypeError: x"), "unclear: it fails there with another error (TypeError: x)"),
    (fails(MISSING), fails(MISSING), "unclear: it fails the same way there, with an error that a fresh checkout gives"),
    (fails("sqlite3.OperationalError: no such table: o"), fails("sqlite3.OperationalError: no such table: o"), "unclear"),
    (fails(), {"result": "error", "summary": "timed out after 60s"}, "unclear: it did not pass there"),
    ({"result": "error", "summary": ""}, fails(), "unclear: it did not pass there"),
])
def test_what_two_runs_say_about_one_test(here, there, said, shop):
    gates = {"suite": {"result": "fail", "failures": {"tests": ["tests/test_old.py::test_old_red"], "tests_total": 1}}}
    run = Scripted(here, there)
    kf.ask(shop, gates, {"suite": ["tests/test_old.py::test_old_red"]}, sha(shop), ONE, run=run)
    (answer,) = gates["suite"]["failures"]["before"]["tests"].values()
    assert answer == said if said.startswith("failing already") else answer.startswith(said), answer
    assert bool(known(gates["suite"])) is said.startswith("failing already")
    assert [side for side, *_ in run.asked] == (["here"] if here is GREEN else ["here", "there"])


def test_an_old_failure_that_got_worse_is_not_only_old(shop, qa_root):
    """A rounding test red for a year, and a change that makes every refund a hundred times too high:
    "it was failing already" alone would have waved it through."""
    commit(shop, {"tests/test_old.py": "from shop import refund\n\n\ndef test_refund():\n    assert refund(1999) == 2000\n",
                  "refunds.md": "r", "shop.py": "def refund(c):\n    return c\n\n\ndef total(xs):\n    return sum(xs)\n"})
    base = sha(shop)
    commit(shop, {"shop.py": "def refund(c):\n    return c * 100\n\n\ndef total(xs):\n    return sum(xs)\n"})
    facts = measure(shop, qa_root, "--range", f"{base}..HEAD")
    assert before(facts)["tests"] == {
        "tests/test_old.py::test_refund": "failing already, with other values (assert 1999 == 2000)"}
    assert known(facts["gates"]["suite"]) == (f"it was failing already at {base[:7]}, before this change, but with "
                                              "other values: it may have got worse")
    assert kf.evidence(facts, "tests/test_old.py::test_refund") == [
        f"tests/test_old.py::test_refund was failing already at {base[:7]}, before this change, with other "
        "values (assert 1999 == 2000): the harness ran it there"]
    assert kf.evidence(facts, "tests/test_old.py::test_other") == []


def test_a_failure_over_another_word_is_not_only_old(shop, qa_root):
    """The price failed on a missing currency for a year, and the change loses the rate. The record
    folds quoted text, so both read `KeyError: '…'`."""
    price = "def price(r):\n    return r['rate'] * 100, r['currency']\n"
    commit(shop, {"tests/test_old.py": "from shop import price\n\n\ndef test_price():\n    assert price({'rate': 1}) == 5\n",
                  "shop.py": price, "tests/test_total.py": "def test_total():\n    pass\n"})
    base = sha(shop)
    commit(shop, {"shop.py": price.replace("r['rate']", "r['amount']")})
    asked = before(measure(shop, qa_root, "--range", f"{base}..HEAD"))["tests"]
    assert asked == {"tests/test_old.py::test_price": "failing already, with other values (KeyError: '…')"}


def test_a_parameter_with_a_space_in_it_is_part_of_the_name(shop, qa_root):
    """`FAILED tests/a.py::test_rate[west 7kg] - assert …` was read up to the space, and no commit has
    a test of that name."""
    commit(shop, {"tests/test_old.py": "import pytest\n\n\n@pytest.mark.parametrize('w', ['west 7kg', 'a[0] - b'])\n"
                                       "def test_rate(w):\n    assert w == ''\n"})
    base = sha(shop)
    commit(shop, {"n.md": "n"})
    assert before(measure(shop, qa_root, "--range", f"{base}..HEAD"))["tests"] == {
        "tests/test_old.py::test_rate[west 7kg]": "failing already",
        "tests/test_old.py::test_rate[a[0] - b]": "failing already"}


def test_a_project_in_a_folder_of_its_repository_is_asked_in_that_folder(repo, qa_root):
    """Looked for at the top of the checkout, a test that has been red for months was "not there yet"."""
    project = repo / "services" / "billing"
    base = commit(repo, {"services/billing/test_old.py": OLD_RED, "services/billing/conftest.py": ""})
    commit(repo, {"services/billing/n.md": "n"})
    assert before(measure(project, qa_root, "--range", f"{base}..HEAD"))["tests"] == {
        "test_old.py::test_old_red": "failing already"}


def test_a_name_no_runner_finds_is_not_called_a_new_test(shop):
    gates = {"suite": {"result": "fail", "failures": {"tests": ["TestFee"], "tests_total": 1}}}
    run = Scripted(AWAY, AWAY)
    kf.ask(shop, gates, {"suite": ["TestFee"]}, sha(shop), ONE, run=run)
    assert before({"gates": gates})["tests"] == {
        "TestFee": "not asked: the runner finds no test by the name it printed"} and len(run.asked) == 1


def test_every_red_gate_is_asked_inside_one_limit_of_time(shop):
    ids = [f"tests/test_old.py::t{n}" for n in range(4)]
    gates = {"suite": {"result": "fail", "failures": {"tests": ids[:3], "tests_total": 3}},
             "slow": {"result": "fail", "failures": {"tests": ids[3:], "tests_total": 1}},
             "lint": {"result": "fail"}, "types": {"result": "pass", "failures": {"tests": ["x"]}}}
    ticks = iter([0, 10, 55, 121, 121])
    run = Scripted(fails(), fails())
    kf.ask(shop, gates, {"suite": ids[:3], "slow": ids[3:], "types": ["x"]}, sha(shop), ONE, run=run,
           seconds=60, now=lambda: next(ticks))
    assert list(gates["suite"]["failures"]["before"]["tests"].values()) == [
        "failing already", "failing already", "not asked: the time for this ran out"]
    assert list(gates["slow"]["failures"]["before"]["tests"].values()) == ["not asked: the time for this ran out"]
    assert [round(t) for _, _, t in run.asked] == [50, 50, 5, 5], "never longer than what is left"
    assert "before" not in gates["types"]["failures"] and "failures" not in gates["lint"]


def test_a_commit_nobody_can_check_out_asks_nothing(shop):
    gates = {"suite": {"result": "fail", "failures": {"tests": ["a.py::t"], "tests_total": 1}}}
    kf.ask(shop, gates, {"suite": ["a.py::t"]}, "0" * 40, ONE, run=Scripted(None, None))
    assert before({"gates": gates})["tests"] == {"a.py::t": "not asked: commit 0000000 is not in this repository"}


# ── where a change started ───────────────────────────────────────────────────

def test_a_change_starts_where_its_branch_left(shop):
    left = sha(shop)
    git(["checkout", "-qb", "feature"], shop)
    tip = commit(shop, {"b.py": "b = 1\n"})
    git(["checkout", "-q", "main"], shop)
    moved = commit(shop, {"c.py": "c = 1\n"})
    for asked in (f"{left}..{tip}", f"{moved}..{tip}", f"main...{tip}"):
        assert kf.started_from(shop, asked, tip, False) == left, "never main's newer tip"
    assert kf.started_from(shop, f"{tip}..{tip}", tip, False) is None is kf.started_from(shop, None, tip, False)
    assert kf.started_from(shop, None, tip, True) == tip == kf.started_from(shop, f"{tip}..{tip}", tip, True), \
        "under uncommitted work, the commit itself"
    assert kf.started_from(shop, None, None, True) is None


def test_the_names_are_run_as_the_runner_printed_them():
    out = ("FAILED tests/a.py::test_x[1.2.3.4] - assert 0\nFAILED tests/a.py::test_y - assert 0\n"
           "FAILED tests/a.py::test_x[1.2.3.4] - assert 0\n--- FAIL: TestFee (0.00s)\n")
    assert failing_ids(out) == ["tests/a.py::test_x[1.2.3.4]", "tests/a.py::test_y", "TestFee"]


def test_what_one_test_failed_with():
    def said(output, repo=None):
        return why_it_failed(output, repo)[0]
    assert said("    def t():\n>       assert f() == 5\nE       assert 3 == 5\nE        +  where 3 = f()\n") \
        == "assert 3 == 5", "a plain assert names no exception"
    assert said("E       AssertionError: total is 'x'\nE       assert 1\n") == "AssertionError: total is '…'"
    assert said("--- FAIL: TestFee (0.00s)\n    fee_test.go:12: got 3, want 4\nFAIL\n") == "got 3, want 4"
    assert why_it_failed("1 passed in 0.1s") == ("", "") == why_it_failed("")
    # the fingerprint tells two words apart that the record folds, and no path or address
    (_, x), (_, y) = why_it_failed("E   KeyError: 'x'\n"), why_it_failed("E   KeyError: 'y'\n")
    assert x != y == why_it_failed("E   KeyError: 'y'\n")[1]
    long = "E   ValueError: " + "z" * 300
    assert why_it_failed(long + "1\n")[1] != why_it_failed(long + "2\n")[1], "past what the record keeps"
    assert why_it_failed("E   ValueError: <F at 0x1f> in /a/b/x.py\n", "/a/b")[1] \
        == why_it_failed("E   ValueError: <F at 0x2e> in /c/x.py\n", "/c")[1]


def test_one_test_under_two_spellings():
    facts = {"gates": {"suite": {"failures": {"before": {"commit": "abc", "tests": {
        "tests/test_a.py::T::test_x[a/b]": "failing already"}}}}, "lint": {}}}
    assert kf.of(facts, "tests.test_a.T::test_x[a/b]") == ("failing already", "abc")
    assert kf.of(facts, "tests/test_a.py::T::test_y") is None and kf.of({}, "x") is None


def test_the_words(shop):
    gate = {"failures": {"tests_total": 12, "before": {"commit": "abcdef012", "tests": {
        f"t{n}": "failing already" for n in range(5)}}}}
    assert known(gate) == "5 of 12 (t0, t1, t2, …) were failing already at abcdef0, before this change"
    gate["failures"]["tests_total"] = 5
    assert known(gate) == "all 5 were failing already at abcdef0, before this change"
    gate["failures"]["before"]["tests"].update({f"t{n}": "failing already, with other values (…)" for n in (1, 3)})
    assert known(gate) == ("all 5 were failing already at abcdef0, before this change, 2 of them with other "
                           "values: they may have got worse")
    assert known({}) == known({"failures": None}) == known({"failures": {"before": {"tests": []}}}) == ""
