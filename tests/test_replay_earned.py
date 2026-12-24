"""A repro that stops showing the defect closes a finding only when the reading is earned.

Found 2026-12-22: "not reproduced" meant that the exit code or the text did not match, whatever
the reason. Skipping the failing test, renaming its file or renaming the function closed a live
Critical as a verified fix, over a tester who said it was still there. On 2026-11-01 seven
findings of a real branch were recorded as fixed and measured because their probes stopped on
one `TypeError`.
"""

import json
import subprocess
import sys

import pytest

from conftest import git, judgment
from verdict_mcp import replay, replay_measure
from verdict_mcp.gate import _fmt_text, evaluate
from verdict_mcp.harness import facts_main, finalize_main
from verdict_mcp.replay_reading import errors_alone, fewer_tests, test_runner as runner_of, unfinished

PY = sys.executable
BUG = "def total(items):\n    return sum(items) - 1\n"
FIX = "def total(items):\n    return sum(items)\n"
TEST = "from shop import total\n\n\ndef test_total():\n    assert total([2, 3]) == 5\n"
BY_TEST = {"command": f"{PY} -m pytest -q tests/test_total.py::test_total", "expect": {"exit": 1}}
BY_CODE = {"command": f"{PY} -c \"import shop; print('TOTAL', shop.total([2, 3]))\"",
           "expect": {"stdout_contains": "TOTAL 4"}}
# The right answer is what it asks for, so it has a word on both sides of a fix.
BY_VALUE = {"command": f"{PY} -c \"import shop; assert shop.total([2, 3]) == 5\"",
            "expect": {"exit": 1, "stderr_contains": "AssertionError"}}
BY_IMPORT = {"command": f"{PY} -c \"from shop import total; print('TOTAL', total([2, 3]))\"",
             "expect": {"stdout_contains": "TOTAL 4"}}


def sha(repo, ref="HEAD"):
    return subprocess.run(["git", "-C", str(repo), "rev-parse", ref], capture_output=True, text=True,
                          check=True).stdout.strip()


def commit(repo, files, message="next"):
    for rel, text in files.items():
        path = repo / rel
        if text is None:
            path.unlink()
        else:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(text, encoding="utf-8")
    git(["add", "-A"], repo)
    git(["commit", "-q", "--allow-empty", "-m", message], repo)
    return sha(repo)


def finding(repro, fid="W-F-1", **over):
    f = {"id": fid, "title": f"total() is one short ({fid})", "severity": "Critical", "priority": "P1",
         "status": "open", "failure_classification": "REAL_DEFECT", "confidence": "proven",
         "evidence": ["shop.py:2 `return sum(items) - 1`"], "repro": repro}
    f.update(over)
    return {k: v for k, v in f.items() if v is not None}


def run(repo, qa_root, *args, **judged):
    """One whole run: verdict-facts, then verdict-finalize → (exit code, state)."""
    assert facts_main(["--repo", str(repo), "--qa-root", str(qa_root), *args]) == 0
    (qa_root / "judgment.json").write_text(json.dumps(judgment(**{"findings": [], **judged})),
                                           encoding="utf-8")
    code = finalize_main(["--qa-root", str(qa_root), "--judgment", str(qa_root / "judgment.json")])
    path = qa_root / "state.json"
    return code, json.loads(path.read_text(encoding="utf-8")) if path.is_file() else None


@pytest.fixture()
def shop(repo):
    """The defect at HEAD, with a test that fails on it."""
    commit(repo, {"shop.py": BUG, "tests/test_total.py": TEST, "conftest.py": ""}, "defect")
    return repo


def filed(shop, qa_root, repro):
    code, state = run(shop, qa_root, findings=[finding(repro)])
    assert code == 0 and state["findings"][0]["replay"]["at_head"] == "reproduced"
    return state


SKIPPED = "import pytest\n" + TEST.replace("def test_total", "@pytest.mark.skip\ndef test_total")

