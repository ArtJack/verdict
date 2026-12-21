# QA report — verdict · run 26 (re-baseline)

**VERDICT: pass with risks**

## In short

Nothing here has to stop a release, but some problems should be fixed soon. They are below, the most serious first.

The project's tests ran: 4,313 passed, 33 skipped. Nothing new was found in the 24 changed functions read. Still open from before: VERDICT-F-89 (Major): Function _qa_root_for ignores 'repo' argument, producing identical QA roots for different repos; VERDICT-F-74 (Minor): The `trigger-separated-from-cause` eval row scores the presence of the single word 'trigger', so a report… This was a quick automatic check: a small model read 24 changed functions one at a time and left 227 unread, and 273 changed lines are run by no test. A full review would read the rest.

## Scope

- Range: `4bacd0cf310c34d1d78159705a3a521871076e50..95c62f373ae129dd780515062ed603fc4ff9ae1c` · 142 files changed, 11369 insertions(+), 1019 deletions(-)
- Branch: `qa/run-26` · measured 2026-12-14T02:56:26Z
- Harness: verdict-qa-mcp 0.96.4 · prompt 002d53d331a1 · `~/.claude/verdict-ops/verdict-pinned/src/verdict_mcp/harness.py`
- Judge: verdict-local · model `local:chat-120b` · 41 call(s), 65778 token(s) · 0 question(s) unanswered · no Claude tokens spent
- Evidence drift: 2 of 2 anchored open findings cite code that moved or changed since the evidence was written (VERDICT-F-89, VERDICT-F-74)
- Isolation check: **pass** — measured before the gates: no plaintext .env file at the checkout root. The profile's own isolation steps were not executed: this engine runs the profile's gates and reads code, and writes nothing outside the QA root

verdict-local: 24 function(s) in 6 file(s) read one at a time by chat-120b, each in isolation, over the range `4bacd0cf310c34d1d78159705a3a521871076e50..95c62f373ae129dd780515062ed603fc4ff9ae1c`, then 12 function(s) beside a changed rule they share or a changed function they call. The harness measured the repository; the model answered bounded questions about single functions.

## Gates

