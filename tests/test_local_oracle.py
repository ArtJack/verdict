"""The local tier's `proven`: a moved value judged against the rule the file states.

VERDICT-F-89 (run 24 of Verdict's own record) was filed Major and `proven` because a flipped
line changed a value: it showed the line matters, not that HEAD is wrong. These tests pin the
three halves that replaced that: the rule is found in the file's own words (`stated_blocks`,
`quoted`) or, when the file states none that settles the call, in the project's README
(`project_docs`, `spec_rule`, `doc_blocks`); a separate question that sees only the rule, the
signature and the call says what the call must return (`judged`, `signature`); and HEAD must
break that value while the flipped line keeps it (`same`, `verdict_of`).
"""
import os
import sys
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "src"))
from verdict_mcp import local_oracle as oracle  # noqa: E402
from test_small import FakeModel  # noqa: E402

SOURCE = '''"""Listing pricer."""

FEE = 0.12  # the marketplace fee, 12 % since PRC-142


def is_listable(price, floor):
    """A price at or above the floor
    is listable (spec rule 1)."""
    # A negative price is
    # refused, never listed.
    if price < 0:
        raise ValueError("price must be "
                         ">= 0")
    return price > floor
'''


def test_the_file_states_its_rules_in_comments_docstrings_and_strings_not_in_code():
    blocks = oracle.stated_blocks(SOURCE)
    assert "a price at or above the floor is listable (spec rule 1)." in blocks, \
        "a docstring is one block, its line break and indentation collapsed"
    assert "a negative price is refused, never listed." in blocks, \
        "comments on adjacent lines are one block"
    assert "price must be >= 0" in blocks, "implicitly joined pieces are one string"
    assert not any("return price > floor" in b or "def is_listable" in b for b in blocks), \
        "code is what is under test, never a rule"
    assert oracle.stated_blocks("def f(:\n    '''never closed\n") is None, \
        "an unreadable file is None, not a file that states nothing"


@pytest.mark.parametrize("rule", [
    "A price at or above the floor is listable",
    '"A price at or above   the floor is listable (spec rule 1)."',
    "# a negative price is refused, never listed.",
    "the marketplace fee, 12 % since PRC-142",
])
def test_a_rule_is_found_word_for_word_whatever_its_spacing_case_and_quote_marks(rule):
    assert oracle.quoted(rule, oracle.stated_blocks(SOURCE)), rule


@pytest.mark.parametrize("rule", [
    "A price above the floor is listable",          # a paraphrase
    "return price > floor",                         # code
    "spec rule",                                    # too short to be a rule
    "",
    None,
    ["A price at or above the floor is listable"],
])
def test_anything_but_the_files_own_words_is_not_a_rule(rule):
    assert not oracle.quoted(rule, oracle.stated_blocks(SOURCE)), rule


def test_the_judge_sees_the_signature_not_the_body():
    assert oracle.signature("    def f(self, x: int = 2, *a, k=None) -> str:\n        return 1") \
        == "def f(self, x: int=2, *a, k=None) -> str:"
    assert oracle.signature("async def g(y):\n    return y") == "async def g(y):"
    assert oracle.signature("def broken(:\n    return 1") == "def broken(:"


def test_values_compare_as_a_probe_prints_them():
    assert oracle.same(18, 18.0) and oracle.same([1, {"a": 2.0}], [1.0, {"a": 2}])
    assert not oracle.same(True, 1) and not oracle.same(0, False), "a bool is not a number"
    assert not oracle.same("3", 3) and not oracle.same(None, "None")
    assert not oracle.same([1, 2], [1, 2, 3]) and not oracle.same({"a": 1}, {"b": 1})


def _verdict(before, after, judge, rule="A price at or above the floor is listable",
             text=SOURCE):
    model = FakeModel([judge])
    shown = oracle.verdict_of(model, rule, SOURCE, text, "m.is_listable(5, 5)", before, after)
    return shown["status"], shown["reason"], shown["expected"], model.asked


def test_proven_needs_head_to_break_the_judged_value_and_the_flip_to_keep_it():
    status, reason, expected, asked = _verdict(False, True, {"settled": True, "value": True})
    assert (status, expected) == ("proven", True), reason
    (question,) = asked
    assert "A price at or above the floor is listable" in question
    assert "def is_listable(price, floor):" in question and "m.is_listable(5, 5)" in question
    assert "return price > floor" not in question and "price < 0" not in question, \
        "the judge reads the rule, not the code it judges"


