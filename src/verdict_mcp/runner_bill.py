"""A headless run's bill, read by verdict-run once the session is over (0.96.2).

`verdict-finalize` measures what a run spent from the session's own transcript
(`finalize_bill._measure_bill`). Inside the tester's sandbox (`runner_provision.tester_sandbox`,
0.94.0) it cannot: the sandbox refuses every read of `CLAUDE_CONFIG_DIR`, because the login
lives there, and the transcripts live there too. The harness runs outside that sandbox only
when the tester calls it by name; called by its path, or behind a pipe, it runs inside, and
its row in usage.jsonl said "no transcript could be read … Unknown, not zero". Second-brain
run 16 (2026-11-21) was a paid Opus gate of about $3.64 at list price, recorded as unknown
(sb 261).

verdict-run is outside every box and launches each session under an id it chooses. When the
sessions are over it reads every transcript of those ids — the main thread's and each
subagent's — and fills the row the run left unknown. A row the run measured itself stays as
it is.
"""
from __future__ import annotations

import json
import os
import sys
import uuid
from pathlib import Path

try:
    from .usage import add, brief, run_usage
except ImportError:  # executed as a bare script
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from usage import add, brief, run_usage


USAGE_FILE = "usage.jsonl"          # the file `finalize_bill._record_bill` writes

# The operator's own choice of session, passed after `--`: the session is then theirs to name.
OWN_SESSION_FLAGS = ("--session-id", "--resume", "-r", "--continue", "-c", "--fork-session")


def new_session(passthrough) -> str | None:
    """A fresh id for one launch, or None when the operator's flags choose the session."""
    for arg in passthrough or []:
        if any(arg == flag or arg.startswith(flag + "=") for flag in OWN_SESSION_FLAGS):
            return None
    return str(uuid.uuid4())


def session_flags(passthrough, sessions: list, named: bool = True) -> list:
    """`--session-id <a fresh id>` for one launch, the id kept in `sessions` → the flags, or []
    when the operator's own flags choose the session or the CLI does not know the flag."""
    session = new_session(passthrough) if named else None
    if session is None:
        return []
    sessions.append(session)
    return ["--session-id", session]


def _sum(bill: dict | None, measured: dict) -> dict:
    """Two sessions' bills as one: tokens and requests add, and so do the models' counts."""
    if bill is None:
        return dict(measured)
    out = add(bill, measured)
    models = dict(bill.get("models") or {})
    for name, count in (measured.get("models") or {}).items():
        models[name] = models.get(name, 0) + count
    out["models"] = models
    if models:
        out["model"] = max(models, key=models.get)
    if "model_wall_s" in bill or "model_wall_s" in measured:
        out["model_wall_s"] = int(bill.get("model_wall_s") or 0) + int(measured.get("model_wall_s") or 0)
    return out


def _unknown_row(lines: list, before: int):
    """(index, row) of the latest row above run `before` whose usage the run could not read."""
    found = None
    for i, line in enumerate(lines):
        try:
            row = json.loads(line)
        except json.JSONDecodeError:
            continue
        if (isinstance(row, dict) and isinstance(row.get("run_number"), int)
                and not isinstance(row["run_number"], bool) and row["run_number"] > before
                and row.get("usage") is None and not row.get("engine")
                and row.get("run_type") != "sweep"):
            found = (i, row)
    return found


def fill_bill(qa_root, before: int, sessions, config_dir=None) -> str | None:
    """Fill the usage the run left unknown → a line for the operator, or None.

    The row is the latest one this invocation wrote (run number above `before`) whose usage
    is null. The bill is every session the invocation launched, summed: an attempt that wrote
    no state was paid for all the same. Nothing is written when no transcript can be read, or
    when the run measured its own bill. Never raises: the state is already on disk, and a bill
    that cannot be filled says so rather than looking like a run that cost nothing."""
    sessions = list(sessions or [])
    if not sessions:
        return None
    try:
        bill, read = None, 0
        for session in sessions:
            measured = run_usage(session, config_dir=config_dir, whole_session=True)
            if measured:
                bill, read = _sum(bill, measured), read + 1
        if bill is None:
            return None
        path = Path(qa_root) / USAGE_FILE
        if not path.is_file():
            return None
        lines = path.read_text(encoding="utf-8").splitlines()
        found = _unknown_row(lines, before)
        if found is None:
            return None
        i, row = found
        bill["sessions"] = read
        row["usage"] = bill
        row["note"] = (f"measured by verdict-run once the session was over, from {read} of "
                       f"{len(sessions)} launched session(s) — the main thread and every subagent, "
                       "the closing handoff included: verdict-finalize could not read the "
                       "transcript where it ran")
        lines[i] = json.dumps(row, sort_keys=True)
        scratch = path.with_name(path.name + ".tmp")
        scratch.write_text("\n".join(lines) + "\n", encoding="utf-8")
        os.replace(scratch, path)
        return f"run {row['run_number']}'s bill was read from its session once it ended — {brief(bill)}"
    except Exception as exc:        # noqa: BLE001 — see the docstring
        return (f"the run's bill could not be filled in from its session ({type(exc).__name__}: "
                f"{exc}); usage.jsonl is as the run left it")


def settle_bill(qa_root, before: int, sessions, config_dir=None) -> None:
    """`fill_bill`, said on stdout when it did or could not do something."""
    line = fill_bill(qa_root, before, sessions, config_dir)
    if line:
        print(f"verdict-run: {line}")