STOPPED_FOR_ANOTHER_REASON = [
    pytest.param(BY_TEST, {"tests/test_total.py": SKIPPED}, "did not end with a passing test",
                 id="the failing test is skipped"),
    pytest.param(BY_TEST, {"tests/test_total.py": None, "tests/test_sums.py": TEST},
                 "did not end with a passing test", id="the test file is renamed"),
    pytest.param(BY_CODE, {"shop.py": BUG.replace("total", "order_total"),
                           "tests/test_total.py": TEST.replace("total(", "order_total(")},
                 "it stopped on another error (AttributeError", id="the function is renamed"),
    pytest.param(BY_CODE, {"shop.py": BUG.replace("(items)", "(items, currency)", 1)},
                 "it stopped on another error (TypeError", id="the function takes one more argument"),
    pytest.param(BY_IMPORT, {"shop.py": BUG.replace("total", "order_total")},
                 "it cannot import what it asks about (ImportError: cannot import name 'total'",
                 id="the function it imports is renamed"),
    pytest.param(BY_IMPORT, {"shop.py": None, "store.py": BUG},
                 "it cannot import what it asks about (ModuleNotFoundError: No module named 'shop'",
                 id="the file it imports is moved"),
]


@pytest.mark.parametrize("repro, change, why", STOPPED_FOR_ANOTHER_REASON)
@pytest.mark.parametrize("judged", [{"still_open": ["W-F-1"]}, {}], ids=["carried", "not named"])
def test_a_repro_that_stops_for_another_reason_closes_nothing(repro, change, why, judged, shop,
                                                              qa_root, capsys):
    filed(shop, qa_root, repro)
    commit(shop, change)
    if judged:                 # the cited line moved or changed: filed again rather than carried
        judged = {"findings": [finding(repro)]}
    code, state = run(shop, qa_root, **judged)
    (f,) = state["findings"]
    assert code == 0, capsys.readouterr().err
    assert (f["status"], f["delta"]) == ("open", "STILL_OPEN")
    assert f["replay"]["at_previous"] == "reproduced" and f["replay"]["at_head"] == "could not run"
    assert why in f["replay"]["stopped_early"] and why in f["repro_stopped"]
    assert not {"fix_verified", "resolved_by", "fixed_at", "fix_suspected"} & set(f), f
    assert f["outcome"] == "unknown"
    report = (qa_root / state["last_run"]["report"]).read_text(encoding="utf-8")
    assert "Its repro no longer runs to its end:" in report
    r = evaluate(str(qa_root), fail_on="fail", max_age_hours=None, min_run_number=None)
    assert "W-F-1" in _fmt_text(r, 10) and r["replays"]["could_not_run"] == ["W-F-1"]


def test_a_package_that_needs_its_build_is_no_word_against_a_new_claim(shop, qa_root, capsys):
    """numpy-financial's `_cfinancial` is not in a fresh checkout. That the import fails there says
    nothing of the claim, and nothing on the finding says that its repro stopped."""
    built = {"command": f"{PY} -c \"import shop._fast; print('TOTAL', shop._fast.total([2, 3]))\"",
             "expect": {"stdout_contains": "TOTAL 4"}}
    code, state = run(shop, qa_root, findings=[finding(built)])
    assert code == 0, capsys.readouterr().err
    commit(shop, {"n.md": "x"})
    for f in (state["findings"][0], run(shop, qa_root)[1]["findings"][0]):
        assert f["replay"]["at_head"] == "could not run" and f["confidence"] == "proven"
        assert "stopped_early" not in f["replay"] and "repro_stopped" not in f, f