@pytest.mark.parametrize("before,after,judge,why", [
    (True, False, {"settled": True, "value": True}, "already returns what the rule the file"),
    (False, None, {"settled": True, "value": True}, "does not give what the rule asks"),
    (False, True, {"settled": True, "value": 1}, "does not give what the rule asks"),
    (False, True, {"settled": False, "value": True}, "does not settle"),
    (False, True, {"value": True}, "does not settle"),
    (False, True, None, "does not settle"),
])
def test_anything_less_is_unconfirmed_and_says_which_half_is_missing(before, after, judge, why):
    status, reason, _, _ = _verdict(before, after, judge)
    assert status == "unconfirmed" and why in reason, reason


def test_a_rule_the_file_does_not_hold_is_refused_before_any_judge_is_asked():
    status, reason, _, asked = _verdict(False, True, {"settled": True, "value": True},
                                        rule="Prices at the floor are listable too")
    assert status == "unconfirmed" and "word for word" in reason and asked == []
    status, reason, _, asked = _verdict(False, True, {"settled": True, "value": True},
                                        text="def f(:\n")
    assert status == "unconfirmed" and "could not be read" in reason and asked == []


# ── the project's README, when the file only points at it ──────────────────────────────

README = """# Pricer (spec of record)

## Requirements

1. **Floor rule:** a price **at or above** the listing floor is listable; below the floor is
   not.
4. **Bulk discount:** orders of **10 or more** units get 10% off the unit price.
"""

BULK = '''def bulk_unit_price(price, qty):
    """Discounted unit price for bulk orders (spec rule 4)."""
    if qty > 10:
        return round(price * 0.9, 2)
    return price
'''


def test_a_readme_sentence_is_found_whatever_its_wrapping_and_emphasis():
    blocks = oracle.doc_blocks(README)
    for rule in ("orders of 10 or more units get 10% off the unit price.",
                 "orders of **10 or more** units get 10% off the unit price",
                 "a price at or above the listing floor is listable; below the floor is not"):
        assert oracle.quoted(rule, blocks), rule
    assert not oracle.quoted("orders of more than 10 units get 10% off", blocks)
    assert oracle.quoted("returns `price` unchanged", ["returns price unchanged."]), \
        "a code mark is typography on both sides"


def test_the_readmes_are_the_nearest_ones_and_never_a_link(tmp_path):
    repo = tmp_path / "repo"
    (repo / "pkg" / "sub").mkdir(parents=True)
    (repo / "README.md").write_text("root spec", encoding="utf-8")
    (repo / "pkg" / "README.rst").write_text("package spec " + "x" * 9000, encoding="utf-8")
    (repo / "pkg" / "sub" / "mod.py").write_text("x = 1\n", encoding="utf-8")
    docs = oracle.project_docs(repo, "pkg/sub/mod.py")
    assert [name for name, _ in docs] == ["pkg/README.rst", "README.md"]
    assert len(docs[0][1]) == oracle.DOC_CHARS
    assert oracle.project_docs(repo, "mod.py") == [("README.md", "root spec")]
    (repo / "pkg" / "README.rst").unlink()
    outside = tmp_path / "secret.txt"
    outside.write_text("a key", encoding="utf-8")
    (repo / "pkg" / "README.md").symlink_to(outside)
    assert oracle.project_docs(repo, "pkg/sub/mod.py") == [("README.md", "root spec")], \
        "a README that is a link is never read"
    assert oracle.project_docs(repo, "../elsewhere/mod.py") == []


def test_a_rule_the_readme_states_proves_what_the_file_only_points_at():
    """The pricer fixture's shape: the docstring cites "spec rule 4" and the rule is README.md's.
    The probe's own sentence is not in the file, so the README is asked for one; it is shown
    the README, the signature, the docstring and the call, never the claim or the body."""
    model = FakeModel([{"rule": "orders of **10 or more** units get 10% off the unit price."},
                       {"settled": True, "value": 18.0}])
    shown = oracle.verdict_of(model, "Bulk orders get ten percent off", BULK, BULK,
                              "m.bulk_unit_price(20.0, 10)", 20.0, 18.0,
                              docs=[("README.md", README)])
    assert (shown["status"], shown["stated_in"], shown["expected"]) == ("proven", "README.md", 18.0)
    assert shown["rule"] == "orders of **10 or more** units get 10% off the unit price."
    assert "HEAD breaks the rule README.md states" in shown["reason"]
    spec, judge = model.asked
    assert "orders of **10 or more** units" in spec and "m.bulk_unit_price(20.0, 10)" in spec
    assert 'Its docstring says: "Discounted unit price for bulk orders (spec rule 4)."' in spec
    for kept_out in ("qty > 10", "return price", "ten percent"):
        assert kept_out not in spec and kept_out not in judge, kept_out
    assert "covers this call only by a stretch" in judge


