"""A gate that turns red, or green again, is news, whatever verdict stands over it.

Sales' run 75, 2026-12-05: a test with a date built in expired and the suite went red on main.
The verdict had been `fail` since September, no finding moved, and the night said "no news".
"""

import json

import pytest

from conftest import git, judgment
from verdict_mcp.gate import evaluate, news_line, news_of
from verdict_mcp.gate_outcome import how_gates_ended, news
from verdict_mcp.harness import facts_main, finalize_main
from verdict_mcp.state import history_row

GREEN = {"result": "pass", "exit_code": 0, "counts": {"passed": 7447}}
RED = {"result": "fail", "exit_code": 1, "counts": {"passed": 7446, "failed": 1},
       "summary": "1 failed, 7446 passed in 300.1s",
       "failures": {"tests": ["tests/test_labels.py::test_the_label"], "tests_total": 1, "errors": []}}
UNSTARTED = {"result": "unavailable", "exit_code": 127, "unavailable": "the command could not start"}


def standing(gates, before):
    """A run under a standing `fail` in which no finding moved; `before` are the last run's gates."""
    state = {"run_number": 75, "verdict": "fail", "release_blockers": [], "gates": gates,
             "last_run": {"gates_before": how_gates_ended(before)}}
    rows = [{"run_number": 74, "verdict": "fail"}, {"run_number": 75, "verdict": "fail"}]
    said = news_of(state, [{"id": "F-1", "severity": "Critical", "status": "open", "delta": "STILL_OPEN"}],
                   rows, [])
    return said, news_line({"verdict": "fail", "news": said})


def test_a_suite_that_turns_red_under_a_standing_fail_is_news():
    said, line = standing({"suite": RED}, {"suite": GREEN})
    assert said["any"] is True
    assert line == "news — gate suite: pass → fail (1 failed): tests/test_labels.py::test_the_label"


def test_a_suite_that_is_green_again_is_news_too():
    said, line = standing({"suite": GREEN}, {"suite": RED})
    assert said["any"] is True and line == "news — gate suite: fail (1 failed) → pass"


@pytest.mark.parametrize("now, was, heard", [
    (RED, RED, False),                                                     # the second red night
    ({**RED, "counts": {"failed": 5}}, RED, True),                         # and it got worse
    (GREEN, GREEN, False),
    ({**GREEN, "counts": {"passed": 3, "errors": 36}}, {**GREEN, "counts": {"errors": 37}}, False),
    (UNSTARTED, GREEN, True),
    (UNSTARTED, UNSTARTED, False),
    (GREEN, None, False),                                                  # a new gate that passes
    (RED, None, True),
])
def test_only_a_gate_that_ended_otherwise_is_news(now, was, heard):
    said, line = standing({"suite": now}, {"suite": was} if was else {"lint": GREEN})
    assert said["any"] is heard, line
    if not heard and now["result"] != "pass":
        assert "still not green: suite: " in line, "a standing red gate is still said, quietly"


def test_many_failing_tests_are_named_three_at_a_time():
    many = {**RED, "counts": {"failed": 9},
            "failures": {"tests": [f"t.py::t{n}" for n in range(9)], "tests_total": 9}}
    (line,) = news({"suite": {"result": "pass"}}, {"suite": many})
    assert line == "gate suite: pass → fail (9 failed): t.py::t0, t.py::t1, t.py::t2 and 6 more"


def test_a_first_run_has_nothing_to_compare():
    assert news(None, {"suite": RED}) == [] == news({}, {}) == news({}, None)
    assert news({}, {"suite": {"result": "fail", "exit_code": 2}}) == [
        "gate suite was not in the record and ended fail (exit 2)"], "the run before ran no gate"


def test_a_night_says_it_end_to_end(repo, qa_root):
    """The same verdict two nights running, and the suite breaks in between."""
    for text, name in (("passed", "a"), ("failed", "b")):
        (repo / f"{name}.md").write_text(name, encoding="utf-8")
        git(["add", "-A"], repo)
        git(["commit", "-qm", name], repo)
        gate = f"suite=echo '1 {text} in 0.1s'" + ("; exit 1" if text == "failed" else "")
        assert facts_main(["--repo", str(repo), "--qa-root", str(qa_root), "--gate", gate]) == 0
        (qa_root / "judgment.json").write_text(json.dumps(judgment(
            verdict="fail", findings=[] if name == "b" else judgment()["findings"],
            still_open=["W-F-1"] if name == "b" else [])), encoding="utf-8")
        assert finalize_main(["--qa-root", str(qa_root), "--judgment", str(qa_root / "judgment.json")]) == 0
    r = evaluate(str(qa_root), fail_on="fail", max_age_hours=None, min_run_number=None)
    assert r["news"]["any"] is True and news_line(r) == "news — gate suite: pass → fail (1 failed)"
    state = json.loads((qa_root / "state.json").read_text(encoding="utf-8"))
    assert state["last_run"]["gates_before"] == {"suite": {"result": "pass"}}


def test_the_signed_line_of_history_gains_no_key():
    """0.96.5 signs a line with every key it does not know to leave out: with one key more it called the
    record broken, and `verdict-gate --require-harness` exited 6 on a teammate's machine."""
    state = {"run_number": 3, "verdict": "pass", "gates": {"suite": {**RED, "duration_s": 3.1}},
             "last_run": {"model": "opus", "gates_before": {"suite": {"result": "pass"}}}, "run_label": "gate"}
    assert set(history_row(state, revision=1)) - {"chain"} <= {
        "run_number", "run_type", "verdict", "timestamp_utc", "git_sha", "sha_range", "git_branch", "tests",
        "findings", "quarantine", "report", "gate_durations", "run_label", "model", "revision"}
