"""The test basis and the attacks list (ISTQB audit, 2026-11-29; vibecoder test, same day).

`basis` is the run's requirement inventory, every row closed; `attacks` names the failure patterns it
looked for. Both are optional in a judgment, refused when malformed, never carried into the next run,
and always shown in the report: absent reads "not recorded", never as an empty clean list.
"""

from verdict_mcp.harness import collect, merge, render_report
from verdict_mcp.judgment_lists import (ATTACK_STATUSES, BASIS_STATUSES, attacks_shape, basis_shape,
                                        render_attacks, render_basis)
from verdict_mcp.validate import validate_judgment

NOT_RECORDED_BASIS = "Not recorded: this run did not list the stated rules it tested against"
NOT_RECORDED_ATTACKS = "Not recorded: this run did not say which failure patterns it looked for"


def judgment(**over):
    j = {"verdict": "pass with risks", "not_tested": ["concurrency"],
         "isolation_check": {"result": "pass", "method": "ls -a"}, "findings": []}
    j.update(over)
    return j


def row(**over):
    r = {"id": "R1", "source": "README rule 4", "requirement": "Each order is refunded at most once.",
         "status": "intact", "how": "refunded twice in a scratch copy: the second call raised"}
    r.update(over)
    return r


def attack(**over):
    a = {"attack": "Money held in a float", "status": "probed", "how": "money.py:14 truncates"}
    a.update(over)
    return a


# ── shape ─────────────────────────────────────────────────────────────────

def test_absent_lists_are_no_problem_so_older_judgments_keep_working():
    assert basis_shape({}) == [] and attacks_shape({}) == []
    assert validate_judgment(judgment()) == []


def test_a_closed_basis_and_a_named_attacks_list_pass():
    rows = [row(), row(id="R2", status="finding", finding="P-F-1", how=None),
            row(id="R3", status="not_tested", how="the export path was not read"),
            row(id="R4", status="question", how="which exchange rate applies?")]
    attacks = [attack(finding="P-F-1"), attack(attack="naive vs aware datetime", status="ruled_out",
                                               how="no datetime in the range"),
               attack(attack="a value broken by a queue", status="not_reached", how="queue not read")]
    assert validate_judgment(judgment(basis=rows, attacks=attacks)) == []


def test_a_basis_row_left_open_is_refused_and_named():
    for status in (None, "open", "todo", "Intact"):
        problems = basis_shape({"basis": [row(), row(id="R9", status=status)]})
        assert len(problems) == 1, (status, problems)
        assert "basis[1] (R9) is left open" in problems[0]
    refused = validate_judgment(judgment(basis=[row(status=None)]))
    assert any("left open" in p for p in refused)


def test_a_basis_row_must_say_what_closed_it():
    assert "names none" in basis_shape({"basis": [row(status="finding", how=None)]})[0]
    for status in ("intact", "not_tested", "question"):
        problems = basis_shape({"basis": [row(status=status, how="  ")]})
        assert problems and "without `how`" in problems[0], status
    no_rule = basis_shape({"basis": [row(requirement="")]})
    assert any("no `requirement`" in p for p in no_rule)
    no_source = basis_shape({"basis": [row(source=None)]})
    assert any("no `source`" in p for p in no_source)


def test_attacks_need_a_known_status_and_their_evidence():
    assert "has status 'checked'" in attacks_shape({"attacks": [attack(status="checked")]})[0]
    assert "without `how`" in attacks_shape({"attacks": [attack(how="")]})[0]
    assert "no `attack`" in attacks_shape({"attacks": [attack(attack=" ")]})[0]
    assert attacks_shape({"attacks": "all of them"})[0].startswith("attacks must be a list")


def test_an_attack_that_is_not_an_object_is_refused_and_the_rest_still_checked():
    bad = attacks_shape({"attacks": ["sql injection", attack(status="checked")]})
    assert bad[0] == "attacks[0] must be an object {attack, status, how, finding?}, not str"
    assert len(bad) == 2 and "has status 'checked'" in bad[1], "the next entry is still read"
    assert basis_shape({"basis": {"R1": "x"}})[0].startswith("basis must be a list")
    assert "must be an object" in basis_shape({"basis": ["README rule 1"]})[0]


def test_finalize_refuses_a_malformed_attacks_list_at_the_judgment():
    """The judgment's boundary, where its author still stands, not only the merged state."""
    refused = validate_judgment(judgment(attacks=[attack(status="checked")]))
    assert any("has status 'checked'" in p for p in refused), refused


def test_the_statuses_are_the_ones_the_prompt_teaches():
    assert BASIS_STATUSES == ("finding", "intact", "not_tested", "question")
    assert ATTACK_STATUSES == ("probed", "ruled_out", "not_reached")


# ── the record: run-scoped ────────────────────────────────────────────────

def test_both_lists_reach_the_state_and_never_carry_into_the_next_run(repo, qa_root):
    facts = collect(repo, qa_root, [])
    first = merge(facts, judgment(basis=[row()], attacks=[attack()]), None)
    assert first["basis"] == [row()] and first["attacks"] == [attack()]
    second = merge(collect(repo, qa_root, []), judgment(), first)
    assert "basis" not in second and "attacks" not in second, \
        "a judgment that listed nothing must not inherit the last run's lists"
    report = render_report(second)
    assert NOT_RECORDED_BASIS in report and NOT_RECORDED_ATTACKS in report


def test_an_open_row_in_a_merged_state_is_refused_at_rest_too(repo, qa_root):
    from verdict_mcp.validate import validate
    state = merge(collect(repo, qa_root, []), judgment(basis=[row()]), None)
    state["basis"][0]["status"] = "open"
    assert any("left open" in p for p in validate(state, qa_root))


# ── the report ────────────────────────────────────────────────────────────

def test_absent_lists_render_as_not_recorded_not_as_clean():
    basis, attacks = render_basis({}), render_attacks({})
    assert basis[0] == "## Test basis" and NOT_RECORDED_BASIS in basis[2]
    assert attacks[0] == "## Attacks tried" and NOT_RECORDED_ATTACKS in attacks[2]
    assert "None found" in render_basis({"basis": []})[2]
    assert "None:" in render_attacks({"attacks": []})[2]


def test_the_basis_renders_one_row_per_rule_with_its_counts():
    rows = [row(), row(id="R2", status="finding", finding="P-F-1", how=None),
            row(id="R3", status="not_tested", how="a | b\nc")]
    lines = render_basis({"basis": rows})
    text = "\n".join(lines)
    assert "3 stated rule(s): 1 finding, 1 verified intact, 1 not tested." in text
    assert "| R2 | Each order is refunded at most once. | README rule 4 | finding | P-F-1 |" in text
    assert "a \\| b c" in text, "a pipe or a line break inside a cell must not break the table"


def test_attacks_render_beside_not_tested_with_the_defects_they_found():
    state = {"attacks": [attack(finding="P-F-1"),
                         attack(attack="naive vs aware datetime", status="ruled_out", how="none read"),
                         attack(attack="a value broken by a queue", status="not_reached", how="unread")]}
    text = "\n".join(render_attacks(state))
    assert "3 failure pattern(s) looked at: 1 probed, 1 ruled out, 1 not reached; 1 probe(s) found a defect." in text
    assert "| Money held in a float | probed | P-F-1: money.py:14 truncates |" in text
    report = render_report({**state, "not_tested": ["the export path"], "verdict": "fail",
                            "findings": [], "release_blockers": []})
    assert report.index("## Not tested") < report.index("## Attacks tried")
