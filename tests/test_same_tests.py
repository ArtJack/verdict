"""A fix is shown by the code that changed, not by the test: what a repro and a cited test stand on.

An independent review of 0.97.0 (2026-12-23) closed a live Critical as a verified fix seven more ways,
with nothing mended: the test was skipped, or made to expect the wrong value, and Python had started
`node --test`, a probe in the QA root had started pytest, or the project's own script had printed a line
after the summary; and the test a finding cites read a golden file, a new data file or a settings file
that had changed. It also found honest fixes that nothing closed any more, because `manage.py test
shop.tests` and `python -m unittest tests.test_shop` name their tests as modules.
"""

import json
import os
import shutil

import pytest

from test_replay_earned import BUG, BY_CODE, FIX, PY, Scripted, commit, measure, sha
from verdict_mcp import replay_measure, tree_state
from verdict_mcp.facts_verify import verify_findings
from verdict_mcp.replay_measure import _named_tests, measure_findings
from verdict_mcp.stands_on import _cites, file_of, files_named_in, not_the_code, of_the_tests

UT = ("import unittest\nfrom shop import total\n\n\nclass T(unittest.TestCase):\n"
      "    def test_total(self):\n        self.assertEqual(total([2, 3]), 5)\n")
PT = "from shop import total\n\n\ndef test_total():\n    assert total([2, 3]) == 5\n"
SKIPPED = UT.replace("    def test", "    @unittest.skip('later')\n    def test")
WRONG = UT.replace(", 5)", ", 4)")


# ── which tests a repro runs ─────────────────────────────────────────────────

@pytest.fixture()
def tree(repo, qa_root):
    commit(repo, {"shop.py": BUG, "manage.py": "", "runtests.py": "import unittest\nunittest.main('tests')\n",
                  "tests/__init__.py": "", "tests/test_shop.py": UT, "tests/unit/test_a.py": PT, "app/tests.py": UT,
                  "app/models.py": "", "test/shop.test.js": "", "checks/total.py": PT, "docs/a.md": ""})
    probes = qa_root / "probes"
    probes.mkdir(parents=True)
    (probes / "plain.py").write_text('"""See tests/test_shop.py."""\nimport shop  # tests/test_shop.py\n', encoding="utf-8")
    (probes / "runs.py").write_text("import subprocess\nsubprocess.call(['pytest', 'tests/test_shop.py::T'])\n", encoding="utf-8")
    (probes / "test_own.py").write_text(PT, encoding="utf-8")
    return repo


NODE = "-c \"import subprocess, sys; sys.exit(subprocess.call(['node', '--test', 'test/shop.test.js']))\""


@pytest.mark.parametrize("command, cwd, counted, named, own", [
    ("-m pytest tests/test_shop.py::T -q", "repo", True, ["tests/test_shop.py"], False),
    ("-m pytest -q tests", "repo", True, ["tests"], False),
    ("-m pytest --cov app -c docs --rootdir app", "repo", True, [], False),
    ("-m pytest checks/total.py", "repo", True, ["checks/total.py"], False),
    ("-m pytest {qa_root}/probes/test_own.py", "repo", True, [], True),
    ("-m pytest test_a.py", "tests/unit", True, ["tests/unit/test_a.py"], False),
    ("-m unittest tests.test_shop.T.test_total", "repo", True, ["tests/test_shop.py"], False),
    ("-m unittest discover -s tests", "repo", True, ["tests"], False),
    ("-m unittest discover", "repo", True, [], False),
    ("-m unittest test_own", "qa_root", True, [], True),
    ("manage.py test app.tests.T", "repo", True, ["app/tests.py"], False),
    ("manage.py test --keepdb app", "repo", True, [], False),
    ("manage.py test app", "repo", True, ["app"], False),
    ("manage.py test", "repo", True, [], False),
    ("runtests.py app.tests", "repo", True, ["app/tests.py", "tests"], False),
    ("runtests.py", "repo", False, [], False),
    ("tests/test_shop.py", "repo", True, ["tests/test_shop.py"], False),
    (NODE, "repo", False, ["test/shop.test.js"], False),
    ("{qa_root}/probes/runs.py", "repo", True, ["tests/test_shop.py"], True),
    ("{qa_root}/probes/plain.py tests", "repo", False, [], True),
    ("-c \"import shop; print(shop.total([2, 3], mode='test'))\"", "repo", False, [], False)])
