"""A standing `fail` that red gates alone made, before the record could say so (SB-F1).

The record these replay, in shape: a model's run said `pass with risks`; the next local night
went red on a suite an environment limit broke; the night after measured the same suite green
and still wrote `fail`, because the run that went red predates `verdict_if_green`; and every
night since repeated `fail` over green gates. The history in `runs.jsonl` says what the marker
would have (`standing_lift.py`).
"""
import json
import subprocess

import pytest

from test_filed import THREE
from test_local_delta import _red_suite, delta, state_of
from test_sweep import project as night_project
from test_sweep import run as night
from verdict_mcp import small
from verdict_mcp.standing_lift import gates_only_fail, lift_due, lift_standing

LOCAL, JUDGED = "local:small-model", "judge-model"


def row(n, verdict, model=LOCAL, failed=0, blocker=0, run_type="delta", sha=None):
    by_severity = {"Major": 1, "Minor": 4, **({"Blocker": blocker} if blocker else {})}
    out = {"run_number": n, "run_type": run_type, "verdict": verdict,
           "git_sha": sha or f"{n:040x}", "tests": {"passed": 530 - failed, "failed": failed},
           "findings": {"open": sum(by_severity.values()), "open_by_severity": by_severity}}
    if model:
        out["model"] = model
    return out


def record(n, **over):
    """The record after run `n`: `fail` over green gates, no blocker, an open Major."""
    state = {"run_number": n, "verdict": "fail", "release_blockers": [],
             "gates": {"suite": {"result": "pass", "counts": {"passed": 530}}},
             "findings": [{"id": "P-F-1", "title": "a rate rounds down", "status": "open",
                           "severity": "Major", "confidence": "probable",
                           "failure_classification": "REAL_DEFECT",
                           "anchors": [{"path": "a.py", "line": 1}]}],
             "last_run": {"git_sha": f"{n:040x}", "local": {"model": "small-model"}}}
    state.update(over)
    return state


STUCK = [row(1, "pass with risks", JUDGED), row(2, "fail", failed=1), row(3, "fail")]


# ── what the history shows ────────────────────────────────────────────────────

def test_a_red_night_then_a_green_one_lifts_to_the_verdict_before_them():
    assert gates_only_fail(record(3), STUCK) == {
        "verdict": "pass with risks", "run": 2, "after": 1, "failed": 1,
        "range": f"{1:040x}..{3:040x}"}


def test_a_paid_run_that_cleared_a_red_night_is_where_the_next_one_lifts_to():
    """A judged run cleared an earlier red streak; the local night after it went red again."""
    rows = [row(1, "fail", failed=3), row(2, "pass with risks", JUDGED), row(3, "fail", failed=1)]
    assert gates_only_fail(record(3), rows)["after"] == 2


def test_the_verdict_before_is_kept_but_never_above_pass_with_risks():
    for before, lifted in (("pass", "pass with risks"), ("blocked", "blocked")):
        rows = [row(1, before, JUDGED), row(2, "fail", failed=1), row(3, "fail")]
        assert gates_only_fail(record(3), rows)["verdict"] == lifted


def test_a_sweep_that_carried_the_fail_is_part_of_it():
    rows = STUCK + [row(4, "fail", model=None, run_type="sweep")]
    assert gates_only_fail(record(4), rows)["run"] == 2


@pytest.mark.parametrize("rows,why", [
    ([row(1, "pass with risks", JUDGED), row(2, "fail", JUDGED), row(3, "fail")],
     "a model judged the fail"),
    ([row(1, "pass with risks", JUDGED), row(2, "fail", failed=1), row(3, "fail", JUDGED)],
     "a model judged the record since"),
    ([row(1, "pass with risks", JUDGED), row(2, "fail"), row(3, "fail")],
     "the run that turned it red counted no failing test"),
    ([row(1, "pass with risks", JUDGED), row(2, "fail", failed=1, blocker=1), row(3, "fail")],
     "a Blocker was open on it"),
    ([row(1, "fail", JUDGED), row(2, "fail", failed=1), row(3, "fail")],
     "never anything but fail"),
    ([row(1, "pass with risks", JUDGED), row(2, "fail", failed=1)],
     "the history ends at another run"),
    ([], "no history"),
])
def test_a_fail_the_history_does_not_show_was_made_by_red_gates_stays(rows, why):
    assert gates_only_fail(record(3), rows) is None, why


