"""A changed rule's siblings and a changed contract's callers join the read set.

On 2026-12-11 a judging run found two money-path Majors in ranges where this engine, reading one
function at a time, found nothing real. Each defect spanned two functions:

  - a new code path applied an exclusion list to one field of an item, while the existing path
    that enforces the same rule through the same setting checks two fields;
  - a guarded update began to return None when nothing changed, and its caller kept
    `x = guarded_update(...) or old_row`, so a money path went on with a stale row.

Everything here is synthetic: a few-line repository per test, and a model that answers by what it
is asked.
"""

import json
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "src"))
from verdict_mcp import local_budget  # noqa: E402
from verdict_mcp.local_contract import new_ways_out, outcomes  # noqa: E402
from verdict_mcp.local_related import (Index, functions_in, index_of, related_plan,  # noqa: E402
                                       rule_shaped)

from test_local_delta import git  # noqa: E402


# ── the budget's hold ─────────────────────────────────────────────────────────

def test_a_hold_keeps_part_of_the_cap_for_later_and_says_what_it_kept_unread():
    budget = local_budget.Budget(functions=4)
    budget.hold(2)
    assert budget.take_function() and budget.take_function()
    assert not budget.take_function(), "the changed code's share is spent"
    assert budget.skipped == 1 and budget.stopped is None, "the run itself has not stopped"
    budget.release()
    assert budget.take_function() and budget.take_function(), "the held two are there"
    assert not budget.take_function() and "cap of 4 function(s)" in budget.stopped
    assert budget.skipped == 2


def test_a_hold_that_kept_something_unread_is_the_reason_when_nothing_else_stopped_the_run():
    budget = local_budget.Budget(functions=4)
    budget.hold(3)
    assert budget.take_function() and not budget.take_function()
    budget.release()
    assert budget.take_function()
    assert budget.stopped is None
    assert "share of the cap" in budget.reason and "(1 of 4; 3 kept" in budget.reason, budget.reason
    plain = local_budget.Budget(functions=4)
    assert plain.take_function() and plain.reason is None, "nothing unread, no reason"


def test_a_hold_larger_than_the_cap_reads_nothing_first_and_never_goes_negative():
    budget = local_budget.Budget(functions=2)
    budget.hold(5)
    assert not budget.take_function()
    budget.release()
    assert budget.take_function() and budget.take_function() and not budget.take_function()


# ── what is a rule, and what is a way out ─────────────────────────────────────

def test_a_rule_is_a_constant_or_a_name_that_says_what_is_let_through():
    for name in ("EXCLUDED_WORDS", "is_excluded", "allowList", "max_retries", "skip_ids",
                 "MIN_MARGIN", "blockedSellers", "price_floor"):
        assert rule_shaped(name), name
    for name in ("item", "title", "self", "None", "len", "get", "count", "id", "x"):
        assert not rule_shaped(name), name


def outcome_of(source):
    return outcomes(functions_in("m.py", source)[0].node)


def test_the_ways_out_of_a_function_are_read_from_its_returns_and_raises():
    assert outcome_of("def f(x):\n    return x\n") == {}
    assert outcome_of("def f(x):\n    if x:\n        return None\n    return x\n") == \
        {"return None": [3]}
    assert outcome_of("def f(x):\n    if x:\n        return\n    return x\n") == \
        {"return None": [3]}
    assert outcome_of("def f(x):\n    if x:\n        return x\n    print(x)\n") == \
        {"return None": [4]}, "a value on one path, nothing on the other"
    assert outcome_of("def f(x):\n    if not x:\n        return []\n    return [x]\n") == \
        {"return an empty value": [3]}
    assert outcome_of("def f(x):\n    if x < 0:\n        raise ValueError(x)\n    return x\n") \
        == {"raise ValueError": [3]}
    assert outcome_of("def f(x):\n    def g():\n        return None\n    return x\n") == {}, \
        "a nested function's way out is not its parent's"
    assert outcome_of("def f(xs):\n    for x in xs:\n        yield x\n    return None\n") == {}


def changed_contract(head_source, base_source, changed):
    head = functions_in("m.py", head_source)[0]
    return new_ways_out(head, functions_in("m.py", base_source)[0].node, set(changed))


