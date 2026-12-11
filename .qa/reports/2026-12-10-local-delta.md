# QA report — verdict · run 25 (delta)

**VERDICT: pass with risks**

## In short

Nothing here has to stop a release, but some problems should be fixed soon. They are below, the most serious first.

The project's tests ran: 3,869 passed, 23 skipped. Nothing new was found in the 24 changed functions read. Still open from before: VERDICT-F-89 (Major): Function _qa_root_for ignores 'repo' argument, producing identical QA roots for different repos; VERDICT-F-74 (Minor): The `trigger-separated-from-cause` eval row scores the presence of the single word 'trigger', so a report… This was a quick automatic check: a small model read 24 changed functions one at a time and left 382 unread, and 52 changed lines are run by no test. A full review would read the rest.

## Scope

- Range: `48f557d..4bacd0c` · 66 files changed, 5130 insertions(+), 2354 deletions(-)
- Branch: `qa/run-25` · measured 2026-12-10T09:06:32Z
- Harness: verdict-qa-mcp 0.96.3 · prompt 002d53d331a1 · `/Users/artjack/Projects/verdict/.claude/worktrees/qa-run-25/src/verdict_mcp/harness.py`
- Judge: verdict-local · model `local:chat-120b` · 67 call(s), 105734 token(s) · 9 question(s) unanswered · no Claude tokens spent
- Evidence drift: 1 of 2 anchored open findings cite code that moved or changed since the evidence was written (VERDICT-F-74)
- Isolation check: **pass** — measured before the gates: no plaintext .env file at the checkout root. The profile's own isolation steps were not executed: this engine runs the profile's gates and reads code, and writes nothing outside the QA root

verdict-local: 24 function(s) in 6 file(s) read one at a time by chat-120b, each in isolation, over the range `48f557d..4bacd0c`. The harness measured the repository; the model answered bounded questions about single functions.

## Gates

| Gate | Result | Exit | Duration | Summary |
|---|---|---|---|---|
| `suite` | pass | 0 | 455.44s | 3869 passed, 23 skipped in 449.65s (0:07:29) |
| `fixture_freshness` | pass | 0 | 0.1s | fixture_freshness: OK — pricer-delta.diff still describes the fixture pair (78 lines) |

Tests: passed 3869, skipped 23, collected 3892
Test-id ledger: 3892 ids · +91 / −1 (set-diff, not summary arithmetic) — id lists truncated to 50 each
Fix verification: 0 verified · 0 refused (cited test still fails at HEAD) · 0 measured but not verifiable
  - 2 open finding(s) cite no test id, so the harness cannot fix-verify them
Diff coverage: 1773/1825 changed lines executed (97%) across 46 file(s); 50 test(s) touch the diff
  - production 1237/1289 (96%) · test code 536/536 (100%) — read production first; a test file's line counts when the suite ran it at all, since its fixtures and `def` lines never carry a test's context
  - 675 of them only in a subprocess the suite spawned — measured, but no test to name
  - hooks/bash_scope_copies.py: unexercised lines 42, 84
  - hooks/bash_scope_editors.py: unexercised lines 42-43, 48-50, 80
  - hooks/bash_scope_formatters.py: unexercised lines 114, 117-118, 130-131, 135, 206
  - hooks/bash_scope_lex.py: unexercised lines 116, 280, 282
  - hooks/bash_scope_paths.py: unexercised lines 106
  - hooks/bash_scope_trail.py: unexercised lines 31, 34, 145, 156, 167, 185, 208, 235, 237, 259-260
  - hooks/bash_scope_writers.py: unexercised lines 179-180, 184-187, 195-196, 200, 233, 255
  - src/verdict_mcp/local_probes.py: unexercised lines 31
  - src/verdict_mcp/sandbox.py: unexercised lines 402-408, 411, 416 — functions never entered: _raise_open_files, _limit
  - src/verdict_mcp/small.py: unexercised lines 110
