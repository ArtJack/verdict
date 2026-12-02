# QA report — verdict · run 22 (delta)

**VERDICT: pass with risks**

## In short

Nothing here has to stop a release, but some problems should be fixed soon. They are below, the most serious first.

_Not written: this run left no summary for the owner. The findings below are the record._

## Scope

- Range: `d163e8c..5bd7016` · 74 files changed, 4311 insertions(+), 577 deletions(-)
- Branch: `qa/run-22` · measured 2026-12-02T16:14:00Z
- Harness: verdict-qa-mcp 0.96.0 · prompt 62d2a7d0a9cc · `/Users/artjack/Projects/verdict/.claude/worktrees/qa-run-22/src/verdict_mcp/harness.py`
- Judge: verdict-local · model `local:chat-120b` · 45 call(s), 37388 token(s) · 0 question(s) unanswered · no Claude tokens spent
- Evidence drift: 1 of 1 anchored open findings cite code that moved or changed since the evidence was written (VERDICT-F-74)
- Isolation check: **pass** — measured before the gates: no plaintext .env file at the checkout root. The profile's own isolation steps were not executed: this engine runs the profile's gates and reads code, and writes nothing outside the QA root

verdict-local: 24 function(s) in 6 file(s) read one at a time by chat-120b, each in isolation, over the range `d163e8c..5bd7016`. The harness measured the repository; the model answered bounded questions about single functions.

## Gates

| Gate | Result | Exit | Duration | Summary |
|---|---|---|---|---|
| `suite` | pass | 0 | 364.8s | 3714 passed, 23 skipped in 359.97s (0:05:59) |
| `fixture_freshness` | pass | 0 | 0.09s | fixture_freshness: OK — pricer-delta.diff still describes the fixture pair (78 lines) |

Tests: passed 3714, skipped 23, collected 3737
Test-id ledger: 3737 ids · +71 / −0 (set-diff, not summary arithmetic) — id lists truncated to 50 each
Fix verification: 0 verified · 0 refused (cited test still fails at HEAD) · 0 measured but not verifiable
  - 1 open finding(s) cite no test id, so the harness cannot fix-verify them
Diff coverage: 762/1040 changed lines executed (73%) across 28 file(s); 50 test(s) touch the diff
  - production 392/477 (82%) · test code 370/563 (66%) — read production first; a test file's fixtures and `def` lines never carry a test context, so the blended number moves with the shape of the diff
  - 105 of them only in a subprocess the suite spawned — measured, but no test to name
  - eval/fixtures/lifecycle/commits/01/orders.py: unexercised lines 1-80 (no test executed it, and no subprocess the suite spawned recorded a line of it)
  - eval/fixtures/lifecycle/commits/01/test_orders.py: unexercised lines 1-59 (no test executed it, and no subprocess the suite spawned recorded a line of it)
  - src/verdict_mcp/facts_branches.py: unexercised lines 95-96
  - src/verdict_mcp/judgment_lists.py: unexercised lines 90, 92
  - src/verdict_mcp/report_render.py: unexercised lines 41
  - tests/test_branch_coverage.py: unexercised lines 9, 11-12, 14-15, 18, 35, 43, 48, 57, 62, 68, 78
  - tests/test_clusters.py: unexercised lines 8, 10-11, 14, 20, 24, 34, 40, 52, 58
  - tests/test_directory_contents.py: unexercised lines 18-26, 28, 30-33, 35, 37-40, 43, 47-48, 52, 60, 73, 86, 102, 112, 127, 135
  - tests/test_directory_policy.py: unexercised lines 143, 147, 157
  - tests/test_hygiene_facts.py: unexercised lines 76
  - tests/test_hygiene_tables.py: unexercised lines 10-13, 15-16, 18, 23, 29, 33, 38, 44, 59, 80, 86, 103, 110, 119, 132, 140, 150, 156, 164, 178, 189, 196, 206, 219, 233
  - tests/test_judgment_lists.py: unexercised lines 8-9, 11, 13-14, 17, 24, 31, 39, 44, 54, 63, 74, 83, 89, 96, 107, 116, 124, 134
  - tests/test_money_severity.py: unexercised lines 11-12, 14, 16, 19, 23, 33, 44, 51
  - tests/test_report_summary.py: unexercised lines 9, 11-13, 15, 17-18, 20, 25, 32, 38, 43, 54, 62, 68, 79, 88, 94, 100
Branch coverage: 203/208 branches leaving changed lines taken (98%)
  - src/verdict_mcp/hygiene_tables.py: never taken 146->142, 182->178
  - src/verdict_mcp/judgment_lists.py: never taken 89->90
  - src/verdict_mcp/report_render.py: never taken 40->41, 47->46

## Risks

Every finding read here is a `hypothesis` unless a counterfactual proved it. This mode cannot see a defect that spans two functions, and it reads the suite only where the range touched it.

## Where defects cluster

Files holding two or more of this record's 11 findings, by severity weight, over 22 run(s).

- `tests/test_hooks.py`: 3 finding(s), 0 open, weight 3.0
- `tests/test_hooks_0903.py`: 2 finding(s), 0 open, weight 2.0