def test_a_new_way_out_is_said_by_the_code_the_docstring_or_the_annotation():
    base = "def f(x):\n    \"\"\"Return x.\"\"\"\n    return x\n"
    gained = "def f(x):\n    \"\"\"Return x.\"\"\"\n    if x:\n        return None\n    return x\n"
    outcome, strength, why = changed_contract(gained, base, [3, 4])
    assert outcome == "return None" and strength == 3
    assert any("never could" in w for _, w in why), why
    said = ("def f(x):\n    \"\"\"Return x. Returns None when nothing changed.\"\"\"\n"
            "    return x if x else None\n")
    outcome, _, why = changed_contract(said, base, [2, 3])
    assert outcome == "return None" and any("docstring" in w for _, w in why), why
    annotated = "def f(x) -> int | None:\n    \"\"\"Return x.\"\"\"\n    return x\n"
    outcome, _, why = changed_contract(annotated, base, [1])
    assert outcome == "return None" and any("annotation" in w for _, w in why), why
    assert changed_contract(base.replace("x\n", "x + 0\n"), base, [3]) == (None, 0, []), \
        "a changed value is not a new way out"


def test_a_way_out_the_base_already_had_is_only_the_weak_sign_of_a_changed_line():
    base = "def f(x):\n    if x:\n        return None\n    return x\n"
    moved = "def f(x):\n    if x > 1:\n        return None\n    return x\n"
    outcome, strength, _ = changed_contract(moved, base, [2, 3])
    assert outcome == "return None" and strength == 1


# ── the plan, on a repository ─────────────────────────────────────────────────

RULES = ('EXCLUDED_WORDS = ("sample", "demo")\n\n\n'
         'def is_excluded(text):\n'
         '    return any(w in (text or "").lower() for w in EXCLUDED_WORDS)\n')
LISTING = ('from rules import is_excluded\n\n\n'
           'def eligible(item):\n'
           '    """An item is eligible unless its title or its notes name an excluded word."""\n'
           '    if is_excluded(item.get("title")) or is_excluded(item.get("notes")):\n'
           '        return False\n'
           '    return True\n')
EXPORT = ('from rules import is_excluded\n\n\n'
          'def exportable(item):\n'
          '    """Items to export: the rule `eligible` keeps, for items with a price."""\n'
          '    if is_excluded(item.get("title")):\n'
          '        return False\n'
          '    return item.get("price", 0) > 0\n')
STORE = ('def mark_paid(rows, order_id):\n'
         '    """Mark an order paid and return its row."""\n'
         '    row = dict(rows[order_id], paid=True)\n'
         '    rows[order_id] = row\n'
         '    return row\n')
GUARDED = ('def mark_paid(rows, order_id):\n'
           '    """Mark an order paid and return its row. Returns None when it was paid already."""\n'
           '    if rows[order_id].get("paid"):\n'
           '        return None\n'
           '    row = dict(rows[order_id], paid=True)\n'
           '    rows[order_id] = row\n'
           '    return row\n')
BILLING = ('from store import mark_paid\n\n\n'
           'def charge(rows, order_id, old):\n'
           '    """Mark the order paid and return what it totals."""\n'
           '    row = mark_paid(rows, order_id) or old\n'
           '    return row["total"]\n')


def repo_with(tmp_path, base: dict, head: dict, name="Shop"):
    repo = tmp_path / name
    repo.mkdir()
    git(repo, "init", "-qb", "main")
    for rel, text in base.items():
        (repo / rel).parent.mkdir(parents=True, exist_ok=True)
        (repo / rel).write_text(text, encoding="utf-8")
    git(repo, "add", "-A")
    git(repo, "commit", "-qm", "base")
    first = git(repo, "rev-parse", "HEAD")
    for rel, text in head.items():
        (repo / rel).parent.mkdir(parents=True, exist_ok=True)
        (repo / rel).write_text(text, encoding="utf-8")
    git(repo, "add", "-A")
    git(repo, "commit", "-qm", "the change")
    return repo, f"{first}..HEAD"


def plan_of(repo, sha_range, seeded=()):
    changed = git(repo, "diff", "--name-only", sha_range).split()
    return related_plan(repo, sha_range, changed, seeded)


