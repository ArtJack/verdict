"""The Python a project's own gate runs: named by the command, or by the tool that starts it.

Split out of local_env.py as a pure move: every block below is byte-identical to what it was
there, and local_env.py imports back what its callers use. It stands apart so that what replays a
proof can ask it too, without the local tier that local_env.py loads.
"""
from __future__ import annotations

import os
import re
import shlex
import shutil
import subprocess
import sys
from pathlib import Path

try:
    from . import sandbox
except ImportError:  # executed as a bare script
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import sandbox

_ENV_ASSIGN = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*=")


_PYTHON_NAME = re.compile(r"^(?:python|pypy)[0-9.]*w?(?:\.exe)?$")


_PY_TOOLS = frozenset({"pytest", "py.test", "coverage", "pytest.exe", "coverage.exe"})


_RUNNERS = frozenset({"uv", "poetry", "pipenv", "pdm", "hatch", "rye"})


_RUNNER_PYTHON: dict = {}           # (runner, repo) → what `<runner> run python` is, or None


RUNNER_TIMEOUT_S = 30


def interpreter_of(command: str, repo=None) -> str | None:
    """The python the project's own gate runs — or None when the gate runs none.

    A probe run with a different interpreter is measuring a different environment.
    Measured 2026-10-02 (audit O-D-11): only a token ending in `python` was recognised, so
    `uv run pytest`, `.venv/bin/pytest` and `npm test` all fell back to Verdict's own
    interpreter, every probe died on the first third-party import, and the run reported
    "probe failed on the original" as the model's failure to prove. Now `<dir>/bin/pytest`
    is `<dir>/bin/python`; `uv run …` (poetry, pipenv, pdm, hatch and rye the same) is asked
    once what it runs; a bare `pytest` or `python` is looked up on PATH; and a gate with no
    Python in it — `npm test`, `go test`, `cargo test` — is None, so the caller says proving
    is off instead of importing the project with the wrong interpreter.
    """
    tokens = _gate_tokens(command)
    for i, token in enumerate(tokens):
        if _ENV_ASSIGN.match(token):
            continue
        head, _, name = token.replace("\\", "/").rpartition("/")
        low = name.lower()
        if _PYTHON_NAME.match(low):
            return token if head else shutil.which(token)
        if low in _PY_TOOLS:
            found = token if head else shutil.which(token)
            return _python_beside(found) if found else None
        if low in _RUNNERS and tokens[i + 1:i + 2] == ["run"]:
            return runner_python(token, repo)
    return None


def _gate_tokens(command: str, windows: bool | None = None) -> list:
    """A gate command as words, a quoted path kept whole on either platform.

    On Windows this was `command.split()`: `"C:\\Program Files\\Python312\\python.exe" -m
    pytest` came apart at the space, no token ended in `python`, and the lookup fell
    through to whatever `pytest` was on PATH — Verdict's own, again (found by the first
    Windows CI run of 0.90.3). shlex's non-POSIX mode keeps a path's backslashes; it also
    keeps the quotes on a token, which come off here.
    """
    windows = (os.name == "nt") if windows is None else windows
    try:
        if not windows:
            return shlex.split(command)
        return [t[1:-1] if len(t) >= 2 and t[0] == t[-1] and t[0] in "\"'" else t
                for t in shlex.split(command, posix=False)]
    except ValueError:
        return command.split()


def _python_beside(tool: str) -> str:
    """`<dir>/bin/pytest` → `<dir>/bin/python`; `Scripts/pytest.exe` → `Scripts/python.exe`."""
    head, _, name = tool.replace("\\", "/").rpartition("/")
    python = "python.exe" if name.lower().endswith(".exe") else "python"
    return f"{head}/{python}" if head else python


def runner_python(runner: str, repo) -> str | None:
    """What `<runner> run python` actually is, asked once per repository and remembered:
    the project's interpreter, not Verdict's, and it does not change within a run. A
    runner that cannot answer — not installed, no project, thirty seconds gone — is None,
    said on stderr, and the caller records that proving is off."""
    key = (runner, str(repo) if repo else "")
    if key not in _RUNNER_PYTHON:
        found, why = None, None
        try:
            # `uv run` syncs the project first, and a sync builds it: the build backend is the
            # project's code, so the question goes in the box like every other run of it.
            proc = sandbox.run(
                [runner, "run", "python", "-c", "import sys; print(sys.executable)"],
                cwd=str(repo) if repo else None, writable=[repo] if repo else [],
                timeout=RUNNER_TIMEOUT_S)
            if proc.returncode == 0 and proc.stdout.strip():
                found = proc.stdout.strip().splitlines()[-1].strip()
            else:
                why = (proc.stderr.strip().splitlines() or [f"exit {proc.returncode}"])[-1][:160]
        except (OSError, subprocess.SubprocessError) as exc:
            why = str(exc)[:160]
        if not found:
            print(f"verdict-local: `{runner} run python` could not name the gate's interpreter "
                  f"({why}) — proving is disabled", file=sys.stderr)
        _RUNNER_PYTHON[key] = found
    return _RUNNER_PYTHON[key]
