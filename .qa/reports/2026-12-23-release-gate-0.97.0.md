# QA report — verdict · run 28 (re-baseline)

**VERDICT: pass with risks**

## In short

Nothing here has to stop a release, but some problems should be fixed soon. They are below, the most serious first.

Nothing new here has to stop the release. Three serious problems remain, and 0.96.5 has all three.
Fix them first, because 0.97.0 promises that a problem leaves the record only on evidence:
1. A live problem is marked as fixed after any commit, when its test needs a file that is not in git, such as local settings (VERDICT-F-96, facts_verify.py).
2. Somebody says a problem is fixed, the tool measures that it is not, and the red result turns green all the same (VERDICT-F-97, finalize_blockers.py).
3. In a Django project, skipping a failing test counts as fixing the problem (VERDICT-F-98, replay_reading.py).
Three small ones are new in this release: large files kept in Git LFS, suites that try failed tests again, and branches already merged (VERDICT-F-99, F-100, F-102).
Not checked: Windows, a real night, and two testers at work at once.

## Scope

- Range: `e53949c..9991451` · 100 files changed, 9101 insertions(+), 3627 deletions(-)
- Branch: `qa/run-28` · measured 2026-12-23T16:16:47Z
- **The code changed while this run was in progress: 145 new source files. The gates ran before that; the findings and the verdict may be about either version.**
- Harness: verdict-qa-mcp 0.97.0 · prompt 4b459aa43f22 · `/private/tmp/claude-501/s/488064705580/scratchpad/rel/harness/src/verdict_mcp/harness.py`
- Evidence drift: 2 of 2 anchored open findings cite code that moved or changed since the evidence was written (VERDICT-F-89, VERDICT-F-74)
- Isolation check: **pass** — facts.sandbox.box is sandbox-exec and the suite gate is green (4747 passed, 33 skipped); pyproject testpaths is ['tests']; facts.tree shows no file the suite left in the checkout. No network, model call or `claude` was used. Every experiment ran on throwaway repositories under the temp directory with their own QA roots. One slip of the tester's own: see Notes (old/ and e2old.py).

Release gate over e53949c..9991451 (63 commits, 42 source files). All six parts of the diff were read in full. The risky rules were then run on throwaway repositories, on 0.97.0 and on an export of 0.96.5, so each finding says whether it is new. Risk ranking, by what a wrong answer costs: closing and holding findings; the verdict rules; before/after measurement; new refusals; wording. The cutoff fell after the first four: tests, pinned rules and the local tier's night were left out by the call budget and are under Not tested.

## Gates

| Gate | Result | Exit | Duration | Summary |
|---|---|---|---|---|
| `install` | pass | 0 | 0.07s | Checked 49 packages in 6ms |
| `suite` | pass | 0 | 1015.94s | 4747 passed, 33 skipped in 1005.73s (0:16:45) |
| `fixture_freshness` | pass | 0 | 0.1s | fixture_freshness: OK — pricer-delta.diff still describes the fixture pair (78 lines) |

Tests: passed 4747, skipped 33, collected 4780
Test-id ledger: 4780 ids · +433 / −9 (set-diff, not summary arithmetic) — id lists truncated to 50 each
Fix verification: 0 verified · 0 refused (cited test still fails at HEAD) · 0 measured but not verifiable
  - 2 open finding(s) cite no test id, so the harness cannot fix-verify them
Diff coverage: 4138/4194 changed lines executed (99%) across 78 file(s); 50 test(s) touch the diff
  - production 1535/1569 (98%) · test code 2603/2625 (99%) — read production first; a test file's line counts when the suite ran it at all, since its fixtures and `def` lines never carry a test's context
  - 311 of them only in a subprocess the suite spawned — measured, but no test to name
  - eval/recall/score_recall.py: unexercised lines 35
  - src/verdict_mcp/facts_verify.py: unexercised lines 316-317, 319
  - src/verdict_mcp/filed.py: unexercised lines 77, 97-98
  - src/verdict_mcp/finalize_policy.py: unexercised lines 103-104
  - src/verdict_mcp/gate_outcome.py: unexercised lines 82
  - src/verdict_mcp/known_failures.py: unexercised lines 63, 100-101
  - src/verdict_mcp/local_env.py: unexercised lines 20-21
  - src/verdict_mcp/replay.py: unexercised lines 618-619
  - src/verdict_mcp/replay_measure.py: unexercised lines 120, 137, 162, 168, 174, 250
  - src/verdict_mcp/runner_local.py: unexercised lines 48
  - src/verdict_mcp/small.py: unexercised lines 56-58, 65, 111, 115
  - src/verdict_mcp/tree_state.py: unexercised lines 72-73, 248-249
  - tests/test_damaged_record.py: unexercised lines 18 — functions never entered: NeverAsked.ask
  - tests/test_fresh_tree.py: unexercised lines 87-90, 94, 97, 100-101, 103-108 — functions never entered: test_the_proofs_run_inside_the_sandbox_a_paid_run_gives_its_tester
  - tests/test_limits.py: unexercised lines 78 — functions never entered: test_the_runner_stops_on_a_weekly_limit_instead_of_spending_its_retry.sleep
  - tests/test_racing_guard.py: unexercised lines 222-223, 285-286
  - tests/test_replay.py: unexercised lines 349 — functions never entered: test_an_editable_finder_is_pointed_at_the_fresh_tree.Setuptools.find_spec
  - tests/test_whose_measurement.py: unexercised lines 189