def test_which_tests_a_repro_names(command, cwd, counted, named, own, tree, qa_root):
    if cwd == "qa_root":
        (qa_root / "test_own.py").write_text(PT, encoding="utf-8")
    f = {"repro": {"command": f"{PY} {command}", "cwd": cwd}}
    assert _named_tests(f, tree, qa_root, counted)[:2] == (named, own)


def test_the_words_before_a_command_are_not_its_name(tree, qa_root):
    f = {"repro": {"command": f"env A=1 B=2 {PY} -m unittest tests.test_shop"}}
    assert _named_tests(f, tree, qa_root, True) == (["tests/test_shop.py"], False, "unittest")


def test_a_folder_with_a_space_in_its_name_is_one_word(tmp_path):
    """Its repro named no test then, and an honest fix stayed open in every project under `My Projects`."""
    repo = tmp_path / "My Projects" / "shop"
    (repo / "tests").mkdir(parents=True)
    (repo / "tests/test_shop.py").write_text(PT, encoding="utf-8")
    f = {"repro": {"command": f"{PY} -m pytest -q {{repo}}/tests/test_shop.py"}}
    assert _named_tests(f, repo, tmp_path / "qa", True) == (["tests/test_shop.py"], False, "pytest")


@pytest.mark.parametrize("name, path", [
    ("tests/test_shop.py::T::test_total", "tests/test_shop.py"), ("tests.test_shop.T.test_total", "tests/test_shop.py"),
    ("tests\\test_shop.py", "tests/test_shop.py"), ("./tests/", "tests"), ("tests.unit", "tests/unit"),
    ("app.nothing", "app"), ("nothing.tests", ""), ("../Widget/shop.py", ""), (".", ""), ("", ""), ("a b", "")])
def test_the_file_a_tests_name_stands_in(name, path, tree):
    assert file_of(tree, name) == path
    assert file_of(tree, str(tree / "shop.py")) == "shop.py" and file_of(tree, str(tree.parent / "x.py")) == ""


@pytest.mark.parametrize("code, folders, found", [
    ("subprocess.call('pytest -q tests/test_shop.py', shell=True)", False, ["tests/test_shop.py"]),
    ("from tests import test_shop", False, ["tests/test_shop.py"]),
    ("import tests.test_shop as t, app.models", False, ["tests/test_shop.py"]),
    ("from tests.test_shop import T", False, ["tests/test_shop.py"]),
    ("unittest.defaultTestLoader.discover('tests')", True, ["tests"]),
    ("unittest.defaultTestLoader.discover('tests')", False, []),
    ("total(mode='app')", True, []), ("print('the tests')", True, []),
    ("'tests/test_shop.py'\nx = 1  # tests/test_shop.py", True, []),
    ("not python: tests/test_shop.py", True, [])])
def test_the_tests_a_probes_code_starts(code, folders, found, tree):
    assert files_named_in(tree, code, folders) == found


@pytest.mark.parametrize("path, of", [("shop/tests.py", True), ("shop/test.py", True), ("tests/want.json", True),
                                      ("web/cart.test.ts", True), ("shop/contests.py", False), ("shop/latest.py", False),
                                      ("shop.py", False), ("settings.ini", False)])
def test_what_is_of_the_tests(path, of):
    assert of_the_tests(path) is of


@pytest.mark.parametrize("evidence, cited", [
    ("rates.json:3 `0.2`", True), ("read ./rates.json", True), ("(rates.json)", True), ("in rates.json.", True),
    ("conf/rates.json:3", False), ("rates.json.bak", False), ("old-rates.json", False), ("rates-json", False)])
def test_a_file_is_cited_by_its_whole_path(evidence, cited):
    assert _cites(evidence, "rates.json") is cited


# ── a repro ──────────────────────────────────────────────────────────────────

