"""The owner's summary a local run writes (local_owner_summary, 2026-12-02).

Every local report said "Not written" under `## In short`, the place its owner reads first.
A local run now says what it measured, in plain words, and never in a way that could cost
it its state: a summary that would break the summary rule is not written.
"""

import json

from verdict_mcp.local_owner_summary import (ERROR_CHARS, TITLE_CHARS, _plain_title,
                                            owner_summary)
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
    assert text.startswith("The project's own checks failed (suite). Fix that first.")


# second-brain's night of 2026-12-09, as its record holds it after the fix: two counting gates.
RED_NIGHT = {"gates": {
    "suite": {"result": "fail", "counts": {"passed": 529, "failed": 1, "errors": 22},
              "failures": {"tests": ["tests/test_store.py::test_upsert"], "tests_total": 23,
                           "errors": [{"error": "OSError: [Errno 24] Too many open files: '…'",
                                       "count": 23}]}},
    "web": {"result": "pass", "counts": {"collected": 40, "passed": 40}}},
    "tests": {"passed": 569, "failed": 1, "errors": 22, "collected": 592}}


def test_a_red_gate_says_its_own_counts_its_errors_and_why():
    """The sentence of 2026-12-09 was "(suite): 40 passed, 1 failed": the web gate's passes,
    and not a word of the 22 errors or of what they were."""
    text = owner_summary(RED_NIGHT, [], [], [], 0, read=0, skipped=0, cold_lines=0)
    assert text.startswith("The project's own checks failed (suite: 529 passed, 1 failed, "
                           "22 errors), most often with OSError: [Errno 24] Too many open "
                           "files: '…'. Fix that first.")
    assert "569" not in text and "40 passed" not in text
    assert summary_problems({"summary": text}) == []


def test_one_error_is_singular():
    night = {"gates": {"suite": {"result": "fail", "counts": {"passed": 3, "errors": 1}}}}
    text = owner_summary(night, [], [], [], 0, read=0, skipped=0, cold_lines=0)
    assert text.startswith("The project's own checks failed (suite: 3 passed, 1 error).")


def test_a_long_error_is_cut_for_the_sentence_and_says_so():
    error = "AssertionError: " + "the order total did not match the ledger " * 4
    night = {"gates": {"suite": {"result": "fail", "counts": {"passed": 3, "failed": 1},
                                 "failures": {"errors": [{"error": error, "count": 2}]}}}}
    text = owner_summary(night, [], [], [], 0, read=0, skipped=0, cold_lines=0)
    said = text.split("most often with ", 1)[1].split(". Fix that first.")[0]
    assert said.endswith("…") and len(said) <= ERROR_CHARS, said
    assert said.startswith(error[:40]) and error not in text
    assert summary_problems({"summary": text}) == []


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


def test_a_status_the_tester_wrote_into_a_title_is_left_out():
    """Sales, 2026-12-05: the owner's first paragraph quoted "STILL OPEN, RE-ANCHORED: …" and
    "STANDING, TWELFTH CONSECUTIVE UNCHANGED READING: …", and the label pushed the defect out of
    the cut. The sentence already says "still open"; the record carries the delta."""
    carried = [
        finding("S-F-136", "Critical", "STILL OPEN, RE-ANCHORED: the crosslist guard still decides oversell risk"),
        finding("S-F-161", "Major", "NEW (#366): the stock gate states a rule the code does not implement"),
        finding("S-F-96", "Major", "STANDING, TWELFTH CONSECUTIVE UNCHANGED READING: the paid sale is unbooked"),
    ]
    text = owner_summary(GREEN, [], [], carried, 0, read=1, skipped=0, cold_lines=0)
    assert ("Still open from before: S-F-136 (Critical): the crosslist guard still decides oversell "
            "risk; S-F-161 (Major): the stock gate states a rule the code does not implement; "
            "S-F-96 (Major): the paid sale is unbooked.") in text
    assert summary_problems({"summary": text}) == []


def test_a_title_that_opens_on_an_acronym_or_a_mixed_label_keeps_it():
    assert _plain_title("JSON payload drops the cents: 1.005 becomes 1.00") == \
        "JSON payload drops the cents: 1.005 becomes 1.00"
    assert _plain_title("NARROWED Major -> Minor: the cap holds") == "NARROWED Major -> Minor: the cap holds"
    assert _plain_title("NEW:") == "NEW:", "a label with nothing after it is all the title there is"


def test_a_long_title_is_cut_on_a_whole_phrase():
    lead = "the sale " * 10
    assert len(lead) == 90 and TITLE_CHARS == 110
    # The old cut ended "…is unbooked — the…" and "…in pricing; the…".
    assert _plain_title(lead + "is unbooked — the remedy shipped on main has never been run") == \
        lead + "is unbooked…"
    assert _plain_title(lead + "in pricing; the cents are dropped when the total is rounded") == \
        lead + "in pricing…"
    assert _plain_title("x" * 200) == "x" * TITLE_CHARS + "…", "one long word is cut where it must be"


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
