"""A gate that never started is not a red suite, and a verdict over it is `blocked` (VERDICT-F-93).

On 2026-12-10 a branch gate's `uv run` could not reach the package index from inside the box
and exited 2 before pytest started. The record said `suite: fail`, and the run went on to a
verdict over a suite nobody had run. Three things here: the resolver's "no network" reads as a
gate that never started; a `pass` or `pass with risks` over such a gate is `blocked`; and the
next local run lifts that block when the gate starts, because it is a measurement like any other.
"""

import json

import pytest

from conftest import git, judgment
from test_local_delta import PY, delta, project, state_of
from verdict_mcp.facts_suite import cannot_start, start_failure
from verdict_mcp.finalize_policy import gate_policy
from verdict_mcp.finalize_unstarted import RULE
from verdict_mcp.gates_run import run_gates
from verdict_mcp.harness import facts_main, finalize_main
from verdict_mcp.local_verdict import standing_verdict

# The shape of what uv printed on 2026-12-10, with a placeholder index.
UV_OFFLINE = ("error: Failed to fetch: `https://index.example/simple/pytest/`\n"
              "  Caused by: Request failed after 3 retries\n"
              "  Caused by: client error (Connect)\n"
              "  Caused by: dns error: failed to lookup address information: nodename nor "
              "servname provided, or not known\n")
OFFLINE_SCRIPT = (f"import os, sys\nif os.path.exists('OFFLINE'):\n"
                  f"    sys.stderr.write({UV_OFFLINE!r})\n    sys.exit(2)\nprint('ok')\n")


@pytest.mark.parametrize("output", [
    UV_OFFLINE,
    "npm ERR! request to https://registry.example/left-pad failed, reason: getaddrinfo "
    "ENOTFOUND registry.example\n",
    "curl: (6) Could not resolve host: registry.example\n",
    "go: downloading example.test/mod v1.0.0\ndial tcp: lookup proxy.example: no such host\n",
])
def test_a_resolver_that_cannot_reach_the_network_never_started_the_command(output):
    why = start_failure(2, output)
    assert why and "could not reach the network" in why and "exit 2" in why
    assert cannot_start(2, output)


def test_a_command_that_ran_is_judged_on_what_it_ran():
    """A suite that ran and failed a test that needed the network is red, not unstarted."""
    ran = ("FAILED test_fetch.py::test_fetch - OSError: Temporary failure in name resolution\n"
           "1 failed, 3 passed in 0.52s\n")
    assert start_failure(1, ran) is None
    assert start_failure(1, UV_OFFLINE, counted=True) is None, "a report file counted its tests"
    assert start_failure(0, UV_OFFLINE) is None, "exit 0 ran"
    assert start_failure(1, "AssertionError: 2 != 3\n") is None, "an ordinary red exit is red"
    assert start_failure(127, "") == "the command could not start (exit 127)"


def test_a_gate_whose_resolver_has_no_network_is_unavailable_not_red(tmp_path):
    (tmp_path / "resolve.py").write_text(OFFLINE_SCRIPT, encoding="utf-8")
    (tmp_path / "OFFLINE").write_text("", encoding="utf-8")
    results, _ = run_gates(tmp_path, [("suite", f"{PY} resolve.py")])
    suite = results["suite"]
    assert suite["result"] == "unavailable" and suite["exit_code"] == 2
    assert "could not reach the network" in suite["unavailable"]
    assert "it is not a test failure" in suite["unavailable"]
    assert "failures" not in suite, "nothing failed: nothing ran"


def _state(verdict, **gates):
    return {"verdict": verdict, "findings": [], "release_blockers": [],
            "gates": {"lint": {"result": "pass", "counts": {"passed": 4}}, **gates}}


IDLE = {"result": "unavailable", "exit_code": 2,
        "unavailable": "the command stopped before it ran anything (exit 2): it could not "
                       "reach the network it needs (\"failed to lookup address information\") "
                       "— the environment is missing something it needs"}


@pytest.mark.parametrize("verdict", ["pass", "pass with risks"])
def test_a_green_verdict_over_a_gate_that_never_started_is_blocked(verdict):
    state = _state(verdict, suite=IDLE)
    notes = gate_policy(state, None, judgment={"verdict": verdict})
    assert state["verdict"] == "blocked"
    rule = state["verdict_rule"]
    assert rule["rule"] == RULE and rule["was"] == verdict
    assert rule["reason"].startswith("gate suite never started: the command stopped before")
    assert "lint" not in rule["reason"], "a gate that ran is not named"
    assert any(n.startswith(f"verdict lowered from '{verdict}' to 'blocked'") for n in notes)


@pytest.mark.parametrize("verdict", ["fail", "blocked"])
def test_a_fail_or_a_block_is_left_as_it_is(verdict):
    state = _state(verdict, suite=IDLE)
    assert gate_policy(state, None, judgment={"verdict": verdict}) == []
    assert state["verdict"] == verdict and "verdict_rule" not in state