RED = {"exit": 1}
RED_UNITTEST = {"exit": 1, "stderr_contains": "FAILED (failures=1)"}
OWN_SCRIPT = ("import sys\nimport unittest\n\nr = unittest.main(None, argv=['x', 'discover'], exit=False).result\n"
              "print('done', file=sys.stderr)\nsys.exit(not r.wasSuccessful())\n")
MORE = "import unittest\n\n\nclass T(unittest.TestCase):\n    def test_more(self):\n        pass\n"
RATES = "import json\nimport pathlib\n\n\ndef total(items):\n    return sum(items) - json.loads(pathlib.Path('rates.json').read_text())\n"
JS = ("const test = require('node:test'), assert = require('node:assert'), fs = require('node:fs')\n"
      "test('total', () => assert.ok(!fs.readFileSync('shop.py', 'utf8').includes('- 1')))\n")


def asked(repo, qa_root, command, before, change, expect=None, evidence=("shop.py:2",), **kw):
    """The defect at one commit and `change` at the next → what the harness makes of the repro."""
    commit(repo, {"shop.py": BUG, "conftest.py": "", "tests/__init__.py": "", "tests/test_shop.py": UT, **before})
    was = sha(repo)
    commit(repo, change)
    f = {"id": "W-F-1", "status": "open", "severity": "Critical", "evidence": list(evidence),
         "repro": {"command": f"{PY} {command}", "expect": expect or RED}}
    rec = measure_findings(repo, [f], was, qa_root, "now", **kw)[0]["W-F-1"]
    assert (rec["at_previous"], rec["at_head"]) == ("reproduced", "not reproduced"), rec
    assert bool(rec.get("shows_fix")) is not bool(rec.get("unsettled"))
    return rec.get("unsettled", "")


NAMED = "the test it runs changed too (tests/test_shop.py)"


@pytest.mark.parametrize("command, before, change, why", [
    pytest.param("runtests.py", {"runtests.py": OWN_SCRIPT}, {"tests/test_shop.py": SKIPPED},
                 "with tests/test_shop.py as at HEAD the previous commit does not show it either",
                 id="its own script prints a line after the summary"),
    pytest.param("runtests.py", {"runtests.py": OWN_SCRIPT}, {"shop.py": FIX}, "", id="that script, mended"),
    pytest.param("runtests.py", {"runtests.py": OWN_SCRIPT.replace("'discover'", "'tests.test_shop'")},
                 {"tests/test_shop.py": SKIPPED}, NAMED, id="that script names the test"),
    pytest.param("runtests.py", {"runtests.py": OWN_SCRIPT.replace("print('done', file=sys.stderr)\n", "")},
                 {"shop.py": FIX}, "its command names no test file", id="that script ends on the summary and names nothing"),
    pytest.param("-m unittest discover", {}, {"shop.py": FIX}, "its command names no test file", id="unittest names nothing"),
    pytest.param("-m unittest tests.test_shop", {}, {"tests/test_shop.py": WRONG}, NAMED, id="unittest, bent"),
    pytest.param("-m unittest tests.test_shop.T.test_total", {}, {"shop.py": FIX, "tests/test_more.py": UT}, "",
                 id="unittest, mended"),
    pytest.param("-m unittest discover -s tests", {}, {"tests/test_shop.py": WRONG}, NAMED, id="a folder, bent"),
    pytest.param("-m unittest discover -s tests -t .", {}, {"shop.py": FIX, "tests/test_more.py": MORE}, "",
                 id="a folder, mended, with a new test"),
    # Two tests fail on the old code now, and the finding expects one.
    pytest.param("-m unittest discover -s tests -t .", {}, {"shop.py": FIX, "tests/test_more.py": UT},
                 "with tests/test_more.py as at HEAD the previous commit could not be asked",
                 id="a folder, mended, with a new test that fails on the defect")])
def test_a_repro_that_runs_tests_is_quiet_because_the_code_changed(command, before, change, why, repo, qa_root):
    said = asked(repo, qa_root, command, before, change, RED_UNITTEST)
    assert why in said and bool(why) is bool(said), said