@pytest.mark.parametrize("command", ["manage.py test billing.tests", "runtests.py billing.tests"])
def test_a_projects_own_test_command_is_a_test_run(command, repo, qa_root):
    """`python manage.py test billing` over a test that had been skipped: exit 0, "OK (skipped=1)", and a
    live Critical was closed as a verified fix (VERDICT-F-98)."""
    own = "import sys\nimport unittest\n\nunittest.main(module=None, argv=[sys.argv[0], sys.argv[-1]])\n"
    case = ("import unittest\n\nfrom shop import total\n\n\nclass Total(unittest.TestCase):\n"
            "    def test_total(self):\n        self.assertEqual(total([2, 3]), 5)\n")
    commit(repo, {"shop.py": BUG, "manage.py": own, "runtests.py": own, "billing/__init__.py": "",
                  "billing/tests.py": case})
    filed(repo, qa_root, {"command": f"{PY} {command}", "expect": {"exit": 1, "stderr_contains": "FAILED (failures=1)"}})
    commit(repo, {"billing/tests.py": case.replace("    def", "    @unittest.skip('later')\n    def")})
    _, state = run(repo, qa_root)
    (f,) = state["findings"]
    assert f["status"] == "open" and "did not end with a passing test" in f["repro_stopped"], f
    # It names its tests as a module, and a module is a file: bent to the defect is not mended, mended is.
    for change, want in (({"billing/tests.py": case}, "reproduced"),
                         ({"billing/tests.py": case.replace(", 5)", ", 4)")}, "not reproduced")):
        commit(repo, change)
        (f,) = run(repo, qa_root)[1]["findings"]
        assert f["replay"]["at_head"] == want and f["status"] == "open"
    assert "the code it cites (shop.py) is the same at both commits" in f["fix_suspected"]
    commit(repo, {"billing/tests.py": case})
    run(repo, qa_root)
    commit(repo, {"shop.py": FIX})
    (f,) = run(repo, qa_root)[1]["findings"]
    assert f["status"] == "resolved" and f["fix_verified"] is True


def test_a_tester_who_says_resolved_over_a_stopped_repro_is_not_called_measured(shop, qa_root):
    """The seven of 2026-11-01: named `resolved` by the tester, and graded `measured` on a crash."""
    filed(shop, qa_root, BY_CODE)
    commit(shop, {"shop.py": FIX.replace("(items)", "(items, currency)", 1)})
    _, state = run(shop, qa_root, resolved=["W-F-1"])
    (f,) = state["findings"]
    assert f["status"] == "resolved" and "fix_verified" not in f
    assert f["outcome"] == "unknown" and "not fix-verified" in f["outcome_reason"]


def test_a_finding_filed_again_with_a_new_repro_is_measured_by_the_new_one(shop, qa_root, capsys):
    filed(shop, qa_root, BY_CODE)
    commit(shop, {"shop.py": BUG.replace("total", "order_total")})
    new = {"command": BY_CODE["command"].replace("shop.total", "shop.order_total"),
           "expect": BY_CODE["expect"]}
    code, state = run(shop, qa_root, findings=[finding(new)])
    (f,) = state["findings"]
    assert code == 0, capsys.readouterr().err
    assert f["status"] == "open" and f["replay"]["command"] == new["command"]
    assert f["replay"]["at_head"] == "reproduced"


def test_a_finding_filed_again_open_without_a_repro_is_not_closed_by_the_old_one(shop, qa_root):
    """The old repro went quiet, honestly; the tester looked at the code and filed the finding
    again with new evidence. Its word stands, with what was measured beside it."""
    filed(shop, qa_root, BY_CODE)
    commit(shop, {"shop.py": FIX})
    _, state = run(shop, qa_root, findings=[
        finding(None, evidence=["shop.py:2 a float list is still one short"])])
    (f,) = state["findings"]
    assert f["replay"]["shows_fix"] is True
    assert f["status"] == "open" and "filed again with another repro, or with none" in f["fix_suspected"]
    report = (qa_root / state["last_run"]["report"]).read_text(encoding="utf-8")
    assert "Looks fixed, not settled: its repro shows the defect at" in report


