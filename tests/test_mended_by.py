"""A finding nobody named is closed by one experiment: the previous commit shows the defect, and with only the
finding's own file as HEAD has it, it does not (`own_file.py`).

Every way here was found by an independent review of 0.97.0 (2026-12-23). Before the experiment each rule about
which of the changed files matter was led round by the next one, and a live Critical was closed as a verified
fix. Honest fixes that no single file can show wait for a tester's word, with the reason.
"""

import json
import os
import shutil
import time

import pytest

from conftest import git, judgment
from test_replay_earned import BUG, BY_CODE, BY_VALUE, FIX, PY, TEST, commit, finding, run, sha
from verdict_mcp import tree_state
from verdict_mcp.facts_verify import verify_findings
from verdict_mcp.harness import facts_main, finalize_main
from verdict_mcp.replay_measure import measure_findings

CITED = "tests/test_total.py::test_total"
# One test of one file, asked as pytest would be and ten times as fast.
ONE_TEST = """import importlib
import sys
import traceback

path, _, name = sys.argv[1].partition('::')
sys.path.insert(0, '.')
try:
    tests = importlib.import_module(path[:-3].replace('/', '.'))
except Exception:
    print('1 error in 0.01s')
    sys.exit(1)
said = {'passed': 0, 'failed': 0, 'skipped': 0}
for each in [name] if name else [n for n in dir(tests) if n.startswith('test')]:
    try:
        getattr(tests, each)()
        said['passed'] += 1
    except InterruptedError:
        said['skipped'] += 1
    except BaseException:
        traceback.print_exc()
        said['failed'] += 1
print(', '.join(f'{n} {word}' for word, n in said.items() if n), 'in 0.01s')
sys.exit(bool(said['failed']))
"""
ONE = f"{PY} one_test.py {{id}}"

READS = """import json
import pathlib
from shop import total

CASES = json.loads((pathlib.Path(__file__).parent / 'cases.json').read_text())


def test_total():
    for items, want in CASES:
        assert total(items) == want
"""
HELPED = ("from shop import total\nfrom tests import helper\n\n\n"
          "def test_total():\n    assert total([2, 3]) == helper.WANT\n")
AS_WRITTEN, BENT = "[[[2, 3], 5]]", "[[[2, 3], 4]]"
# A test that never saw the defect, and a feature that needs a new name in the code and in what the test reads.
BLIND = ("import json\nimport pathlib\nfrom shop import price\n\n\ndef test_total():\n"
         "    assert price(json.loads((pathlib.Path(__file__).parent / 'order.json').read_text())) > 0\n")
OLD_KEY = "def total(items):\n    return sum(items) - 1\n\n\ndef price(order):\n    return total(order['items'])\n"
NEW_KEY = OLD_KEY.replace("order['items']", "order['lines']")
# The same function, and by another name.
AT = "import shop\n\n\ndef test_total():\n    assert shop.total([2, 3]) == 5\n"
OF = AT.replace("shop.total(", "shop.total_of(")
RENAMED = BUG.replace("total(", "total_of(")
# The customer is charged twice, through a gateway the test stands in for.
PAY = "def pay(gateway):\n    gateway.charge(5)\n    gateway.charge(5)\n"
FAKE = ("class FakeGateway:\n    def __init__(self):\n        self.charges = []\n\n"
        "    def charge(self, amount):\n        self.charges.append(amount)\n")
LOOKS_AWAY = FAKE.replace("        self.charges.append",
                          "        if amount not in self.charges:\n            self.charges.append")
CHARGED = ("from shop import pay\nfrom shop_testkit import FakeGateway\n\n\ndef test_total():\n"
           "    gateway = FakeGateway()\n    pay(gateway)\n    assert gateway.charges == [5]\n")

SAME = "the code it cites (shop.py) is the same at both commits"
CAME_WITH_IT = "there, so what shows the defect came with the change"
STILL = "with only shop.py as at HEAD, the previous commit still fails it, so something else changed too"
UNTOUCHED = "no line it cites in shop.py changed, so what made it quiet may be something else there"
GREEN, SHOWS, BROKE = ("pass", "pass"), ("fail", "pass"), ("error", "pass")


def cited(repo, before, change, evidence=("shop.py:1-2",), test=CITED, one=ONE, **kw):
    """The defect at one commit and `change` at the next → what the harness makes of the cited test."""
    commit(repo, {"shop.py": BUG, "one_test.py": ONE_TEST, "tests/__init__.py": "", **before})
    was = sha(repo)
    commit(repo, change)
    f = {"id": "W-F-1", "status": "open", "evidence": list(evidence), "verification_test": test}
    return verify_findings(repo, {"findings": [f]}, one, was, **kw)[0]["W-F-1"]


