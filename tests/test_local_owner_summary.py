"""The owner's summary a local run writes (local_owner_summary, 2026-12-02).

Every local report said "Not written" under `## In short`, the place its owner reads first.
A local run now says what it measured, in plain words, and never in a way that could cost
it its state: a summary that would break the summary rule is not written.
"""

import json

from verdict_mcp.local_owner_summary import owner_summary
from verdict_mcp.report_summary import SUMMARY_MAX_CHARS, summary_problems

from test_local_delta import delta, git, project, state_of

GREEN = {"gates": {"suite": {"result": "pass"}}, "tests": {"passed": 3714, "skipped": 23}}
RED = {"gates": {"suite": {"result": "fail"}, "lint": {"result": "pass"}},
       "tests": {"passed": 6360, "failed": 8}}


def finding(fid, severity, title="a plain title"):
    return {"id": fid, "severity": severity, "title": title}


def test_a_quiet_night_says_the_counts_that_nothing_is_new_and_what_was_not_read():
    text = owner_summary(GREEN, [], [], [finding("VERDICT-F-74", "Minor")], 0, read=24,
                         skipped=98, cold_lines=278)
    assert text.startswith("The project's tests ran: 3,714 passed, 23 skipped.")
    assert "Nothing new was found in the 24 changed functions read." in text
    assert "Still open from before: VERDICT-F-74 (Minor): a plain title." in text
    assert ("a small model read 24 changed functions one at a time and left 98 unread, and 278 "
            "changed lines are run by no test") in text
    assert summary_problems({"summary": text}) == []


def test_new_problems_come_most_serious_first_and_the_rest_are_counted():
    new = [finding("P-F-9", "Minor"), finding("P-F-7", "Critical", "the total is a cent short"),
           finding("P-F-8", "Major"), finding("P-F-10", "Minor")]
    text = owner_summary(GREEN, new, [], [], 2, read=6, skipped=0, cold_lines=0)
    assert ("New this run, 4 problems: P-F-7 (Critical): the total is a cent short; "
            "P-F-8 (Major): a plain title; P-F-9 (Minor): a plain title; and 1 more.") in text
    assert "2 earlier findings closed this run." in text
    assert "run by no test" not in text and "unread" not in text


def test_red_checks_come_first():
    text = owner_summary(RED, [], [], [], 0, read=3, skipped=0, cold_lines=0)
    assert text.startswith("The project's own checks failed (suite): 6,360 passed, 8 failed. Fix that first.")


def test_no_counts_and_no_code_read_are_said_not_dressed_up():
    text = owner_summary({"gates": {}}, [], [], [], 0, read=0, skipped=0, cold_lines=5)
    assert text.startswith("No test counts came back from the project's checks")
    assert "no model read any changed code; 5 changed lines are run by no test." in text
    assert "Nothing new was found" not in text


def test_a_refiled_finding_says_no_one_has_re_read_it():
    text = owner_summary(GREEN, [], [finding("S-F-3", "Major")], [], 0, read=1, skipped=0,
                         cold_lines=0)
    assert ("1 earlier finding was filed again because the code it points at changed, and no "
            "one has re-read it: S-F-3 (Major): a plain title.") in text


def test_a_title_in_the_tool_s_own_words_is_left_out_and_the_id_kept():
    text = owner_summary(GREEN, [finding("P-F-1", "Major", "STILL_OPEN since run 3, P1")], [], [], 0,
                         read=1, skipped=0, cold_lines=0)
    assert "P-F-1 (Major)." in text and "STILL_OPEN" not in text
    assert summary_problems({"summary": text}) == []


def test_a_summary_that_would_break_the_rule_is_not_written_rather_than_refused():
    """A gate named like one of the tool's commands puts its words in the first sentence;
    finalize would refuse the judgment, so the summary stays out of it."""
    facts = {"gates": {"verdict-gate": {"result": "fail"}}, "tests": {"passed": 1}}
    assert owner_summary(facts, [], [], [], 0, read=1, skipped=0, cold_lines=0) is None


def test_a_long_night_stays_under_the_limit():
    many = [finding(f"P-F-{i}", "Major", "x" * 200) for i in range(40)]
    text = owner_summary(GREEN, many, many, many, 9, read=24, skipped=900, cold_lines=10_000)
    assert len(text) <= SUMMARY_MAX_CHARS and summary_problems({"summary": text}) == []


def test_a_local_run_writes_its_summary_where_the_owner_reads_first(tmp_path):
    repo, qa = project(tmp_path)
    (repo / "other.py").write_text("def other(x):\n    return x  # c\n", encoding="utf-8")
    git(repo, "commit", "-qam", "touch an uncited file")
    assert delta(repo, qa) == 0
    last = state_of(qa)["last_run"]
    report = (qa / last["report"]).read_text(encoding="utf-8")
    short = report.split("## In short", 1)[1].split("\n## ", 1)[0]
    assert "Not written" not in short, short
    assert "The project's tests ran:" in short and "Still open from before: PROJ-F-1 (Major)" in short
    assert json.loads((qa / "judgment.json").read_text(encoding="utf-8"))["prose"]["summary"] in report