@pytest.mark.parametrize("over,why", [
    ({"release_blockers": ["P-F-1: a rate rounds down"]}, "a release blocker"),
    ({"findings": [{"id": "P-F-2", "title": "t", "status": "open", "severity": "Blocker"}]},
     "an open Blocker"),
    ({"last_run": {"local": {"held_if_green": {"was": "pass with risks"}}}},
     "the money rule held it"),
    ({"last_run": {"local": {"verdict_if_green": "fail"}}}, "the run said what it would be"),
    ({"verdict": "pass with risks"}, "not a fail"),
])
def test_a_record_that_says_why_it_fails_is_not_read_from_history(over, why):
    assert gates_only_fail(record(3, **over), STUCK) is None, why


def test_a_night_is_news_only_when_every_gate_passes(tmp_path):
    (tmp_path / "runs.jsonl").write_text("".join(json.dumps(r) + "\n" for r in STUCK),
                                         encoding="utf-8")
    green = {"suite": {"result": "pass"}, "lint": {"result": "pass"}}
    assert lift_due(record(3), tmp_path, None, green) == (
        "run 2's `fail` was made by red gates alone, before the record could say so, and every "
        "gate passes now")
    assert lift_due(record(3), tmp_path, None, {**green, "lint": {"result": "fail"}}) is None
    assert lift_due(record(3), tmp_path, None, {}) is None


# ── the money rule reads the runs the lift steps over ─────────────────────────

def _git(repo, *args):
    return subprocess.run(["git", "-c", "user.email=t@t", "-c", "user.name=t", "-C", str(repo),
                           *args], capture_output=True, text=True, check=True).stdout.strip()