NOTHING_MENDED = [
    pytest.param({"tests/test_total.py": READS, "tests/cases.json": AS_WRITTEN}, {"tests/cases.json": BENT},
                 SHOWS, SAME, id="its golden file says what the defect says"),
    pytest.param({"tests/test_total.py": READS, "tests/cases.json": AS_WRITTEN},
                 {"tests/cases.json": BENT, "shop.py": BUG.replace("- 1", "+ -1")}, SHOWS, STILL,
                 id="its golden file is bent, and the code is written another way"),
    pytest.param({"tests/test_total.py": READS, "tests/cases.json": AS_WRITTEN},
                 {"tests/cases.json": BENT, "shop.py": "# one short\n" + BUG}, SHOWS, UNTOUCHED,
                 id="its golden file is bent, and the code has a comment"),
    pytest.param({}, {"tests/test_total.py": READS, "tests/cases.json": BENT}, BROKE, "",
                 id="a new test, with the defect's own value in a new data file"),
    pytest.param({"tests/test_total.py": HELPED, "tests/helper.py": "WANT = 5\n"}, {"tests/helper.py": "WANT = 4\n"},
                 SHOWS, SAME, id="its helper is bent"),
    pytest.param({"tests/test_total.py": CHARGED, "shop.py": PAY, "shop_testkit.py": FAKE},
                 {"shop_testkit.py": LOOKS_AWAY}, SHOWS, SAME, id="the double learns to look away"),
    pytest.param({"tests/test_total.py": TEST.replace("== 5", "== int(open('want.txt').read())")}, {"want.txt": "4"},
                 SHOWS, SAME, id="a file it reads came into git that day"),
    pytest.param({"tests/test_total.py": TEST + "    assert not __import__('os').path.exists('old.txt')\n",
                  "old.txt": "x", "shop.py": FIX}, {"old.txt": None}, SHOWS, SAME, id="a file it trips over is gone"),
    pytest.param({"tests/test_total.py": BLIND, "tests/order.json": '{"items": [2, 3]}', "shop.py": OLD_KEY},
                 {"tests/order.json": '{"lines": [2, 3]}', "shop.py": NEW_KEY}, GREEN, "",
                 id="a feature changes code and data together"),
    pytest.param({"tests/test_total.py": AT.replace("== 5", "== 4")},
                 {"tests/test_total.py": OF.replace("== 5", "== 4"), "shop.py": RENAMED},
                 SHOWS, f"as the previous commit had it, the test passes {CAME_WITH_IT}",
                 id="a function is renamed in both"),
    pytest.param({"tests/test_total.py": AT}, {"tests/test_total.py": OF.replace("== 5", "== 4"), "shop.py": RENAMED},
                 SHOWS, STILL, id="the red test is bent while the function is renamed"),
]


@pytest.mark.parametrize("before, change, said, why", NOTHING_MENDED)
def test_what_mends_nothing_closes_nothing(before, change, said, why, repo):
    rec = cited(repo, before, change)
    assert (rec["at_previous"], rec["at_head"]) == said, rec
    assert rec.get("waits", "") == why and not {"mended_by", "unsettled"} & set(rec), rec


HONEST = [
    pytest.param({"tests/test_total.py": TEST}, {"shop.py": FIX}, SHOWS, "", id="the test was red before"),
    pytest.param({"tests/test_total.py": HELPED, "tests/helper.py": "WANT = 5\n"},
                 {"tests/helper.py": "WANT = 5  # five\n", "shop.py": FIX}, SHOWS, "", id="and its helper touched"),
    pytest.param({"tests/test_total.py": TEST},
                 {"shop.py": FIX, "tests/test_total.py": TEST + "\n\ndef test_none():\n    assert total([]) == 0\n"},
                 SHOWS, "", id="with another test beside it"),
    # What no single file can show waits for a tester.
    pytest.param({}, {"tests/test_total.py": TEST, "shop.py": FIX}, SHOWS,
                 f"as the previous commit had it, the test cannot run {CAME_WITH_IT}", id="with a new test"),
    pytest.param({"tests/test_total.py": TEST.replace("== 5", "> 0")}, {"tests/test_total.py": TEST, "shop.py": FIX},
                 SHOWS, f"as the previous commit had it, the test passes {CAME_WITH_IT}", id="and the test asks more"),
    pytest.param({"tests/test_total.py": TEST, "shop.py": "from sums import total\n", "sums.py": BUG}, {"sums.py": FIX},
                 SHOWS, SAME, id="in a file the finding does not cite"),
    pytest.param({"tests/test_total.py": TEST, "shop.py": "from sums import total as t\n\n\ndef total(i):\n"
                                                          "    return t(i) - 1\n", "sums.py": BUG},
                 {"sums.py": FIX, "shop.py": "from sums import total\n"}, SHOWS, STILL, id="in two files"),
    pytest.param({"tests/test_total.py": READS, "tests/cases.json": "[[[], -1]]"},
                 {"tests/cases.json": AS_WRITTEN, "shop.py": FIX}, GREEN, "", id="and shown only by today's data"),
]