def test_a_new_check_of_a_rule_is_put_beside_the_existing_check_of_it(tmp_path):
    repo, sha_range = repo_with(tmp_path, {"rules.py": RULES, "listing.py": LISTING},
                                {"export.py": EXPORT})
    plan = plan_of(repo, sha_range)
    assert [(r.kind, r.focus.qual, r.other.qual) for r in plan] == \
        [("sibling", "eligible", "exportable")]
    assert plan[0].shared == ["is_excluded"]


def test_a_contract_that_can_now_return_none_puts_its_callers_in_the_read_set(tmp_path):
    repo, sha_range = repo_with(tmp_path, {"store.py": STORE, "billing.py": BILLING},
                                {"store.py": GUARDED})
    plan = plan_of(repo, sha_range)
    assert [(r.kind, r.focus.qual, r.other.qual, r.outcome) for r in plan] == \
        [("caller", "charge", "mark_paid", "return None")]
    assert plan[0].line == 6, "the call whose result is trusted through `or`"
    assert any("docstring" in w for _, w in plan[0].why), plan[0].why


def test_a_function_new_in_the_range_has_no_callers_to_ask_about(tmp_path):
    repo, sha_range = repo_with(tmp_path, {"billing.py": BILLING.replace(
        "from store import mark_paid\n", "")}, {"store.py": GUARDED})
    assert plan_of(repo, sha_range) == []


def test_without_a_range_or_with_only_tests_changed_there_is_nothing_to_plan(tmp_path):
    repo, sha_range = repo_with(tmp_path, {"store.py": STORE, "billing.py": BILLING},
                                {"tests/test_store.py": "def test_x():\n    assert True\n"})
    assert plan_of(repo, sha_range) == []
    assert related_plan(repo, None, ["store.py"]) == []


def test_a_rule_too_many_functions_check_is_a_common_word_and_raises_no_question(tmp_path):
    many = {f"use{i}.py": (f"from rules import is_excluded\n\n\ndef use{i}(x):\n"
                           f"    if is_excluded(x):\n        return {i}\n    return 0\n")
            for i in range(6)}
    repo, sha_range = repo_with(tmp_path, {"rules.py": RULES, **many}, {"export.py": EXPORT})
    assert plan_of(repo, sha_range) == []


def test_seeded_files_and_tests_are_never_a_sibling_or_a_caller(tmp_path):
    repo, sha_range = repo_with(
        tmp_path, {"store.py": STORE, "fixtures/billing.py": BILLING,
                   "tests/test_billing.py": BILLING.replace("def charge", "def test_charge")},
        {"store.py": GUARDED})
    assert plan_of(repo, sha_range, seeded=[("fixtures/", 1)]) == []
    index = Index(index_of(repo, [("fixtures/", 1)]))
    assert "fixtures/billing.py" not in index.files and "tests/test_billing.py" not in index.files


# ── a run ─────────────────────────────────────────────────────────────────────

from test_local_delta import MATCHES, ScriptedModel  # noqa: E402
from test_local_gate import gate_run, throwaway_root  # noqa: E402

SIBLING = "comparing two functions that enforce the same rule"
CALLER = "calls it on line"
CLAIMED = "A defect has been claimed in this function"
BRITTLE = "reading one test that currently passes"


class Reader(ScriptedModel):
    """A model that answers by what it is asked, so a test does not depend on the order the
    run asks in — only on what it asks."""

    def __init__(self, answers: dict):
        super().__init__()
        self.answers = answers

    def ask(self, prompt, max_tokens=1200):
        self.prompts.append(prompt)
        self.calls += 1
        reply = next((a for key, a in self.answers.items() if key in prompt), MATCHES)
        return json.dumps(reply)

    def asked(self, key):
        return [i for i, p in enumerate(self.prompts) if key in p]


def found(qa):
    return [json.loads(p.read_text(encoding="utf-8"))
            for p in sorted((qa / "findings").glob("*.json"))]