@pytest.mark.parametrize("change, why", [({"tests/test_shop.py": WRONG}, NAMED), ({"shop.py": FIX}, "")])
def test_a_probe_that_starts_the_projects_test_is_a_test_run(change, why, repo, qa_root):
    qa_root.mkdir(parents=True, exist_ok=True)
    (qa_root / "probe.py").write_text(
        "import subprocess, sys\nsys.exit(subprocess.call([sys.executable, '-m', 'pytest', '-q', "
        "'-p', 'no:cacheprovider', 'tests/test_shop.py']))\n", encoding="utf-8")
    assert asked(repo, qa_root, "{qa_root}/probe.py", {}, change) == why


@pytest.mark.skipif(not shutil.which("node"), reason="needs node")
@pytest.mark.parametrize("change, why", [
    ({"test/shop.test.js": JS.replace("test('total', ", "test('total', {skip: true}, ")},
     "the test it runs changed too (test/shop.test.js)"), ({"shop.py": FIX}, "")])
def test_a_runner_started_through_python_is_a_test_run(change, why, repo, qa_root):
    assert asked(repo, qa_root, NODE, {"test/shop.test.js": JS}, change) == why


def test_a_setting_is_the_product_and_what_a_test_reads_is_not(repo, qa_root):
    """The wrong rate stands in rates.json. A repro that asks the product shows that it was mended. One
    that runs a test may have been given the number its test wants, unless the finding names the file."""
    before, change = {"shop.py": RATES, "rates.json": "1"}, {"rates.json": "0"}
    by_test = "-m pytest -q -p no:cacheprovider tests/test_shop.py"
    assert asked(repo, qa_root, BY_CODE["command"].split(" ", 1)[1], before, change, BY_CODE["expect"]) == ""
    assert asked(repo, qa_root, by_test, before, change).startswith(
        "with rates.json as at HEAD the previous commit does not show it either, so it may be the test")
    assert asked(repo, qa_root, by_test, before, change, evidence=["rates.json:1 `1`"]) == ""


def test_a_reason_names_no_file_that_nobody_committed(repo, qa_root):
    """The record may be public, and an uncommitted file can be called anything."""
    reads = UT.replace("import unittest\n", "import pathlib\nimport unittest\n").replace(
        ", 5)", ", 4 if pathlib.Path('tests/acme-secret.txt').exists() else 5)")
    commit(repo, {"shop.py": BUG, "tests/__init__.py": "", "tests/test_shop.py": reads, "runtests.py": OWN_SCRIPT})
    (repo / "tests" / "acme-secret.txt").write_text("x", encoding="utf-8")
    (repo / "loose.py").write_text("x = 1\n", encoding="utf-8")
    f = {"id": "W-F-1", "status": "open", "severity": "Critical",
         "repro": {"command": f"{PY} runtests.py", "expect": RED_UNITTEST}}
    work = tree_state.read(repo, sha(repo))
    rec = measure_findings(repo, [f], sha(repo), qa_root, "now", tree=work)[0]["W-F-1"]
    assert rec["unsettled"].startswith("with its tests as at HEAD the previous commit does not show it either")
    assert "acme" not in json.dumps(rec)


@pytest.mark.parametrize("once_more, why", [
    ("R", ""), ("N", "with tests/test_other.py as at HEAD the previous commit does not show it either"),
    ("?", "could not be asked, so nothing says that it is the code that changed")])
def test_the_previous_commit_has_to_show_it_with_todays_tests(once_more, why, repo, qa_root):
    before = commit(repo, {"BEFORE": "x"})
    two = repo, before, commit(repo, {"BEFORE": None, "tests/test_other.py": PT})
    script = Scripted(before="RRR" + once_more, after="NNN")
    rec, _ = measure(two, qa_root, script)
    assert script.asked[-1] == "before" and not script.answers["before"], "asked once more, of that commit"
    assert why in rec.get("unsettled", "") and bool(rec.get("shows_fix")) is not bool(why)