def _money_history(tmp_path):
    """a.py at the run before the streak, then the red night's commit changes line 2."""
    repo = tmp_path / "repo"
    repo.mkdir()
    _git(repo, "init", "-qb", "main")
    (repo / "a.py").write_bytes(THREE)
    _git(repo, "add", "-A")
    _git(repo, "commit", "-qm", "base")
    base = _git(repo, "rev-parse", "HEAD")
    (repo / "a.py").write_bytes(THREE.replace(b"y = 2", b"y = 3"))
    _git(repo, "commit", "-qam", "the red night's change")
    head = _git(repo, "rev-parse", "HEAD")
    qa = tmp_path / "qa"
    qa.mkdir()
    rows = [row(1, "pass with risks", JUDGED, sha=base), row(2, "fail", failed=1, sha=head),
            row(3, "fail", sha=head)]
    (qa / "runs.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows), encoding="utf-8")
    return repo, qa, head


def _proven_at(line, head):
    finding = {"id": "M-F-1", "title": "a refund is paid twice", "status": "open",
               "severity": "Minor", "confidence": "proven", "failure_classification": "REAL_DEFECT",
               "anchors": [{"path": "a.py", "line": line}], "evidence": [f"a.py:{line}"]}
    return record(3, findings=[finding], last_run={"git_sha": head, "local": {}})


def test_a_proven_money_defect_the_lifted_runs_made_holds_the_fail_and_blocks(tmp_path):
    repo, qa, head = _money_history(tmp_path)
    held = lift_standing(_proven_at(2, head), qa, repo, {"risk_class": "money"})
    assert held["verdict"] is None
    assert [b.split(":")[0] for b in held["held"]] == ["M-F-1"]
    assert "the money rule holds it: M-F-1" in held["note"]


def test_a_money_defect_from_before_them_or_no_risk_class_lets_it_lift(tmp_path):
    repo, qa, head = _money_history(tmp_path)
    assert lift_standing(_proven_at(1, head), qa, repo, {"risk_class": "money"})["verdict"] \
        == "pass with risks", "line 1 was there before the red night"
    lifted = lift_standing(_proven_at(2, head), qa, repo, {})
    assert lifted["verdict"] == "pass with risks", "no risk_class, no money rule"
    assert lifted["record"] == {"from_run": 2, "after_run": 1, "to": "pass with risks"}


def test_runs_at_one_commit_made_no_change_for_the_money_rule_to_read(tmp_path):
    """The record's own shape: the red night and the green one ran on the commit the judged run
    had read, so no line is theirs."""
    repo, qa, head = _money_history(tmp_path)
    rows = [row(1, "pass with risks", JUDGED, sha=head), row(2, "fail", failed=1, sha=head),
            row(3, "fail", sha=head)]
    (qa / "runs.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows), encoding="utf-8")
    assert lift_standing(_proven_at(2, head), qa, repo, {"risk_class": "money"})["verdict"] \
        == "pass with risks"


def test_a_night_is_not_news_when_the_money_rule_would_hold_the_fail(tmp_path):
    """Else every night would run the local tier, to hold the same `fail` again."""
    repo, qa, head = _money_history(tmp_path)
    (qa / "profile.md").write_text("---\nrisk_class: money\n---\n", encoding="utf-8")
    green = {"suite": {"result": "pass"}}
    assert lift_due(_proven_at(2, head), qa, repo, green) is None
    assert lift_due(_proven_at(1, head), qa, repo, green).startswith("run 2's `fail`")


def test_under_money_a_range_that_cannot_be_read_keeps_the_fail(tmp_path):
    repo, qa, head = _money_history(tmp_path)
    rows = [row(1, "pass with risks", JUDGED, sha="0" * 40), row(2, "fail", failed=1, sha=head),
            row(3, "fail", sha=head)]
    (qa / "runs.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows), encoding="utf-8")
    held = lift_standing(_proven_at(1, head), qa, repo, {"risk_class": "money"})
    assert held["verdict"] is None and held["held"] == []
    assert "cannot be read here: the `fail` stands" in held["note"]


# ── the record, replayed through the local tier and the night ────────────────

def _stuck(monkeypatch, repo, qa):
    """Runs 2 and 3 as the code before 2026-12-09 wrote them: red, then green and still fail."""
    with monkeypatch.context() as old:
        old.setattr(small, "beneath", lambda *_: {})            # no `verdict_if_green` written
        old.setattr(small, "lift_standing", lambda *a: None)    # and no history read
        _red_suite(repo, True)
        assert delta(repo, qa) == 0
        _red_suite(repo, False)
        assert delta(repo, qa) == 0
    stuck = state_of(qa)
    assert stuck["run_number"] == 3 and stuck["verdict"] == "fail"
    assert all(g["result"] == "pass" for g in stuck["gates"].values())
    assert "verdict_if_green" not in stuck["last_run"]["local"]
    return stuck


def test_a_record_stuck_before_the_marker_lifts_on_the_next_local_night(tmp_path, monkeypatch):
    repo, _home, qa = night_project(tmp_path)          # run 1: a judgment's `pass with risks`
    _stuck(monkeypatch, repo, qa)
    subprocess.run(["git", "-c", "user.email=t@t", "-c", "user.name=t", "-C", str(repo),
                    "commit", "-q", "--allow-empty", "-m", "the next night"], check=True)
    assert delta(repo, qa) == 0
    state = state_of(qa)
    assert state["verdict"] == "pass with risks", "the gates pass, and the history says why"
    assert state["last_run"]["local"]["lifted"] == {"from_run": 2, "after_run": 1,
                                                    "to": "pass with risks"}
    assert "Run 2's `fail` was made by red gates alone (1 failing test(s))" in \
        (qa / state["last_run"]["report"]).read_text(encoding="utf-8")


def test_an_unchanged_night_over_that_record_is_news_and_no_sweep_carries_it(tmp_path,
                                                                             monkeypatch):
    repo, home, qa = night_project(tmp_path)
    _stuck(monkeypatch, repo, qa)
    proc, model_ran = night(tmp_path, repo, home, "--skip-unless-drift", "--on-drift", "none")
    assert not model_ran
    due = ("run 2's `fail` was made by red gates alone, before the record could say so, and "
           "every gate passes now")
    assert f"verdict-run: news — HEAD unchanged since run 3, and {due}" in proc.stdout, \
        proc.stdout + proc.stderr
    assert f"no sweep — {due}" in proc.stderr, "the sweep does not carry it either"
    assert proc.returncode == 5 and state_of(qa)["run_number"] == 3, proc.stderr


def test_a_lift_the_money_rule_holds_keeps_the_fail_and_its_blocker_reaches_the_record(
        tmp_path, monkeypatch):
    repo, _home, qa = night_project(tmp_path)
    _stuck(monkeypatch, repo, qa)
    line = ("PROJ-F-1: a is off by one (Major, proven, in the change; risk_class money: a proven "
            "defect blocks)")
    monkeypatch.setattr(small, "lift_standing", lambda *a: {
        "verdict": None, "held": [line], "note": "The money rule holds it."})
    subprocess.run(["git", "-c", "user.email=t@t", "-c", "user.name=t", "-C", str(repo),
                    "commit", "-q", "--allow-empty", "-m", "the next night"], check=True)
    assert delta(repo, qa) == 0
    state = state_of(qa)
    assert state["verdict"] == "fail" and line in state["release_blockers"]
    assert "lifted" not in state["last_run"]["local"]