def test_a_run_reads_a_new_check_beside_the_existing_one_and_files_what_it_misses(tmp_path):
    repo, sha_range = repo_with(tmp_path, {"rules.py": RULES, "listing.py": LISTING},
                                {"export.py": EXPORT})
    qa = throwaway_root(tmp_path)
    model = Reader({SIBLING: {"verdict": "first_misses", "line": 6,
                              "mechanism": "the export checks the title only; the listing "
                                           "checks the title and the notes"},
                    CLAIMED: {"is_real": True, "severity": "Major",
                              "title": "an excluded word in the notes is exported"}})
    assert gate_run(repo, qa, sha_range, model=model) == 0
    [question] = [model.prompts[i] for i in model.asked(SIBLING)]
    assert "def exportable" in question and "def eligible" in question
    assert "`is_excluded`" in question
    [finding] = found(qa)
    assert finding["title"] == "an excluded word in the notes is exported"
    assert finding["severity"] == "Minor", "a reading of two functions is still unproven"
    assert finding["evidence"][0].startswith("export.py:6 — read beside `eligible` (listing.py:4)")
    [claim_q] = [model.prompts[i] for i in model.asked(CLAIMED)]
    assert "def eligible" in claim_q, "the claim's question sees what it was compared with"
    facts = json.loads((qa / "facts.json").read_text(encoding="utf-8"))
    assert facts["related"] == [{"kind": "sibling", "path": "listing.py", "function": "eligible",
                                 "beside": "export.py:exportable", "why": "is_excluded",
                                 "answer": "first_misses", "claim": True}]


def test_a_run_asks_a_caller_how_it_handles_what_the_changed_function_now_returns(tmp_path):
    repo, sha_range = repo_with(tmp_path, {"store.py": STORE, "billing.py": BILLING},
                                {"store.py": GUARDED})
    qa = throwaway_root(tmp_path)
    model = Reader({CALLER: {"verdict": "mishandles", "line": 6,
                             "mechanism": "a None from mark_paid falls through `or` to the old "
                                          "row, so the total charged is the stale one"},
                    CLAIMED: {"is_real": True, "severity": "Major",
                              "title": "a second charge reads the stale row"}})
    assert gate_run(repo, qa, sha_range, model=model) == 0
    [question] = [model.prompts[i] for i in model.asked(CALLER)]
    assert "can now return None" in question and "Returns None when it was paid already" in question
    assert "def charge" in question
    [finding] = found(qa)
    assert finding["evidence"][0].startswith(
        "billing.py:6 — read as a caller of `mark_paid` (store.py:1)"), finding["evidence"]
    contract = model.asked("reading one function")
    assert contract and contract[0] < model.asked(CALLER)[0], "the changed code is read first"


def test_a_caller_that_handles_it_and_a_sibling_that_matches_file_nothing(tmp_path):
    repo, sha_range = repo_with(tmp_path, {"store.py": STORE, "billing.py": BILLING,
                                           "rules.py": RULES, "listing.py": LISTING},
                                {"store.py": GUARDED, "export.py": EXPORT})
    qa = throwaway_root(tmp_path)
    model = Reader({CALLER: {"verdict": "handles", "line": 6, "mechanism": "n/a"},
                    SIBLING: {"verdict": "same", "line": 6, "mechanism": "n/a"}})
    assert gate_run(repo, qa, sha_range, model=model) == 0
    assert len(model.asked(CALLER)) == 1 and len(model.asked(SIBLING)) == 1
    assert found(qa) == [] and model.asked(CLAIMED) == []


def test_the_related_questions_are_asked_inside_the_cap_and_what_they_left_is_said(tmp_path):
    """Three changed functions and one caller, under a cap of two: the changed code gets one,
    the caller the other, and the two changed functions left unread are counted and named."""
    extra = "".join(f"\n\ndef extra{i}(x):\n    return x + {i}\n" for i in range(2))
    repo, sha_range = repo_with(tmp_path, {"store.py": STORE, "billing.py": BILLING},
                                {"store.py": GUARDED + extra})
    qa = throwaway_root(tmp_path)
    model = Reader({})
    budget = local_budget.Budget(functions=2)
    assert gate_run(repo, qa, sha_range, model=model, budget=budget) == 0
    assert len(model.asked("reading one function")) == 1
    assert len(model.asked(CALLER)) == 1
    judgment = json.loads((qa / "judgment.json").read_text(encoding="utf-8"))
    unread = [n for n in judgment["not_tested"] if "never asked about" in n]
    assert unread and "2 candidate function(s)" in unread[0] and "share of the cap" in unread[0], \
        judgment["not_tested"]