def test_a_test_that_changed_with_the_code_shows_a_fix_only_where_the_code_does(shop, qa_root):
    """Bent to the defect, it is quiet over the same code. With one more test beside it, the change of the
    code alone still turns the previous commit quiet."""
    filed(shop, qa_root, BY_TEST)
    commit(shop, {"tests/test_total.py": TEST.replace("== 5", "== 4")})
    _, state = run(shop, qa_root)
    (f,) = state["findings"]
    why = "the code it cites (shop.py) is the same at both commits"
    assert f["replay"]["at_head"] == "not reproduced" and f["replay"]["unsettled"] == why
    assert f["status"] == "open" and why in f["fix_suspected"] and "shows_fix" not in f["replay"]
    commit(shop, {"tests/test_total.py": TEST})
    assert run(shop, qa_root)[1]["findings"][0]["replay"]["at_head"] == "reproduced"
    commit(shop, {"shop.py": FIX, "tests/test_total.py": TEST + "\n\ndef test_none():\n    assert total([]) == 0\n"})
    _, state = run(shop, qa_root)
    (f,) = state["findings"]
    assert f["replay"]["mended_by"] == "shop.py" and f["resolved_by"] == "measurement (repro)"


SKIPS_IT = ("import pytest\n\n\ndef pytest_collection_modifyitems(items):\n"
            "    for item in items:\n        if item.name == 'test_total':\n"
            "            item.add_marker(pytest.mark.skip(reason='slow'))\n")


def test_a_test_skipped_from_elsewhere_is_left_to_the_tester(shop, qa_root):
    """The file is the same and it ends green; the one test that failed was skipped by a conftest.py."""
    commit(shop, {"tests/test_total.py": TEST + "\n\ndef test_none():\n    assert total([]) == -1\n"})
    filed(shop, qa_root, {"command": f"{PY} -m pytest -q tests/test_total.py", "expect": {"exit": 1}})
    commit(shop, {"conftest.py": SKIPS_IT})
    _, state = run(shop, qa_root)
    (f,) = state["findings"]
    assert f["replay"]["at_head"] == "not reproduced" and f["status"] == "open"
    assert "the code it cites (shop.py) is the same at both commits" in f["fix_suspected"]


def test_a_real_fix_is_still_closed_by_measurement_on_three_runs_a_side(shop, qa_root):
    first = filed(shop, qa_root, BY_TEST)
    commit(shop, {"shop.py": FIX})
    _, state = run(shop, qa_root)
    (f,) = state["findings"]
    assert f["status"] == "resolved" and f["resolved_by"] == "measurement (repro)"
    assert f["outcome"] == "confirmed" and f["outcome_basis"] == "measured"
    assert f["replay"]["shows_fix"] is True
    assert f["replay"]["previous_sha"] == first["last_run"]["git_sha"] != f["replay"]["head_sha"]
    rows = [r for r in replay.replay_rows(qa_root) if r["source"] == "facts"]
    assert [(r["ref"], r["result"], r["samples"]) for r in rows] == [
        ("previous", "reproduced", 3), ("HEAD", "not reproduced", 3)], "HEAD last: the gate reads it"


def test_a_repro_gone_quiet_does_not_outvote_a_cited_test_that_still_fails(shop, qa_root):
    commit(shop, {"tests/test_total.py": TEST + "\n\ndef test_floats():\n    assert total([0.5]) == 0.5\n"})
    first = finding(BY_CODE, verification_test="tests/test_total.py::test_floats")
    one = f"{PY} -m pytest -q -p no:cacheprovider {{id}}"
    assert run(shop, qa_root, "--test-one-cmd", one, findings=[first])[0] == 0
    commit(shop, {"shop.py": BUG.replace("- 1", "- (0 if len(items) > 1 else 1)")})
    _, state = run(shop, qa_root, "--test-one-cmd", one)
    (f,) = state["findings"]
    assert f["replay"]["shows_fix"] is True and f["verification"]["at_head"] == "fail"
    assert f["status"] == "open" and "its cited test still fails at HEAD" in f["fix_suspected"]


# ── a race: the runs are scripted, so the test never races ────────────────────

class Scripted:
    """Stands in for `replay_one`: answers each run of the repro from a list, per side."""

    def __init__(self, **answers):
        self.answers, self.asked = {k: list(v) for k, v in answers.items()}, []

    def __call__(self, finding, repo, scratch, qa_root, timeout, unattended=False):
        side = "before" if (scratch / "BEFORE").exists() else "after"
        self.asked.append(side)
        return {"id": finding["id"], "repro": finding["repro"]["command"], "command": "x", "checks": [],
                "result": {"R": "reproduced", "N": "not reproduced", "?": "could not run"}[
                    self.answers[side].pop(0)]}


