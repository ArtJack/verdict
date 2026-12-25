"""Fixtures shared by the harness tests and the run-chain tests.

They lived in test_harness.py and were imported by name, which made every test
signature a redefinition of an imported symbol — noisy to lint and fragile to
read. A conftest is where pytest looks anyway.
"""

import subprocess

import pytest


@pytest.fixture(autouse=True)
def _no_ambient_session(monkeypatch):
    """The suite runs as CI runs it: outside any Claude Code session. Run from inside one,
    `CLAUDE_CODE_SESSION_ID` led the bill to the developer's own transcript, and a session
    that had answered on two models made the one-model rule block the finalize tests
    (2026-10-14). A test that needs a session sets its own.

    Nor inside a run: `verdict-run` exports the gate's range, its premeasured head, its own
    name, its record's folder, the assertion-gap default and the strict guards, and a tester that
    ran this suite from its own shell went red on the range alone (VERDICT-F-93). `VERDICT_HOME` stays: a run points
    it at a scratch root, and a test that forgot its own would otherwise reach the record."""
    for name in ("CLAUDE_CODE_SESSION_ID", "CLAUDE_CONFIG_DIR", "VERDICT_MODEL",
                 "VERDICT_LOCAL_MODEL", "VERDICT_SANDBOX", "VERDICT_OUTER_BOX",
                 "VERDICT_RANGE", "VERDICT_FACTS_PREMEASURED", "VERDICT_LAUNCH",
                 "VERDICT_REPO", "VERDICT_QA_ROOT",
                 "VERDICT_ASSERTION_GAPS", "VERDICT_STRICT"):
        monkeypatch.delenv(name, raising=False)


@pytest.fixture(autouse=True)
def _default_box():
    """The box target code runs in (`sandbox.py`) is set per process by whichever entry point
    read a profile last. A test whose profile said `sandbox: off` must not leave the next test
    running without it, so every test starts from the default and leaves it there."""
    try:
        from verdict_mcp import sandbox
    except ImportError:   # the hooks-floor job runs its tests with no project installed
        yield
        return
    sandbox.configure(None)
    yield
    sandbox.configure(None)


def git(args, cwd):
    subprocess.run(["git", "-c", "user.email=t@t", "-c", "user.name=t", *args],
                   cwd=cwd, check=True, capture_output=True)


@pytest.fixture()
def repo(tmp_path):
    r = tmp_path / "Widget"
    r.mkdir()
    git(["init", "-qb", "main"], r)
    (r / "a.py").write_text("x = 1\n", encoding="utf-8")
    git(["add", "-A"], r)
    git(["commit", "-qm", "first"], r)
    return r


@pytest.fixture()
def qa_root(tmp_path):
    root = tmp_path / "qa"
    (root / "reports").mkdir(parents=True)
    (root / "reports" / "r.md").write_text("# report", encoding="utf-8")
    return root


def judgment(**over):
    j = {
        "report": "reports/r.md",
        "isolation_check": {"result": "pass"},
        "verdict": "pass with risks",
        "release_blockers": [],
        "not_tested": ["concurrency"],
        "findings": [{
            "id": "W-F-1", "title": "off-by-one at line 42", "severity": "Major",
            "priority": "P1", "status": "open", "failure_classification": "REAL_DEFECT",
            "confidence": "proven", "evidence": ["a.py:42 the guard"]}],
    }
    j.update(over)
    return j
