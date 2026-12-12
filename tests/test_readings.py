"""A database reading is this run's measurement, or it says it was carried.

Audit 2026-12-10, SAL-F3 (P-64): a local night printed "TWELFTH CONSECUTIVE UNCHANGED READING" and
a query result over a Critical whose fix had shipped weeks before. `verdict-local` takes no
database reading; the text was an earlier run's, carried by id and printed as if measured.
"""

import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "src"))
from verdict_mcp.readings import CARRIED, as_printed, is_reading, readings_note  # noqa: E402

from test_local_delta import delta, project, state_of  # noqa: E402

READING = "`SELECT status FROM items WHERE id=7` -> 'unlisted' / 1. Twelfth consecutive reading."
TITLE = "STANDING, TWELFTH CONSECUTIVE UNCHANGED READING: rate doubles where the spec says triples"


def test_a_reading_is_a_query_and_what_it_gave_back():
    assert is_reading(READING)
    assert is_reading("COUNT(*) of the day's rows → 0")
    assert is_reading("mcp__shop__query_db on orders returned 3 rows")
    assert not is_reading("excerpt:\ncur.execute(\"SELECT id FROM items\") -> rows")
    assert not is_reading("db.py:44 `cur.execute(\"SELECT id FROM items WHERE id=?\")`"), \
        "a cited line that quotes a query ran nothing"
    assert not is_reading("select the item from the list, then retry")


def test_a_run_that_took_no_reading_labels_it_and_never_counts_it():
    assert as_printed(READING, took_none=False) == READING
    assert as_printed(TITLE, took_none=False, title=True) == TITLE
    line = as_printed(READING, took_none=True)
    assert line.startswith(f"_({CARRIED})_ ") and "Twelfth consecutive" not in line
    title = as_printed(TITLE, took_none=True, title=True)
    assert "CONSECUTIVE" not in title and "a reading carried from an earlier run" in title
    assert not title.startswith("_("), "a title is not a reading line"
    assert as_printed("cited.py:3 — `return weight * 2`", took_none=True) == \
        "cited.py:3 — `return weight * 2`"


def test_the_note_names_the_findings_that_quote_readings():
    findings = [{"id": "P-1", "evidence": [READING]}, {"id": "P-2", "evidence": ["a.py:1 — x"]}]
    (line,) = readings_note(findings)
    assert "(P-1)" in line and "P-2" not in line
    assert readings_note([findings[1]]) == []


def test_a_local_night_prints_a_carried_reading_as_carried(tmp_path):
    repo, qa = project(tmp_path, findings=[{
        "id": "PROJ-F-1", "title": TITLE, "severity": "Major", "priority": "P1",
        "status": "open", "failure_classification": "REAL_DEFECT", "confidence": "proven",
        "evidence": ["cited.py:3 — `return weight * 2`", READING]}])
    judged = (qa / state_of(qa)["last_run"]["report"]).read_text(encoding="utf-8")
    assert "TWELFTH CONSECUTIVE UNCHANGED READING" in judged and f"- {READING}" in judged, \
        "the run that took the reading prints it as written"

    assert delta(repo, qa) == 0
    state = state_of(qa)
    report = (qa / state["last_run"]["report"]).read_text(encoding="utf-8")
    assert "CONSECUTIVE" not in report.upper().replace("CONSECUTIVE_", "")
    assert f"- _({CARRIED})_ `SELECT status FROM items" in report
    assert any("(PROJ-F-1)" in str(t) and "readings an earlier run took" in str(t)
               for t in state["not_tested"]), state["not_tested"]
