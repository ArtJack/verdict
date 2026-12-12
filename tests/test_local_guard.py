"""A caller is shown when the changed function takes its new way out, not only that it can.

On the 2026-12-11 replays three of seven caller findings were false. A function began to raise
when an argument failed a new check, and every caller asked about it passed a value the check
accepts. The question said only "line N can raise", so the model could not hold the caller's own
argument against the check. The condition of the `if` the new way out sits under now goes with it,
and the caller is asked first whether its own call can meet it.

Everything here is synthetic.
"""

import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "src"))
from verdict_mcp.local_contract import new_ways_out  # noqa: E402
from verdict_mcp.local_related import functions_in  # noqa: E402

from test_local_gate import gate_run, throwaway_root  # noqa: E402
from test_local_related import CALLER, CLAIMED, Reader, repo_with  # noqa: E402


def why_of(head_source, base_source, changed):
    head = functions_in("m.py", head_source)[0]
    return new_ways_out(head, functions_in("m.py", base_source)[0].node, set(changed))[2]


BASE = ('def redeem(order, voucher, code):\n'
        '    order["voucher"] = voucher\n'
        '    order["code"] = code\n'
        '    return order\n')
CHECKED = ('def redeem(order, voucher, code):\n'
           '    if not code.startswith(("GIFT-", "PROMO-")):\n'
           '        raise ValueError(code)\n'
           '    order["voucher"] = voucher\n'
           '    order["code"] = code\n'
           '    return order\n')


def test_a_new_raise_is_said_with_the_condition_it_is_taken_under():
    why = why_of(CHECKED, BASE, [2, 3])
    assert why and why[0][1] == (
        "line 3 can raise ValueError, which the base version never could; it does so when "
        "`not code.startswith(('GIFT-', 'PROMO-'))`"), why
    assert all("it does so when" in w for _, w in why if "line 3" in w), why


def test_an_else_branch_is_said_as_the_condition_negated_and_an_elif_as_its_own():
    in_else = ('def redeem(order, voucher, code):\n'
               '    if code.startswith("GIFT-"):\n'
               '        order["code"] = code\n'
               '    else:\n'
               '        raise ValueError(code)\n'
               '    return order\n')
    assert "it does so when `not (code.startswith('GIFT-'))`" in why_of(
        in_else, BASE, [2, 3, 4, 5])[0][1]
    in_elif = ('def redeem(order, voucher, code):\n'
               '    if not code:\n'
               '        order["code"] = "none"\n'
               '    elif code == "EXPIRED":\n'
               '        raise PermissionError(code)\n'
               '    return order\n')
    assert "it does so when `code == 'EXPIRED'`" in why_of(in_elif, BASE, [2, 3, 4, 5])[0][1]


def test_a_way_out_under_no_if_or_one_that_only_falls_off_the_end_is_said_without_a_condition():
    plain = 'def redeem(order, voucher, code):\n    raise NotImplementedError(code)\n'
    assert "it does so when" not in why_of(plain, BASE, [2])[0][1]
    falls = ('def redeem(order, voucher, code):\n'
             '    if code:\n'
             '        return order\n')
    why = why_of(falls, BASE, [2, 3])
    assert why and all("it does so when" not in w for _, w in why), \
        "the None of falling off the end is taken when the `if` is false, not true: no condition"


def test_a_long_condition_is_cut_to_one_short_line():
    long_test = " and ".join(f"code != 'CODE{i}'" for i in range(30))
    long_guard = ('def redeem(order, voucher, code):\n'
                  f'    if {long_test}:\n'
                  '        raise ValueError(code)\n'
                  '    return order\n')
    [said] = [w for _, w in why_of(long_guard, BASE, [2, 3]) if "never could" in w]
    condition = said.split("it does so when ", 1)[1]
    assert len(condition) <= 162 and condition.endswith("…`"), condition


STORE = ('def redeem(orders, key, code):\n'
         '    order = orders[key]\n'
         '    order["code"] = code\n'
         '    return order\n')
STORE_CHECKED = ('def redeem(orders, key, code):\n'
                 '    if not code.startswith(("GIFT-", "PROMO-")):\n'
                 '        raise ValueError(code)\n'
                 '    order = orders[key]\n'
                 '    order["code"] = code\n'
                 '    return order\n')
CHECKOUT = ('from store import redeem\n\n\n'
            'def apply_gift_cards(orders):\n'
            '    """Apply the welcome gift card to every open order."""\n'
            '    for key in list(orders):\n'
            '        redeem(orders, key, code="GIFT-WELCOME")\n'
            '    return len(orders)\n')


def test_the_caller_question_shows_the_condition_beside_the_callers_own_call(tmp_path):
    repo, sha_range = repo_with(tmp_path, {"store.py": STORE, "checkout.py": CHECKOUT},
                                {"store.py": STORE_CHECKED})
    qa = throwaway_root(tmp_path)
    model = Reader({CALLER: {"verdict": "handles", "line": 7, "mechanism": "n/a"}})
    assert gate_run(repo, qa, sha_range, model=model) == 0
    [question] = [model.prompts[i] for i in model.asked(CALLER)]
    assert ("line 3 can raise ValueError, which the base version never could; it does so when "
            "`not code.startswith(('GIFT-', 'PROMO-'))`") in question, question
    assert 'redeem(orders, key, code="GIFT-WELCOME")' in question


FIRST = "first read whether the values this call passes can meet it"


def test_a_caller_is_asked_first_whether_its_call_can_meet_the_condition(tmp_path):
    repo, sha_range = repo_with(tmp_path, {"store.py": STORE, "checkout.py": CHECKOUT},
                                {"store.py": STORE_CHECKED})
    model = Reader({CALLER: {"verdict": "mishandles", "line": 7,
                             "mechanism": "a ValueError from redeem is caught nowhere"}})
    assert gate_run(repo, throwaway_root(tmp_path), sha_range, model=model) == 0
    [question] = [model.prompts[i] for i in model.asked(CALLER)]
    assert f"It does so only when that condition holds: {FIRST}." in question, question
    [claim] = [model.prompts[i] for i in model.asked(CLAIMED)]
    assert FIRST in claim, "the claim is judged beside the same condition"


def test_a_way_out_the_code_takes_under_no_condition_asks_no_such_thing(tmp_path):
    find = 'def find(rows, key):\n    """Return the row."""\n    return rows[key]\n'
    gone = 'def find(rows, key):\n    """Return the row, or None when it is gone."""\n' \
           '    return rows.get(key)\n'
    use = ('from store import find\n\n\ndef total(rows, key):\n'
           '    """The total of the row, or nothing."""\n    row = find(rows, key) or {}\n'
           '    return row.get("total", 0)\n')
    repo, sha_range = repo_with(tmp_path, {"store.py": find, "use.py": use}, {"store.py": gone})
    model = Reader({})
    assert gate_run(repo, throwaway_root(tmp_path), sha_range, model=model) == 0
    [question] = [model.prompts[i] for i in model.asked(CALLER)]
    assert "its docstring, now says" in question and FIRST not in question, question
