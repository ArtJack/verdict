"""Running a project's gates: the commands its profile names, each in the box, read for counts.

Split out of harness.py (`collect`) as a pure move, so that a night on an unchanged head can
re-run the gates alone with the code every run measures with (`gates_only`,
`verdict-facts --gates-only`).
"""
from __future__ import annotations

import shutil
import sys
import tempfile
import time
from pathlib import Path

try:
    from . import clock, sandbox
    from .exit_zero import behind_zero, green_counts
    from .facts_suite import (UNPARSEABLE, _counts, _summary_line, ran_nothing,
                              start_failure)
    from .gate_command import marked, tries, worth
    from .gate_failures import failing_ids, failures
    from .profile import sandbox_from
    from .reports import read_report
except ImportError:  # executed as a bare script
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import clock
    import sandbox
    from exit_zero import behind_zero, green_counts
    from facts_suite import (UNPARSEABLE, _counts, _summary_line, ran_nothing,
                             start_failure)
    from gate_command import marked, tries, worth
    from gate_failures import failing_ids, failures
    from profile import sandbox_from
    from reports import read_report


def run_gates(repo: Path, gates: list[tuple[str, str]], named: dict | None = None) -> tuple[dict, list]:
    """Each gate's result, keyed by name, and the test ids the first report-writing gate listed.
    `named`, when given, gets each red gate's failing tests as its runner printed them: the
    record's copy is cleaned, and cannot always be run again."""
    gate_results = {}
    report_ids: list = []
    # A gate that writes a report file (`{report}` in its command) is read
    # from the file: exact counts, per-test durations, failures with their
    # messages, the ids. The summary-line dialects are the fallback — a
    # dialect is a guess, and vitest's and jest's counted the file line.
    reports_dir = (Path(tempfile.mkdtemp(prefix="verdict-reports-"))
                   if any("{report}" in c for _, c in gates) else None)
    for name, command in gates:
        report_path = None
        rendered = command
        if reports_dir is not None and "{report}" in command:
            report_path = reports_dir / f"{name}.report"
            rendered = command.replace("{report}", str(report_path))
        said = worth(rendered, repo)                   # before the run, which may change the scripts it names
        started = time.monotonic()
        # A gate is the project's own command: target code, run in the box (`sandbox.py`).
        # A gate the profile names under `sandbox_network:` keeps the network, nothing else.
        proc = sandbox.run(marked(rendered, said[1]), cwd=repo, shell=True,
                           writable=[repo, *([reports_dir] if reports_dir else [])],
                           network=name in sandbox.current().network_gates)
        duration = round(time.monotonic() - started, 2)
        printed = tries(said[1], proc.stdout, proc.stderr)
        output = "".join(printed)
        counts, dialect = _counts(output, proc.returncode)
        report = None
        if report_path is not None:
            report, ids = read_report(report_path)
            if report.get("status") == "measured":
                counts, dialect = dict(report["counts"]), f"report/{report['format']}"
                if ids and not report_ids:
                    report_ids = ids
        not_run = start_failure(proc.returncode, output, counted=bool(counts))
        unparsed = bool(not_run) and not_run.startswith(UNPARSEABLE)
        if unparsed:    # any count is the shell quoting the line it could not parse
            counts, dialect = {}, None
        zero = behind_zero(proc.returncode, counts, dialect, printed, said, repo)
        green = proc.returncode == 0 and "exit_hidden" not in zero
        if green:
            counts, dialect = green_counts(printed, said[1], counts, dialect)
        gate_results[name] = {
            "command": command,
            "exit_code": proc.returncode,
            "result": "pass" if green else "unavailable" if not_run else "fail",
            **zero,
            **({"unavailable": (f"{not_run} — "
                                + ("the command in the profile is not one the shell can read"
                                   if unparsed else
                                   "the environment is missing something it needs")
                                + ", so nothing this gate checks was measured; it is not a "
                                "test failure")}
               if not_run else {}),
            "duration_s": duration,
            "summary": _summary_line(output),
            **({"counts": counts, "counts_dialect": dialect} if counts else
               {"counts_unparsed": "no recognised runner summary — the count-drop gate "
                                   "and the id set-diff cannot fire for this gate"}),
            **({"executed_nothing": idle} if (idle := ran_nothing(counts, dialect, output))
               else {}),
            **({"report": report} if report is not None else {}),
            # Why it went red, now or at first, read from its own output (`gate_failures.py`).
            **({"failures": found} if (proc.returncode != 0 or zero) and not not_run
               and (found := failures(output, repo)) else {}),
        }
        if named is not None and gate_results[name].get("failures"):
            named[name] = failing_ids(output)
    if reports_dir is not None:
        shutil.rmtree(reports_dir, ignore_errors=True)
    return gate_results, report_ids


def gates_only(repo: Path, qa_root: Path, gates: list[tuple[str, str]], config: dict,
               notes: list, head: str | None) -> dict:
    """The gates alone, in the box the profile sets, and nothing written in the QA root: no
    run marker, no facts.json, no finding moved aside. What a night on an unchanged head
    measures before it repeats a standing verdict (`runner_recheck.py`)."""
    sandbox.configure(sandbox.policy_from(sandbox_from(config, notes), qa_root, notes))
    results, _ = run_gates(repo, gates)
    return {"git_sha": head, "measured_at": clock.stamp(), "gates": results,
            "sandbox": sandbox.current().as_fact(),
            **({"profile_notes": list(notes)} if notes else {})}
