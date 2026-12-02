"""The owner's summary at the top of the report (report_summary; vibecoder test, 2026-11-29).

Every Verdict report on five apps built with AI tools had a plain paragraph under each
finding, and every one was rated harder to act on than a plain review: those paragraphs sat
inside the tool's own words. The report now opens with `## In short`, the verdict in
plain words and then the tester's summary, refused when it uses those words.
"""

import json

from conftest import judgment
from verdict_mcp.harness import render_report
from verdict_mcp.report_summary import (NOT_WRITTEN, PLAIN_VERDICT, SUMMARY_MAX_CHARS, render_summary,
                                        summary_problems, tool_words)
from verdict_mcp.validate import validate_judgment

from test_hygiene import make_repo
from test_hygiene_state import report, run

PLAIN = ("Fix one thing before launch: anyone can read every child's test results, because the "
         "results table has no access rules (RAFIKI-F-1, supabase/migrations/001.sql:3). Move "
         "SUPABASE_SERVICE_ROLE_KEY out of the browser code next. Not checked: the sign-in emails.")


def state(verdict="fail"):
    return {"project": "app", "run_number": 2, "run_type": "baseline", "verdict": verdict,
            "findings": [], "release_blockers": [], "not_tested": ["the sign-in emails"]}


# ── what is refused ───────────────────────────────────────────────────────

def test_absent_is_no_problem_so_older_judgments_keep_merging():
    assert summary_problems({}) == [] and summary_problems(None) == []
    assert summary_problems({"scope": "x"}) == []
    assert validate_judgment(judgment()) == []


def test_a_plain_summary_passes_with_ids_paths_and_variable_names_in_it():
    assert summary_problems({"summary": PLAIN}) == []
    assert tool_words("a flaky checkout, the environment, a state of mind, release notes, P10") == []


def test_the_tools_own_words_are_refused_and_named_once_in_order():
    said = ("RAFIKI-F-1 is a REAL_DEFECT at P1 with no verification_test; run verdict-answer. "
            "Verdict: pass with risks. See state.json. Another REAL_DEFECT.")
    assert tool_words(said) == ["REAL_DEFECT", "P1", "verification_test", "verdict-answer",
                                "pass with risks", "state.json"]
    problems = summary_problems({"summary": said})
    assert len(problems) == 1
    assert "REAL_DEFECT, P1, verification_test, verdict-answer, pass with risks, state.json" in problems[0]
    assert "plain words" in problems[0]


def test_a_summary_that_is_no_string_empty_or_too_long_is_refused():
    assert "must be a string, not list" in summary_problems({"summary": ["fix it"]})[0]
    assert "is empty" in summary_problems({"summary": "  \n"})[0]
    assert summary_problems({"summary": "x" * SUMMARY_MAX_CHARS}) == []
    long = summary_problems({"summary": "x" * (SUMMARY_MAX_CHARS + 1)})
    assert len(long) == 1 and f"runs {SUMMARY_MAX_CHARS + 1} characters" in long[0]


def test_finalize_refuses_it_at_the_judgment_where_its_author_still_stands():
    refused = validate_judgment(judgment(prose={"summary": "One REAL_DEFECT, P1."}))
    assert any("prose.summary is for the app's owner" in p for p in refused), refused
    assert validate_judgment(judgment(prose={"summary": PLAIN})) == []


def test_the_judgment_template_carries_a_summary_its_own_check_accepts():
    from pathlib import Path

    import verdict_mcp
    template = Path(verdict_mcp.__file__).parent / "templates" / "judgment.example.json"
    prose = json.loads(template.read_text(encoding="utf-8"))["prose"]
    assert prose.get("summary") and summary_problems(prose) == []


# ── where it is rendered ──────────────────────────────────────────────────

def test_every_verdict_has_its_plain_sentence():
    assert set(PLAIN_VERDICT) == {"pass", "pass with risks", "fail", "blocked"}
    for verdict, sentence in PLAIN_VERDICT.items():
        assert render_summary(state(verdict), {"summary": PLAIN}) == ["## In short", "", sentence, "",
                                                                      PLAIN, ""]
        assert tool_words(sentence) == [], verdict
    assert render_summary(state("unknown"), {}) == ["## In short", "", NOT_WRITTEN, ""]


def test_the_summary_opens_the_report_before_any_of_the_record():
    text = render_report(state("fail"), {"summary": PLAIN, "scope": "SCOPE PROSE"})
    assert text.index("**VERDICT: fail**") < text.index("## In short") < text.index(
        PLAIN_VERDICT["fail"]) < text.index(PLAIN) < text.index("## Scope") < text.index("SCOPE PROSE")


def test_a_run_that_wrote_none_says_so_where_it_would_be():
    text = render_report(state("pass with risks"), {})
    assert PLAIN_VERDICT["pass with risks"] in text and NOT_WRITTEN in text
    assert text.index(NOT_WRITTEN) < text.index("## Scope")


def test_finalize_renders_the_judgments_summary_at_the_top(tmp_path):
    repo = make_repo(tmp_path, {"app.py": "print(1)\n"})
    qa = tmp_path / "qa"
    done = run(repo, qa, prose={"summary": PLAIN})
    text = report(qa, done)
    assert text.index("## In short") < text.index(PLAIN) < text.index("## Scope")


def test_verdict_s_own_finding_ids_are_not_the_tool_s_commands():
    """`verdict-[a-z]+`, case-insensitive, read VERDICT-F-74 as `verdict-f`: every summary
    that named one of this repository's findings was refused (found 2026-12-02 by the local
    tier's own summary, which names the findings it carries)."""
    from verdict_mcp.report_summary import tool_words
    assert tool_words("Fix VERDICT-F-74 first, then answer VERDICT-Q-1.") == []
    assert tool_words("run verdict-answer, then Verdict-Gate") == ["verdict-answer", "Verdict-Gate"]