def test_the_project_lessons_reach_the_related_questions(tmp_path):
    repo, sha_range = repo_with(tmp_path, {"store.py": STORE, "billing.py": BILLING},
                                {"store.py": GUARDED})
    qa = throwaway_root(tmp_path)
    (qa / "lessons.md").write_text("## run 3\n\nRule: read every caller of a guarded update.\n",
                                   encoding="utf-8")
    model = Reader({})
    assert gate_run(repo, qa, sha_range, model=model) == 0
    [question] = [model.prompts[i] for i in model.asked(CALLER)]
    assert question.rstrip().endswith("- read every caller of a guarded update."), question[-300:]


def test_a_name_many_functions_call_keeps_only_the_callers_that_import_its_module(tmp_path):
    """Nine functions call a `mark_paid`. Three reach the method the range changed through its
    class, imported under the package path; six call a method of their own by that name. Only
    the three are callers."""
    store = "class Store:\n" + "".join("    " + ln + "\n" for ln in STORE.replace(
        "(rows, order_id)", "(self, rows, order_id)").splitlines())
    guarded = "class Store:\n" + "".join("    " + ln + "\n" for ln in GUARDED.replace(
        "(rows, order_id)", "(self, rows, order_id)").splitlines())
    importers = {f"pay/use{i}.py": ("from shop.store import Store\n\n\n"
                                    f"def use{i}(rows, oid):\n"
                                    "    return Store().mark_paid(rows, oid) or {}\n")
                 for i in range(3)}
    others = {f"other/own{i}.py": (f"def own{i}(ledger, oid):\n"
                                   "    return ledger.mark_paid(oid)\n") for i in range(6)}
    repo, sha_range = repo_with(tmp_path, {"shop/store.py": store, **importers, **others},
                                {"shop/store.py": guarded})
    plan = plan_of(repo, sha_range)
    assert sorted(r.focus.path for r in plan) == ["pay/use0.py", "pay/use1.py", "pay/use2.py"]


def test_a_rule_read_into_a_local_before_the_check_is_still_the_rule_checked(tmp_path):
    """`words = settings.get("blocked_words")` and then `if w in words`: the check names the
    local, and the setting is what both functions enforce."""
    existing = ('def listable(item, settings):\n'
                '    words = settings.get("blocked_words", [])\n'
                '    if any(w in item["title"] or w in item["notes"] for w in words):\n'
                '        return False\n'
                '    return True\n')
    added = ('def feedable(item, settings):\n'
             '    words = settings.get("blocked_words", [])\n'
             '    if any(w in item["title"] for w in words):\n'
             '        return False\n'
             '    return item.get("price", 0) > 0\n')
    repo, sha_range = repo_with(tmp_path, {"listing.py": existing}, {"feed.py": added})
    plan = plan_of(repo, sha_range)
    assert [(r.kind, r.focus.qual, r.other.qual) for r in plan] == \
        [("sibling", "listable", "feedable")]
    assert "blocked_words" in plan[0].shared


def test_a_long_sibling_is_shown_where_it_checks_the_rule_not_from_its_first_line(tmp_path):
    """A question shows at most 120 lines of a function. A sibling longer than that is shown
    around the line where it checks the shared rule, or the comparison is with the wrong code."""
    filler = "".join(f"    step{i} = {i}\n" for i in range(150))
    long_listing = ('from rules import is_excluded\n\n\n'
                    'def eligible(item):\n'
                    '    """An item is eligible unless its title or its notes name an excluded word."""\n'
                    + filler +
                    '    if is_excluded(item.get("title")) or is_excluded(item.get("notes")):\n'
                    '        return False\n'
                    '    return True\n')
    repo, sha_range = repo_with(tmp_path, {"rules.py": RULES, "listing.py": long_listing},
                                {"export.py": EXPORT})
    qa = throwaway_root(tmp_path)
    model = Reader({})
    assert gate_run(repo, qa, sha_range, model=model) == 0
    [question] = [model.prompts[i] for i in model.asked(SIBLING)]
    assert 'is_excluded(item.get("notes"))' in question, "the sibling's check is not in view"
    assert 'is_excluded(item.get("title")):' in question, "the changed check is in view"