| Gate | Result | Exit | Duration | Summary |
|---|---|---|---|---|
| `install` | pass | 0 | 4.41s | + verdict-qa-mcp==0.96.4 (from file://~/Projects/verdict/.claude/worktrees/qa-run-26) |
| `suite` | pass | 0 | 447.75s | 4313 passed, 33 skipped in 443.05s (0:07:23) |
| `fixture_freshness` | pass | 0 | 0.07s | fixture_freshness: OK — pricer-delta.diff still describes the fixture pair (78 lines) |

Tests: passed 4313, skipped 33, collected 4346
Test-id ledger: 4346 ids · +454 / −0 (set-diff, not summary arithmetic) — id lists truncated to 50 each
Fix verification: 0 verified · 0 refused (cited test still fails at HEAD) · 0 measured but not verifiable
  - 2 open finding(s) cite no test id, so the harness cannot fix-verify them
Diff coverage: 3969/4242 changed lines executed (94%) across 98 file(s); 50 test(s) touch the diff
  - production 1822/1971 (92%) · test code 2147/2271 (95%) — read production first; a test file's line counts when the suite ran it at all, since its fixtures and `def` lines never carry a test's context
  - 740 of them only in a subprocess the suite spawned — measured, but no test to name
  - eval/mutate.py: unexercised lines 30, 108, 133
  - eval/pin_check.py: unexercised lines 79, 93, 146, 166, 170
  - eval/run_eval.py: unexercised lines 85, 368, 376, 626, 640-641, 694, 696-697, 833 — functions never entered: run_once, main
  - eval/swebench.py: unexercised lines 955, 963, 1626, 1635, 1653 — functions never entered: cmd_rescore
  - eval/sweep.py: unexercised lines 141-142, 174 (no test executed it, and no subprocess the suite spawned recorded a line of it)
  - hooks/bash_scope_gitslots.py: unexercised lines 110-111, 119-120, 188, 196-197, 207, 215, 222, 242, 244
  - hooks/bash_scope_scripts.py: unexercised lines 38-39, 43, 84, 95-97, 122-123, 125, 144, 151, 173-174, 178-179, 184, 207-209, 225, 241 — functions never entered: _to_label_end
  - hooks/bash_scope_tools.py: unexercised lines 117-119
  - src/verdict_mcp/gate_failures.py: unexercised lines 89
  - src/verdict_mcp/local_contract.py: unexercised lines 51, 54
  - src/verdict_mcp/local_findings.py: unexercised lines 25, 245
  - src/verdict_mcp/local_lessons.py: unexercised lines 83
  - src/verdict_mcp/local_probes.py: unexercised lines 32
  - src/verdict_mcp/local_questions.py: unexercised lines 16
  - src/verdict_mcp/local_related.py: unexercised lines 27-30, 140, 236-237
  - src/verdict_mcp/local_related_ask.py: unexercised lines 19-22, 104, 117, 145-146, 160, 183, 217, 234-236, 238, 254
  - src/verdict_mcp/local_related_sources.py: unexercised lines 15-16
  - src/verdict_mcp/local_seeded.py: unexercised lines 55, 96, 108-109, 133-134
  - src/verdict_mcp/local_skip_close.py: unexercised lines 41
  - src/verdict_mcp/local_suite.py: unexercised lines 21
  - src/verdict_mcp/report_rule.py: unexercised lines 22
  - src/verdict_mcp/repro_shape.py: unexercised lines 123-124
  - src/verdict_mcp/sandbox.py: unexercised lines 439-440, 463 — functions never entered: _cut_off
  - src/verdict_mcp/sandbox_base.py: unexercised lines 72-84, 89-94, 102-108 — functions never entered: prepare, give_up_port, drop_bootstrap
  - src/verdict_mcp/small.py: unexercised lines 102, 113, 127-132, 219-221
  - src/verdict_mcp/standing_lift.py: unexercised lines 104-105
  - tests/test_committed_record.py: unexercised lines 36, 60-62, 65
  - tests/test_hooks_1210.py: unexercised lines 30, 120
  - tests/test_hooks_git_slots.py: unexercised lines 158
  - tests/test_hooks_scripts.py: unexercised lines 186
  - tests/test_sandbox_launchd.py: unexercised lines 62, 64-66, 71-72, 74-76, 90-96, 99-104, 110-113, 115-116, 118-122, 124, 131-135, 137-142, 164-168, 176-179, 182-184, 186-187 — functions never entered: _probe, _domain, test_the_rules_alone_give_no_port_to_launchservices_or_apple_events, test_without_its_bootstrap_port_boxed_code_reaches_no_launchd, test_without_its_bootstrap_port_boxed_code_reaches_no_launchd.call, test_launchctl_and_lsappinfo_in_the_box_see_nothing, test_a_gate_in_the_box_knows_its_user_by_the_two_names_passed, test_a_model_written_repro_in_the_box_knows_its_user_too
  - tests/test_tmp_scratch.py: unexercised lines 31, 37-38, 203-205, 207-213, 216-217, 225-236, 238-239, 242-243, 263-269, 271, 273, 276-278, 280-282, 284-286 — functions never entered: _run, test_verdict_run_clears_the_testers_own_scratch_once_the_run_is_over, test_an_eval_run_takes_its_testers_scratch_into_its_workdir
  - tests/test_verification.py: unexercised lines 415-416, 421-422, 424-426 — functions never entered: test_in_a_box_that_denies_the_git_directory_the_note_says_the_box_refused
Branch coverage: 865/980 branches leaving changed lines taken (88%)
  - eval/mutate.py: never taken 132->133
  - eval/run_eval.py: never taken 375->376, 640->641, 640->643, 696->697, 696->698
  - eval/swebench.py: never taken 962->963
  - hooks/bash_scope_gitslots.py: never taken 113->112, 158->160, 165->148, 169->171, 187->188, 206->207, 208->210, 214->215, 221->222, 223->218
  - hooks/bash_scope_scripts.py: never taken 37->38, 42->43, 58->60, 67->69, 77->84, 95->96, 95->97, 121->122, 122->103, 122->123
  - hooks/bash_scope_tools.py: never taken 60->62, 116->117, 117->118, 117->119
  - src/verdict_mcp/gate_failures.py: never taken 88->89, 94->86
  - src/verdict_mcp/local_contract.py: never taken 50->51, 52->54, 74->68
  - src/verdict_mcp/local_findings.py: never taken 244->245, 256->exit, 269->271
  - src/verdict_mcp/local_lessons.py: never taken 82->83, 171->161
  - src/verdict_mcp/local_related.py: never taken 138->140
  - src/verdict_mcp/local_related_ask.py: never taken 103->104, 116->117, 149->151, 159->160, 182->183, 216->217, 221->228, 228->230, 233->234, 234->235
  - src/verdict_mcp/local_seeded.py: never taken 51->55, 52->55, 95->96
  - src/verdict_mcp/report_rule.py: never taken 19->22
  - src/verdict_mcp/repro_shape.py: never taken 122->123, 125->134
  - src/verdict_mcp/sandbox.py: never taken 462->463
  - src/verdict_mcp/sandbox_base.py: never taken 72->73, 72->74, 90->91, 90->92, 102->103, 102->104, 105->106, 105->107
  - src/verdict_mcp/small.py: never taken 218->219, 220->218, 220->221
  - tests/test_committed_record.py: never taken 35->36, 64->65
  - tests/test_harness.py: never taken 578->exit
  - tests/test_hooks_1210.py: never taken 29->30, 119->120
  - tests/test_hooks_git_slots.py: never taken 157->158
  - tests/test_hooks_scripts.py: never taken 185->186
  - tests/test_local_ranged_suite_reading.py: never taken 42->44
  - tests/test_sandbox_launchd.py: never taken 71->72, 71->76, 74->71, 74->75, 95->96, 95->99, 111->112, 111->113, 133->134, 133->135
  - tests/test_tmp_scratch.py: never taken 30->31, 205->207, 205->208, 233->234, 233->238, 242->exit, 242->243, 285->exit, 285->286

## Risks

Every finding read here is a `hypothesis` unless a counterfactual proved it. This mode sees a defect that spans two functions only where it put them side by side: a changed rule beside its siblings, a changed contract beside its callers. It reads the suite only where the range touched it.

## Where defects cluster

Files holding two or more of this record's 12 findings, by severity weight, over 26 run(s).

- `tests/test_hooks.py`: 3 finding(s), 0 open, weight 3.0
- `tests/test_hooks_0903.py`: 2 finding(s), 0 open, weight 2.0

## Findings — REGRESSED first (2 open of 12 tracked · 1 accepted)

### VERDICT-F-89 — STILL_OPEN — Major/P1 — REAL_DEFECT — age 5d

Function _qa_root_for ignores 'repo' argument, producing identical QA roots for different repos
- COUNTERFACTUAL (both runs in the scratch copy at /var/folders/95/670m4j2n4738g9pq1tq1mq8c0000gn/T/verdict-cf-ne9rsyw7/tree, PYTHONDONTWRITEBYTECODE=1, __pycache__ swept, import verified inside the scratch, environment allowlisted): `m._qa_root_for('proj', 'repo')` returns "PosixPath('~/.claude/verdict/proj')" at HEAD; with src/verdict_mcp/runner.py:203 changed from `return state_home() / project       # first run: the agent will create it` to `return state_home() / project / repo  # first run: the agent will create it` it returns "PosixPath('~/.claude/verdict/proj/repo')". the value follows the line: flipping it changed the result.
- src/verdict_mcp/runner.py:199 — read against the function's own contract
- excerpt:
def _qa_root_for(project, repo) -> Path:
    root = resolve_root(project)
    if root is not None:
        return root
    return state_home() / project       # first run: the agent will create it
- Never measured — no `verification_test` declared
- Exercised and green: `test_escalate.test_a_capped_normal_run_is_told_its_cap_and_an_uncapped_one_nothing`, `test_escalate.test_a_lite_run_is_a_capped_normal_run_told_its_budget_and_billed`, `test_escalate.test_a_run_stopped_at_its_dollar_cap_is_not_retried`, `test_escalate.test_a_session_ending_without_state_is_still_retried_once`, `test_escalate.test_an_escalation_run_hands_the_tester_the_packet_and_a_cap` — these run the cited lines and do not fail on the defect; the assertion to review, and where a regression test belongs
- Cited code moved since the evidence was written: src/verdict_mcp/runner.py:203 (now line 205), src/verdict_mcp/runner.py:199 (now line 201)
- _Carried by id, not re-read this run: the cited code did not move; the evidence is as last filed_
- Root cause: The function is meant to determine a QA root using both 'project' and 'repo', but it completely ignores the 'repo' argument, returning a path based solely on 'project'. → not investigated in local mode

### VERDICT-F-21 — ACCEPTED — Major/P2 — age 4d

The run-history chain's anti-fabrication signal can still be shed by deleting data, and the gate then exits 0: 0.66.0 moved the ratchet into outcomes.json, but the anchor is itself unauthenticated, so removing one JSON key restores `unchained` with the whole track record intact
- Re-reported open per the contract; the fold to `accepted` is verdict-finalize's to write, never the tester's. .qa/accepted.json records it accepted by ArtJack on 2026-09-05 citing 'DECISIONS.md 2026-09-02'.
- Unchanged as a defect and untouched by this range: `git log 0892869..4dc006a --oneline -- src/verdict_mcp/gate.py src/verdict_mcp/state.py` shows gate.py was not touched at all and state.py only for the accepted-risk fold, not for authenticating the anchor.
- Not re-measured this run.
- _Accepted risk — 2026-09-05 by ArtJack, citing DECISIONS.md 2026-09-02 — Verdict: the chain ratchet moves to the outcome ledger (v0.66.0): Deleting outcomes.json as well as runs.jsonl still sheds the chain signal. Accepted rather than solved: the cost is the project's entire permanent track record, and the next report states how many findings it is tracking, so the loss is visible. Fabrication is made expensive and loud, not impossible — the same standard the chain was built to._

### VERDICT-F-74 — STILL_OPEN — Minor/P2 — age 100d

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

- **VERDICT-Q-2** (asked run 15, 92d ago) — The re-baseline surface (~2,300 new/changed lines across src/verdict_mcp/small.py +1089, questions.py +326, anchors.py +169, clock.py +72, filed.py +99, reports.py +132, runner.py +470, harness.py +903, validate.py +314, plus eval/swebench.py +1311) was NOT audited this scoped run (caller scope was F-75 + run-14 next_run_focus). Schedule a dedicated baseline run over these modules before the next release that touches them?

_Answer with `verdict-answer verdict <Q-id> --answer "…"`; the next run reads the decision instead of asking again._

## Test basis

_Not recorded: this run did not list the stated rules it tested against, so none of them can be read as tested._

## Reading map (180 production modules, 87% covered overall)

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

- no agent ran: 33 bounded question(s) went to chat-120b — no exploratory charter, no archaeology, no adversarial reading of the suite
- the commit history: no origin was traced, and no `git log -S` was run
- 2 of 2 prior open finding(s) were carried unread, and 0 re-filed because the code they cite changed and no model looked at the change
- 6 file(s) and 24 function(s) were read; nothing else in the repository was
- everything a counterfactual would show: proving disabled: no Python interpreter in the gate (`uv run --group dev python -m pytest tests/`), so every finding from reading is a hypothesis, and a failing test the model classified is held at Major
- nothing outside the checkout was read — no database, no MCP tools, no production numbers — so a standing blocker that quotes one was NOT re-read
- 0 question(s) the model did not answer
- 227 candidate function(s) were never asked about: the cap of 24 function(s) was reached
- 13 of 25 question(s) about a changed rule's siblings or a changed contract's callers were left at the cap
- changed in the range and read by no question here, because none of it is program source: 12 configuration or data file(s), 29 document(s), 3 other file(s)
- 8 reading(s) this engine could not prove were listed as leads in the report, not filed — a lead is a question for a run that can judge it, not a finding

## Attacks tried

_Not recorded: this run did not say which failure patterns it looked for, so none of them can be read as checked._

## Next run focus

- needs a model run — diff_over_limit: the range is larger than the caps this engine runs under; part of it was never read
- needs a model run — unexercised_changed_lines: 273
- lead, unproven: eval/run_eval.py:861 `main` — `--repeat 0` yields empty runs causing IndexError when accessing runs[0]
- lead, unproven: eval/swebench.py:964 `ledger_line` — ledger_line replaces home path inside longer names due to missing left-side boundary
- lead, unproven: eval/mutate.py:177 `main` — Uncaught SystemExit from census aborts CLI output
- lead, unproven: eval/run_mutation.py:155 `main` — census can raise SystemExit, causing main() to exit abruptly
- lead, unproven: hooks/bash_scope_scripts.py:203 `_awk_tokens` — _awk_tokens fails to treat newlines as whitespace, breaking token separation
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

## Notes

No Claude tokens were spent on this run. The verdict cannot improve on its own: a previous `fail` stays `fail`, and a previous `blocked` stays `blocked`, until something with judgment looks at it. The one exception is a `fail` that red gates alone made: it lifts when the same gates pass again.

**Leads — read by a small model, not proven, not filed (8).** Each is a question for a run that can judge it; none is on the record.
- `eval/run_eval.py:861` `main` — `--repeat 0` yields empty runs causing IndexError when accessing runs[0] (read as Major; no counterfactual was attempted)
- `eval/swebench.py:964` `ledger_line` — ledger_line replaces home path inside longer names due to missing left-side boundary (read as Major; no counterfactual was attempted)
- `eval/mutate.py:177` `main` — Uncaught SystemExit from census aborts CLI output (read as Major; read as a caller of `census` (eval/mutate.py:108), which this range changed so that it can raise SystemExit; not executed)
- `eval/run_mutation.py:155` `main` — census can raise SystemExit, causing main() to exit abruptly (read as Critical; read as a caller of `census` (eval/mutate.py:108), which this range changed so that it can raise SystemExit; not executed)
- `hooks/bash_scope_scripts.py:203` `_awk_tokens` — _awk_tokens fails to treat newlines as whitespace, breaking token separation (read as Major; read beside `_sed_commands` (hooks/bash_scope_scripts.py:100), which checks the same rule through `_skip_delimited`; a comparison of two functions, not executed)
- `hooks/qa_paths.py:98` `note_checkout_under_test` — note_checkout_under_test misses checkouts when start path contains ~ or symlinks (read as Major; read beside `is_allowed_path` (hooks/qa_paths.py:103), which checks the same rule through `UNDER_TEST`; a comparison of two functions, not executed)
- `src/verdict_mcp/local_chunks.py:162` `chunks_of` — Off‑by‑one error allows chunks larger than MAX_SOURCE_LINES (read as Major; read beside `chunk_of` (src/verdict_mcp/local_related_ask.py:140), which checks the same rule through `MAX_SOURCE_LINES`; a comparison of two functions, not executed)
- `src/verdict_mcp/local_related.py:102` `rule_shaped` — rule_shaped uses `ident in _STOP` instead of regex match, leading to incorrect stop handling (read as Major; read beside `rules_in` (src/verdict_mcp/local_lessons.py:155), which checks the same rule through `_STOP`; a comparison of two functions, not executed)

---

*Countable sections rendered from `state.json` by `verdict-finalize`; the prose is the agent's. They cannot disagree.*
