"""How a gate ended, in words, and whether it ended as the record says (`gate_outcome.py`).

The unchanged-head night repeats a standing verdict only when every gate ends as recorded, and
the session banner opens with the gates that did not pass.
"""

from verdict_mcp.gate_outcome import changes, describe, failing, plain

GREEN = {"result": "pass", "exit_code": 0, "summary": "529 passed in 5.1s",
         "counts": {"passed": 529}}
RED = {"result": "fail", "exit_code": 1, "summary": "1 failed, 529 passed, 22 errors in 5.45s",
       "counts": {"passed": 529, "failed": 1, "errors": 22}}
GONE = {"result": "unavailable", "exit_code": 127, "summary": "sh: pytest: command not found"}
HIDDEN = {"result": "fail", "exit_code": 0, "summary": "9 passed in 0.1s", "counts": {"passed": 9},
          "exit_hidden": "the command ended 0 and its runner counted 2 failed: a pipe hid the exit code"}


def test_each_ending_is_said_in_words():
    assert describe(GREEN) == "pass"
    assert describe(RED) == "fail (1 failed, 22 errors)"
    assert describe({"result": "fail", "exit_code": 2}) == "fail (exit 2)"
    assert describe(GONE) == "could not start (exit 127)"
    assert describe(HIDDEN) == "fail (the command ended 0 and its runner counted 2 failed)"
    assert describe({**HIDDEN, "counts": {"passed": 1, "failed": 2}}) == "fail (2 failed)"


def test_gates_that_ended_as_recorded_are_no_change():
    assert changes({"suite": GREEN}, {"suite": dict(GREEN)}) == []
    assert changes({"suite": RED}, {"suite": dict(RED, summary="other words")}) == []
    assert changes({"suite": GONE}, {"suite": dict(GONE)}) == []


def test_a_gate_that_turned_red_or_green_is_a_change():
    assert changes({"suite": GREEN}, {"suite": RED}) == \
        ["gate suite: pass → fail (1 failed, 22 errors)"]
    assert changes({"suite": RED}, {"suite": GREEN}) == \
        ["gate suite: fail (1 failed, 22 errors) → pass"]
    assert changes({"suite": GREEN}, {"suite": GONE}) == \
        ["gate suite: pass → could not start (exit 127)"]


def test_a_red_gate_that_fails_differently_is_a_change():
    """A standing `fail` stays quiet; a new failure under it does not."""
    worse = dict(RED, counts={"passed": 527, "failed": 3, "errors": 22})
    assert changes({"suite": RED}, {"suite": worse}) == \
        ["gate suite: fail (1 failed, 22 errors) → fail (3 failed, 22 errors)"]


def test_a_passing_gate_is_not_read_for_its_counts():
    """A type checker at its baseline passes with 36 errors one night and 35 the next."""
    types = {"result": "pass", "exit_code": 0, "counts": {"errors": 36}}
    assert changes({"types": types}, {"types": dict(types, counts={"errors": 35})}) == []


def test_a_gate_the_profile_added_is_a_change_and_one_it_dropped_is_not():
    assert changes({}, {"lint": GREEN}) == ["gate lint was not in the record and ended pass"]
    assert changes({"suite": GREEN, "web": RED}, {"suite": GREEN}) == []


def test_a_count_that_is_not_a_number_is_left_out_and_the_others_still_compared():
    """A record edited by hand, or a dialect no parser knew, can hold a count that is not a
    number. That count is left out of the comparison, and the counts that are numbers are
    still compared."""
    for odd in ("n/a", [1]):            # int() refuses them: ValueError, then TypeError
        before = dict(RED, counts={"failed": odd, "errors": 22})
        assert changes({"suite": before}, {"suite": dict(RED, counts={"errors": 22})}) == []
        assert changes({"suite": before}, {"suite": dict(RED, counts={"errors": 23})}) == \
            [f"gate suite: fail ({odd} failed, 22 errors) → fail (23 errors)"]


def test_a_fresh_entry_that_is_not_a_gate_is_passed_over_and_the_rest_still_compared():
    assert changes({"lint": GREEN, "suite": GREEN}, {"lint": "pass", "suite": RED}) == \
        ["gate suite: pass → fail (1 failed, 22 errors)"]


def test_failing_names_each_red_gate_with_its_own_summary():
    gates = {"suite": RED, "lint": GREEN, "web": dict(RED, summary="\x1b[31m2 failed\x1b[39m"),
             "box": GONE, "bare": {"result": "fail", "exit_code": 2}}
    assert failing(gates) == [
        "bare: fail (exit 2)",
        "box: could not start (exit 127) — sh: pytest: command not found",
        "suite: 1 failed, 529 passed, 22 errors in 5.45s",
        "web: 2 failed",
    ]
    assert failing({"suite": GREEN}) == [] and failing({}) == [] and failing(None) == []
    # a red suite and a green one after it: the summary is the green one's
    assert failing({"suite": HIDDEN}) == [
        "suite: fail (the command ended 0 and its runner counted 2 failed) — 9 passed in 0.1s"]
    assert failing({"suite": {**HIDDEN, "counts": {"failed": 2}, "summary": "2 failed in 0.1s"}}) == [
        "suite: 2 failed in 0.1s"]


def test_plain_strips_colour_and_folds_lines():
    assert plain("\x1b[2m Tests \x1b[22m\n  40 passed ") == "Tests 40 passed"