## Findings — REGRESSED first (1 open of 11 tracked · 1 accepted)

### VERDICT-F-21 — ACCEPTED — Major/P2 — age 4d

The run-history chain's anti-fabrication signal can still be shed by deleting data, and the gate then exits 0: 0.66.0 moved the ratchet into outcomes.json, but the anchor is itself unauthenticated, so removing one JSON key restores `unchained` with the whole track record intact
- Re-reported open per the contract; the fold to `accepted` is verdict-finalize's to write, never the tester's. .qa/accepted.json records it accepted by ArtJack on 2026-09-05 citing 'DECISIONS.md 2026-09-02'.
- Unchanged as a defect and untouched by this range: `git log 0892869..4dc006a --oneline -- src/verdict_mcp/gate.py src/verdict_mcp/state.py` shows gate.py was not touched at all and state.py only for the accepted-risk fold, not for authenticating the anchor.
- Not re-measured this run.
- _Accepted risk — 2026-09-05 by ArtJack, citing DECISIONS.md 2026-09-02 — Verdict: the chain ratchet moves to the outcome ledger (v0.66.0): Deleting outcomes.json as well as runs.jsonl still sheds the chain signal. Accepted rather than solved: the cost is the project's entire permanent track record, and the next report states how many findings it is tracking, so the loss is visible. Fabrication is made expensive and loud, not impossible — the same standard the chain was built to._

### VERDICT-F-74 — STILL_OPEN — Minor/P2 — age 88d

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

87 findings tracked across this project's history · 69 settled, 18 still undecided.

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

## Needs human decision (3 parked)

- **VERDICT-Q-1** (asked run 15, 80d ago · about VERDICT-F-74) — VERDICT-F-74 (Minor): fix the single-keyword `trigger-separated-from-cause` scorer row, or record its acceptance with verdict-accept? It has been 'scorer work owed' since 0.79.0 and is the only single-keyword report_contains row across the seven answer keys.
- **VERDICT-Q-2** (asked run 15, 80d ago) — The re-baseline surface (~2,300 new/changed lines across src/verdict_mcp/small.py +1089, questions.py +326, anchors.py +169, clock.py +72, filed.py +99, reports.py +132, runner.py +470, harness.py +903, validate.py +314, plus eval/swebench.py +1311) was NOT audited this scoped run (caller scope was F-75 + run-14 next_run_focus). Schedule a dedicated baseline run over these modules before the next release that touches them?
- **VERDICT-Q-3** (asked run 15, 80d ago) — The profile's isolation check part (1) grep now matches the verdict-local local-model client (small.py) and will always 'fail' while that feature exists. Refine it to exclude the declared local-model client, or scope it to the test-execution path only?

_Answer with `verdict-answer verdict <Q-id> --answer "…"`; the next run reads the decision instead of asking again._

## Test basis

_Not recorded: this run did not list the stated rules it tested against, so none of them can be read as tested._

## Reading map (145 production modules, 86% covered overall)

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

- no agent ran: 42 bounded question(s) went to chat-120b — no exploratory charter, no archaeology, no adversarial reading of the suite
- the commit history: no origin was traced, and no `git log -S` was run
- 1 of 1 prior open finding(s) were carried unread, and 0 re-filed because the code they cite changed and no model looked at the change
- 6 file(s) and 24 function(s) were read; nothing else in the repository was
- claims the counterfactual could not reach — a probe that would not run leaves its finding a hypothesis, and an unproven severity is held at Minor for a reading and at Major for a failing test the model classified
- nothing outside the checkout was read — no database, no MCP tools, no production numbers — so a standing blocker that quotes one was NOT re-read
- 0 question(s) the model did not answer
- 98 candidate function(s) were never asked about: the cap of 24 function(s) was reached
- changed in the range and read by no question here, because none of it is program source: 24 configuration or data file(s), 14 document(s), 3 other file(s)
- 12 reading(s) this engine could not prove were listed as leads in the report, not filed — a lead is a question for a run that can judge it, not a finding

## Attacks tried

_Not recorded: this run did not say which failure patterns it looked for, so none of them can be read as checked._

## Next run focus

