"""The test a finding cites is asked of the previous commit twice: as that commit was, and with today's
tests and data over its code. Only a test that is red both ways and green at HEAD watched a fix.

Asked one way it can be led either way. As that commit was, a golden file rewritten to the defect's own
value closed a live Critical as a verified fix. With today's files alone, so did a feature that changed
code and data together, over a test that had never been red. Both were found on 2026-12-23.
"""

import json
import os
import types

import pytest

from test_replay_earned import BUG, FIX, PY, commit, sha
from test_same_tests import PT, RATES
from verdict_mcp import tree_state
from verdict_mcp.facts_verify import _apply_verification, _classify, verify_findings
from verdict_mcp.finalize_carry import hold_unmentioned

ONE = f"{PY} -m pytest -q -p no:cacheprovider {{id}}"
CITED = "tests/test_total.py::test_total"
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
PASSES_TOO, GREEN = "as at HEAD the previous commit passes it too, so it may be the test that changed", ("pass", "pass")
SHOWS = ("fail", "pass")


def cited(repo, before, change, evidence=("shop.py:2",), **kw):
    """The defect at one commit and `change` at the next → what the cited test says at each."""
    commit(repo, {"shop.py": BUG, "conftest.py": "", "tests/__init__.py": "", **before})
    was = sha(repo)
    commit(repo, change)
    f = {"id": "W-F-1", "status": "open", "evidence": list(evidence), "verification_test": CITED}
    return verify_findings(repo, {"findings": [f]}, ONE, was, **kw)[0]["W-F-1"]


@pytest.mark.parametrize("before, change, said, why", [
    pytest.param({"tests/test_total.py": READS, "tests/cases.json": AS_WRITTEN}, {"tests/cases.json": BENT},
                 SHOWS, f"with tests/cases.json {PASSES_TOO}", id="its golden file says what the defect says"),
    pytest.param({}, {"tests/test_total.py": READS, "tests/cases.json": BENT}, GREEN, "",
                 id="a new test, with the defect's own value in a new data file"),
    pytest.param({"tests/test_total.py": HELPED, "tests/helper.py": "WANT = 5\n"}, {"tests/helper.py": "WANT = 4\n"},
                 SHOWS, f"with tests/helper.py {PASSES_TOO}", id="its helper is bent"),
    pytest.param({"tests/test_total.py": PT.replace("== 5", "== int(open('want.txt').read())")}, {"want.txt": "4"},
                 SHOWS, f"with want.txt {PASSES_TOO}", id="a file it reads came into git that day"),
    pytest.param({"tests/test_total.py": PT + "    assert not __import__('os').path.exists('old.txt')\n",
                  "old.txt": "x", "shop.py": FIX}, {"old.txt": None}, SHOWS, f"with old.txt {PASSES_TOO}",
                 id="a file it trips over is gone"),
    pytest.param({"tests/test_total.py": BLIND, "tests/order.json": '{"items": [2, 3]}', "shop.py": OLD_KEY},
                 {"tests/order.json": '{"lines": [2, 3]}', "shop.py": NEW_KEY}, GREEN, "",
                 id="a feature changes code and data together, and mends nothing"),
    pytest.param({"tests/test_total.py": AT.replace("== 5", "== 4")},
                 {"tests/test_total.py": OF.replace("== 5", "== 4"), "shop.py": BUG.replace("total(", "total_of(")},
                 SHOWS, "it asks for what the previous commit does not have (AttributeError: module '…' has no",
                 id="a function is renamed in both, and nothing is mended"),
    pytest.param({}, {"tests/test_total.py": PT, "shop.py": FIX}, SHOWS, "", id="mended, with a new test"),
    pytest.param({}, {"tests/test_total.py": OF, "shop.py": FIX.replace("total(", "total_of(")}, SHOWS, "",
                 id="mended and renamed, with a new test"),
    pytest.param({"tests/test_total.py": PT}, {"shop.py": FIX}, SHOWS, "", id="mended, and the test was red before"),
    pytest.param({"tests/test_total.py": PT.replace("== 5", "> 0")}, {"tests/test_total.py": PT, "shop.py": FIX},
                 SHOWS, "", id="mended, and the test asks more now"),
    pytest.param({}, {"tests/test_total.py": HELPED, "tests/helper.py": "WANT = 5\n", "shop.py": FIX}, SHOWS, "",
                 id="mended, with a new test and the helper it needs"),
    pytest.param({"tests/test_total.py": HELPED, "tests/helper.py": "WANT = 5\n"},
                 {"tests/helper.py": "WANT = 5  # five\n", "shop.py": FIX}, SHOWS, "",
                 id="mended, and its helper touched"),
    # The test was green before, so nothing here saw the defect go: a tester's word closes it.
    pytest.param({"tests/test_total.py": READS, "tests/cases.json": "[[[], -1]]"},
                 {"tests/cases.json": AS_WRITTEN, "shop.py": FIX}, GREEN, "",
                 id="mended, and shown only by today's data"),
])
def test_a_cited_test_has_to_be_red_both_ways(before, change, said, why, repo):
    rec = cited(repo, before, change)
    assert (rec["at_previous"], rec["at_head"]) == said, rec
    assert why in rec.get("unsettled", "") and bool(why) is ("unsettled" in rec), rec


def test_what_came_with_a_new_test_is_on_the_record(repo):
    rec = cited(repo, {}, {"tests/test_total.py": HELPED, "tests/helper.py": "WANT = 5\n", "shop.py": FIX})
    assert rec["support_copied_from_head"] == ["tests/helper.py"] and rec["test_copied_from_head"] is True
    assert "1 failed" in rec["summary"].split(" → ")[0], "what it said with its helper, not without"