@pytest.mark.parametrize("before, change, said, why", HONEST)
def test_an_honest_fix_closes_by_its_own_file_or_says_what_it_waits_for(before, change, said, why, repo):
    rec = cited(repo, before, change)
    assert (rec["at_previous"], rec["at_head"]) == said and rec.get("waits", "") == why, rec
    assert (rec.get("mended_by") == "shop.py") is (said == SHOWS and not why) and "unsettled" not in rec, rec


def test_a_test_that_is_skipped_with_only_that_file_shows_no_fix(repo):
    """The code says which of the two tests are worth running, and one of them is not run any more."""
    tests = ("import shop\n\n\ndef test_none():\n    assert shop.total([]) is not None\n\n\ndef test_total():\n"
             "    if shop.OLD:\n        raise InterruptedError\n    assert shop.total([2, 3]) == 5\n")
    rec = cited(repo, {"shop.py": f"OLD = False\n{BUG}", "tests/test_total.py": tests},
                {"shop.py": f"OLD = True\n{BUG}"}, test="tests/test_total.py")
    assert (rec["at_previous"], rec["at_head"]) == SHOWS and "mended_by" not in rec
    assert rec["waits"] == "with only shop.py as at HEAD, only 1 of its 2 tests passed"


def test_todays_test_has_no_word_on_the_commit_before(repo):
    """As that commit had it, it was green over the defect. That it asks more now is no word of it from then."""
    rec = cited(repo, {"tests/test_total.py": TEST.replace("== 5", "> 0")}, {"tests/test_total.py": TEST})
    assert rec["at_previous"] == "fail" and rec["test_copied_from_head"] is True
    assert not {"showed_at", "quiet_at"} & set(rec), rec


def test_a_folder_of_tests_names_no_test(repo):
    """Any file under it may be the one, and nobody can say that it is not the code itself."""
    rec = cited(repo, {"tests/test_total.py": TEST}, {"shop.py": FIX}, test="tests",
                one=f"{PY} -m pytest -q -p no:cacheprovider {{id}}")
    assert (rec["at_previous"], rec["at_head"]) == SHOWS and "mended_by" not in rec, rec
    assert rec["waits"] == "its test may stand in the code it cites (shop.py), and be what changed"


def test_work_that_was_edited_since_is_not_asked_about(repo):
    """What was measured is nowhere any more, and the commit alone is not it."""
    commit(repo, {"shop.py": BUG, "one_test.py": ONE_TEST, "tests/__init__.py": "", "tests/test_total.py": TEST})
    was = sha(repo)
    commit(repo, {"n.md": "x"})
    (repo / "shop.py").write_text(FIX, encoding="utf-8")
    work = tree_state.read(repo, sha(repo))
    (repo / "shop.py").write_text(f"{FIX}# edited since\n", encoding="utf-8")
    f = {"id": "W-F-1", "status": "open", "evidence": ["shop.py:2"], "verification_test": CITED}
    rec = verify_findings(repo, {"findings": [f]}, ONE, was, work=work)[0]["W-F-1"]
    assert (rec["at_previous"], rec["at_head"]) == SHOWS and "uncommitted" not in rec
    assert rec["unsettled"] == "it could not be asked on a fresh checkout of HEAD, as it was at the previous commit"


@pytest.mark.parametrize("test, one, said, why", [
    ("shop.py::test_total", ONE, GREEN, ""),                                # today's test, and today's code with it
    ("adds_two", f"{PY} one_test.py shop.py::test_total", SHOWS,
     "its test may stand in the code it cites (shop.py), and be what changed")], ids=["it says so", "nobody can say"])
