"""Runs over a change that is no mending of what the finding says (`changed_places.py`, `replay_measure.py`).

Three ways the review of 2026-12-24 closed a live Critical in a run whose judgment said nothing of it. Each stays
open now, with the reason on it, and a tester's word that it is gone is confirmed as before.
"""

import os
from pathlib import Path

import pytest

from conftest import git
from test_replay_earned import BUG, BY_CODE, BY_TEST, BY_VALUE, FIX, PY, TEST, commit, finding, run
from verdict_mcp.replay_measure import _no_word_on_right

BOTH = {"shop.py": BUG, "billing/invoice.py": BUG}
SITES = ["shop.py:2", "billing/invoice.py:2 — the same sum"]
ONE = ("--test-one-cmd", f"{PY} -m pytest -q -p no:cacheprovider {{id}}")
GUARD = "tests/test_total.py::test_total"
PROOFS = {"a repro": {"repro": BY_VALUE}, "a repro that runs its test": {"repro": BY_TEST},
          "a cited test": {"repro": None, "verification_test": GUARD}}


@pytest.fixture()
def shop(repo):
    commit(repo, {**BOTH, "tests/test_total.py": TEST, "conftest.py": ""})
    return repo


def filed(shop, qa_root, proof, **over):
    code, _ = run(shop, qa_root, *ONE, findings=[finding(**{**proof, **over})], verdict="fail",
                  release_blockers=["W-F-1: charged one short"])
    assert code == 0


def held(state, why):
    (f,) = state["findings"]
    assert (f["status"], state["verdict"]) == ("open", "fail") and why in f["fix_suspected"], f
    assert not {"fix_verified", "resolved_by", "fixed_at"} & set(f)


@pytest.mark.parametrize("proof", PROOFS.values(), ids=PROOFS)
def test_the_first_of_two_places_is_mended(proof, shop, qa_root):
    """The probe asks about the first, and goes quiet. The invoice is one short as before."""
    filed(shop, qa_root, proof, root_cause={"why": "both sum it", "class": {"name": "one short", "sites": SITES}})
    commit(shop, {"shop.py": FIX})
    held(run(shop, qa_root, *ONE)[1], "billing/invoice.py:2, which it lists as a place of this defect, did not change")


@pytest.mark.parametrize("proof", PROOFS.values(), ids=PROOFS)
def test_both_places_are_mended_or_a_tester_says_so(proof, shop, qa_root):
    filed(shop, qa_root, proof, root_cause={"why": "both sum it", "class": {"name": "one short", "sites": SITES}})
    commit(shop, {"shop.py": FIX, "billing/invoice.py": FIX})
    (f,) = run(shop, qa_root, *ONE)[1]["findings"]
    assert (f["status"], f["fix_verified"]) == ("resolved", True), f


@pytest.mark.parametrize("proof", PROOFS.values(), ids=PROOFS)
def test_a_testers_word_over_a_place_that_is_left_is_confirmed(proof, shop, qa_root):
    """Whoever names it has read it. The other place is a finding of its own by then, or none."""
    filed(shop, qa_root, proof, root_cause={"why": "both sum it", "class": {"name": "one short", "sites": SITES}})
    commit(shop, {"shop.py": FIX})
    (f,) = run(shop, qa_root, *ONE, resolved=["W-F-1"], verdict="pass with risks")[1]["findings"]
    assert (f["status"], f["fix_verified"], f["outcome_basis"]) == ("resolved", True, "measured"), f


@pytest.mark.parametrize("proof", PROOFS.values(), ids=PROOFS)
def test_something_else_in_its_file_made_it_quiet(proof, shop, qa_root):
    """The line it cites says what it said, and a name it uses means something else since."""
    filed(shop, qa_root, proof)
    commit(shop, {"shop.py": "sum = lambda items: 6\n\n\n" + BUG})
    held(run(shop, qa_root, *ONE)[1], "no line it cites in shop.py changed, so what made it quiet may be something else")


