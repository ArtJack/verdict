"""A paid run's bill, read by verdict-run once the session is over (0.96.2, sb 261).

Second-brain run 16 (2026-11-21) was a paid Opus gate, about $3.64 at list price, and its row
in usage.jsonl said "no transcript could be read … Unknown, not zero": the tester ran the
harness by its path, inside its own sandbox, and that sandbox refuses every read of
CLAUDE_CONFIG_DIR, where the transcript was. verdict-run names each session it launches and
reads the transcripts itself, outside the box, once the sessions are over.
"""
import json
import os
import subprocess
import sys
import uuid

from test_runner import HARNESS, RUNNER, write_stub
from verdict_mcp.runner_bill import fill_bill, new_session, session_flags
from verdict_mcp.runner_limits import refusal


def _assistant(request, model="claude-opus-5-5", out=1000, cache_read=50_000, at="2026-12-08T01:00:00Z"):
    return {"type": "assistant", "timestamp": at, "requestId": request,
            "message": {"model": model, "usage": {"input_tokens": 10, "output_tokens": out,
                                                  "cache_creation_input_tokens": 100,
                                                  "cache_read_input_tokens": cache_read}}}


def _transcript(config_dir, session, records, agent=None):
    """A session's transcript where the CLI keeps it: `<config>/projects/<key>/<id>.jsonl`, or a
    subagent's beside it under `<id>/subagents/`."""
    base = config_dir / "projects" / "-tmp-repo"
    path = base / session / "subagents" / f"{agent}.jsonl" if agent else base / f"{session}.jsonl"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("".join(json.dumps(r) + "\n" for r in records), encoding="utf-8")


UNKNOWN = {"model": "opus", "note": "no transcript could be read for this run — outside Claude Code, "
           "another machine, or a cleaned home. Unknown, not zero", "run_type": "delta",
           "timestamp_utc": "2026-12-08T01:10:00Z", "usage": None}


def _usage_file(qa_root, *rows):
    qa_root.mkdir(parents=True, exist_ok=True)
    lines = [json.dumps(r, sort_keys=True) for r in rows]
    (qa_root / "usage.jsonl").write_text("\n".join(lines) + "\n", encoding="utf-8")
    return lines


def _rows(qa_root):
    return [json.loads(line) for line in (qa_root / "usage.jsonl").read_text(encoding="utf-8").splitlines()]


# ── naming the session ────────────────────────────────────────────────────

def test_every_launch_gets_a_fresh_id_unless_the_operator_chose_the_session():
    first, second = new_session([]), new_session(["--max-budget-usd", "5"])
    assert str(uuid.UUID(first)) == first and first != second
    for own in (["--resume", "abc"], ["-r"], ["--continue"], ["-c"], ["--session-id=abc"],
                ["--fork-session"]):
        assert new_session(own) is None, own
    sessions = []
    flags = session_flags([], sessions)
    assert flags == ["--session-id", sessions[0]] and len(sessions) == 1
    assert session_flags([], sessions, named=False) == [] and len(sessions) == 1
    assert session_flags(["--resume", "abc"], sessions) == [] and len(sessions) == 1


def test_a_cli_that_does_not_know_the_session_flag_runs_the_session_unnamed(capsys):
    refused = "error: unknown option '--session-id'\n"
    assert refusal(1, refused, ["--agent", "verdict"], True) == (["--agent", "verdict"], False)
    assert "does not know --session-id" in capsys.readouterr().err
    assert refusal(1, "error: unknown option '--agent'", ["--agent", "verdict"], True) == ([], True)
    # Only what this runner added: an operator's own --session-id refused is an attempt.
    assert refusal(1, refused, ["--agent", "verdict"], False) is None
    assert refusal(0, refused, ["--agent", "verdict"], True) is None, "exit 0 refused nothing"


# ── filling the row ───────────────────────────────────────────────────────