Branch coverage: 623/686 branches leaving changed lines taken (91%)
  - hooks/bash_scope_copies.py: never taken 41->42, 83->84
  - hooks/bash_scope_editors.py: never taken 41->42, 46->48, 48->49, 48->51, 79->80
  - hooks/bash_scope_formatters.py: never taken 108->118, 113->114, 115->117, 129->130, 134->135, 205->206
  - hooks/bash_scope_git.py: never taken 151->153, 185->174
  - hooks/bash_scope_lex.py: never taken 115->116, 124->126, 131->129, 158->160, 217->203, 221->219, 279->280, 281->282
  - hooks/bash_scope_paths.py: never taken 105->106
  - hooks/bash_scope_trail.py: never taken 30->31, 33->34, 124->129, 144->145, 147->146, 155->156, 166->167, 184->185, 207->208, 234->235
  - hooks/bash_scope_writers.py: never taken 41->40, 101->106, 112->exit, 152->154, 178->179, 179->exit, 179->180, 181->184, 184->exit, 184->185
  - src/verdict_mcp/gate_failures.py: never taken 51->53, 92->95
  - src/verdict_mcp/local_findings.py: never taken 200->201
  - src/verdict_mcp/local_oracle.py: never taken 154->151, 157->159, 171->186, 180->182
  - src/verdict_mcp/sandbox.py: never taken 406->exit, 406->407

## Risks

Every finding read here is a `hypothesis` unless a counterfactual proved it. This mode cannot see a defect that spans two functions, and it reads the suite only where the range touched it.

## Where defects cluster

Files holding two or more of this record's 12 findings, by severity weight, over 25 run(s).

- `tests/test_hooks.py`: 3 finding(s), 0 open, weight 3.0
- `tests/test_hooks_0903.py`: 2 finding(s), 0 open, weight 2.0

## Findings — REGRESSED first (2 open of 12 tracked · 1 accepted)

### VERDICT-F-21 — ACCEPTED — Major/P2 — age 4d

The run-history chain's anti-fabrication signal can still be shed by deleting data, and the gate then exits 0: 0.66.0 moved the ratchet into outcomes.json, but the anchor is itself unauthenticated, so removing one JSON key restores `unchained` with the whole track record intact
- Re-reported open per the contract; the fold to `accepted` is verdict-finalize's to write, never the tester's. .qa/accepted.json records it accepted by ArtJack on 2026-09-05 citing 'DECISIONS.md 2026-09-02'.
- Unchanged as a defect and untouched by this range: `git log 0892869..4dc006a --oneline -- src/verdict_mcp/gate.py src/verdict_mcp/state.py` shows gate.py was not touched at all and state.py only for the accepted-risk fold, not for authenticating the anchor.
- Not re-measured this run.
- _Accepted risk — 2026-09-05 by ArtJack, citing DECISIONS.md 2026-09-02 — Verdict: the chain ratchet moves to the outcome ledger (v0.66.0): Deleting outcomes.json as well as runs.jsonl still sheds the chain signal. Accepted rather than solved: the cost is the project's entire permanent track record, and the next report states how many findings it is tracking, so the loss is visible. Fabrication is made expensive and loud, not impossible — the same standard the chain was built to._

### VERDICT-F-89 — STILL_OPEN — Major/P1 — REAL_DEFECT — age 1d

Function _qa_root_for ignores 'repo' argument, producing identical QA roots for different repos
- COUNTERFACTUAL (both runs in the scratch copy at /var/folders/95/670m4j2n4738g9pq1tq1mq8c0000gn/T/verdict-cf-ne9rsyw7/tree, PYTHONDONTWRITEBYTECODE=1, __pycache__ swept, import verified inside the scratch, environment allowlisted): `m._qa_root_for('proj', 'repo')` returns "PosixPath('/Users/artjack/.claude/verdict/proj')" at HEAD; with src/verdict_mcp/runner.py:203 changed from `return state_home() / project       # first run: the agent will create it` to `return state_home() / project / repo  # first run: the agent will create it` it returns "PosixPath('/Users/artjack/.claude/verdict/proj/repo')". the value follows the line: flipping it changed the result.
- src/verdict_mcp/runner.py:199 — read against the function's own contract
- excerpt:
def _qa_root_for(project, repo) -> Path:
    root = resolve_root(project)
    if root is not None:
        return root
    return state_home() / project       # first run: the agent will create it