def test_a_test_in_the_cited_file_is_no_witness_of_that_files_change(test, one, said, why, repo):
    """The defect is where it was, and the test beside it asks for the wrong sum now."""
    tested = BUG + "\n\ndef test_total():\n    assert total([2, 3]) == {}\n"
    commit(repo, {"shop.py": tested.format(5), "one_test.py": ONE_TEST})
    was = sha(repo)
    commit(repo, {"shop.py": tested.format(4)})
    f = {"id": "W-F-1", "status": "open", "evidence": ["shop.py:2"], "verification_test": test}
    rec = verify_findings(repo, {"findings": [f]}, one, was)[0]["W-F-1"]
    assert (rec["at_previous"], rec["at_head"]) == said and rec.get("waits", "") == why and "mended_by" not in rec


def test_a_project_in_a_folder_of_its_repository_is_mended_there(repo):
    before = {"shop.py": BUG, "one_test.py": ONE_TEST, "tests/__init__.py": "", "tests/test_total.py": TEST}
    commit(repo, {f"services/billing/{name}": text for name, text in before.items()})
    was = sha(repo)
    commit(repo, {"services/billing/shop.py": FIX})
    f = {"id": "W-F-1", "status": "open", "evidence": ["shop.py:2"], "verification_test": CITED}
    rec = verify_findings(repo / "services" / "billing", {"findings": [f]}, ONE, was)[0]["W-F-1"]
    assert rec["mended_by"] == "shop.py", rec


@pytest.fixture()
def shop(repo):
    """The defect, and a test that shows it."""
    commit(repo, {"shop.py": BUG, "one_test.py": ONE_TEST, "tests/__init__.py": "", "tests/test_total.py": HELPED,
                  "tests/helper.py": "WANT = 5\n"})
    return repo


def night(repo, qa_root, change, **judged):
    """One more commit, and a whole run over it → the finding as the record has it."""
    commit(repo, change)
    _, state = run(repo, qa_root, "--test-one-cmd", ONE, **judged)
    return state["findings"][0]


def test_a_finding_closed_by_its_test_says_by_which_file(shop, qa_root):
    night(shop, qa_root, {}, findings=[finding(None, verification_test=CITED)])
    f = night(shop, qa_root, {"shop.py": FIX})
    assert (f["status"], f["resolved_by"], f["fix_verified"]) == ("resolved", "measurement (verification_test)", True)
    assert "passes there with only shop.py as at HEAD — resolved by measurement" in f["carried_forward"]
    assert f["outcome"] == "confirmed" and f["outcome_basis"] == "measured"


def test_a_witness_that_was_led_astray_once_is_heard_again(shop, qa_root):
    """Its helper was bent for a night. Mended, the finding closes all the same: the test had shown it before."""
    night(shop, qa_root, {}, findings=[finding(None, verification_test=CITED)])
    opened = sha(shop)
    assert night(shop, qa_root, {"n.md": "x"})["verification"]["showed_at"] == opened
    f = night(shop, qa_root, {"tests/helper.py": "WANT = 4\n"})
    assert f["status"] == "open" and f"that settles nothing: {SAME}" in f["fix_suspected"]
    assert night(shop, qa_root, {"tests/helper.py": "WANT = 5\n"})["verification"]["at_head"] == "fail"
    f = night(shop, qa_root, {"shop.py": FIX})
    assert f["status"] == "resolved" and f["verification"]["showed_at"] == opened


@pytest.mark.parametrize("witness", ["verification_test", "repro"])
def test_one_that_never_saw_the_defect_is_no_witness(witness, shop, qa_root):
    """It is green over the defect. The same file breaks another way, that is mended, and the defect lives on."""
    blind = "from shop import total\n\n\ndef test_total():\n    assert total([2]) in (1, 2)\n"
    asks = {"command": f"{PY} -c \"import shop; print(shop.total([2]) in (1, 2))\"",
            "expect": {"stdout_contains": "False"}}
    f = night(shop, qa_root, {"tests/test_total.py": blind}, findings=[finding(
        asks if witness == "repro" else None, confidence="probable", **{witness: CITED} if witness != "repro" else {})])
    opened = sha(shop)
    f = night(shop, qa_root, {"shop.py": BUG.replace("- 1", "- 9")})
    f = night(shop, qa_root, {"shop.py": BUG})
    rec = f["replay" if witness == "repro" else "verification"]
    assert rec["quiet_at"] == opened and "mended_by" not in rec
    assert f["status"] == "open" and f"at {opened[:7]}, where this finding stood open, and no earlier run saw it" in \
        f["fix_suspected"]