@pytest.fixture()
def two(repo):
    before = commit(repo, {"BEFORE": "x"})
    return repo, before, commit(repo, {"BEFORE": None})


def measure(two, qa_root, run, previous=None, head=None, **kw):
    repo, before, after = two
    f = {"id": "W-F-1", "status": "open", "severity": "Major", "repro": {"command": "race"}}
    records, notes = replay_measure.measure_findings(
        repo, [f], previous or before, qa_root, "2026-12-22T00:00:00Z", head=head or after, run=run, **kw)
    return records["W-F-1"], notes


def test_a_change_of_reading_is_asked_three_times_on_each_side(two, qa_root):
    run = Scripted(before="RRR", after="NNN")
    rec, _ = measure(two, qa_root, run)
    assert rec["shows_fix"] is True and run.asked == ["before", "after", "after", "after", "before", "before"]
    quiet = Scripted(before="R", after="R")
    rec, _ = measure(two, qa_root, quiet)
    assert quiet.asked == ["before", "after"], "nothing changed, so nothing is asked again"
    assert "shows_fix" not in rec


@pytest.mark.parametrize("before, after, at_head, why", [
    ("RRR", "NRN", "reproduced", None),            # it shows one time in three: it is there
    ("RNR", "NNN", "not reproduced", "may be quiet by chance"),
    ("RRR", "N?N", "not reproduced", "did not all end the same way"),
])
def test_a_repro_that_answers_both_ways_settles_nothing(before, after, at_head, why, two, qa_root):
    rec, _ = measure(two, qa_root, Scripted(before=before, after=after))
    assert rec["at_head"] == at_head and "shows_fix" not in rec
    assert (why in rec["unsettled"]) if why else "unsettled" not in rec


def test_a_race_seen_once_is_remembered_from_the_ledger(two, qa_root):
    """Quiet three times and shown three times happens by chance too. A repro that has answered
    both ways on one commit, on any earlier night, is never proof again."""
    measure(two, qa_root, Scripted(before="RRR", after="NRN"))          # both ways at HEAD, on the record
    repo, before, after = two
    later = commit(repo, {"BEFORE": None} if (repo / "BEFORE").exists() else {"c.py": "c = 1\n"})
    rec, _ = measure(two, qa_root, Scripted(before="RRR", after="NNN"), head=later)
    assert "may be quiet by chance" in rec["unsettled"] and "shows_fix" not in rec
    # and a night that contradicts the last one at the same commit counts as such, on one run a side
    other = {"id": "W-F-1", "repro": "race", "checkout": before, "result": "not reproduced"}
    (qa_root / "replays.jsonl").write_text(json.dumps(other) + "\n", encoding="utf-8")
    rec, _ = measure(two, qa_root, Scripted(before="RRR", after="NNN"))
    assert "may be quiet by chance" in rec["unsettled"]


def test_a_commit_is_never_compared_with_itself(two, qa_root):
    """`r02`: HEAD had not moved, and a race closed itself against its own commit."""
    _, before, _ = two
    run = Scripted(before="N")
    rec, notes = measure(two, qa_root, run, head=before)
    assert run.asked == ["before"], "one side only"
    assert rec["at_previous"] is None and rec["previous_sha"] is None and rec["head_sha"] == before
    assert not {"shows_fix", "unsettled"} & set(rec)
    assert any(n.startswith("replay: 1 open finding(s) measured at HEAD — ") for n in notes)


def test_a_change_the_budget_could_not_confirm_closes_nothing(two, qa_root, monkeypatch):
    ticks = iter([0, 1, 2] + [999] * 9)
    monkeypatch.setattr(replay_measure.time, "monotonic", lambda: next(ticks))
    rec, notes = measure(two, qa_root, Scripted(before="R", after="N"), budget=60)
    assert "time ran out" in rec["unsettled"] and "shows_fix" not in rec
    assert any("stopped at its 60s budget: 1 finding(s)" in n for n in notes)


# ── the rule itself, on what real probes printed ─────────────────────────────