def test_the_reason_stands_on_a_finding_nobody_named(repo):
    before = {"tests/test_total.py": HELPED, "tests/helper.py": "WANT = 5\n"}
    rec = cited(repo, before, {"tests/helper.py": "WANT = 4\n"})
    prior = {"id": "W-F-1", "status": "open", "severity": "Critical", "title": "charges twice",
             "verification_test": CITED}
    held = hold_unmentioned(prior)
    _apply_verification(held, prior, {"W-F-1": rec}, "2026-12-23T00:00:00Z")
    assert held["status"] == "open" and "fix_verified" not in held
    assert f"that settles nothing: with tests/helper.py {PASSES_TOO}" in held["fix_suspected"]
    said = {**prior, "status": "resolved", "delta": "RESOLVED"}   # a tester's word stands, and is not called measured
    _apply_verification(said, prior, {"W-F-1": rec}, "2026-12-23T00:00:00Z")
    assert said["status"] == "resolved" and not {"fix_verified", "fix_suspected"} & set(said)


def test_a_fix_in_a_file_the_finding_cites_is_the_products(repo):
    """A wrong rate in rates.json is the defect when the finding says so, and else what the test reads."""
    before, change = {"shop.py": RATES, "rates.json": "1", "tests/test_total.py": PT}, {"rates.json": "0"}
    assert f"with rates.json {PASSES_TOO}" in cited(repo, before, change)["unsettled"]
    rec = cited(repo, before, change, evidence=["rates.json:1 `1`"])
    assert (rec["at_previous"], rec["at_head"]) == SHOWS and "unsettled" not in rec
    # A file of the tests is the tests' own, whoever cites it.
    before = {"shop.py": BUG, "tests/test_total.py": READS, "tests/cases.json": AS_WRITTEN}
    assert PASSES_TOO in cited(repo, before, {"tests/cases.json": BENT}, evidence=["tests/cases.json:1"])["unsettled"]


def test_data_nobody_committed_yet_is_todays_data_too(repo):
    rec = cited(repo, {"tests/test_total.py": READS, "tests/cases.json": AS_WRITTEN}, {"n.md": "x"})
    assert (rec["at_previous"], rec["at_head"]) == ("fail", "fail")
    (repo / "tests" / "cases.json").write_text(BENT, encoding="utf-8")
    f = {"id": "W-F-1", "status": "open", "verification_test": CITED}
    rec = verify_findings(repo, {"findings": [f]}, ONE, sha(repo, "HEAD~1"))[0]["W-F-1"]
    assert rec["unsettled"].startswith(f"with tests/cases.json, n.md {PASSES_TOO}"), "the tests' own file first"


def test_a_file_that_no_commit_has_is_counted_and_not_named(repo):
    """The record may be public, and an uncommitted file can be called anything."""
    reads = PT.replace("== 5", "== (4 if __import__('os').path.exists('tests/acme-secret.txt') else 5)")
    commit(repo, {"shop.py": BUG, "tests/test_total.py": reads})
    was = sha(repo)
    commit(repo, {f"docs/{n}.md": "x" for n in "abcd"})
    (repo / "tests" / "acme-secret.txt").write_text("x", encoding="utf-8")
    f = {"id": "W-F-1", "status": "open", "verification_test": CITED}
    rec = verify_findings(repo, {"findings": [f]}, ONE, was, work=tree_state.read(repo, sha(repo)))[0]["W-F-1"]
    assert rec["unsettled"].startswith(f"with docs/a.md, docs/b.md, docs/c.md and 2 more {PASSES_TOO}"), rec
    assert "acme" not in json.dumps(rec)


@pytest.mark.skipif(os.name == "nt", reason="chmod keeps nobody from reading a file on Windows")
def test_a_previous_commit_that_cannot_be_given_todays_data_settles_nothing(repo):
    commit(repo, {"shop.py": BUG, "tests/test_total.py": PT})
    was = sha(repo)
    commit(repo, {"shop.py": FIX, "data.txt": "x"})
    (repo / "data.txt").chmod(0)
    f = {"id": "W-F-1", "status": "open", "verification_test": CITED}
    try:
        rec = verify_findings(repo, {"findings": [f]}, ONE, was)[0]["W-F-1"]
    finally:
        (repo / "data.txt").chmod(0o644)
    assert (rec["at_previous"], rec["at_head"]) == SHOWS
    assert "the previous commit could not be asked (" in rec["unsettled"] and "data.txt" in rec["unsettled"]


GO = "ok  \texample.com/{}\t0.2s{}\n"


@pytest.mark.parametrize("output, reading", [
    (GO.format("shop", " [no tests to run]"), "error"), (GO.format("shop", ""), "pass"),
    (GO.format("a", " [no tests to run]") + GO.format("shop", ""), "pass"),
    (GO.format("shop", "  coverage: [no statements]"), "pass"), ("?   \texample.com/shop\t[no test files]\n", "error"),
    ("No tests executed!\n", "error"), ("No test matches the given testcase filter `X` in shop.dll\n", "error"),
    ("\n  0 passing (1ms)\n", "error"), ("\n  10 passing (1ms)\n", "pass"), ("", "pass")])
def test_a_run_of_no_test_is_no_pass(output, reading):
    """`go test -run TestNew` ends 0 where no test has that name: at the commit before the test was written
    it read as a pass, and the fix that came with it was never measured."""
    assert _classify(types.SimpleNamespace(returncode=0), output) == reading