- needs a model run — diff_over_limit: the range is larger than the caps this engine runs under; part of it was never read
- needs a model run — unexercised_changed_lines: 278
- lead, unproven: eval/fixtures/lifecycle/commits/01/orders.py:68 `cancel` — Cancel may trigger negative payout when over‑refunded, causing incorrect ledger debit
- lead, unproven: eval/fixtures/lifecycle/commits/01/orders.py:79 `refund` — Refund always pays full amount, causing over‑payment on repeated calls
- lead, unproven: eval/fixtures/lifecycle/commits/01/orders.py:38 `charge` — Charge method accepts negative cents, permitting invalid charge entries
- lead, unproven: eval/fixtures/lifecycle/commits/01/test_orders.py:11 `test_full_lifecycle_charges_once` — Order charges are recorded in dollars instead of cents, leading to underbilling
- lead, unproven: eval/fixtures/lifecycle/commits/01/test_orders.py:30 `test_cancel_paid_order_refunds_in_full` — Cancel refunds recorded in wrong ledger attribute causing missing entries in ledger.paid_out
- needs a model run — unexercised_changed_lines: 185
- lead, unproven: src/verdict_mcp/census_aliases.py:90 `_inside` — _inside treats repository root as inside, violating strict containment
- lead, unproven: src/verdict_mcp/census_aliases.py:127 `_under` — _under incorrectly treats the repository root as a valid subpath
- lead, unproven: src/verdict_mcp/census_aliases.py:172 `_options` — `paths` option incorrectly converted to list of keys, dropping pattern mappings
- lead, unproven: src/verdict_mcp/local_skip_close.py:195 `close_by_scan` — eligible set mixes int and string IDs causing missed closures
- needs a model run — unexercised_changed_lines: 66
- lead, unproven: src/verdict_mcp/sandbox.py:540 `run` — run() always forces capture_output=True, ignoring caller's capture_output setting
- lead, unproven: src/verdict_mcp/small.py:327 `mint` — Validator uses wrong directory path, mismatching write target
- lead, unproven: tests/test_local_refuted.py:58 `checkout` — checkout fails on empty file set due to missing --allow-empty flag
- lead, unproven: tests/test_local_refuted.py:62 `claim` — Hard‑coded line number always 19 misleads callers
- lead, unproven: tests/test_local_refuted.py:68 `test_a_null_claim_on_a_member_declared_non_null_is_set_aside_with_its_declaration` — Refuter reports the declaration line instead of the claim line, misleading the location of the issue
- needs a model run — unexercised_changed_lines: 2273
- lead, unproven: scripts/check_structure.py:78 `git` — git() discards stdout on non‑zero exit when check=False

## Notes

No Claude tokens were spent on this run. The verdict cannot improve on its own: a previous `fail` stays `fail`, and a previous `blocked` stays `blocked`, until something with judgment looks at it.

**Leads — read by a small model, not proven, not filed (12).** Each is a question for a run that can judge it; none is on the record.
- `eval/fixtures/lifecycle/commits/01/orders.py:68` `cancel` — Cancel may trigger negative payout when over‑refunded, causing incorrect ledger debit (read as Critical; probe_unsafe: argument 1 is not a literal (m.Order(id=1, status='open', paid_cents=0, refunded_cents=10))
- `eval/fixtures/lifecycle/commits/01/orders.py:79` `refund` — Refund always pays full amount, causing over‑payment on repeated calls (read as Critical; probe_unsafe: argument 1 is not a literal (m.Order(id=1, paid_cents=1000, status='completed', refunded_))
- `eval/fixtures/lifecycle/commits/01/orders.py:38` `charge` — Charge method accepts negative cents, permitting invalid charge entries (read as Major; probe_unsafe: calls m.Order().charge, not a function of m)
- `eval/fixtures/lifecycle/commits/01/test_orders.py:11` `test_full_lifecycle_charges_once` — Order charges are recorded in dollars instead of cents, leading to underbilling (read as Critical; probe failed on the original: SyntaxError: invalid syntax)
- `eval/fixtures/lifecycle/commits/01/test_orders.py:30` `test_cancel_paid_order_refunds_in_full` — Cancel refunds recorded in wrong ledger attribute causing missing entries in ledger.paid_out (read as Major; probe failed on the original: SyntaxError: invalid syntax)
- `eval/fixtures/lifecycle/commits/01/test_orders.py:39` `test_return_after_delivery_refunds_what_was_paid` — Refund amount recorded as float dollars instead of integer cents, breaking ledger verification (read as Critical; the line to flip (22) is outside test_return_after_delivery_refunds_what_was_paid)
- `eval/fixtures/lifecycle/commits/01/test_orders.py:52` `test_cannot_ship_an_unpaid_order` — orders.ship raises ValueError instead of OrderError for unpaid orders (read as Major; the proof budget was spent)
- `eval/fixtures/lifecycle/commits/01/test_orders.py:59` `test_cannot_return_an_undelivered_order` — refund() does not check delivery status, allowing refunds on undelivered orders (read as Major; the proof budget was spent)
- `src/verdict_mcp/facts_branches.py:95` `suggested_coverage_cmd` — Early return on probe failure stops evaluation of remaining gates (read as Major; the proof budget was spent)
- `tests/test_branch_coverage.py:35` `test_statement_only_data_reads_unmeasured_never_zero` — Branch coverage incorrectly reported as measured when only statement-only data reads exist (read as Major; the proof budget was spent)
- `tests/test_branch_coverage.py:43` `test_an_arc_that_leaves_the_function_is_named_exit` — Missing branch destination -1 not converted to 'exit' in branch coverage output (read as Minor; the proof budget was spent)
- `tests/test_branch_coverage.py:48` `test_arcs_from_unchanged_lines_are_not_the_change_s` — branch_lines returns numeric percent instead of None when total branches are zero (read as Minor; the proof budget was spent)

---

*Countable sections rendered from `state.json` by `verdict-finalize`; the prose is the agent's. They cannot disagree.*