UNITTEST = "s\n------\nRan 1 test in 0.001s\n\n"
DROPPED = "Destroying test database for alias 'default'...\n"
CRASH = "Traceback (most recent call last):\n  File \"p.py\", line 9, in <module>\nTypeError: no 'relink'\n"


@pytest.mark.parametrize("argv, expect, code, out, err, why", [
    (["python", "p.py"], {"exit": 1}, 0, "", "", ""),                                 # ended clean
    (["python", "p.py"], {"exit": 0, "stdout_contains": "DEFECT:"}, 0, "ok", "", ""),
    (["python", "p.py"], {"exit": 0, "stdout_contains": "DEFECT:"}, 3, "NOT SHOWN", "", ""),
    (["python", "p.py"], {"exit": 0}, 1, "", "", ""),                                 # sys.exit(1), silent
    (["python", "p.py"], {}, 3, "", "a warning", ""),
    (["python", "p.py"], {"exit": 0, "stdout_contains": "DEFECT:"}, 1, "", CRASH, "TypeError: no 'relink'"),
    (["python", "p.py"], {"stdout_contains": "4"}, 0, "5", "Exception in thread T:\n" + CRASH, "TypeError"),
    (["python", "p.py"], {"exit": 1, "stderr_contains": "assert nothing"}, 1, "", CRASH, "TypeError"),
    (["python", "p.py"], {"exit": 0}, 2, "", "python: can't open file 'p.py'", "can't open file"),
    (["python", "p.py"], {"exit": 1, "stdout_contains": "rows left: 0"}, 1, "", "", "exit 1, which does not say"),
    (["python", "p.py"], {"exit": 1}, 2, "", "usage: p.py", "exit 2 (usage: p.py)"),
    (["python", "p.py"], {"exit": 0}, -11, "", "", "exit -11"),
    (["python", "-m", "pytest", "t.py"], {"exit": 1}, 0, "1 passed in 0.1s", "", ""),
    (["pytest", "t.py"], {"exit": 1}, 0, "1 skipped in 0.1s", "", "exit 0: 1 skipped"),
    (["pytest", "t.py::gone"], {"exit": 1}, 4, "no tests ran in 0.1s", "ERROR: not found: t.py::gone", "exit 4"),
    (["pytest", "t.py"], {"exit": 0, "stdout_contains": "1 passed"}, 1, "1 failed, 1 passed in 0.7s", "",
     "exit 1: 1 failed, 1 passed"),
    (["pytest", "-qq", "t.py"], {"exit": 1}, 0, "", "", "it printed nothing"),
    (["python", "-m", "unittest", "t"], {"exit": 1}, 0, "", "Ran 1 test in 0.000s\n\nOK", ""),
    (["python", "-m", "unittest", "t"], {"exit": 1}, 0, "", "Ran 1 test in 0.000s\n\nOK (skipped=1)", "unittest"),
    ("cd core && pytest -q t.py", {"exit": 1}, 0, "1 skipped in 0.1s", "", "1 skipped"),
    # Django's runner, which closes on a line of its own
    (["python", "manage.py", "test", "billing"], {"exit": 1}, 0, "", UNITTEST + "OK (skipped=1)\n" + DROPPED,
     "manage.py test did not end with a passing test (exit 0"),
    (["python", "manage.py", "test", "billing"], {"exit": 1}, 0, "", UNITTEST + "OK\n" + DROPPED, ""),
    ("cd web && python manage.py test billing", {"exit": 1}, 0, "", UNITTEST + "OK (skipped=1)", "in 0.001s, 1 skipped)"),
    (["python", "manage.py", "check"], {"exit": 1}, 0, "no issues", "", ""),
    (["python", "-m", "doctest", "shop.py"], {"exit": 1}, 0, "", "", "doctest did not end with a passing test"),
    # a program known for a test run by its last words
    (["python", "tests/test_a.py"], {"exit": 1}, 0, "", UNITTEST + "OK (skipped=1)\n", "its test run did not end"),
    (["python", "tests/test_a.py"], {"exit": 1}, 0, "", UNITTEST + "OK\n", ""),
    (["python", "runtests.py"], {"exit": 1}, 0, "", UNITTEST + "OK (skipped=1)\n" + DROPPED, "1 skipped"),
    (["python", "runtests.py"], {"exit": 1}, 0, "==== 1 skipped in 0.1s ====\n", "", "1 skipped"),
    (["python", "p.py"], {"exit": 0}, 5, "no tests ran in 0.1s\n", "", "no tests ran"),
    (["python", "p.py"], {"exit": 0}, 1, "1 failed in 0.1s\n", "", "1 failed"),
    # and a probe that says what it makes of the tests it ran
    (["python", "p.py"], {"exit": 1}, 0, "1 skipped in 0.1s\nNOT SHOWN\n", "", ""),
    (["python", "p.py"], {"exit": 0}, 1, "1 passed in 0.1s\n", "", ""),
    (["python", "p.py"], {"exit": 0}, 3, "", UNITTEST + "OK (skipped=1)\n", ""),
])
def test_only_a_run_that_got_to_its_check_says_the_defect_is_gone(argv, expect, code, out, err, why):
    said = unfinished(argv, expect, code, out, err)
    assert (why in said) if why else said == "", said


