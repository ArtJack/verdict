"""The report file of each try of a gate's command.

`pytest --junitxml={report} || pytest --lf --junitxml={report}` wrote one file twice, and the second time it held
only the test that had failed: the record counted one test of five, and the other four looked taken out of the
suite (fifth review of 0.97.0, 2026-12-24). So each try writes a file of its own, and is read from it.
"""
from __future__ import annotations

import sys
from pathlib import Path

try:
    from .gate_command import each_try
    from .reports import read_report
except ImportError:  # executed as a bare script
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from gate_command import each_try
    from reports import read_report


def own_files(command: str, again: str, folder: Path | None, name: str) -> tuple[str, list[Path | None]]:
    """The command with a file of its own in `folder` for each of its tries that names a `{report}`, and the files,
    None for a try that names none."""
    steps = each_try(command, again)
    files = [folder / f"{name}.{n}.report" if folder and "{report}" in step else None
             for n, step in enumerate(steps, 1)]
    return " || ".join(step.replace("{report}", str(file)) if file else step for step, file in zip(steps, files)), files


def read_tries(files: list[Path | None], ran: int, again: str) -> tuple[dict | None, dict | None, list[str]]:
    """What the files of the tries that `ran` say: the last one's report, the first one's, None for a try that was
    given no file, and the ids of the tests. A second try of only what had failed names no other test: its names are
    the suite's where the first one was to write a file and broke before it had a test to name."""
    read = [read_report(file) if file else (None, []) for file in files[:ran]]
    (first, every_id), (last, ids) = read[0], read[-1]
    if again == "failed":
        return last, first, every_id or (ids if files[0] else [])
    return last, first, ids or every_id


def counted(report: dict | None) -> tuple[dict, str] | None:
    """The counts of a report file that could be read, and the name they go by."""
    if not report or report.get("status") != "measured":
        return None
    return dict(report["counts"]), f"report/{report['format']}"