def test_an_older_measurement_closes_nothing(shop, qa_root):
    """Facts written before the experiment say nothing of it, and neither do they close by it."""
    night(shop, qa_root, {}, findings=[finding(BY_VALUE, verification_test=CITED)])
    commit(shop, {"shop.py": FIX})
    assert facts_main(["--repo", str(shop), "--qa-root", str(qa_root), "--test-one-cmd", ONE]) == 0
    facts = json.loads((qa_root / "facts.json").read_text(encoding="utf-8"))
    for kind in ("verification", "replay"):
        assert facts[kind]["W-F-1"].pop("mended_by") == "shop.py"
    (qa_root / "facts.json").write_text(json.dumps(facts), encoding="utf-8")
    (qa_root / "judgment.json").write_text(json.dumps(judgment(findings=[])), encoding="utf-8")
    assert finalize_main(["--qa-root", str(qa_root), "--judgment", str(qa_root / "judgment.json")]) == 0
    (f,) = json.loads((qa_root / "state.json").read_text(encoding="utf-8"))["findings"]
    assert f["status"] == "open" and "nothing says which change mends it" in f["fix_suspected"]


# ── a repro ──────────────────────────────────────────────────────────────────

RED, RED_UNITTEST = {"exit": 1}, {"exit": 1, "stderr_contains": "FAILED (failures=1)"}
UT = ("import unittest\nfrom shop import total\n\n\nclass T(unittest.TestCase):\n"
      "    def test_total(self):\n        self.assertEqual(total([2, 3]), 5)\n")
SKIPPED = UT.replace("    def test", "    @unittest.skip('later')\n    def test")
WRONG = UT.replace(", 5)", ", 4)")
ONE_MORE = "\n    def test_more(self):\n        pass\n"
OWN_SCRIPT = ("import sys\nimport unittest\n\nr = unittest.main(None, argv=['x', 'discover'], exit=False).result\n"
              "print('done', file=sys.stderr)\nsys.exit(not r.wasSuccessful())\n")
STARTS_PYTEST = ("import subprocess, sys\nsys.exit(subprocess.call([sys.executable, '-m', 'pytest', '-q', "
                 "'-p', 'no:cacheprovider', 'tests/test_shop.py']))\n")
RATES = ("import json\nimport pathlib\n\n\ndef total(items):\n"
         "    return sum(items) - json.loads(pathlib.Path('rates.json').read_text())\n")
JS = ("const test = require('node:test'), assert = require('node:assert'), fs = require('node:fs')\n"
      "test('total', () => assert.ok(!fs.readFileSync('shop.py', 'utf8').includes('- 1')))\n")
NODE = "-c \"import subprocess, sys; sys.exit(subprocess.call(['node', '--test', 'test/shop.test.js']))\""
STANDS = "its test may stand in the code it cites (shop.py), and be what changed"
NO_LONGER = "with only shop.py as at HEAD, the previous commit still shows it, so something else changed too"


def asked(repo, qa_root, command, before, change, expect=None, evidence=("shop.py:2",), cwd="repo"):
    """The defect at one commit and `change` at the next → what the harness makes of the repro."""
    qa_root.mkdir(parents=True, exist_ok=True)
    (qa_root / "probe.py").write_text(STARTS_PYTEST, encoding="utf-8")
    commit(repo, {"shop.py": BUG, "conftest.py": "", "tests/__init__.py": "", "tests/test_shop.py": UT, **before})
    was = sha(repo)
    commit(repo, change)
    f = {"id": "W-F-1", "status": "open", "severity": "Critical", "evidence": list(evidence),
         "repro": {"command": f"{PY} {command}", "cwd": cwd, "expect": expect or (
             RED_UNITTEST if "unittest" in command or command == "runtests.py" else RED)}}
    rec = measure_findings(repo, [f], was, qa_root, "now")[0]["W-F-1"]
    assert (rec["at_previous"], rec["at_head"]) == ("reproduced", "not reproduced"), rec
    return rec