def test_which_commands_start_a_test_runner():
    assert runner_of(["pytest", "t.py"]) == runner_of(["env", "A=1", "/v/bin/python", "-m", "pytest"]) == "pytest"
    assert runner_of(["A=1", "python3", "-m", "unittest", "t"]) == "unittest"
    assert runner_of(["python", "probe.py", "pytest"]) == runner_of(["python", "-c", "import pytest"]) == ""
    assert runner_of("cd x; python -m pytest -q") == runner_of("/v/bin/pytest t.py") == "pytest"
    assert runner_of("node probe.mjs") == runner_of([]) == ""
    assert runner_of(["python", "web/manage.py", "test", "a"]) == runner_of("python manage.py test a") == "manage.py test"
    assert runner_of(["python", "manage.py", "shell", "test"]) == runner_of(["python", "manage.py"]) == ""


def test_the_same_number_of_tests_must_have_run():
    assert fewer_tests({"failed": 1, "passed": 1}, {"passed": 2}) == ""
    assert fewer_tests({"failed": 1, "passed": 1}, {"passed": 1, "skipped": 1}) == "only 1 of its 2 tests passed"
    assert fewer_tests({}, {}) == "", "a plain program counts no tests"


def test_an_error_is_not_a_failing_test():
    assert errors_alone({"exit": 1}, {"errors": 1}) is True
    assert errors_alone({"exit": 1}, {"errors": 1, "failed": 1}) is False
    assert errors_alone({"exit": 1, "stdout_contains": "E  x"}, {"errors": 1}) is False
    assert errors_alone({"exit": 1}, {}) is errors_alone({"exit": 0}, {"errors": 1}) is False


def test_a_repro_whose_fixture_broke_did_not_show_the_defect(shop, qa_root):
    commit(shop, {"tests/test_total.py": TEST.replace("def test_total()", "def test_total(missing)")})
    code, state = run(shop, qa_root, findings=[finding(BY_TEST, confidence="probable")])
    (f,) = state["findings"]
    assert code == 0 and f["replay"]["at_head"] == "could not run"
    assert "cannot tell a broken fixture from the defect" in f["replay"]["checks_head"][-1]


# ── a claim filed this run, and one the record already held ──────────────────

def test_a_proven_claim_whose_repro_stops_early_is_sent_back(shop, qa_root, capsys):
    wrong = {"command": f"{PY} {{qa_root}}/scratch/no-such-probe.py", "expect": {"exit": 1}}
    code, state = run(shop, qa_root, findings=[finding(wrong)])
    err = capsys.readouterr().err
    assert code == 2 and state is None
    assert "claim `proven` on a repro that did not reproduce" in err and "can't open file" in err