@pytest.mark.parametrize("proof", PROOFS.values(), ids=PROOFS)
def test_a_run_on_a_branch_that_never_had_it(proof, shop, qa_root):
    """The gate of a feature branch and the night on main write one record. After the merge main has the defect,
    and the record had said that it was mended and measured."""
    commit(shop, {"shop.py": FIX, "billing/invoice.py": FIX})
    git(["checkout", "-q", "-b", "feature"], shop)
    commit(shop, {"shop.py": BUG})
    filed(shop, qa_root, proof)
    git(["checkout", "-q", "-"], shop)
    commit(shop, {"n.md": "main goes on"})
    held(run(shop, qa_root, *ONE)[1], "HEAD's history here does not hold the previous commit (another branch,")
    git(["merge", "-q", "-m", "merge", "feature"], shop)
    _, state = run(shop, qa_root, *ONE)
    (f,) = state["findings"]
    assert f["status"] == "open" and state["verdict"] == "fail"
    assert (f.get("replay") or {}).get("at_head", "reproduced") == "reproduced"
    assert (f.get("verification") or {}).get("at_head", "fail") == "fail"


# ── a repro that knows the one wrong value ───────────────────────────────────

def test_another_wrong_total_is_no_fix(shop, qa_root):
    """It waits for `TOTAL 4`. The total is 3 now, and 5 is right."""
    filed(shop, qa_root, {"repro": BY_CODE})
    commit(shop, {"shop.py": BUG.replace("- 1", "- 2")})
    held(run(shop, qa_root, *ONE)[1], "it tells what is wrong and not what is right: at HEAD it ended 0 and said "
                                      "'TOTAL 3'")


ENDED = "it tells what is wrong and not what is right: at HEAD it ended {}"


@pytest.mark.parametrize("was, now, said", [
    ({"exit": 1}, {"exit": 0}, ""), ({"exit": 0, "tests": {"failed": 1}}, {"exit": 0}, ""),       # `… | tail -5`
    ({"exit": 0}, {"exit": 0}, ENDED.format("0")), ({"exit": 0, "tests": {"passed": 2}}, {"exit": 0}, ENDED.format("0")),
    ({"exit": 1}, {"exit": 1}, ENDED.format("1")), ({"exit": 1}, {"exit": 3}, ENDED.format("3")),
    ({"exit": 0}, {"exit": 0, "output_tail": "one\nTOTAL 3  \n\n"}, f"{ENDED.format('0')} and said 'TOTAL 3'"),
    ({"exit": 0}, {"exit": 0, "output_tail": "x" * 99}, f"{ENDED.format('0')} and said {'x' * 80!r}")])
def test_which_repro_has_a_word_on_what_is_right(was, now, said):
    assert _no_word_on_right(was, now, Path("/work/shop")) == said


@pytest.mark.skipif(os.name == "nt", reason="a link needs a right that a Windows user has not")
def test_what_it_said_names_no_folder_of_this_machine(tmp_path):
    """The record may be public, and a scratch checkout has two names where the temporary folder is a link."""
    real, link = tmp_path / "real", tmp_path / "link"
    real.mkdir()
    link.symlink_to(real, target_is_directory=True)
    for folder, scratch in ((link, link), (real, link), (Path("/work/shop"), link), (real, None)):
        now = {"exit": 0, "output_tail": f"{folder}/shop.py says 3", "scratch": scratch and str(scratch)}
        assert _no_word_on_right({"exit": 0}, now, Path("/work/shop") if scratch else real) \
            == f"{ENDED.format('0')} and said 'shop.py says 3'"
    at_home = {"exit": 0, "output_tail": f"{Path.home()}/notes says 3"}
    assert _no_word_on_right({"exit": 0}, at_home, real) == f"{ENDED.format('0')} and said '~/notes says 3'"
