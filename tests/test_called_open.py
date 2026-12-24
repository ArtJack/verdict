"""Who has the last word on a finding whose repro went quiet: the tester who just read the code (`finalize_carry.py`).

A judged run filed a Critical again, still there and worse, and the harness closed it: its old repro knew one
wrong value, and the value had moved (review of 2026-12-24).
"""

import json

import pytest

from conftest import judgment
from test_replay_earned import BY_VALUE, FIX, commit, filed, finding, run, shop as shop
from verdict_mcp.finalize_carry import with_judgment
from verdict_mcp.harness import facts_main, finalize_main

HELD = "this run's judgment says it is still there"


def test_what_a_tester_files_again_is_not_closed_by_its_repro(shop, qa_root):
    filed(shop, qa_root, BY_VALUE)
    commit(shop, {"shop.py": FIX})
    _, state = run(shop, qa_root, findings=[finding(BY_VALUE)])
    (f,) = state["findings"]
    assert f["replay"]["mended_by"] == "shop.py", "and silence would have closed it"
    assert (f["status"], f["delta"]) == ("open", "STILL_OPEN") and HELD in f["fix_suspected"]
    assert not {"fix_verified", "resolved_by", "fixed_at"} & set(f), f


@pytest.mark.parametrize("engine, run_type, status", [
    ("verdict-local", "delta", "resolved"), (None, "sweep", "resolved"), (None, "delta", "open")])
def test_a_night_with_no_tester_names_every_finding_by_rule(engine, run_type, status, shop, qa_root):
    """Its word is none, so the measurement closes what it mended, as if nobody had named it."""
    filed(shop, qa_root, BY_VALUE)
    commit(shop, {"shop.py": FIX})
    assert facts_main(["--repo", str(shop), "--qa-root", str(qa_root)]) == 0
    path = qa_root / "facts.json"
    facts = json.loads(path.read_text(encoding="utf-8"))
    facts["run_type"] = run_type
    facts["last_run"].update({"run_type": run_type, **({"engine": engine} if engine else {})})
    path.write_text(json.dumps(facts), encoding="utf-8")
    (qa_root / "judgment.json").write_text(json.dumps(judgment(findings=[finding(BY_VALUE)])), encoding="utf-8")
    assert finalize_main(["--qa-root", str(qa_root), "--judgment", str(qa_root / "judgment.json")]) == 0
    (f,) = json.loads((qa_root / "state.json").read_text(encoding="utf-8"))["findings"]
    assert f["status"] == status, f
    assert f.get("resolved_by") == ("measurement (repro)" if status == "resolved" else None)


@pytest.mark.parametrize("record, judged", [
    ({}, True), ({"run_type": "delta", "last_run": None}, True), ({"last_run": {"engine": "claude"}}, True),
    ({"run_type": "sweep"}, False), ({"run_type": "delta", "last_run": {"engine": "verdict-local"}}, False)])
def test_which_run_has_a_judgment(record, judged):
    assert with_judgment(record) is judged