def test_a_carried_repro_beyond_the_facts_cap_never_refuses_the_run(shop, qa_root, monkeypatch, capsys):
    """verdict-facts measures twelve; finalize takes the rest. One of those that has gone quiet
    refused the whole run, and a night with no judge could not mend a repro it did not write."""
    filed(shop, qa_root, BY_CODE)
    commit(shop, {"shop.py": FIX})
    assert facts_main(["--repo", str(shop), "--qa-root", str(qa_root)]) == 0
    facts = json.loads((qa_root / "facts.json").read_text(encoding="utf-8"))
    del facts["replay"]                                    # as if the cap had cut it
    (qa_root / "facts.json").write_text(json.dumps(facts), encoding="utf-8")
    (qa_root / "judgment.json").write_text(json.dumps(judgment(findings=[])), encoding="utf-8")
    args = ["--qa-root", str(qa_root), "--judgment", str(qa_root / "judgment.json")]
    assert finalize_main(args) == 0, capsys.readouterr().err
    (f,) = json.loads((qa_root / "state.json").read_text(encoding="utf-8"))["findings"]
    assert f["status"] == "open" and f["replay"]["at_head"] == "not reproduced"


def test_a_replay_copied_out_of_the_record_is_not_a_measurement(shop, qa_root):
    """A finding file made from state.json's copy brought an old reading with it."""
    commit(shop, {"shop.py": FIX})
    forged = {"command": BY_CODE["command"], "at_previous": "reproduced", "at_head": "not reproduced",
              "shows_fix": True}
    code, state = run(shop, qa_root, findings=[finding(BY_CODE, status="resolved", replay=forged)])
    (f,) = state["findings"]
    assert code == 0 and "replay" not in f and f["outcome"] == "unknown"


# ── the replay a person asks for reads the commit the verdict is about ───────

@pytest.fixture()
def judged_on_a_branch(shop, qa_root):
    """The record judged a branch that holds the defect; the checkout is back on a fixed main."""
    git(["checkout", "-qb", "feature"], shop)
    judged = commit(shop, {"note.md": "a branch"})
    code, _ = run(shop, qa_root, findings=[finding(BY_CODE)])
    assert code == 0
    git(["checkout", "-q", "main"], shop)
    commit(shop, {"shop.py": FIX}, "main has the fix")
    (qa_root / "profile.md").write_text(f"# QA Profile\n\nRepo-Path: {shop}\n", encoding="utf-8")
    return shop, judged


def test_verdict_replay_checks_out_the_commit_the_run_judged(judged_on_a_branch, qa_root, capsys):
    repo, judged = judged_on_a_branch
    assert replay.main([str(qa_root)]) == 0, capsys.readouterr().err
    assert replay.replay_rows(qa_root)[-1]["checkout"] == judged
    r = evaluate(str(qa_root), fail_on="fail", max_age_hours=None, min_run_number=None)
    assert r["replays"]["reproduced"] == ["W-F-1"]


def test_a_reading_of_another_commit_is_said_and_counted_nowhere(judged_on_a_branch, qa_root, capsys):
    repo, judged = judged_on_a_branch
    assert replay.main([str(qa_root), "--at", "main"]) == 1, capsys.readouterr().err
    r = evaluate(str(qa_root), fail_on="fail", max_age_hours=None, min_run_number=None)
    assert not any(r["replays"][k] for k in ("reproduced", "not_reproduced", "could_not_run"))
    assert r["replays"]["unreplayed_proven"] == ["W-F-1"]
    text = _fmt_text(r, 10)
    assert f"replay ? replayed at {sha(repo, 'main')[:7]}, not the gated commit" in text
    assert "NOT reproduced" not in text


def test_a_judged_commit_that_is_not_here_is_never_replaced_by_head(judged_on_a_branch, qa_root, capsys):
    state = json.loads((qa_root / "state.json").read_text(encoding="utf-8"))
    state["last_run"]["git_sha"] = "f" * 40
    (qa_root / "state.json").write_text(json.dumps(state), encoding="utf-8")
    rows = len(replay.replay_rows(qa_root))
    assert replay.main([str(qa_root)]) == 2
    err = capsys.readouterr().err
    assert "commit ffffffffffff is not in this repository" in err and "--at" in err
    assert len(replay.replay_rows(qa_root)) == rows