def test_the_readme_is_asked_only_while_no_stated_rule_has_settled_the_call():
    # The file's rule settles the call and HEAD already keeps it: the project has spoken.
    model = FakeModel([{"settled": True, "value": True}])
    shown = oracle.verdict_of(model, "A price at or above the floor is listable", SOURCE,
                              SOURCE, "m.is_listable(5, 5)", True, False,
                              docs=[("README.md", README)])
    assert shown["status"] == "unconfirmed" and len(model.asked) == 1, shown
    # The file's rule settles nothing: the README is asked next, and its rule is judged.
    model = FakeModel([{"settled": False}, {"rule": "a price at or above the listing floor is "
                                                     "listable"}, {"settled": True, "value": True}])
    shown = oracle.verdict_of(model, "A price at or above the floor is listable", SOURCE,
                              SOURCE, "m.is_listable(5, 5)", False, True,
                              docs=[("README.md", README)])
    assert (shown["status"], shown["stated_in"]) == ("proven", "README.md"), shown
    assert len(model.asked) == 3


def test_a_readme_sentence_the_readme_does_not_hold_is_not_a_rule_and_the_reason_says_so():
    model = FakeModel([{"rule": "Bulk orders are cheaper."}, {"settled": True, "value": 18.0}])
    shown = oracle.verdict_of(model, "", BULK, BULK, "m.bulk_unit_price(20.0, 10)", 20.0, 18.0,
                              docs=[("README.md", README)])
    assert shown["status"] == "unconfirmed" and len(model.asked) == 1, shown
    assert "the file holds no rule quoted word for word (none was offered)" in shown["reason"]
    assert ('README.md holds no rule quoted word for word (the sentence offered was "Bulk '
            'orders are cheaper.")') in shown["reason"]
    model = FakeModel([None])
    shown = oracle.verdict_of(model, None, BULK, BULK, "m.bulk_unit_price(20.0, 10)", 20.0, 18.0,
                              docs=[("README.md", README)])
    assert shown["status"] == "unconfirmed" and shown["rule"] == "", shown


# The lines the batch's local gate of 2026-12-10 found no test ran: each fallback, pinned.

def test_a_string_the_parser_cannot_evaluate_still_states_its_words():
    """`literal_eval` refuses a bad `\\N{...}` escape, and an f-string, which is one token on
    the Pythons before 3.12: the words are read with the prefix and the quotes taken off."""
    blocks = oracle.stated_blocks('NOTE = "\\N{NO SUCH NAME} orders of ten or more get a discount"\n')
    assert oracle.quoted("orders of ten or more get a discount", blocks)
    assert oracle._literal('rf"total {n} units"') == "total {n} units"


def test_a_rule_in_an_f_string_is_the_files_words_too():
    """From 3.12 an f-string comes as pieces, and its text is the piece in the middle."""
    blocks = oracle.stated_blocks('MSG = f"orders of 10 or more units get 10% off the unit price"\n')
    assert oracle.quoted("orders of 10 or more units get 10% off the unit price", blocks)


@pytest.mark.skipif(
    os.name == "nt" or os.geteuid() == 0,
    reason="chmod does not deny the owner a read on Windows, and root reads anything",
)
def test_a_readme_that_cannot_be_read_is_passed_over_for_the_next_one_up(tmp_path):
    repo = tmp_path / "repo"
    (repo / "pkg").mkdir(parents=True)
    (repo / "README.md").write_text("root spec", encoding="utf-8")
    near = repo / "pkg" / "README.md"
    near.write_text("package spec", encoding="utf-8")
    (repo / "pkg" / "mod.py").write_text("x = 1\n", encoding="utf-8")
    near.chmod(0o000)
    try:
        assert oracle.project_docs(repo, "pkg/mod.py") == [("README.md", "root spec")]
    finally:
        near.chmod(0o644)


def test_a_source_that_is_not_a_function_shows_its_first_line_and_has_no_docstring():
    assert oracle.signature("RATE = 0.1  # the bulk rate\n") == "RATE = 0.1  # the bulk rate"
    assert oracle._docstring("RATE = 0.1\n") == ""
    assert oracle._docstring("def broken(:\n") == ""
