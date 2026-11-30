"""Branch coverage of the changed lines, and a coverage command for a profile that has none. Stdlib only.

**Branch coverage.**
- The ISTQB audit of 2026-11-29 found the gap: the coverage run read only `executed_lines` and
  `missing_lines`, so a changed `if` whose false side no test ever took read as fully covered.
- The run now measures branches (`[run] branch = True`, facts_coverage).
- `branch_lines` counts the arcs that leave a changed line: taken, and not taken.

**The suggested command.**
- The same audit found statement coverage measured in only 4 of 12 eval runs. None of the other 8 profiles
  named a `coverage_suite_cmd`, though coverage.py was installed.
- `suggested_coverage_cmd` derives one from the suite gate when coverage.py imports in that gate's
  interpreter. It runs nothing else: the agent writes it into the profile on a baseline, and the next run
  measures.
"""

from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path

try:
    from . import sandbox
except ImportError:  # executed as a bare script
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import sandbox

# The interpreter bare or double-quoted: a Windows profile quotes `"C:\...\python.exe"`, and a path
# with a space has to be quoted anywhere.
_PYTEST = re.compile(r'^(?P<py>"[^"]*python[\w.]*"|\S*python[\w.]*)\s+-m\s+pytest(?P<rest>(?:\s.*)?)$')
IMPORT_TIMEOUT_S = 30


def _arc(a, b) -> str:
    return f"{a}->{b}" if b >= 0 else f"{a}->exit"


def branch_lines(files: dict, changed: dict) -> dict:
    """The branches leaving the range's changed lines, from coverage.py's JSON.

    A branch is an arc `(from_line, to_line)` (a negative `to_line` leaves the function). It leaves a
    changed line when `from_line` is one: taken when coverage lists it in `executed_branches`, not taken
    when it lists it in `missing_branches`.

    A database measured without branches has neither key, as under pytest-cov without `--cov-branch`
    or with a project's own config that turns it off. Then the result is `unmeasured` and says why.
    It never reads as zero branches.

    Returns {status, changed_branches, changed_branches_taken, percent, per_file}, or
    {status: unmeasured, reason}.
    """
    total = taken = 0
    per_file: dict = {}
    measured = False
    for path, lines in changed.items():
        f = files.get(path) or files.get(path.replace("/", "\\"))
        if not f or ("executed_branches" not in f and "missing_branches" not in f):
            continue
        measured = True
        hit = [tuple(a) for a in f.get("executed_branches") or [] if len(a) == 2 and a[0] in lines]
        miss = [tuple(a) for a in f.get("missing_branches") or [] if len(a) == 2 and a[0] in lines]
        if not hit and not miss:
            continue
        per_file[path] = {"branches": len(hit) + len(miss), "taken": len(hit),
                          "not_taken": [_arc(a, b) for a, b in sorted(miss)][:10]}
        total += len(hit) + len(miss)
        taken += len(hit)
    if not measured:
        return {"status": "unmeasured",
                "reason": "the coverage data holds no branch arcs for the changed files: the run "
                          "measured statements only (pytest-cov needs --cov-branch, and a project "
                          "config can turn branch off)"}
    return {"status": "measured", "changed_branches": total, "changed_branches_taken": taken,
            "percent": round(100 * taken / total) if total else None, "per_file": per_file}


def suggested_coverage_cmd(repo: Path, gates) -> str | None:
    """`<python> -m coverage run -m pytest <args>` for a suite gate shaped `<python> -m pytest
    <args>`, when coverage.py imports in that interpreter; otherwise None.

    The import runs in the box, like every command of the project's (`sandbox.py`). Anything that
    stops it means no suggestion, never a guess: an error, a timeout, or no box under
    `sandbox: required`."""
    for _name, cmd in gates or []:
        m = _PYTEST.match(str(cmd).strip())
        if not m:
            continue
        # Double quotes: the gate runs under `sh` on POSIX and `cmd.exe` on Windows, and only these
        # quote in both (shlex's single quotes reached Windows' Python as code; CI, 2026-11-29).
        probe = f'{m.group("py")} -c "import coverage"'
        try:
            proc = sandbox.run(probe, cwd=str(repo), shell=True, writable=[repo], timeout=IMPORT_TIMEOUT_S)
        except (OSError, subprocess.TimeoutExpired):
            return None
        if getattr(proc, "returncode", 1) != 0:
            return None
        return f"{m.group('py')} -m coverage run -m pytest{m.group('rest')}"
    return None


def with_suggestion(coverage: dict, coverage_suite_cmd, repo: Path, gates) -> dict:
    """`coverage`, plus `suggested_coverage_suite_cmd` when nothing measured it because the profile
    names no command and the suite gate's interpreter imports coverage.py."""
    if coverage.get("status") == "unavailable" and not coverage_suite_cmd:
        hint = suggested_coverage_cmd(repo, gates)
        if hint:
            return {**coverage, "suggested_coverage_suite_cmd": hint}
    return coverage