def test_a_previous_commit_that_nobody_could_ask_settles_nothing(repo, qa_root, monkeypatch):
    before = commit(repo, {"BEFORE": "x"})
    two = repo, before, commit(repo, {"BEFORE": None, "tests/test_other.py": PT})
    ticks = iter([0] * 7 + [999] * 9)                     # the budget is spent after three runs a side
    monkeypatch.setattr(replay_measure.time, "monotonic", lambda: next(ticks))
    rec, _ = measure(two, qa_root, Scripted(before="RRR", after="NNN"), budget=60)
    assert "the previous commit could not be asked" in rec["unsettled"] and "shows_fix" not in rec


def test_a_change_that_nobody_could_read_settles_nothing(repo, qa_root, monkeypatch):
    monkeypatch.setattr(tree_state, "MAX_CHANGED", 0)     # more changed than a run carries
    before = commit(repo, {"BEFORE": "x"})
    two = repo, before, commit(repo, {"BEFORE": None})
    rec, _ = measure(two, qa_root, Scripted(before="RRR", after="NNN"))
    assert "git could not say what changed beside the code" in rec["unsettled"] and "shows_fix" not in rec


# ── a cited test ─────────────────────────────────────────────────────────────

ONE = f"{PY} -m pytest -q -p no:cacheprovider {{id}}"
CITED = "tests/test_total.py::test_total"
READS = ("import json\nimport pathlib\nfrom shop import total\n\nCASES = json.loads((pathlib.Path(__file__).parent / "
         "'cases.json').read_text())\n\n\ndef test_total():\n    for items, want in CASES:\n        assert total(items) == want\n")
HELPED = "from shop import total\nfrom tests import helper\n\n\ndef test_total():\n    assert total([2, 3]) == helper.WANT\n"
AS_WRITTEN, BENT = "[[[2, 3], 5]]", "[[[2, 3], 4]]"


def cited(repo, before, change, evidence=("shop.py:2",), **kw):
    """The defect at one commit and `change` at the next → what the cited test says at each."""
    commit(repo, {"shop.py": BUG, "conftest.py": "", "tests/__init__.py": "", **before})
    was = sha(repo)
    commit(repo, change)
    f = {"id": "W-F-1", "status": "open", "evidence": list(evidence), "verification_test": CITED}
    records, notes = verify_findings(repo, {"findings": [f]}, ONE, was, **kw)
    return records["W-F-1"], notes


@pytest.mark.parametrize("before, change, said", [
    pytest.param({"tests/test_total.py": READS, "tests/cases.json": AS_WRITTEN}, {"tests/cases.json": BENT},
                 ("pass", "pass"), id="its golden file is rewritten to what the defect says"),
    pytest.param({}, {"tests/test_total.py": READS, "tests/cases.json": BENT}, ("pass", "pass"),
                 id="a new test, with the defect's own value in a new data file"),
    pytest.param({"tests/test_total.py": HELPED, "tests/helper.py": "WANT = 5\n"}, {"tests/helper.py": "WANT = 4\n"},
                 ("pass", "pass"), id="its helper is bent"),
    pytest.param({"tests/test_total.py": PT.replace("== 5", "== int(open('want.txt').read())")}, {"want.txt": "4"},
                 ("pass", "pass"), id="a file it reads came into git that day"),
    pytest.param({"tests/test_total.py": PT.replace("def test_total():", "def test_total():\n    assert not __import__('os').path.exists('old.txt')"),
                  "old.txt": "x", "shop.py": FIX}, {"old.txt": None}, ("pass", "pass"), id="a file it trips over is gone"),
    pytest.param({}, {"tests/test_total.py": PT, "shop.py": FIX}, ("fail", "pass"), id="mended, with a new test"),
    pytest.param({"tests/test_total.py": READS, "tests/cases.json": "[[[], -1]]"},
                 {"tests/cases.json": AS_WRITTEN, "shop.py": FIX}, ("fail", "pass"),
                 id="mended, with the failing case added to its data"),
    pytest.param({"tests/test_total.py": HELPED, "tests/helper.py": "WANT = 5\n"},
                 {"tests/helper.py": "WANT = 5  # five\n", "shop.py": FIX}, ("fail", "pass"), id="mended, and its helper touched"),
])
def test_a_cited_test_is_asked_of_yesterdays_code_with_todays_data(before, change, said, repo):
    rec, notes = cited(repo, before, change)
    assert (rec["at_previous"], rec["at_head"]) == said, (rec, notes)