def test_gates_that_all_started_leave_the_verdict_alone():
    state = _state("pass with risks", suite={"result": "fail", "counts": {"failed": 1}})
    gate_policy(state, None, judgment={"verdict": "pass with risks"})
    assert state["verdict"] == "pass with risks" and "verdict_rule" not in state


def test_a_money_fail_stands_over_a_gate_that_never_started():
    proven = {"id": "W-F-1", "title": "refund rounds down", "severity": "Major",
              "status": "open", "confidence": "proven", "failure_classification": "REAL_DEFECT",
              "anchors": [{"path": "a.py", "line": 2}]}
    state = {**_state("pass with risks", suite=IDLE), "findings": [proven]}
    gate_policy(state, None, risk_class="money", in_change=lambda path, line: True,
                judgment={"verdict": "pass with risks"})
    assert state["verdict"] == "fail", "the defect the change made needs no suite"
    assert state["verdict_rule"]["rule"].startswith("risk_class money")


def test_finalize_records_the_block_and_the_report_says_why(repo, qa_root):
    (repo / "resolve.py").write_text(OFFLINE_SCRIPT, encoding="utf-8")
    (repo / "OFFLINE").write_text("", encoding="utf-8")
    git(["add", "-A"], repo)
    git(["commit", "-qm", "a gate that needs the network"], repo)
    (qa_root / "profile.md").write_text(
        f"---\ngates:\n  suite: {PY} resolve.py\n"
        f"  lint: {PY} -c \"print('4 passed in 0.01s')\"\n---\n\n# QA Profile — widget\n",
        encoding="utf-8")
    assert facts_main(["--repo", str(repo), "--qa-root", str(qa_root)]) == 0
    (qa_root / "judgment.json").write_text(json.dumps(judgment()), encoding="utf-8")
    assert finalize_main(["--qa-root", str(qa_root), "--judgment",
                          str(qa_root / "judgment.json")]) == 0
    state = json.loads((qa_root / "state.json").read_text(encoding="utf-8"))
    assert state["gates"]["suite"]["result"] == "unavailable"
    assert state["gates"]["lint"]["result"] == "pass", "the other gate ran: one never started"
    assert state["verdict"] == "blocked" and state["verdict_rule"]["rule"] == RULE
    report = (qa_root / state["last_run"]["report"]).read_text(encoding="utf-8")
    assert f"> Set by the harness ({RULE}): the judgment said `pass with risks`; gate suite " \
           "never started" in report


def test_the_block_a_never_started_gate_made_stands_at_the_verdict_it_blocked():
    blocked = {"verdict": "blocked", "verdict_rule": {"rule": RULE, "was": "pass with risks"}}
    assert standing_verdict(blocked) == "pass with risks"
    assert standing_verdict({"verdict": "blocked"}) == "blocked", "any other block stays"
    assert standing_verdict({"verdict": "blocked",
                             "verdict_rule": {"rule": "one model", "was": "pass"}}) == "blocked"
    assert standing_verdict({"verdict": "blocked",
                             "verdict_rule": {"rule": RULE, "was": "fail"}}) == "blocked"


def test_a_local_night_blocks_on_a_gate_that_never_started_and_lifts_when_it_starts(tmp_path):
    repo, qa = project(tmp_path)
    profile = (qa / "profile.md").read_text(encoding="utf-8")
    (qa / "profile.md").write_text(
        profile.replace("\ntest_ids_cmd:", f"\n  tool: {PY} resolve.py\ntest_ids_cmd:", 1),
        encoding="utf-8")
    (repo / "resolve.py").write_text(OFFLINE_SCRIPT, encoding="utf-8")
    (repo / "OFFLINE").write_text("", encoding="utf-8")
    git(["add", "-A"], repo)
    git(["commit", "-qm", "a tool gate that needs the network"], repo)

    assert delta(repo, qa) == 0
    state = state_of(qa)
    assert state["gates"]["suite"]["result"] == "pass"
    assert state["gates"]["tool"]["result"] == "unavailable"
    assert state["verdict"] == "blocked", "the suite counted, and a gate still never started"
    assert state["verdict_rule"] == {"rule": RULE, "was": "pass with risks",
                                     "reason": state["verdict_rule"]["reason"]}

    git(["rm", "-q", "OFFLINE"], repo)
    git(["commit", "-qm", "the network is back"], repo)
    assert delta(repo, qa) == 0
    state = state_of(qa)
    assert state["gates"]["tool"]["result"] == "pass"
    assert state["verdict"] == "pass with risks", "the gate started, and the block is lifted"
    assert "verdict_rule" not in state
    assert not any("cannot tell whether what blocked it" in n for n in state["not_tested"])