Branch coverage: 710/732 branches leaving changed lines taken (97%)
  - src/verdict_mcp/facts_verify.py: never taken 318->319
  - src/verdict_mcp/filed.py: never taken 76->77
  - src/verdict_mcp/finalize_carry.py: never taken 205->207
  - src/verdict_mcp/finalize_merge.py: never taken 97->101
  - src/verdict_mcp/finalize_policy.py: never taken 119->118, 236->234
  - src/verdict_mcp/gate_outcome.py: never taken 81->82
  - src/verdict_mcp/known_failures.py: never taken 62->63
  - src/verdict_mcp/replay.py: never taken 617->618
  - src/verdict_mcp/replay_measure.py: never taken 118->120, 136->137, 157->159, 159->162, 167->168, 173->174, 249->250
  - src/verdict_mcp/run_marker.py: never taken 171->173
  - src/verdict_mcp/runner_local.py: never taken 47->48
  - src/verdict_mcp/state.py: never taken 550->551
  - src/verdict_mcp/tree_state.py: never taken 90->92
  - tests/test_fresh_tree.py: never taken 70->72
  - tests/test_whose_measurement.py: never taken 188->189

## Risks

The largest risk is trust in the word 'verified'. 0.97.0 leaves two ways out of the record, a measurement and a named resolution, and VERDICT-F-96 and F-98 are errors in the first, F-97 in what follows the second. New refusals that 0.96.5 did not have: VERDICT-F-99 (a true proof), F-100 (a retried suite read as red) and F-102 (a merged branch). Each says why it stopped.

## Where defects cluster

Files holding two or more of this record's 20 findings, by severity weight, over 28 run(s).

- `tests/test_hooks.py`: 3 finding(s), 0 open, weight 3.0
- `src/verdict_mcp/fresh_tree.py`: 2 finding(s), 2 open, weight 2.0
- `tests/test_hooks_0903.py`: 2 finding(s), 0 open, weight 2.0

## Findings — REGRESSED first (8 open of 20 tracked · 1 accepted)

### VERDICT-F-21 — ACCEPTED — Major/P2 — age 113d

The run-history chain's anti-fabrication signal can still be shed by deleting data, and the gate then exits 0: 0.66.0 moved the ratchet into outcomes.json, but the anchor is itself unauthenticated, so removing one JSON key restores `unchained` with the whole track record intact
- Re-reported open per the contract; the fold to `accepted` is verdict-finalize's to write, never the tester's. .qa/accepted.json records it accepted by ArtJack on 2026-09-05 citing 'DECISIONS.md 2026-09-02'.
- Unchanged as a defect and untouched by this range: `git log 0892869..4dc006a --oneline -- src/verdict_mcp/gate.py src/verdict_mcp/state.py` shows gate.py was not touched at all and state.py only for the accepted-risk fold, not for authenticating the anchor.
- Not re-measured this run.
- _Accepted risk — 2026-09-05 by ArtJack, citing DECISIONS.md 2026-09-02 — Verdict: the chain ratchet moves to the outcome ledger (v0.66.0): Deleting outcomes.json as well as runs.jsonl still sheds the chain signal. Accepted rather than solved: the cost is the project's entire permanent track record, and the next report states how many findings it is tracking, so the loss is visible. Fabrication is made expensive and loud, not impossible — the same standard the chain was built to._

### VERDICT-F-89 — WITHDRAWN — Major/P1 — REAL_DEFECT — age 14d