BY_PYTEST = "-m pytest -q -p no:cacheprovider tests/test_shop.py"
RUNS_TESTS = [
    pytest.param("runtests.py", {"runtests.py": OWN_SCRIPT}, {"tests/test_shop.py": SKIPPED}, SAME,
                 id="its own script, and the test is skipped"),
    pytest.param("runtests.py", {"runtests.py": OWN_SCRIPT}, {"shop.py": FIX}, STANDS,
                 id="its own script names no test, mended"),
    pytest.param("-m unittest discover", {}, {"shop.py": FIX}, STANDS, id="unittest names no test, mended"),
    pytest.param("-m unittest tests.test_shop", {}, {"tests/test_shop.py": WRONG}, SAME, id="unittest, bent"),
    pytest.param("-m unittest tests.test_shop", {}, {"tests/test_shop.py": WRONG, "shop.py": f"# x\n{BUG}"}, NO_LONGER,
                 id="unittest, bent, and the code is touched"),
    pytest.param("-m unittest tests.test_shop.T.test_total", {}, {"shop.py": FIX, "tests/test_more.py": UT}, "",
                 id="unittest, mended"),
    pytest.param("-m unittest discover -s tests -t .", {}, {"shop.py": FIX}, STANDS, id="a folder of tests, mended"),
    pytest.param("{qa_root}/probe.py", {}, {"tests/test_shop.py": WRONG}, SAME, id="a probe starts pytest, bent"),
    pytest.param("{qa_root}/probe.py", {}, {"shop.py": FIX}, STANDS, id="a probe starts pytest, mended"),
    pytest.param(BY_PYTEST, {"tests/test_shop.py": UT + ONE_MORE},
                 {"tests/test_shop.py": SKIPPED.replace("skip('later')", "expectedFailure") + ONE_MORE}, SAME,
                 id="pytest, and the test is expected to fail now"),
    pytest.param(BY_PYTEST, {}, {"shop.py": FIX, "tests/test_shop.py": UT + ONE_MORE}, "",
                 id="pytest, mended with another test beside it"),
]


@pytest.mark.parametrize("command, before, change, why", RUNS_TESTS)
def test_a_repro_that_runs_tests_is_quiet_because_the_code_changed(command, before, change, why, repo, qa_root):
    """And where nothing says so it confirms no tester's word either (`unsettled`): the test may be bent."""
    rec = asked(repo, qa_root, command, before, change)
    assert rec.get("unsettled", "") == why and "waits" not in rec, rec
    assert (rec.get("mended_by"), rec.get("shows_fix")) == ((None, None) if why else ("shop.py", True)), rec


@pytest.mark.skipif(not shutil.which("node"), reason="needs node")
@pytest.mark.parametrize("change, why", [
    ({"test/shop.test.js": JS.replace("test('total', ", "test('total', {skip: true}, ")}, SAME),
    ({"shop.py": FIX}, "")])
def test_a_runner_started_through_python(change, why, repo, qa_root):
    rec = asked(repo, qa_root, NODE, {"test/shop.test.js": JS}, change)
    assert rec.get("waits", rec.get("unsettled", "")) == why and bool(rec.get("mended_by")) is not bool(why), rec


@pytest.mark.parametrize("command, cwd", [
    ("-m pytest -q -p no:cacheprovider test_shop.py", "tests"),
    ("-m pytest -q -p no:cacheprovider --rootdir={repo} {repo}/tests/test_shop.py", "repo")])
def test_a_repro_names_its_test_from_where_it_starts(command, cwd, tmp_path, qa_root):
    """In a folder with a space in its name no repro named a test, and every honest fix under it stayed open."""
    repo = tmp_path / "My Projects" / "shop"
    repo.mkdir(parents=True)
    for args in ("init -q -b main", "config user.email qa@test.example", "config user.name QA"):
        git(args.split(), repo)
    assert asked(repo, qa_root, command, {}, {"shop.py": FIX}, cwd=cwd)["mended_by"] == "shop.py"


def test_a_probe_of_the_code_confirms_a_tester_and_closes_by_its_own_file_alone(repo, qa_root):
    """The wrong rate stands in rates.json: a tester who says so is right, and nobody's silence is."""
    ask = BY_VALUE["command"].split(" ", 1)[1]
    rec = asked(repo, qa_root, ask, {"shop.py": RATES, "rates.json": "1"}, {"rates.json": "0"}, BY_VALUE["expect"])
    assert rec["shows_fix"] is True and rec["waits"] == SAME and "mended_by" not in rec
    rec = asked(repo, qa_root, ask, {}, {"shop.py": FIX}, BY_VALUE["expect"])
    assert rec["shows_fix"] is True and rec["mended_by"] == "shop.py" and "waits" not in rec


@pytest.mark.parametrize("judged, status", [({"resolved": ["W-F-1"]}, "resolved"), ({}, "open")],
                         ids=["a tester says so", "nobody does"])