def test_a_caller_that_goes_on_through_or_is_told_what_that_line_does(tmp_path):
    """The harness knows the call's result is used through `or`: it says so, names the value the
    line goes on with, one the code held before the call, and says the line was written when
    the callee could not return None. A caller that calls it plainly is told nothing of the
    kind."""
    plain = BILLING.replace("def charge", "def charge_plain").replace(
        "    row = mark_paid(rows, order_id) or old\n", "    row = mark_paid(rows, order_id)\n")
    repo, sha_range = repo_with(tmp_path, {"store.py": STORE, "billing.py": BILLING,
                                           "plain.py": plain}, {"store.py": GUARDED})
    qa = throwaway_root(tmp_path)
    model = Reader({})
    assert gate_run(repo, qa, sha_range, model=model) == 0
    questions = {("def charge_plain" in model.prompts[i]): model.prompts[i]
                 for i in model.asked(CALLER)}
    told = questions[False]
    assert ("Line 6 uses the result through `or`: when `mark_paid` returns None or another false "
            "value, the line goes on with `old`, a value the code held before the call.") in told, told
    assert "written when `mark_paid` could not return None" in told
    assert "uses the result through `or`" not in questions[True]


def test_a_fallback_made_up_on_the_line_is_not_said_to_be_held_before_the_call(tmp_path):
    """`or old` goes on with a value from before the call in place of the call's result. A
    literal, a constant or a value read through another call is a default made up on the line:
    the question names no value for it."""
    defaults = {f"billing_{i}.py": BILLING.replace("def charge", f"def charge_{i}").replace(
        " or old\n", f" or {fallback}\n")
        for i, fallback in enumerate(["{}", "EMPTY", "load(rows)[order_id]"])}
    repo, sha_range = repo_with(tmp_path, {"store.py": STORE, **defaults}, {"store.py": GUARDED})
    qa = throwaway_root(tmp_path)
    model = Reader({})
    assert gate_run(repo, qa, sha_range, model=model) == 0
    questions = [model.prompts[i] for i in model.asked(CALLER)]
    assert len(questions) == 3, "one question per caller"
    for question in questions:
        assert "the line goes on with the value on the right of `or`." in question, question
        assert "held before the call" not in question


def test_a_caller_line_the_range_changed_is_not_said_to_predate_the_new_outcome(tmp_path):
    """"Written when the function could not return None" is a fact only of a line the range left
    alone. A fallback the range added beside the new None is said to be changed too."""
    repo, sha_range = repo_with(tmp_path, {"store.py": STORE, "billing.py": BILLING},
                                {"store.py": GUARDED,
                                 "billing.py": BILLING.replace(" or old\n", " or old  # kept\n")})
    qa = throwaway_root(tmp_path)
    model = Reader({CALLER: {"verdict": "handles", "line": 6, "mechanism": "n/a"}})
    assert gate_run(repo, qa, sha_range, model=model) == 0
    [question] = [model.prompts[i] for i in model.asked(CALLER)]
    assert "Line 6 uses the result through `or`" in question
    assert "could not return None" not in question and "The range changed that line too." in question
    facts = json.loads((qa / "facts.json").read_text(encoding="utf-8"))
    assert [(r["kind"], r["answer"], r["claim"]) for r in facts["related"]] == \
        [("caller", "handles", False)], "the question's own answer is on the record"


# ── which sibling questions come first ────────────────────────────────────────

LIMITS = ('MAX_ITEMS = 50\nMIN_PRICE = 5\n\n\n'
          'def within_limits(order):\n'
          '    """An order is within limits when it is small enough and priced high enough."""\n'
          '    if len(order["items"]) > MAX_ITEMS or order["price"] < MIN_PRICE:\n'
          '        return False\n'
          '    return True\n')
BATCH = ('from limits import MAX_ITEMS, MIN_PRICE\n\n\n'
         'def batch_ok(order):\n'
         '    """A batch is exported when it is within the order limits."""\n'
         '    if len(order["items"]) > MAX_ITEMS or order["price"] < MIN_PRICE:\n'
         '        return False\n'
         '    return True\n')


def test_a_builtin_is_never_a_rule():
    """`max(...)` and `min(...)` name no rule of the project's: two functions that both call
    them are not two places of one rule."""
    for name in ("max", "min", "filter", "BlockingIOError"):
        assert not rule_shaped(name), name
    assert rule_shaped("max_items") and rule_shaped("MAX_ITEMS") and rule_shaped("min_price")