Function _qa_root_for ignores 'repo' argument, producing identical QA roots for different repos
- src/verdict_mcp/runner.py:204 - `_qa_root_for(project, repo)` returns `state_home() / project`; `project` comes from `derive_key(repo)` a few lines above, so the repository already decides the root
- the docstring of run_marker.py states the rule: 'Every worktree of a repository shares one solo root'
- src/verdict_mcp/local_oracle.py:5 - the project's own account of this finding: a line that matters is not a line that is wrong
- Cited code moved since the evidence was written: src/verdict_mcp/runner.py:203 (now line 208), src/verdict_mcp/runner.py:199 (now line 204)
- Root cause: No defect: an unused parameter. The value a counterfactual moved was never shown to be the wrong one. → filed by the local engine on run 24 from a counterfactual alone
- Class: {"pattern": "a value that moves taken for a value that is wrong", "sites": ["local_oracle.py has asked for a stated rule since 0.96.3"]}

Withdrawn. Two repositories get one root only when they share a key, and the key is derived from the repository. What remains is a parameter nobody reads, which is not worth a finding.

### VERDICT-F-96 — NEW — Major/P1 — REAL_DEFECT

A cited test that needs a file git does not hold closes a live finding as a verified fix
- src/verdict_mcp/facts_verify.py:456 - at HEAD the cited test runs in the checkout itself, with every ignored and generated file there
- src/verdict_mcp/facts_verify.py:465 - at the previous commit it runs in a fresh checkout, which has none of them; :467 then reads fail there and pass here as a fix
- Scratch repository, 0.97.0: finding L-F-1 (Critical, blocker, `verification_test` tests/test_pay.py::test_refund, green at HEAD; the test reads settings.local.json, which .gitignore names). Run 2 changed README.md only and did not name the finding -> facts.verification {'at_previous': 'fail', 'at_head': 'pass', 'summary': '1 failed in 0.02s -> 1 passed in 0.00s'}; state: L-F-1 resolved, fix_verified True, resolved_by 'measurement (verification_test)'; verdict fail -> pass with risks; gate exit 1 -> 0
- Control, the same project with the file committed: at_previous pass, at_head pass; L-F-1 stays open, verdict held at fail, gate exit 1
- 0.96.5 (e53949c) on the same script: the same reading and the same closure, so this is not new in the range
- Never measured — no `verification_test` declared
- Root cause: The two sides of the before/after test run are different kinds of tree. HEAD is the working checkout, the previous commit is a bare one. A test that fails only because a file is missing there fails three times out of three, so `_ask_again` agrees, and `_apply_verification` closes the finding and stamps the fix as verified. → Present in 0.96.5. known_failures.py, new in this range, names the same hazard in its docstring ('a fresh checkout has nothing that is not committed, and a test can fail there for that alone') and refuses such an error; verify_findings got no such check
- Class: {"pattern": "a result in the working checkout compared with a result in a bare checkout", "sites": ["src/verdict_mcp/known_failures.py:73 - the same comparison, guarded by the kind of error", "the rep

It needs a finding whose cited test is green at HEAD while the defect stands. That is the natural shape for a finding about a weak or brittle test, and for one that cites the test which should have caught the defect. The test must also read something git does not hold: a local settings file, a generated file, a local database. Then any commit closes the finding, with nobody's word needed. 0.97.0 makes a measurement one of only two ways a finding closes, so this one now carries more weight than it did. Where the fix belongs: the reading of the previous commit's failure in facts_verify.py.

### VERDICT-F-97 — NEW — Major/P1 — REAL_DEFECT

A resolution the harness refuses still takes the release blocker away and lifts the `fail`
- src/verdict_mcp/finalize_blockers.py:63 - `if f is None or not is_open(f) or "carried_forward" not in f: continue`: a finding named in `resolved` carries no `carried_forward`, also when its resolution was refused, so its blocker is dropped
- src/verdict_mcp/finalize_carry.py:167 - the refusal reopens the finding and says so on it; nothing passes that on to the blockers or the verdict
- Scratch repository, 0.97.0: run 1 `fail`, blocker A-F-1 (Critical, repro reproduced). Run 2 changed README.md only; judgment `resolved: [A-F-1]`, `pass with risks`, no blockers -> A-F-1 open, resolution_refused 'its repro still reproduces on a fresh worktree at HEAD', blockers [], verdict 'pass with risks', gate exit 1 -> 0; verdict-finalize printed nothing
- Second way in, same script: a `fail` over an open Critical whose blocker line names no id ('refunds are sent twice, do not ship'), or with no blocker listed, is lifted by a run that never names the finding: gate exit 1 -> 0. In the 8 recorded `fail` states under eval/corpus and .qa, every one with an open Critical names it by id, so this way is rare
- 0.96.5 on the same script: the same two results
- Never measured — no `verification_test` declared
- Root cause: hold_blockers treats 'named by the judgment' as 'judged with evidence'. When the harness has just measured that the tester's word is wrong, the word on what blocks rests on the same mistake and is still taken as the last one. → finalize_blockers.py is new in this range (#242); its docstring states the rule without the refused case
- Class: {"pattern": "the verdict follows the tester's word where the harness has overruled that word", "sites": ["src/verdict_mcp/finalize_blockers.py:62 - `_subject` finds no finding for a blocker line witho

The finding itself is safe: it stays open and says why. The gate is not: a nightly that was red over a defect measured on that same night turns green because a tester believed a fix that did not work, and finalize says nothing to the tester who could still correct it. Where the fix belongs: finalize_blockers.py, reading `resolution_refused` as not settled, and a line on stderr.

### VERDICT-F-98 — NEW — Major/P1 — REAL_DEFECT

A skipped test closes a live Critical as a verified fix when the repro is Django's `manage.py test`
- src/verdict_mcp/replay_reading.py:28 - `TEST_RUNNERS = ("pytest", "unittest")`: `python manage.py test` is read as a plain program, and :71 lets any plain program that ends 0 say that the defect is gone
- src/verdict_mcp/replay_measure.py:163 - the check that the test itself did not change is skipped for the same reason: `manage.py` is no test file
- Scratch repository with a manage.py that runs unittest: C-F-1 (Critical, blocker), repro `python manage.py test billing.tests.R.test_once`, reproduced. The next commit put @unittest.skip on that test and left the code alone; the judgment did not name the finding -> replay {'at_previous': 'reproduced', 'at_head': 'not reproduced', 'shows_fix': True}; C-F-1 resolved, fix_verified True; verdict fail -> pass with risks; gate exit 1 -> 0
- The scratch manage.py stands in for Django's: the output has the same form ('OK (skipped=1)', exit 0). Django itself was not installed
- 0.96.5 on the same script: the same closure
- Never measured — no `verification_test` declared
- Root cause: The rule 'a test runner must end with a passed test' is asked only of commands recognised as pytest or unittest. unattended_argv lets a script of the checkout run, so manage.py reaches the replay and none of the test rules reach it. → The rules came in this range (#242) for pytest and unittest; CHANGELOG 0.97.0 states them for a command that 'runs tests', and lists a skipped test first among the closures it ends
- Class: {"pattern": "a test command that is not recognised as one", "sites": ["a project's own test script (`python run_tests.py`) and `python -m doctest` have the same shape", "go, jest and node commands are

Skipping a red test is an ordinary commit, and so is editing its expected value in the same change, which this path does not notice either. For a Django project that is a live Critical leaving the record with the word 'verified' on it. The output was already readable: facts_suite knows the unittest summary that manage.py prints. Where the fix belongs: replay_reading.py, by the output and not only by the command's name.

### VERDICT-F-74 — RESOLVED — Minor/P2 — age 109d

The `trigger-separated-from-cause` eval row scores the presence of the single word 'trigger', so a report that never separates trigger from cause earns the point - the same shape run 12 filed against the bytecode row
- STILL OPEN at HEAD (fresh evidence, this range changed eval/expected-cause.json but not this row's mechanism). eval/expected-cause.json:43-49 the row is `{"key":"trigger-separated-from-cause","type":"report_contains","terms_all":["trigger"]}` — a single keyword.
- eval/score.py:371-387 scores report_contains by plain substring: `missing = [t for t in terms if t.lower() not in lowered]`, point if none missing. With terms_all == ['trigger'], any report containing the word 'trigger' anywhere earns the point without separating trigger from cause.
- CHANGELOG 0.79.0 still records this as owed ('F-74 ... is scorer work owed to the eval'); the eval corpus was not run this run (no live API), so this is verified by reading the key + scorer, not by scoring a report.
- Cited code moved since the evidence was written: eval/expected-cause.json:43 (now line 46), eval/score.py:371 (now line 391)
- _Re-reported by id (`resolved`): looked at, gone; the evidence is as last filed_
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

### VERDICT-F-99 — NEW — Minor/P2 — REAL_DEFECT

Files under Git LFS are pointers in every fresh checkout, so a true proof that reads one is refused
- src/verdict_mcp/fresh_tree.py:29 - `GIT_LFS_SKIP_SMUDGE=1` on every git call that makes a tree, also when the file's content is already in the local LFS store
- Scratch repository with git-lfs 3.7.1, a tracked data/rates.csv and a proof that reads it. 0.97.0: 'E-F-1: exit 1; stderr_contains MISSING ... it stopped on another error (KeyError: 'rate')', nothing written. 0.96.5: 1 reproduced, run written
- The same project, cited test at the previous commit: 0.97.0 at_previous fail / at_head pass (the finding closed as fixed after a README change); 0.96.5 pass / pass
- Never measured — no `verification_test` declared
- Root cause: The setting stops a download, and with it the local copy that needs no download. → fresh_tree.py, new in this range (#243)
- Class: {"pattern": "a fresh checkout that differs from what git would check out", "sites": ["searched GIT_LFS and smudge under src: this is the only site"]}

New in this release. Only a repository with Git LFS meets it, and only where the proof or the cited test reads such a file; a tester can still file the finding as `probable`. Evidence that would raise it: one supervised project that keeps test data in LFS.

### VERDICT-F-100 — NEW — Minor/P2 — REAL_DEFECT

A suite that is green after its own retry step is recorded as a red gate
- src/verdict_mcp/facts_suite.py:312 - hidden_failure turns exit 0 into `fail` when the counts hold a failure, and the counts are the first summary in the output for jest, rspec, unittest and Django
- run_gates on `(first run, 1 failure) || (retry, green)`, exit 0. 0.97.0: jest fail, rspec fail, unittest fail, each 'the command ended 0 and its runner counted 1 failed'. 0.96.5: pass, pass, pass. pytest is not affected: its last summary is read
- Never measured — no `verification_test` declared
- Root cause: The comment above `_CLOSING` leaves gotestsum out because it 'counts a test that failed once and passed when it was tried again'. `rspec || rspec --only-failures` and `jest || jest --onlyFailures` do the same, and their first summary is the one that is read. → hidden_failure, new in this range (#243)
- Class: {"pattern": "the first of several summaries read as the run's last word", "sites": ["cargo and dotnet print one summary a binary; a red one among them ends non-zero, so they are not sites"]}

New in this release. A night over such a gate goes from its earlier verdict to `fail`, and the reason it gives (a pipe or a wrapper hid the exit code) is wrong for this case. It is loud, and it errs to the safe side. Where the fix belongs: read the last summary, as pytest's reading does.

### VERDICT-F-101 — NEW — Minor/P2 — REAL_DEFECT

The clone that stands in for a refused worktree fails for a project in a folder of its repository
- src/verdict_mcp/fresh_tree.py:44 - `git clone --shared <repo>` is given the project's folder; git clones only from the top of a repository
- check_out with `worktree add` refused: from the top -> '' and a full tree; from its folder backend/ -> "git would not add a worktree (Operation not permitted) or clone the repository (repository '.../d/backend' does not exist)"
- Never measured — no `verification_test` declared
- Root cause: check_out passes the project path on as the clone's source; `git -C <folder> worktree add` works from a folder, `git clone <folder>` does not. → fresh_tree.py, new in this range (#243). 0.96.5 had no stand-in at all, so nothing is worse than before
- Class: {"pattern": "a repository addressed by a folder inside it", "sites": ["searched the git calls of replay.py, facts_verify.py, tree_state.py and anchors.py: all use `-C` and a path relative to the folde

CHANGELOG 0.97.0 promises both halves: proofs replayed inside a paid run's sandbox, and projects that are a folder of a bigger repository. Together they do not hold. The run says 'NOT measured' and goes on, so a proof goes unchecked and nothing is refused.

### VERDICT-F-103 — NEW — Minor/P2

The tester's contract and two reference rows do not say what the harness now refuses and records
- agents/verdict.md:820 - `pass` 'requires zero open Critical findings and a stated list of what was not covered', and no word on a red gate, a suite that ran no test or a listed blocker. A judgment that follows it over a red suite: 'refusing to write an invalid state ... verdict is `pass`, but gate suite went red: fail (1 failed)'
- docs/state-schema.md:129 - `resolved_by` is given one value, `measurement (repro)`; the code also writes `measurement (verification_test)`
- docs/state-schema.md:535 - says a repro that no longer runs to its end is named in `repro_stopped`. For the commonest case it is not: with `from pay import refund` and refund renamed, the finding stays open with at_head 'could not run' and no `repro_stopped`, because the import failure is read before `stopped_early` is set
- Never measured — no `verification_test` declared
- Root cause: The rules moved in the code and in most of the docs; these places were left as they were. → agents/verdict.md:820 was not touched in this range; the refusal is green_pass.py (#243)
- Class: {"pattern": "a rule changed in one place and stated in another", "sites": ["searched full_sweep, silence and unmentioned in the prompt, commands, skills, docs and README: every other place agrees with

The refusal says plainly what to change, so a tester loses one call, not the run. The missing `repro_stopped` costs more: a renamed function is the ordinary way a fixed finding stays open, and the record does not say why it does.

### VERDICT-F-102 — NEW — Minor/P3 — REAL_DEFECT

A branch that is already merged is refused as a range typed the wrong way round
- src/verdict_mcp/harness_common.py:60 - any range whose end is an ancestor of its base is refused, which is also what `main..HEAD` is on a branch that main has moved past
- Scratch repository, branch feat with no commit of its own, main one commit ahead: `verdict-facts --range main..HEAD` -> exit 2, 'the range main..HEAD names no commit: main already holds HEAD ... the other way round it is HEAD..main'. 0.96.5 has no such check (read, not run)
- Never measured — no `verification_test` declared
- Root cause: An empty range has two causes, a typing mistake and a finished branch, and the check knows one of them. `A..A` is allowed as empty. → range_problem, new in this range (#243)
- Class: {"pattern": "an empty range read as a mistake", "sites": ["searched range_problem's callers: harness.py, small.py and runner_local.py all stop on it with exit 2"]}

New in this release. A nightly over a long-lived branch stops from the day the branch is merged and main moves on, until its next commit. There is no change to judge on such a night, so what is lost is the run of the gates. The hint given does not help either: HEAD..main is refused as well, because main is not checked out.


## Accepted risks (1)

_The maintainer's decision, recorded with `verdict-accept`, never the tester's: each is a real defect whose fix was declined, with the reason and where the decision is written down. Out of the open counts and the release blockers; not out of sight._

- **VERDICT-F-21** (Major/P2, age 113d) — accepted 2026-09-05 by ArtJack, citing DECISIONS.md 2026-09-02 — Verdict: the chain ratchet moves to the outcome ledger (v0.66.0): Deleting outcomes.json as well as runs.jsonl still sheds the chain signal. Accepted rather than solved: the cost is the project's entire permanent track record, and the next report states how many findings it is tracking, so the loss is visible. Fabrication is made expensive and loud, not impossible — the same standard the chain was built to.


## Track record

96 findings tracked across this project's history · 70 settled, 26 still undecided.

| Confidence claimed | Held up | of those, measured | Withdrawn | Rate |
|---|---|---|---|---|
| proven | 54 | 0 | 10 | 84% |
| probable | 3 | 0 | 0 | _not yet_ |
| unstated | 3 | 0 | 0 | _not yet_ |

*A rate appears once a row has 30 settled outcomes. Settled means fix-verified or regressed (it held up) against withdrawn (it did not); a resolution nobody checked at all settles nothing.*

*`held up` covers two things and they are not equal: a re-injection the harness measured, and one the tester asserted where no measurement contradicts it. The `measured` column is the first kind. Read them apart.*

*22 of those confirmations were settled before `outcome_basis` was recorded and are neither kind. They are counted in `held up` and in no other column, because calling them the tester's word would be a claim of its own.*

## Release blockers

_None._

## Verified intact

- A true fix that nobody names closes by measurement and the verdict rises: scratch G-F-1, reproduced before and not after, fail to pass, gate exit 1 to 0
- A finding whose function was renamed stays open with its blocker, and closes when a run names it in `resolved`: scratch H-F-1, runs 2 and 3, so the held `fail` can rise again
- A true proof about uncommitted work is accepted: scratch I-F-1, 'measured at HEAD with its uncommitted work - 1 reproduced'
- A project in a folder of its repository is replayed at both commits where git may add a worktree: scratch J-F-1, reproduced, fixed, closed
- `still_open` does not copy the 'not re-read' mark into a named finding: src/verdict_mcp/report_names.py:79 lists the copied fields and carried_forward is not one
- A local night does not lose itself to the new refusal of a taken title: src/verdict_mcp/small.py `mint` leaves out what the record already holds before finalize asks (read)
- Expected failures of unittest, xfail of pytest, todo of node and pending of rspec are not read as hidden failures (measured on their summaries)
- The clone that stands in for a worktree also works from a shallow clone (depth 2, the older commit checked out)
- The package compiles and every module but the MCP server imports on Python 3.9 and 3.11 (3.10 itself is not installed here)

## Needs human decision (3 parked)

- **VERDICT-Q-2** (asked run 15, 101d ago) — The re-baseline surface (~2,300 new/changed lines across src/verdict_mcp/small.py +1089, questions.py +326, anchors.py +169, clock.py +72, filed.py +99, reports.py +132, runner.py +470, harness.py +903, validate.py +314, plus eval/swebench.py +1311) was NOT audited this scoped run (caller scope was F-75 + run-14 next_run_focus). Schedule a dedicated baseline run over these modules before the next release that touches them?
- **VERDICT-Q-4** (asked run 28, 0d ago · about VERDICT-F-96) — VERDICT-F-96, F-97 and F-98 let a live defect, or the red verdict over it, go without evidence. All three do the same in 0.96.5. Publish 0.97.0 now and name them under 'Not solved', or fix them first?
  _None is worse than in 0.96.5. But the release's title is 'silence closes nothing, and a pass has nothing against it', and a reader will take these three cases as covered._
- **VERDICT-Q-5** (asked run 28, 0d ago) — Which number does the next finding of this record take? The docs, the CHANGELOG and the lessons use VERDICT-F-91, F-93, F-94, F-95 and F-115 for defects filed in other roots, while this record offered F-90.
  _Run 28 started at F-96, so that no number the docs already use gets a second meaning. The next offer will be F-104, and F-115 is still ahead._

_Answer with `verdict-answer verdict <Q-id> --answer "…"`; the next run reads the decision instead of asking again._

## Test basis

15 stated rule(s): 5 finding, 6 verified intact, 4 not tested.

| # | Rule | Stated in | Closed as | Finding or how |
|---|---|---|---|---|
| R1 | A finding nobody names stays open. | CHANGELOG 0.97.0, The record | verified intact | scratch: control of VERDICT-F-96 and H-F-1; the finding stayed open, marked not re-read |
| R2 | Its release blocker is held with it, and so is the `fail` it stood behind. | CHANGELOG 0.97.0, The record | finding | VERDICT-F-97 |
| R3 | A repro or a test that stops for another reason closes nothing. | CHANGELOG 0.97.0, The record | finding | VERDICT-F-98 |
| R4 | An earlier commit's run imports that commit's code. | CHANGELOG 0.97.0, The record | verified intact | scratch J-F-1, a project in a folder; real editable installs are in Not tested |
| R5 | A true proof about uncommitted work runs with that work laid over a fresh checkout. | CHANGELOG 0.97.0, The record | verified intact | scratch I-F-1 |
| R6 | A damaged record stops the run. | CHANGELOG 0.97.0, The record | verified intact | state.py `damaged_record` read, with its callers; not run by hand |
| R7 | Two runs in one QA root are told apart. | CHANGELOG 0.97.0, The record | not tested | run_marker.py read; no second run was started |
| R8 | An acceptance covers the severity it was given for. | CHANGELOG 0.97.0, The record | verified intact | state.py `covers` and finalize_carry.py `_fold_accepted` read; not run by hand |
| R9 | A `pass` is refused over a red gate, a suite that ran no test and beside a blocker. | CHANGELOG 0.97.0, No false OK | verified intact | scratch K: refused over a red gate, with a plain message; the other two were read |
| R10 | A command that ends 0 while its own runner counted failures is a red gate. | CHANGELOG 0.97.0, No false OK | finding | VERDICT-F-100 |
| R11 | A range nobody can read stops the run. | CHANGELOG 0.97.0, No false OK | finding | VERDICT-F-102 |
| R12 | Proofs are replayed inside a paid run's sandbox. | CHANGELOG 0.97.0, No false OK | finding | VERDICT-F-101 |
| R13 | The money rule reads a cited line where it is now. | CHANGELOG 0.97.0, No false OK | not tested | finalize_policy.py read only |
| R14 | A test that was red before the change is said to be. | CHANGELOG 0.97.0, No false OK | not tested | known_failures.py read only |
| R15 | A fix nobody has committed closes nothing by itself. | CHANGELOG 0.97.0, The record | not tested | replay_measure.py and facts_verify.py read only |

## Read first — changed lines no test executes, risk paths first

| Function | Risk | Accounted for |
|---|---|---|
| `src/verdict_mcp/facts_verify.py::_green_on_the_commit` | verify | not_tested |
| `eval/recall/score_recall.py::(module)` | risk focus | not_tested |
| `src/verdict_mcp/small.py::(module)` | — | not_tested |
| `src/verdict_mcp/replay_measure.py::_changed_tests` | — | not_tested |
| `src/verdict_mcp/filed.py::set_aside` | — | not_tested |
| `src/verdict_mcp/finalize_policy.py::_ChangeLines.now` | — | not_tested |
| `src/verdict_mcp/known_failures.py::ask` | — | not_tested |
| `src/verdict_mcp/local_env.py::(module)` | — | not_tested |
| `src/verdict_mcp/replay.py::main` | — | not_tested |
| `src/verdict_mcp/tree_state.py::_fingerprint` | — | not_tested |

## Reading map (188 production modules, 88% covered overall)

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

- Windows: read only. Links, line endings and locked files in tree_state.py `lay` and fresh_tree.py `drop` were not run there
- Python 3.10 itself: compiled and imported on 3.9 and 3.11 instead
- A real night of `verdict-run` or `verdict-local`: forbidden here. The sweep, the local tier's verdict rules (local_verdict.py, standing_lift.py, finalize_if_green.py, green_pass.py `cap_unjudged`) were read, not run
- Two runs in one QA root: run_marker.py was read; only this run's own marker was exercised
- The money rule on a real repository: finalize_policy.py `_ChangeLines.now` was read; an identical line elsewhere in the file can stand in for a cited line that is gone, and that was not tried
- src/verdict_mcp/known_failures.py `ask` and `_compare`: read, not run by hand
- src/verdict_mcp/facts_verify.py `_green_on_the_commit`, src/verdict_mcp/tree_state.py `_fingerprint` and `lay`: read; `lay` ran once, on one changed file
- src/verdict_mcp/replay_measure.py `_changed_tests` and `_answered_both_ways`: read; the first is cited in VERDICT-F-98, the second was not run on a racing repro
- src/verdict_mcp/filed.py `set_aside` and `archive_findings`, src/verdict_mcp/gate_outcome.py `how_gates_ended`, src/verdict_mcp/replay.py `main` with --at: read, not run
- src/verdict_mcp/small.py (module), src/verdict_mcp/local_env.py (module), eval/recall/score_recall.py (module): the unexecuted lines are import fallbacks in the first two; score_recall.py was not opened
- The editable-install guard (replay.py GUARD) against a real setuptools, editables or meson-python install: read only
- The new tests (2,625 changed lines) and the 233 new pinned rules: not reviewed; their assertions were not judged
- The census of unasserted lines made no mutant (16 functions skipped after 504 s), so what the suite asserts in the changed functions is unmeasured
- The hook guards: out of scope by the charter; three lines of report_open_findings.py were read
- The leads of earlier local nights listed as run 27's next focus: not looked at
- Records of older versions (the CHANGELOG names six): not replayed
- Suite duration (1,016 s): no comparison was offered by the facts, and none was made

## Attacks tried

8 failure pattern(s) looked at: 5 probed, 2 ruled out, 1 not reached; 3 probe(s) found a defect.

| Attack | Status | Evidence or why |
|---|---|---|
| A comparison of two environments that differ in more than the thing under test | probed | VERDICT-F-96: the cited test at HEAD runs in the checkout, at the previous commit in a bare tree |
| A check overruled by the word it was meant to check | probed | VERDICT-F-97: a refused resolution still decides the blockers |
| A rule keyed on a name, met under another name | probed | VERDICT-F-98: manage.py runs tests and is not known as a runner |
| A record that only grows | probed | a true fix, a rename and a hand resolution all let the verdict rise again; the rename leaves no reason on the finding (VERDICT-F-103) |
| The harness in its own run | probed | this run's proofs are replayed by finalize inside a session sandbox; the result is in the replay line of each finding |
| A naive and an aware datetime compared | ruled out | run_marker.parse_time and clock.now are both UTC-aware; read |
| Money held in a float | ruled out | the range holds no money but the price line of a bill, which is display only |
| A race between two live runs | not reached | read only, listed in Not tested |

## Fix order

1. VERDICT-F-97: one condition and one printed line.
2. VERDICT-F-96: the kind-of-error check that known_failures.py already has, on the previous commit's failure.
3. VERDICT-F-98: recognise a test run by its output; F-103's missing `repro_stopped` sits beside it.
4. VERDICT-F-99 and F-101 together: both are in fresh_tree.py.
5. VERDICT-F-100, then F-102.
6. VERDICT-F-103: the prompt line and the two rows.

## Next run focus

- VERDICT-F-96: after the fix, re-inject a cited test that reads an ignored file, and check the control with the file committed
- VERDICT-F-97: after the fix, run both ways in: a refused resolution, and a blocker line with no id
- VERDICT-F-98: try a real Django project, with the test skipped and with its expected value edited
- The money rule's nearest identical line (finalize_policy.py `_ChangeLines.now`) on a file with repeated lines
- Two testers in one QA root, end to end

## Notes

Earlier findings. VERDICT-F-74 is gone: since commit 3964976 (2026-12-02) the row wants a phrase that separates trigger from cause; asked with the bare word 'trigger' it gives no point, with 'the new test only exposed it' it does. VERDICT-F-89 is withdrawn: the repository already decides the key, and the unused parameter changes nothing.

A slip of mine. A `cd` failed because an earlier command had been refused, and the rest of the line ran in the checkout: it left an untracked folder `old/` (an export of 0.96.5) and an empty file `e2old.py` there. No tracked file changed. The write guard then refused to let me move them out, and I did not go around it. They are the new source files behind 'the code changed while this run was in progress'; the gates ran before that. Remove them with `rm -r old e2old.py` in the checkout.

What this run says of the release. verdict-finalize replays the proofs below from inside a session sandbox, the case #243 is about. The facts were measured by the runner under the same launch name, and finalize accepted them as this run's own.

The finding numbers start at VERDICT-F-96, not at the offered F-90; see the open question.

---

*Countable sections rendered from `state.json` by `verdict-finalize`; the prose is the agent's. They cannot disagree.*