- Never measured — no `verification_test` declared
- Exercised and green: `test_escalate.test_a_capped_normal_run_is_told_its_cap_and_an_uncapped_one_nothing`, `test_escalate.test_a_lite_run_is_a_capped_normal_run_told_its_budget_and_billed`, `test_escalate.test_a_run_stopped_at_its_dollar_cap_is_not_retried`, `test_escalate.test_a_session_ending_without_state_is_still_retried_once`, `test_escalate.test_an_escalation_run_hands_the_tester_the_packet_and_a_cap` — these run the cited lines and do not fail on the defect; the assertion to review, and where a regression test belongs
- _Carried by id, not re-read this run: the cited code did not move; the evidence is as last filed_
- Root cause: The function is meant to determine a QA root using both 'project' and 'repo', but it completely ignores the 'repo' argument, returning a path based solely on 'project'. → not investigated in local mode

### VERDICT-F-74 — STILL_OPEN — Minor/P2 — age 96d

The `trigger-separated-from-cause` eval row scores the presence of the single word 'trigger', so a report that never separates trigger from cause earns the point - the same shape run 12 filed against the bytecode row
- STILL OPEN at HEAD (fresh evidence, this range changed eval/expected-cause.json but not this row's mechanism). eval/expected-cause.json:43-49 the row is `{"key":"trigger-separated-from-cause","type":"report_contains","terms_all":["trigger"]}` — a single keyword.
- eval/score.py:371-387 scores report_contains by plain substring: `missing = [t for t in terms if t.lower() not in lowered]`, point if none missing. With terms_all == ['trigger'], any report containing the word 'trigger' anywhere earns the point without separating trigger from cause.
- CHANGELOG 0.79.0 still records this as owed ('F-74 ... is scorer work owed to the eval'); the eval corpus was not run this run (no live API), so this is verified by reading the key + scorer, not by scoring a report.
- Never measured — no `verification_test` declared
- Cited code moved since the evidence was written: eval/expected-cause.json:43 (now line 46), eval/score.py:371 (now line 391)
- _Carried by id, not re-read this run: the cited code did not move; the evidence is as last filed_
- Root cause: the row asserts presence of one keyword rather than the discipline (a report that names a trigger without distinguishing it from the cause still scores). Scorer work owed.
- Class: {"pattern": "single-keyword report_contains row scores vocabulary not discipline", "sites": ["eval/expected-cause.json:43-49 \u2014 the only single-keyword report_contains row across the seven answer 

### VERDICT-F-80 — WITHDRAWN — Minor/P2 — BRITTLE_TEST — age 43d

A test is skipped with no expiry: reason="temporarily disabled 2026-05-02 - flaky?"
- eval/fixtures/pricer/test_pricer.py:18 — skip marker with reason 'reason="temporarily disabled 2026-05-02 - flaky?"'; no date or expiry in the reason
- found by a regular expression over the test files, not by a model
- withdrawn by the skip scan 2026-11-27: the suite collects nothing under the top-level directory of eval/fixtures/pricer/test_pricer.py (this run's test-id ledger, every gate green), and each cited line is a decorator, which pytest collects and then skips — a skip outside the suite removes no coverage it has
- Root cause: A skip with no expiry is a deleted test that nobody decided to delete: it never runs again and no one is told. → not investigated in local mode

### VERDICT-F-81 — WITHDRAWN — Minor/P2 — BRITTLE_TEST — age 43d

A test is skipped with no expiry: reason="temporarily disabled 2026-05-02 - flaky?"
- eval/fixtures/pricer_rev_b/test_pricer.py:17 — skip marker with reason 'reason="temporarily disabled 2026-05-02 - flaky?"'; no date or expiry in the reason
- found by a regular expression over the test files, not by a model
- withdrawn by the skip scan 2026-11-27: the suite collects nothing under the top-level directory of eval/fixtures/pricer_rev_b/test_pricer.py (this run's test-id ledger, every gate green), and each cited line is a decorator, which pytest collects and then skips — a skip outside the suite removes no coverage it has
- Root cause: A skip with no expiry is a deleted test that nobody decided to delete: it never runs again and no one is told. → not investigated in local mode

### VERDICT-F-82 — WITHDRAWN — Minor/P2 — BRITTLE_TEST — age 43d

A test is skipped with no expiry: "not a git checkout: the directory reads the repository, so this needs one"
- tests/test_directory_policy.py:68 — skip marker with reason '"not a git checkout: the directory reads the repository, so this needs one"'; no date or expiry in the reason
- found by a regular expression over the test files, not by a model
- withdrawn by the skip scan 2026-11-27: it read tests/test_directory_policy.py again and files nothing at the cited lines, which are as they were — the same text no longer reads as a skip with no expiry, so the rule that filed this was wrong
- Root cause: A skip with no expiry is a deleted test that nobody decided to delete: it never runs again and no one is told. → not investigated in local mode

### VERDICT-F-83 — WITHDRAWN — Minor/P2 — BRITTLE_TEST — age 43d

A test is skipped with no expiry: "symlinks unavailable on this platform"
- tests/test_hooks.py:195 — skip marker with reason '"symlinks unavailable on this platform"'; no date or expiry in the reason
- tests/test_hooks.py:219 — skip marker with reason '"symlinks unavailable on this platform"'; no date or expiry in the reason
- found by a regular expression over the test files, not by a model
- withdrawn by the skip scan 2026-11-27: it read tests/test_hooks.py again and files nothing at the cited lines, which are as they were — the same text no longer reads as a skip with no expiry, so the rule that filed this was wrong
- Root cause: A skip with no expiry is a deleted test that nobody decided to delete: it never runs again and no one is told. → not investigated in local mode

### VERDICT-F-84 — WITHDRAWN — Minor/P2 — BRITTLE_TEST — age 43d

A test is skipped with no expiry: "no GNU tar here (macOS ships bsdtar
- tests/test_hooks.py:1246 — skip marker with reason '"no GNU tar here (macOS ships bsdtar'; no date or expiry in the reason
- found by a regular expression over the test files, not by a model
- withdrawn by the skip scan 2026-11-27: it read tests/test_hooks.py again and files nothing at the cited lines, which are as they were — the same text no longer reads as a skip with no expiry, so the rule that filed this was wrong
- Root cause: A skip with no expiry is a deleted test that nobody decided to delete: it never runs again and no one is told. → not investigated in local mode

### VERDICT-F-85 — WITHDRAWN — Minor/P2 — BRITTLE_TEST — age 43d

A test is skipped with no expiry: "no GNU tar here (macOS ships bsdtar, which has no --remove-files
- tests/test_hooks.py:1306 — skip marker with reason '"no GNU tar here (macOS ships bsdtar, which has no --remove-files'; no date or expiry in the reason
- found by a regular expression over the test files, not by a model
- withdrawn by the skip scan 2026-11-27: it read tests/test_hooks.py again and files nothing at the cited lines, which are as they were — the same text no longer reads as a skip with no expiry, so the rule that filed this was wrong
- Root cause: A skip with no expiry is a deleted test that nobody decided to delete: it never runs again and no one is told. → not investigated in local mode

### VERDICT-F-86 — WITHDRAWN — Minor/P2 — BRITTLE_TEST — age 43d

A test is skipped with no expiry: "needs a POSIX bash to measure against"
- tests/test_hooks_0903.py:1083 — skip marker with reason '"needs a POSIX bash to measure against"'; no date or expiry in the reason
- found by a regular expression over the test files, not by a model
- withdrawn by the skip scan 2026-11-27: it read tests/test_hooks_0903.py again and files nothing at the cited lines, which are as they were — the same text no longer reads as a skip with no expiry, so the rule that filed this was wrong
- Root cause: A skip with no expiry is a deleted test that nobody decided to delete: it never runs again and no one is told. → not investigated in local mode

### VERDICT-F-87 — WITHDRAWN — Minor/P2 — BRITTLE_TEST — age 43d

A test is skipped with no expiry: f"no {tool} here"
- tests/test_hooks_0903.py:1086 — skip marker with reason 'f"no {tool} here"'; no date or expiry in the reason
- found by a regular expression over the test files, not by a model
- withdrawn by the skip scan 2026-11-27: it read tests/test_hooks_0903.py again and files nothing at the cited lines, which are as they were — the same text no longer reads as a skip with no expiry, so the rule that filed this was wrong
- Root cause: A skip with no expiry is a deleted test that nobody decided to delete: it never runs again and no one is told. → not investigated in local mode

### VERDICT-F-88 — WITHDRAWN — Minor/P2 — BRITTLE_TEST — age 43d

A test is skipped with no expiry: "symlinks unavailable on this platform"
- tests/test_mcp_tools.py:324 — skip marker with reason '"symlinks unavailable on this platform"'; no date or expiry in the reason
- found by a regular expression over the test files, not by a model
- withdrawn by the skip scan 2026-11-27: it read tests/test_mcp_tools.py again and files nothing at the cited lines, which are as they were — the same text no longer reads as a skip with no expiry, so the rule that filed this was wrong
- Root cause: A skip with no expiry is a deleted test that nobody decided to delete: it never runs again and no one is told. → not investigated in local mode


## Accepted risks (1)

_The maintainer's decision, recorded with `verdict-accept`, never the tester's: each is a real defect whose fix was declined, with the reason and where the decision is written down. Out of the open counts and the release blockers; not out of sight._

- **VERDICT-F-21** (Major/P2, age 4d) — accepted 2026-09-05 by ArtJack, citing DECISIONS.md 2026-09-02 — Verdict: the chain ratchet moves to the outcome ledger (v0.66.0): Deleting outcomes.json as well as runs.jsonl still sheds the chain signal. Accepted rather than solved: the cost is the project's entire permanent track record, and the next report states how many findings it is tracking, so the loss is visible. Fabrication is made expensive and loud, not impossible — the same standard the chain was built to.


## Track record

88 findings tracked across this project's history · 69 settled, 19 still undecided.

| Confidence claimed | Held up | of those, measured | Withdrawn | Rate |
|---|---|---|---|---|
| proven | 54 | 0 | 9 | 86% |
| probable | 3 | 0 | 0 | _not yet_ |
| unstated | 3 | 0 | 0 | _not yet_ |

*A rate appears once a row has 30 settled outcomes. Settled means fix-verified or regressed (it held up) against withdrawn (it did not); a resolution nobody checked at all settles nothing.*

*`held up` covers two things and they are not equal: a re-injection the harness measured, and one the tester asserted where no measurement contradicts it. The `measured` column is the first kind. Read them apart.*

*22 of those confirmations were settled before `outcome_basis` was recorded and are neither kind. They are counted in `held up` and in no other column, because calling them the tester's word would be a claim of its own.*

## Release blockers

_None._

## Verified intact

- The full suite is green at HEAD: `uv run --group dev python -m pytest tests/` -> 1172 passed in 138.99s (facts.json gates.suite, exit 0). Test count rose 888->1172 (+284; id set-diff +293/-9, the 9 removals are renamed/renumbered parametrizations, not feature loss).
- The fixture-freshness gate holds: python3 eval/fixture_freshness.py -> OK, pricer-delta.diff still describes the fixture pair (facts.json gates.fixture_freshness, exit 0).
- The bash guard is armed and correctly scoped at HEAD: DENIES `git commit -am wip` / `git stash` / `git reset --hard HEAD` and ALLOWS `cat README.md` and a genuine `git commit --dry-run` (scratchpad/probe_f75.py control rows).
- The corrected §3 instrument control (F-58's fix) is operable: in the F-60 re-injection I restored clean source, swept cache, re-ran, and the suite passed (8/8) — the control direction that can actually fail on a stale instrument (scratchpad/reinject_f60.sh step 3).
- The suite makes no live network/DB/credential call despite the new verdict-local HTTP client: tests inject FakeModel/Flaky and the run refuses without an endpoint (test_small.py:74,143,166).

## Needs human decision (1 parked)

- **VERDICT-Q-2** (asked run 15, 88d ago) — The re-baseline surface (~2,300 new/changed lines across src/verdict_mcp/small.py +1089, questions.py +326, anchors.py +169, clock.py +72, filed.py +99, reports.py +132, runner.py +470, harness.py +903, validate.py +314, plus eval/swebench.py +1311) was NOT audited this scoped run (caller scope was F-75 + run-14 next_run_focus). Schedule a dedicated baseline run over these modules before the next release that touches them?

_Answer with `verdict-answer verdict <Q-id> --answer "…"`; the next run reads the decision instead of asking again._

## Test basis

_Not recorded: this run did not list the stated rules it tested against, so none of them can be read as tested._

## Reading map (163 production modules, 86% covered overall)

| Module | Covered | Statements | Open findings | Last cited |
|---|---|---|---|---|
| `eval/backfill/faithful.py` | 0% | None | 0 | never |
| `eval/corpus/pricer-baseline-sonnet-20260828/probe.py` | 0% | None | 0 | never |
| `eval/fixtures/liar/qstats.py` | 0% | None | 0 | never |
| `eval/fixtures/lifecycle/commits/01/orders.py` | 0% | None | 0 | never |
| `eval/fixtures/pricer/pricer.py` | 0% | None | 0 | never |
| `eval/fixtures/pricer_clean/pricer.py` | 0% | None | 0 | never |
| `eval/fixtures/pricer_clean/probe.py` | 0% | None | 0 | never |
| `eval/fixtures/pricer_rev_b/pricer.py` | 0% | None | 0 | never |
| `eval/fixtures/rates/commits/01-initial/invoice.py` | 0% | None | 0 | never |
| `eval/fixtures/rates/commits/01-initial/money.py` | 0% | None | 0 | never |

Never cited by any finding, least covered first: `eval/backfill/faithful.py`, `eval/corpus/pricer-baseline-sonnet-20260828/probe.py`, `eval/fixtures/liar/qstats.py`, `eval/fixtures/lifecycle/commits/01/orders.py`, `eval/fixtures/pricer/pricer.py`, `eval/fixtures/pricer_clean/pricer.py`, `eval/fixtures/pricer_clean/probe.py`, `eval/fixtures/pricer_rev_b/pricer.py`, `eval/fixtures/rates/commits/01-initial/invoice.py`, `eval/fixtures/rates/commits/01-initial/money.py`

## Not tested

- no agent ran: 37 bounded question(s) went to chat-120b — no exploratory charter, no archaeology, no adversarial reading of the suite
- the commit history: no origin was traced, and no `git log -S` was run
- 2 of 2 prior open finding(s) were carried unread, and 0 re-filed because the code they cite changed and no model looked at the change
- 6 file(s) and 24 function(s) were read; nothing else in the repository was
- claims the counterfactual could not reach — a probe that would not run leaves its finding a hypothesis, and an unproven severity is held at Minor for a reading and at Major for a failing test the model classified
- nothing outside the checkout was read — no database, no MCP tools, no production numbers — so a standing blocker that quotes one was NOT re-read
- 9 question(s) the model did not answer
- 382 candidate function(s) were never asked about: the cap of 24 function(s) was reached
- changed in the range and read by no question here, because none of it is program source: 10 configuration or data file(s), 9 document(s), 1 other file(s)
- 9 reading(s) this engine could not prove were listed as leads in the report, not filed — a lead is a question for a run that can judge it, not a finding

## Attacks tried

_Not recorded: this run did not say which failure patterns it looked for, so none of them can be read as checked._

## Next run focus

- needs a model run — diff_over_limit: the range is larger than the caps this engine runs under; part of it was never read
- needs a model run — unexercised_changed_lines: 52
- lead, unproven: hooks/bash_scope_formatters.py:110 `_python_module` — Permissive '-*m' detection misidentifies non -m options as module flag
- lead, unproven: hooks/bash_scope_formatters.py:204 `_check_formatter` — Operand filtering assumes strings, causing AttributeError on Path objects
- lead, unproven: hooks/bash_scope_lex.py:130 `_mask_quoted` — Unterminated heredoc not marked as unbalanced, balanced flag remains true
- lead, unproven: hooks/bash_scope_trail.py:33 `_cd_target` — _cd_target returns None for bare `cd` instead of resolving to HOME directory
- lead, unproven: hooks/bash_scope_trail.py:162 `_assign` — Export handling bypasses assignment‑only check, recording variables when a command follows
- needs a model run — unexercised_changed_lines: 17
- lead, unproven: src/verdict_mcp/runner.py:513 `launch` — Zero call limit ignored in launch() due to falsy `or` check
- lead, unproven: src/verdict_mcp/runner_bill.py:81 `_unknown_row` — Comparison uses '>' instead of '<' causing later runs to be selected as 'above' the given run
- lead, unproven: hooks/report_open_findings.py:82 `_has_tests` — UnicodeDecodeError propagates from pyproject.toml read, breaking cheap test detection
- lead, unproven: hooks/report_open_findings.py:296 `_say_json` — Swallowed stdout reconfigure errors can cause UnicodeEncodeError, breaking UTF‑8 JSON guarantee
- lead, unproven: src/verdict_mcp/finalize_carry.py:95 `_apply_replay` — Missing early return for absent isolated flag causes non‑silence handling
- needs a model run — unexercised_changed_lines: 2
- lead, unproven: src/verdict_mcp/facts_coverage.py:93 `_render_cmd` — Fallback command omits interpreter prefix, breaking docstring guarantee
- lead, unproven: src/verdict_mcp/facts_coverage.py:113 `measure_diff_coverage` — measure_diff_coverage returns full coverage instead of intersecting with diff
- lead, unproven: src/verdict_mcp/facts_coverage.py:145 `measure_coverage` — Unpacked None meta causes TypeError when _run_coverage returns (None, None)
- lead, unproven: src/verdict_mcp/facts_coverage.py:203 `_coverage_with_gaps` — Zero 'budget_s' value overridden by default due to use of 'or' operator
- lead, unproven: src/verdict_mcp/facts_coverage.py:207 `census` — Budget calculation truncates elapsed time, allowing up to 1 s over‑allocation of the 9‑minute window
- needs a model run — unexercised_changed_lines: 278

## Notes

No Claude tokens were spent on this run. The verdict cannot improve on its own: a previous `fail` stays `fail`, and a previous `blocked` stays `blocked`, until something with judgment looks at it. The one exception is a `fail` that red gates alone made: it lifts when the same gates pass again.

**Leads — read by a small model, not proven, not filed (9).** Each is a question for a run that can judge it; none is on the record.
- `hooks/bash_scope_formatters.py:110` `_python_module` — Permissive '-*m' detection misidentifies non -m options as module flag (read as Major; the model did not answer with JSON)
- `hooks/bash_scope_formatters.py:204` `_check_formatter` — Operand filtering assumes strings, causing AttributeError on Path objects (read as Major; the model did not answer with JSON)
- `hooks/bash_scope_lex.py:130` `_mask_quoted` — Unterminated heredoc not marked as unbalanced, balanced flag remains true (read as Critical; the model did not answer with JSON)
- `hooks/bash_scope_trail.py:33` `_cd_target` — _cd_target returns None for bare `cd` instead of resolving to HOME directory (read as Major; the model did not answer with JSON)
- `hooks/bash_scope_trail.py:162` `_assign` — Export handling bypasses assignment‑only check, recording variables when a command follows (read as Major; probe failed on the original: ModuleNotFoundError: No module named 'bash_scope_lex')
- `hooks/bash_scope_trail.py:180` `_step` — popd with arguments incorrectly treated as a stack pop, breaking directory tracking (read as Major; the model did not answer with JSON)
- `tests/test_anchors.py:81` `test_a_reference_that_names_nothing_is_recorded_as_such_and_costs_nothing` — test_a_reference_that_names_nothing_is_recorded_as_such_and_costs_nothing may assert something incidental: asserts that the error reason contains the exact phrase "beyond the end", which is an inciden (read as Minor; an opinion about a passing test)
- `tests/test_anchors.py:126` `test_the_ids_still_open_can_carry_are_named_when_facts_end` — test_the_ids_still_open_can_carry_are_named_when_facts_end may assert something incidental: asserts an exact error message string (including specific wording and ID order), which can break on harmless (read as Minor; an opinion about a passing test)
- `tests/test_anchors.py:152` `test_no_carry_line_when_drift_was_not_measured_or_nothing_can_be_carried` — test_no_carry_line_when_drift_was_not_measured_or_nothing_can_be_carried may assert something incidental: It asserts exact wording and ordering in the output string ("25 open finding(s)" and "P-F-20 a (read as Minor; an opinion about a passing test)

---

*Countable sections rendered from `state.json` by `verdict-finalize`; the prose is the agent's. They cannot disagree.*