def test_what_a_rule_is_applied_to_is_read_from_predicates_and_membership_tests():
    source = ('def keep(item, title):\n'
              '    if item.kind in BLOCKED_KINDS or item.get("brand") not in ALLOWED_BRANDS:\n'
              '        return False\n'
              '    if is_excluded(title.lower(), EXCLUDED_WORDS):\n'
              '        return False\n'
              '    return max(item.price, 0) > 0\n')
    assert functions_in("m.py", source)[0].applied == {
        "BLOCKED_KINDS": {"kind"}, "ALLOWED_BRANDS": {"brand"}, "is_excluded": {"title"}}


def test_a_pair_where_one_side_applies_the_rule_to_less_is_asked_first(tmp_path):
    """Two identifiers in common outrank one, unless one side applies the rule to a value the
    other never does: one field where the other checks two is the gap itself."""
    repo, sha_range = repo_with(tmp_path, {"rules.py": RULES, "listing.py": LISTING,
                                           "limits.py": LIMITS},
                                {"export.py": EXPORT, "batch.py": BATCH})
    plan = plan_of(repo, sha_range)
    assert [(r.focus.qual, r.other.qual) for r in plan] == \
        [("eligible", "exportable"), ("within_limits", "batch_ok")]
    assert plan[0].applied == ("is_excluded", ["title"], ["notes", "title"])
    assert plan[1].applied == (), "a limit compared, not applied to a field: nothing to say"


def test_two_changed_siblings_raise_one_question_between_them(tmp_path):
    """The sibling question compares both ways, so a pair the range changed on both sides is
    asked once, not once from each side."""
    wider = LISTING.replace('is_excluded(item.get("notes")):',
                            'is_excluded(item.get("notes")) or is_excluded(item.get("tags")):')
    repo, sha_range = repo_with(tmp_path, {"rules.py": RULES, "listing.py": LISTING},
                                {"listing.py": wider, "export.py": EXPORT})
    plan = plan_of(repo, sha_range)
    assert [(r.kind, sorted((r.focus.qual, r.other.qual))) for r in plan] == \
        [("sibling", ["eligible", "exportable"])]


def test_a_sibling_question_says_what_each_side_applies_the_rule_to(tmp_path):
    repo, sha_range = repo_with(tmp_path, {"rules.py": RULES, "listing.py": LISTING},
                                {"export.py": EXPORT})
    qa = throwaway_root(tmp_path)
    model = Reader({})
    assert gate_run(repo, qa, sha_range, model=model) == 0
    [question] = [model.prompts[i] for i in model.asked(SIBLING)]
    assert ("`exportable` applies `is_excluded` to `title`; `eligible` applies it to `notes` "
            "and `title`.") in question, question


def test_two_sides_that_apply_the_rule_to_different_values_are_not_ranked_as_a_gap(tmp_path):
    """Only a strict subset is the gap: the title in one place and the notes in the other may be
    two rules that share a predicate."""
    notes_only = EXPORT.replace('item.get("title")', 'item.get("notes")')
    title_only = LISTING.replace(' or is_excluded(item.get("notes"))', '')
    repo, sha_range = repo_with(tmp_path, {"rules.py": RULES, "listing.py": title_only},
                                {"export.py": notes_only})
    [r] = plan_of(repo, sha_range)
    assert r.applied == ()


def test_a_callers_claim_is_judged_with_what_the_range_changed_in_the_callee(tmp_path):
    """The claim's question decides whether a caller's reading is filed. Shown the caller alone,
    it cannot see that the callee can now return None, and a caller the first question found was
    turned down there. It is shown the change, as a sibling's claim is shown the other function."""
    repo, sha_range = repo_with(tmp_path, {"store.py": STORE, "billing.py": BILLING},
                                {"store.py": GUARDED})
    qa = throwaway_root(tmp_path)
    model = Reader({CALLER: {"verdict": "mishandles", "line": 6,
                             "mechanism": "a None from mark_paid falls through `or` to the old row"},
                    CLAIMED: {"is_real": True, "severity": "Major",
                              "title": "a stale row is charged"}})
    assert gate_run(repo, qa, sha_range, model=model) == 0
    [claim_q] = [model.prompts[i] for i in model.asked(CLAIMED)]
    assert "changed `mark_paid` in store.py so that it can now return None" in claim_q, claim_q
    assert "Returns None when it was paid already" in claim_q
    assert "Line 6 uses the result through `or`" in claim_q