def test_a_fix_in_the_settings_needs_a_testers_word(judged, status, repo, qa_root):
    """The two readings confirm the word, and no change of the code alone shows the fix."""
    commit(repo, {"shop.py": RATES, "rates.json": "1"})
    assert night(repo, qa_root, {"n.md": "x"}, findings=[finding(BY_CODE)])["replay"]["at_head"] == "reproduced"
    f = night(repo, qa_root, {"rates.json": "0"}, **judged)
    assert f["status"] == status and f.get("fix_verified") is (True if judged else None), f
    assert judged or SAME in f["fix_suspected"]


def test_a_test_skipped_by_that_file_alone_is_fewer_tests(repo, qa_root):
    skips = UT.replace("import unittest\n", "import unittest\nimport shop\n").replace(
        "    def test", "    @unittest.skipIf(shop.OLD, 'later')\n    def test") + ONE_MORE
    rec = asked(repo, qa_root, BY_PYTEST, {"shop.py": f"OLD = 0\n{BUG}", "tests/test_shop.py": skips},
                {"shop.py": f"OLD = 1\n{BUG}"})
    assert rec["unsettled"] == "with only shop.py as at HEAD, only 1 of its 2 tests passed" and "shows_fix" not in rec


class Answers:
    """Stands in for `replay_one`: three times quiet at HEAD, three times shown at the commit before it, and
    what is listed where that commit has shop.py as HEAD has it."""

    def __init__(self, repo, was, mended, then=lambda: None):
        self.now, self.was, self.mended, self.then = sha(repo), was, list(mended), then

    def __call__(self, finding, repo, scratch, qa_root, timeout, unattended=False):
        said = "N" if sha(scratch) == self.now else "R"
        if said == "R" and (scratch / "shop.py").read_text() != BUG:
            said = self.mended.pop(0)
        self.then()
        return {"id": "W-F-1", "repro": "x", "command": "x", "checks": [], "output_tail": "",
                "exit": {"R": 1, "N": 0}.get(said),
                "result": {"R": "reproduced", "N": "not reproduced", "?": "could not run"}[said]}


ASKED = {"id": "W-F-1", "status": "open", "severity": "Major", "evidence": ["shop.py:2"], "repro": {"command": "x"}}


def scripted(repo, qa_root, mended, budget=600, last=None, **kw):
    was = commit(repo, {"shop.py": BUG})
    commit(repo, {"shop.py": FIX})
    f = {**ASKED, **({"replay": last} if last else {})}
    return measure_findings(repo, [f], was, qa_root, "now", run=Answers(repo, was, mended, **kw),
                            budget=budget)[0]["W-F-1"]


@pytest.mark.parametrize("last, mended_by", [("x", None), ("another", "shop.py")])
def test_a_new_repro_has_its_own_first_word(last, mended_by, repo, qa_root):
    """The one before it never saw the defect, and a tester wrote one that does."""
    rec = scripted(repo, qa_root, "NNN", last={"command": last, "quiet_at": "0" * 40})
    assert rec.get("mended_by") == mended_by and ("quiet_at" in rec) is (mended_by is None), rec
    assert mended_by or "it did not show the defect at 0000000, where this finding stood open" in rec["waits"]


@pytest.mark.parametrize("mended, why", [
    ("NNN", ""), ("R", "still shows it"), ("NNR", "still shows it"), ("?", "cannot run it"), ("N?R", "cannot run it")])
def test_a_repro_is_asked_three_times_with_its_own_file_mended(mended, why, repo, qa_root):
    rec = scripted(repo, qa_root, mended.ljust(3, "N"))
    assert rec["shows_fix"] is True and "unsettled" not in rec, "it was shown and is gone: a tester's word is confirmed"
    assert rec.get("waits", "") == (why and f"with only shop.py as at HEAD, the previous commit {why}, so something "
                                            "else changed too")
    assert rec.get("mended_by") == (None if why else "shop.py")


