"""A resolved finding whose own test fails again comes back REGRESSED (2026-12-02).

The seeded delta's rounding defect, resolved in the record, came back as a red test. The
local tier classified the failure and filed it under a fresh id, because `failure_on_record`
looks at open findings only and the identity rule cannot tie two titles worded apart: the
regression read as news, and the run hard-failed `regressed_not_first`. A failing test is
a measurement, not a reading, so it may re-open the finding whose test it is.
"""

from verdict_mcp.local_quarantine import resolved_by_test

from test_local_delta import CITED, ScriptedModel, delta, git, project, state_of


def record(*findings):
    return {"findings": list(findings)}


def resolved(fid="P-F-3", **over):
    return {"id": fid, "status": "resolved", "title": "round_cents used banker's rounding", **over}


def test_its_verification_test_or_a_test_its_evidence_names():
    by_vt = record(resolved(verification_test="test_pricer.py::test_round_cents_half_up"))
    f, how = resolved_by_test(by_vt, "test_pricer.py::test_round_cents_half_up")
    assert f["id"] == "P-F-3" and how.startswith("its verification test")
    by_text = record(resolved(evidence=["resolved in run 2: test_round_cents_half_up green"]))
    f, how = resolved_by_test(by_text, "test_pricer.py::test_round_cents_half_up")
    assert f["id"] == "P-F-3" and "its evidence names `test_round_cents_half_up`" in how


def test_only_resolved_findings_and_only_the_whole_name():
    named = ["test_round_cents_half_up still fails"]
    assert resolved_by_test(record(dict(resolved(evidence=named), status="open")),
                            "t.py::test_round_cents_half_up") == (None, None), "open ones are carried elsewhere"
    assert resolved_by_test(record(resolved(evidence=["test_round_cents_half_up_again green"])),
                            "t.py::test_round_cents_half_up") == (None, None), "a longer name is another test"
    assert resolved_by_test(record(resolved(evidence=["test_ab green"])), "t.py::test_ab") == (None, None), \
        "a short name is too easy to meet by chance; only verification_test links it"
    assert resolved_by_test(record(resolved(verification_test="t.py::test_ab")), "t.py::test_ab")[0]["id"] == "P-F-3"
    assert resolved_by_test(None, "t.py::test_round_cents_half_up") == (None, None)


def _back_to_red(tmp_path):
    repo, qa = project(tmp_path, findings=[{
        "id": "PROJ-F-1", "title": "rate doubles where the spec says triples",
        "severity": "Major", "priority": "P1", "status": "resolved",
        "failure_classification": "REAL_DEFECT", "confidence": "proven",
        "evidence": ["cited.py:3 — `return weight * 2`; fixed, test_rate green"]}])
    # A new size, not only new text: written in the second the setup compiled it, a same-size
    # file keeps its stale bytecode and the old code runs (ubuntu 3.10 CI, 2026-12-02).
    (repo / "cited.py").write_text(CITED.replace("weight * 2", "weight * 25"), encoding="utf-8")
    git(repo, "commit", "-qam", "the rate changes")
    return repo, qa


def test_a_resolved_finding_whose_test_fails_again_is_regressed_under_its_own_id(tmp_path):
    repo, qa = _back_to_red(tmp_path)
    classified = {"classification": "REAL_DEFECT", "severity": "Major",
                  "title": "rate returns 25 times the weight", "mechanism": "rate multiplies by 25"}
    delta(repo, qa, ScriptedModel([classified]))
    state = state_of(qa)
    back = [f for f in state["findings"] if f["id"] == "PROJ-F-1"]
    assert [(f["delta"], f["status"]) for f in back] == [("REGRESSED", "open")]
    assert back[0]["title"] == "rate doubles where the spec says triples", "the id names that finding"
    assert any(e.startswith("REGRESSED — PROJ-F-1 was resolved") and "test_rate" in e
               for e in back[0]["evidence"]), back[0]["evidence"]
    assert not [f for f in state["findings"] if f.get("delta") == "NEW"], "and no NEW twin"


def test_a_stale_expectation_never_reopens_the_fixed_code(tmp_path):
    repo, qa = _back_to_red(tmp_path)
    stale = {"classification": "STALE_EXPECTATION", "severity": "Minor",
             "title": "test_rate expects the old rate", "mechanism": "the spec changed"}
    delta(repo, qa, ScriptedModel([stale]))
    state = state_of(qa)
    assert not [f for f in state["findings"] if f["id"] == "PROJ-F-1" and f.get("delta") == "REGRESSED"]