def test_a_fix_in_a_file_the_finding_cites_is_the_products(repo):
    """A wrong rate in rates.json is the defect when the finding says so, and else what the test reads."""
    before, change = {"shop.py": RATES, "rates.json": "1", "tests/test_total.py": PT}, {"rates.json": "0"}
    assert cited(repo, before, change)[0]["at_previous"] == "pass"
    assert cited(repo, before, change, evidence=["rates.json:1 `1`"])[0]["at_previous"] == "fail"
    # A file of the tests is the tests' own, whoever cites it.
    before = {"shop.py": BUG, "tests/test_total.py": READS, "tests/cases.json": AS_WRITTEN}
    assert cited(repo, before, {"tests/cases.json": BENT}, evidence=["tests/cases.json:1"])[0]["at_previous"] == "pass"


def test_data_nobody_committed_yet_is_todays_data_too(repo):
    rec, _ = cited(repo, {"tests/test_total.py": READS, "tests/cases.json": AS_WRITTEN}, {"n.md": "x"})
    assert (rec["at_previous"], rec["at_head"]) == ("fail", "fail")
    (repo / "tests" / "cases.json").write_text(BENT, encoding="utf-8")
    f = {"id": "W-F-1", "status": "open", "verification_test": CITED}
    records, _ = verify_findings(repo, {"findings": [f]}, ONE, sha(repo, "HEAD~1"))
    assert (records["W-F-1"]["at_previous"], records["W-F-1"]["at_head"]) == ("pass", "pass")


@pytest.mark.skipif(os.name == "nt", reason="chmod keeps nobody from reading a file on Windows")
def test_a_previous_commit_that_cannot_be_given_todays_tests_is_not_asked(repo):
    """Its own tests say something else, and a test that fails there for want of a file proves nothing."""
    commit(repo, {"shop.py": BUG, "tests/test_total.py": PT})
    was = sha(repo)
    commit(repo, {"shop.py": FIX, "data.txt": "x"})
    (repo / "data.txt").chmod(0)
    f = {"id": "W-F-1", "status": "open", "verification_test": CITED}
    try:
        records, notes = verify_findings(repo, {"findings": [f]}, ONE, was)
    finally:
        (repo / "data.txt").chmod(0o644)
    assert (records["W-F-1"]["at_previous"], records["W-F-1"]["at_head"]) == ("unavailable", "pass")
    assert any("could not be asked with today's tests and data" in n and "HEAD only" in n for n in notes), notes


def test_what_is_no_code_is_told_from_git(repo, monkeypatch):
    commit(repo, {"shop.py": BUG, "tests/test_a.py": PT, "rates.json": "1", "gone.txt": "x"})
    was = sha(repo)
    commit(repo, {"shop.py": FIX, "tests/test_a.py": UT, "rates.json": "0", "gone.txt": None, "docs/new.md": "x"})
    (repo / "tests" / "loose.json").write_text("1", encoding="utf-8")
    every = not_the_code(repo, was, [])
    assert set(every["changed"]) == {"tests/test_a.py", "rates.json", "gone.txt"}
    assert set(every["new"]) == {"docs/new.md", "tests/loose.json"} and every["changed"]["gone.txt"] == tree_state.GONE
    of_tests = not_the_code(repo, was, [], data=False)
    assert (set(of_tests["changed"]), set(of_tests["new"])) == ({"tests/test_a.py"}, {"tests/loose.json"})
    assert "rates.json" not in not_the_code(repo, was, [{"evidence": ["rates.json:1"]}])["changed"]
    assert not_the_code(repo, "0" * 40, []) is None, "a commit that is not here"
    monkeypatch.setattr(tree_state, "MAX_CHANGED", 3)
    assert not_the_code(repo, was, []) is None, "more changed than a run carries"
