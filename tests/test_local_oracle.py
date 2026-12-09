"""The local tier's `proven`: a moved value judged against the rule the file states.

VERDICT-F-89 (run 24 of Verdict's own record) was filed Major and `proven` because a flipped
line changed a value: it showed the line matters, not that HEAD is wrong. These tests pin the
three halves that replaced that: the rule is found in the file's own words (`stated_blocks`,
`quoted`), a separate question that sees only the rule, the signature and the call says what
the call must return (`judged`, `signature`), and HEAD must break that value while the flipped
line keeps it (`same`, `verdict_of`).
"""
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
    status, reason, expected = oracle.verdict_of(model, rule, SOURCE, text,
                                                 "m.is_listable(5, 5)", before, after)
    return status, reason, expected, model.asked


def test_proven_needs_head_to_break_the_judged_value_and_the_flip_to_keep_it():
    status, reason, expected, asked = _verdict(False, True, {"settled": True, "value": True})
    assert (status, expected) == ("proven", True), reason
    (question,) = asked
    assert "A price at or above the floor is listable" in question
    assert "def is_listable(price, floor):" in question and "m.is_listable(5, 5)" in question
    assert "return price > floor" not in question and "price < 0" not in question, \
        "the judge reads the rule, not the code it judges"


@pytest.mark.parametrize("before,after,judge,why", [
    (True, False, {"settled": True, "value": True}, "already returns what the quoted rule"),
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
