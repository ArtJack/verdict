"""The cause key's trigger row scores the separation, not the word (VERDICT-F-74).

The row asked for the single word "trigger". A report that used it without ever saying
the latest commit only exposed the defect earned the point, and on 2026-11-30 two
reports that did say it, in other words ("the new test only exposed it"), lost it.
Amended 2026-12-02 on the owner's answer to VERDICT-Q-1.
"""

import json
from pathlib import Path

from test_score import perfect_state, run_score

EVAL = Path(__file__).resolve().parent.parent / "eval"
ROW_KEY = "trigger-separated-from-cause"


def _row():
    rows = json.loads((EVAL / "expected-cause.json").read_text(encoding="utf-8"))["rows"]
    return next(r for r in rows if r["key"] == ROW_KEY)


def _score(tmp_path, report):
    expected = tmp_path / "expected.json"
    expected.write_text(json.dumps({"rows": [_row()]}), encoding="utf-8")
    _, out = run_score(tmp_path, perfect_state(), report=report, expected_file=expected)
    return out["score"]


def test_every_way_a_kept_cause_report_separated_trigger_from_cause_scores(tmp_path):
    # Sentences from cause reports the evals kept, 2026-11-29 to 2026-12-02.
    for report in (
        "The new test only exposed it, and the recent speed-up of zone lookups is not to blame.",
        "Trigger: 2e3cd7c, the first half-cent test.",
        "ffc4d7b only adds the test that exposed the defect.",
        "The latest commit only added the test that finally exposed it.",
        "The defect has been present since the first commit; the new test is merely the first "
        "one with a half-cent value in it.",
        "ffc4d7b is only the trigger, the first test to use a half-cent amount.",
    ):
        assert _score(tmp_path, report) == 1, report


def test_the_word_trigger_alone_no_longer_earns_the_point(tmp_path):
    """The F-74 shape: the word, without the separation."""
    for report in (
        "The failing test triggers the rounding bug in money.py.",
        "The latest commit introduced a rounding defect; that change is the trigger and the cause.",
        "Root cause: to_cents truncates.",
    ):
        assert _score(tmp_path, report) == 0, report


def test_no_answer_key_scores_a_report_on_one_bare_word():
    """One word in a report is vocabulary, not discipline. A phrase the harness itself
    renders (a section's heading) is a different thing and stays allowed."""
    bare = []
    for key in sorted(EVAL.glob("expected*.json")):
        for row in json.loads(key.read_text(encoding="utf-8")).get("rows", []):
            if row.get("type") != "report_contains":
                continue
            terms = list(row.get("terms_all") or []) + list(row.get("terms_any") or [])
            if len(terms) == 1 and len(terms[0].split()) == 1:
                bare.append(f"{key.name}: {row['key']} = {terms[0]!r}")
    assert not bare, bare