def test_the_unknown_row_is_filled_from_every_transcript_of_every_session(tmp_path):
    config, qa_root = tmp_path / "config", tmp_path / "qa"
    lost, kept = str(uuid.uuid4()), str(uuid.uuid4())
    # The first attempt wrote no state and was paid for all the same.
    _transcript(config, lost, [_assistant("r0", out=500, cache_read=10_000)])
    # The second: a request written twice as it streamed, a synthetic turn, and a subagent.
    _transcript(config, kept, [_assistant("r1"), _assistant("r1"), _assistant("r2"),
                               _assistant("r9", model="<synthetic>", out=0, cache_read=0)])
    _transcript(config, kept, [_assistant("r3", model="claude-haiku-5-5", out=200)], agent="agent-a1")
    lines = _usage_file(qa_root, {**UNKNOWN, "run_number": 3},
                        {**UNKNOWN, "run_number": 4})
    line = fill_bill(qa_root, 3, [lost, kept], config)
    rows = _rows(qa_root)
    assert (qa_root / "usage.jsonl").read_text(encoding="utf-8").splitlines()[0] == lines[0], \
        "a row from before this invocation is not touched"
    bill = rows[1]["usage"]
    assert bill["requests"] == 5 and bill["sessions"] == 2 and bill["files"] == 3
    assert bill["output_tokens"] == 500 + 1000 + 1000 + 0 + 200
    assert bill["cache_read_input_tokens"] == 10_000 + 50_000 + 50_000 + 50_000
    assert bill["model"] == "claude-opus-5-5"
    assert bill["models"] == {"claude-opus-5-5": 3, "claude-haiku-5-5": 1}
    assert rows[1]["note"].startswith("measured by verdict-run once the session was over, from 2 of 2")
    assert rows[1]["model"] == "opus" and rows[1]["run_number"] == 4, "the rest of the row stands"
    assert line == "run 4's bill was read from its session once it ended — 2k out · 160k cache read · 5 requests"
    assert not (qa_root / "usage.jsonl.tmp").exists()


def test_a_row_the_run_measured_itself_and_rows_of_another_engine_are_left_alone(tmp_path):
    config, qa_root = tmp_path / "config", tmp_path / "qa"
    session = str(uuid.uuid4())
    _transcript(config, session, [_assistant("r1")])
    measured = {**UNKNOWN, "run_number": 4, "usage": {"requests": 7, "output_tokens": 1}}
    local = {**UNKNOWN, "run_number": 5, "engine": "verdict-local"}
    sweep = {**UNKNOWN, "run_number": 6, "run_type": "sweep"}
    before = _usage_file(qa_root, measured, local, sweep)
    assert fill_bill(qa_root, 3, [session], config) is None
    assert (qa_root / "usage.jsonl").read_text(encoding="utf-8").splitlines() == before


def test_nothing_is_written_when_no_transcript_can_be_read(tmp_path):
    qa_root = tmp_path / "qa"
    before = _usage_file(qa_root, {**UNKNOWN, "run_number": 4})
    assert fill_bill(qa_root, 3, [str(uuid.uuid4())], tmp_path / "config") is None
    assert fill_bill(qa_root, 3, [], tmp_path / "config") is None
    assert (qa_root / "usage.jsonl").read_text(encoding="utf-8").splitlines() == before
    assert _rows(qa_root)[0]["note"].endswith("Unknown, not zero"), "unknown stays unknown, not zero"


def test_a_line_that_is_not_json_is_passed_over_and_written_back_as_it_was(tmp_path):
    """A crash can cut a line short. The scan reads past it to the row this run left
    unknown and fills that row. The torn line is written back unchanged."""
    config, qa_root = tmp_path / "config", tmp_path / "qa"
    session = str(uuid.uuid4())
    _transcript(config, session, [_assistant("r1")])
    torn = '{"run_number": 2, "usage": {"requ'
    qa_root.mkdir()
    (qa_root / "usage.jsonl").write_text(
        torn + "\n" + json.dumps({**UNKNOWN, "run_number": 4}, sort_keys=True) + "\n", encoding="utf-8")
    line = fill_bill(qa_root, 3, [session], config)
    assert line is not None and line.startswith("run 4's bill was read from its session"), line
    written = (qa_root / "usage.jsonl").read_text(encoding="utf-8").splitlines()
    assert written[0] == torn and json.loads(written[1])["usage"]["requests"] == 1


def test_a_root_with_no_usage_file_has_no_row_to_fill_and_none_is_made(tmp_path):
    """The run never wrote its usage line, or its QA root at all: there is no row to fill,
    and none is created to hold the bill."""
    config, qa_root = tmp_path / "config", tmp_path / "qa"
    session = str(uuid.uuid4())
    _transcript(config, session, [_assistant("r1")])
    qa_root.mkdir()
    assert fill_bill(qa_root, 3, [session], config) is None
    assert list(qa_root.iterdir()) == []
    assert fill_bill(tmp_path / "never", 3, [session], config) is None
    assert not (tmp_path / "never").exists()


def test_one_unreadable_session_of_two_is_said_in_the_note(tmp_path):
    config, qa_root = tmp_path / "config", tmp_path / "qa"
    session = str(uuid.uuid4())
    _transcript(config, session, [_assistant("r1")])
    _usage_file(qa_root, {**UNKNOWN, "run_number": 4})
    fill_bill(qa_root, 3, [str(uuid.uuid4()), session], config)
    assert "from 1 of 2 launched session(s)" in _rows(qa_root)[0]["note"]