def test_a_repro_that_could_not_be_asked_again_closes_nothing(repo, qa_root, monkeypatch):
    """The time ran out, or the commit is not here any more."""
    clock = {"now": 0}
    monkeypatch.setattr(time, "monotonic", lambda: clock["now"])
    rec = scripted(repo, qa_root, "NNN", budget=60, then=lambda: clock.update(now=clock["now"] + 9))
    assert rec["waits"] == "the replay's time ran out before the change was confirmed" and "mended_by" not in rec
    before = sha(repo, "HEAD~1")
    lost = repo / ".git" / "objects" / before[:2] / before[2:]
    asked = []

    def lose_it():
        asked.append(1)
        if len(asked) == 6 and lost.exists():
            lost.chmod(0o644)
            lost.unlink()

    rec = measure_findings(repo, [ASKED], before, qa_root, "now", run=Answers(repo, before, "NNN", lose_it))[0]["W-F-1"]
    assert len(asked) == 6 and "mended_by" not in rec and rec["shows_fix"] is True
    assert rec["waits"] == "the code it cites (shop.py) is no plain file of this project at the previous commit"


CARD = "QUJD" * 90
SHOWS_IT = "import shop\nimport sys\nCARD = '{}'\nsys.exit(shop.total([2, 3]) != 5)\n"


@pytest.mark.parametrize("command, probe", [
    (f"{{qa_root}}/long.py {CARD}", SHOWS_IT), (f"{{qa_root}}/long.py {{repo}}/{CARD}", SHOWS_IT),
    ("{qa_root}/long.py", SHOWS_IT.format(CARD)),
    (f"-c \"import shop; card = '{CARD}'; assert shop.total([2, 3]) == 5\"", ""),
    (f"{BY_PYTEST} -k total --deselect {CARD}", "")],
    ids=["an argument", "a path nobody has", "a token in the probe", "a one-liner", "a test run"])
def test_a_long_word_in_a_repro_stops_no_run(command, probe, repo, qa_root):
    """verdict-facts died over such a repro, and every run after it did too (review of 0.97.0, 2026-12-23)."""
    qa_root.mkdir(parents=True, exist_ok=True)
    (qa_root / "long.py").write_text(probe, encoding="utf-8")
    rec = asked(repo, qa_root, command, {}, {"shop.py": FIX}, BY_VALUE["expect"] if "assert" in command else RED)
    assert rec["mended_by"] == "shop.py"


def test_a_reason_names_no_file_that_nobody_committed(repo, qa_root):
    """The record may be public, and an uncommitted file can be called anything."""
    reads = UT.replace("import unittest\n", "import pathlib\nimport unittest\n").replace(
        ", 5)", ", 4 if pathlib.Path('tests/acme_secret.py').exists() else 5)")
    commit(repo, {"shop.py": BUG, "tests/__init__.py": "", "tests/test_shop.py": reads, "one_test.py": ONE_TEST})
    was = sha(repo)
    commit(repo, {"n.md": "x"})
    (repo / "tests" / "acme_secret.py").write_text("x = 1\n", encoding="utf-8")
    f = {"id": "W-F-1", "status": "open", "severity": "Critical", "evidence": ["shop.py:2"],
         "repro": {"command": f"{PY} -m unittest tests.test_shop", "expect": RED_UNITTEST},
         "verification_test": "tests.test_shop.T.test_total"}
    work = tree_state.read(repo, sha(repo))
    rec = measure_findings(repo, [f], was, qa_root, "now", tree=work)[0]["W-F-1"]
    assert rec["unsettled"] == SAME and rec["uncommitted"] is True and "acme" not in json.dumps(rec)
    rec = verify_findings(repo, {"findings": [f]}, f"{PY} -m pytest -q -p no:cacheprovider tests/test_shop.py", was,
                          work=work)[0]["W-F-1"]
    assert (rec["at_previous"], rec["at_head"]) == SHOWS and rec["uncommitted"] is True
    assert "acme" not in json.dumps(rec)


@pytest.mark.skipif(os.name == "nt", reason="chmod keeps nobody from reading a file on Windows")
@pytest.mark.parametrize("loose", ["a run of the tests rewrites it", "nobody can read it"])
def test_a_file_beside_the_code_holds_no_honest_fix_open(loose, shop, qa_root):
    night(shop, qa_root, {}, findings=[finding(None, verification_test=CITED)])
    commit(shop, {"shop.py": FIX, "tests/helper.py": "WANT = 5\nopen('acme.log', 'a').write('x')\n"
                  if "rewrites" in loose else "WANT = 5\n"})
    (shop / "acme.log").write_text("x", encoding="utf-8")
    try:
        (shop / "acme.log").chmod(0o644 if "rewrites" in loose else 0)
        _, state = run(shop, qa_root, "--test-one-cmd", ONE)
    finally:
        (shop / "acme.log").chmod(0o644)
    assert state["findings"][0]["resolved_by"] == "measurement (verification_test)", state["findings"][0]
    assert "acme" not in json.dumps(state)
