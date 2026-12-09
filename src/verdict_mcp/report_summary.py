"""The owner's summary: what a report says first, for someone who is not a tester. Stdlib only.

On 2026-11-29, five apps built with AI tools were each reviewed twice, by a Verdict run
and by plain Claude Code, with the same request: "tell me what to fix first, in plain
words". Blind scorers rated every Verdict report 2 of 3 for plain language and every
plain review 3 of 3. Each Verdict finding had a plain paragraph, but those paragraphs
sat inside the tool's own vocabulary (REAL_DEFECT, P1, verification_test,
coverage_suite_cmd, `verdict-answer` commands), across 27 to 47 thousand characters, and
that vocabulary is what an owner meets first on opening the report.

So the report now opens with `## In short`:
- **The verdict in plain words,** one sentence the harness writes.
- **`prose.summary`,** the tester's plain answer to "what do I fix first".

The summary is checked like any other judgment field: it is refused when it uses the
tool's own words or runs past SUMMARY_MAX_CHARS. A run that wrote none says so in that
place, so the section is never blank.
"""
from __future__ import annotations

import re

SUMMARY_MAX_CHARS = 1500

PLAIN_VERDICT = {
    "pass": "Nothing this run checked needs fixing before a release. What it did not check is "
            "listed under Not tested.",
    "pass with risks": "Nothing here has to stop a release, but some problems should be fixed soon. "
                       "They are below, the most serious first.",
    "fail": "Not ready to release: fix the problems below first, starting at the top.",
    "blocked": "This run could not finish checking the project, so it gives no verdict on it. "
               "Why is below.",
}
NOT_WRITTEN = ("_Not written: this run left no summary for the owner. The findings below are "
               "the record._")

# The tool's own words, which an owner who is not a tester cannot act on: the labels, the
# field names, the commands and the state files. The 2026-11-29 scorers quoted them from
# reports whose owner-facing paragraphs were otherwise plain.
_LABELS = re.compile(r"\b(?:REAL_DEFECT|STALE_EXPECTATION|BRITTLE_TEST|ENVIRONMENT|FLAKY|STILL_OPEN"
                     r"|REGRESSED|RESOLVED|P[0-4])\b")
_TOOL_WORDS = re.compile(
    r"\b(?:verification_test|coverage_suite_cmd|not_tested|still_open|next_run_focus|release_blockers"
    r"|verified_intact|failure_classification|root_cause|fix_verified|run_type|isolation_check"
    r"|full_sweep|assertion_gaps|read_first|evidence_drift|pass with risks)\b"
    r"|\bverdict-[a-z]{2,}\b|\b(?:judgment|state|facts)\.json\b", re.IGNORECASE)
# `{2,}`: the commands (verdict-answer, verdict-gate) and not Verdict's own finding and question
# ids, which read `VERDICT-F-74` and `VERDICT-Q-1` and are what an owner of this repository fixes.


def tool_words(text: str) -> list:
    """The tool's own words in `text`, each once, in the order they first appear."""
    hits = sorted([(m.start(), m.group(0)) for m in _LABELS.finditer(text)]
                  + [(m.start(), m.group(0)) for m in _TOOL_WORDS.finditer(text)])
    return list(dict.fromkeys(word for _pos, word in hits))


def summary_problems(prose) -> list:
    """What is wrong with `prose.summary`, each said so its author can act on it. Absent
    is no problem, so a judgment from before the summary still merges, and the
    report says that none was written."""
    if not isinstance(prose, dict) or "summary" not in prose:
        return []
    summary = prose["summary"]
    if not isinstance(summary, str):
        return [f"prose.summary must be a string, not {type(summary).__name__}: a few plain lines "
                "for the app's owner, saying what to fix first"]
    if not summary.strip():
        return ["prose.summary is empty: say what to fix first, for the app's owner, or leave the key out"]
    bad = []
    if len(summary) > SUMMARY_MAX_CHARS:
        bad.append(f"prose.summary runs {len(summary)} characters; keep it under {SUMMARY_MAX_CHARS}. "
                   "Say what to fix first and why it matters; the findings below hold the detail")
    words = tool_words(summary)
    if words:
        bad.append("prose.summary is for the app's owner, who may not be a tester, and it uses the "
                   f"tool's own words: {', '.join(words)}. Say what goes wrong, for whom and where, "
                   "in plain words; the harness states the verdict in plain words above it")
    return bad


def render_summary(state: dict, prose: dict) -> list:
    """`## In short`: the verdict in plain words, then the tester's summary, or a line
    saying it wrote none."""
    out = ["## In short", ""]
    plain = PLAIN_VERDICT.get(str(state.get("verdict") or "").strip().lower())
    if plain:
        out += [plain, ""]
    summary = prose.get("summary") if isinstance(prose, dict) else None
    out += [summary.strip() if isinstance(summary, str) and summary.strip() else NOT_WRITTEN, ""]
    return out