def test_a_file_that_cannot_be_rewritten_is_said_not_hidden(tmp_path):
    config, qa_root = tmp_path / "config", tmp_path / "qa"
    session = str(uuid.uuid4())
    _transcript(config, session, [_assistant("r1")])
    _usage_file(qa_root, {**UNKNOWN, "run_number": 4})
    (qa_root / "usage.jsonl.tmp").mkdir()            # the scratch name is taken by a directory
    line = fill_bill(qa_root, 3, [session], config)
    assert line.startswith("the run's bill could not be filled in from its session")
    assert _rows(qa_root)[0]["usage"] is None


# ── end to end: the tester's finalize cannot read the transcript, the runner can ──

PAID_RUN = f'''
import json, os, subprocess, sys
from pathlib import Path
session = sys.argv[sys.argv.index("--session-id") + 1]
# The transcript, where the CLI writes it — and where the tester's sandbox cannot look.
base = Path(os.environ["CLAUDE_CONFIG_DIR"]) / "projects" / "-the-repo"
base.mkdir(parents=True, exist_ok=True)
usage = {{"input_tokens": 3, "output_tokens": 2000, "cache_creation_input_tokens": 0,
          "cache_read_input_tokens": 90000}}
(base / (session + ".jsonl")).write_text("".join(json.dumps(
    {{"type": "assistant", "requestId": r, "timestamp": "2026-12-08T01:00:00Z",
      "message": {{"model": "claude-opus-5-5", "usage": usage}}}}) + "\\n" for r in ("q1", "q2")),
    encoding="utf-8")
qa_root = Path(os.environ["VERDICT_HOME"]) / "widget"
qa_root.mkdir(parents=True, exist_ok=True)
subprocess.run([sys.executable, r"{HARNESS}", "facts", "--repo", ".", "--qa-root", str(qa_root)],
               check=True, capture_output=True)
judgment = {{"verdict": "pass with risks", "release_blockers": [], "not_tested": ["x"],
            "isolation_check": {{"result": "pass"}}, "topic": "paid", "findings": []}}
(qa_root / "judgment.json").write_text(json.dumps(judgment), encoding="utf-8")
subprocess.run([sys.executable, r"{HARNESS}", "finalize", "--qa-root", str(qa_root),
                "--judgment", str(qa_root / "judgment.json")], check=True, capture_output=True)
print("handoff: pass with risks")
'''


def test_a_paid_runs_bill_reaches_the_record_when_finalize_could_not_read_it(tmp_path):
    repo = tmp_path / "Widget"
    repo.mkdir()
    for args in (["init", "-qb", "main"], ["config", "user.email", "t@t"], ["config", "user.name", "t"]):
        subprocess.run(["git", *args], cwd=repo, check=True, capture_output=True)
    (repo / "a.py").write_text("x = 1\n", encoding="utf-8")
    subprocess.run(["git", "add", "-A"], cwd=repo, check=True, capture_output=True)
    subprocess.run(["git", "commit", "-qm", "first"], cwd=repo, check=True, capture_output=True)
    stub = write_stub(tmp_path, PAID_RUN, name="paid")
    # No session id reaches the tester's harness: the marker names none, and finalize
    # records the bill as unknown — the shape run 16 left.
    env = {k: v for k, v in os.environ.items()
           if not k.startswith("VERDICT_") and k not in ("CLAUDE_CODE_SESSION_ID", "CLAUDE_CONFIG_DIR")}
    env.update(VERDICT_HOME=str(tmp_path / "home"), CLAUDE_CONFIG_DIR=str(tmp_path / "config"))
    proc = subprocess.run([sys.executable, str(RUNNER), "--repo", str(repo), "--claude-cmd", str(stub),
                           "--model", "opus", "--", "--max-budget-usd", "5"],
                          capture_output=True, text=True, encoding="utf-8", env=env)
    assert proc.returncode == 0, proc.stdout + proc.stderr
    (row,) = _rows(tmp_path / "home" / "widget")
    assert row["usage"]["requests"] == 2 and row["usage"]["output_tokens"] == 4000, row
    assert row["usage"]["model"] == "claude-opus-5-5"
    assert row["note"].startswith("measured by verdict-run once the session was over")
    assert "verdict-run: run 1's bill was read from its session once it ended — 4k out" in proc.stdout
    assert "verdict-run: run bill — 2 request(s), 4,000 output and 180,000 cache-read token(s), " \
           "about $0.12 at list price" in proc.stdout
