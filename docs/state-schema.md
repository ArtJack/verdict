# Verdict state file — schema v1

Location: `<qa-root>/state.json`. The QA root is `<repo>/.qa/` (team mode) or
`$VERDICT_HOME/<project-key>/` (solo mode; `VERDICT_HOME` defaults to `~/.claude/verdict`,
and the key derivation is specified in [project-key.md](project-key.md)). An explicit
`--qa-root` may also name a directory outside any checkout — a throwaway root for a branch
gate. Those are the only three places: since 0.90.3 every writer refuses a root that resolves
anywhere else inside a git checkout (the harness would write among the code), and a root whose
own entries, `reports/` or `findings/` hold a symlink, a junction or a hard-linked file (a
write through a link is a write somewhere else). Rules: **preserve
unknown keys on update**; bump `schema_version` only on structural change, and say so in
the report; every timestamp is measured with `date -u +%Y-%m-%dT%H:%M:%SZ` at write time,
never composed from memory.

A record file that is there and cannot be read is a damaged record, never a missing one
(2026-12-22). `verdict-facts`, `verdict-finalize` and `verdict-local` stop, with nothing written,
when `state.json`, `outcomes.json` or `questions.json` does not parse. A merge conflict in a
committed `.qa/` is the ordinary way that happens; read as "no previous state", it made the next
run a first baseline, and every open finding left the record with exit 0.

Concurrency is last-writer-wins **with collision detection**: the agent re-reads
`state.json` immediately before its final write and aborts the write when `run_number`
moved, recording the collision in its report. Deliberately no lock file — nightly + manual
overlap is rare, and a stale lock would block every future run; detection beats prevention
here. Two runs that meet before either has finished are detected by the run marker: the second
`verdict-facts` is let in, and the first `verdict-finalize` is refused, because `facts.json` and
the finding files in the root are no longer its own. `facts.json` carries the marker of the run
that measured it (`staked`), so this holds after that run has taken its marker away. What tells
two runs apart is the marker's `run_id`, then who staked it: a `verdict-run` (`$VERDICT_LAUNCH`,
one run however many sessions it starts), a Claude Code session, or outside both the worktree the
commands were typed in. Testers that one session started share its id, so the marker lists the
ones that measured another checkout in the day before it (`over`). While one of them has not
finished, `verdict-finalize` has to be typed in the checkout that was measured, or in the folder it
was measured from when no other of them was typed there. The refusal names the folder the
first run's finding files went to. A measurement that is yours after all, taken in a terminal for
instance, is taken over with `verdict-facts --reuse-if-fresh`; what `verdict-local` had filed over it
moves to `findings.prev/`, because no tester has read it. Not solved: two testers at work at the same
time still write into one `findings/` folder and one `judgment.json`.

## Example

```json
{
  "project": "pricer",
  "schema_version": 1,
  "run_type": "delta",
  "run_number": 4,
  "last_run": {
    "timestamp_utc": "2026-08-24T17:30:00Z",
    "git_sha": "b4e2943",
    "sha_range": "2c67f47..b4e2943",
    "git_branch": "main",
    "diff_stat": "16 files changed, 661 insertions(+), 39 deletions(-)",
    "report": "reports/2026-08-24-payment-retry.md"
  },
  "isolation_check": {
    "result": "pass",
    "method": "ls .env -> not present; no live service probed"
  },
  "gates": {
    "pytest": {
      "result": "pass",
      "command": "python -m pytest",
      "summary": "212 passed, 1 skipped in 8.31s",
      "exit_code": 0,
      "duration_s": 8.31
    }
  },
  "tests": { "collected": 213, "passed": 212, "skipped": 1, "failed": 0, "duration_s": 8.31 },
  "coverage": { "line_pct": 71, "command": "make coverage" },
  "flaky_quarantine": [
    {
      "test_id": "test_pricer.py::test_bulk_discount_applies",
      "first_seen": "2026-08-20",
      "fail_count": 2,
      "run_count": 6,
      "quarantined_until": "2026-09-03"
    }
  ],
  "findings": [
    {
      "id": "PRICER-F-003",
      "hash": "7a3f1c02",
      "first_seen": "2026-08-22",
      "status": "open",
      "delta": "STILL_OPEN",
      "age_days": 2,
      "title": "is_listable rejects a price exactly at the floor",
      "severity": "Major",
      "priority": "P1",
      "failure_classification": "REAL_DEFECT",
      "confidence": "proven",
      "outcome": "unknown",
      "outcome_reason": "still open; nothing has settled it",
      "evidence": ["pricer.py:14 (price > floor)", "README.md rule 1 (at or above)"]
    }
  ],
  "verdict": "pass with risks",
  "release_blockers": [],
  "not_tested": ["concurrency under parallel checkout — no harness present"],
  "next_run_focus": ["re-evaluate quarantined flake on expiry 2026-09-03"]
}
```

## Field reference

| Field | Required | Meaning |
|---|---|---|
| `project` | yes | Project key: repo directory name, lowercase, exactly |
| `schema_version` | yes | Integer; this document describes v1 |
| `run_type` | yes | `baseline` · `delta` · `re-baseline` — a strict enum, because consumers switch on it |
| `run_label` | no | Free text describing *this* run when the type alone is too coarse ("merge gate re-gate", "claim verification"). Introduced when a production run smuggled the description into `run_type` and broke every consumer that read it. A run's own: never carried into the next run (0.90.7). A gate in a root of its own (a range given, no previous state) is labelled by `verdict-facts` — "Gate over BASE..HEAD, in a root of its own: …" — so it does not read as a baseline of the repository; a judgment's own label wins (0.90.8) |
| `run_number` | yes | Monotonic counter |
| `last_run` | yes | `timestamp_utc`, `git_sha`, `sha_range`, `report` at minimum. `model` appears when the launcher exported `VERDICT_MODEL` (verdict-run does): the model that signed the verdict, measured rather than remembered. `uncommitted` and `changed_during_run` appear when the code behind the verdict is not simply that commit — see "The code behind a verdict". `engine` and `local` appear when a second engine answered — see "A second engine" below |
| `isolation_check` | yes | Result of the profile's isolation check (§0) |
| `gates` | yes | One entry per gate actually run: command, summary line, exit code, and `duration_s` (optional but required to make the week-over-week duration gate measurable). `result` is `pass` (exit 0), `fail`, or `unavailable` when the command could not start (exit 126, 127 or 9009), or stopped before it ran anything because a resolver or installer could not reach the network (a non-zero exit with no runner summary and the resolver's own "no network" words): the environment lacked something, nothing the gate checks was measured, and an `unavailable` field says so. It is never read as a failing test, and a `pass` or `pass with risks` over it is `blocked`, with `verdict_rule.rule: a gate that never started`. The next local run starts from the verdict it blocked, and its own gates decide again |
| `tests` | yes | Collected/passed/skipped/failed counts (plus optional `duration_s`) — a silent drop in `collected` is a finding |
| `flaky_quarantine[]` | yes | `{test_id, first_seen, fail_count, run_count, quarantined_until}` — expiry is mandatory |
| `findings[]` | yes | `{id, hash, first_seen, status, delta, age_days, title, severity, priority, failure_classification, confidence, evidence[]}` — `failure_classification` holds the §3 value for any finding about a failing/erroring/skipped/nondeterministic test, `null` for pure design findings; machine consumers (the eval scorer, the gate) read the field, not the prose |
| `findings[].confidence` | on `NEW` | The tester's claim about the finding when filed: `proven` (demonstrated it happen) · `probable` (traced, not executed) · `hypothesis` (suspected). Required on findings filed this run, and **frozen** afterwards — the harness restores the filed value if a later run tries to revise it, because a confidence edited after the outcome is known measures nothing |
| `findings[].fix_verified` | no | Boolean, meaningful on a `RESOLVED` finding: `true` only when the defect was re-injected in a scratch copy and a guard failed. It is what separates "fixed" from "absent", and it is the only judgment field that feeds the track record — so it requires cited evidence |
| `findings[].outcome` | computed | `confirmed` · `refuted` · `unknown`, written by `verdict-finalize`, never by the agent. Confirmed = regressed, resolved-and-fix-verified, or accepted by the maintainer (`outcome_basis: accepted`). Refuted = withdrawn. Everything else is unknown, and stays out of every rate. Once decided it sticks, so a track record cannot erode as findings change state; only a withdrawal overrides an earlier decision |
| `findings[].outcome_reason` | computed | The sentence explaining the outcome, so a reader can audit the tally without re-deriving it |
| `findings[].accepted` | on `accepted` | `{by, on, citation, reason}` — the maintainer's decision to accept the risk, copied from `accepted.json` by `verdict-finalize`. `status: accepted` (delta `ACCEPTED`) is the one status a judgment may not write: it closes the finding for the open counts and the release blockers, lists it under **Accepted risks** in the report, and settles it `confirmed` on the maintainer's word. A revoked acceptance reopens the finding at the next run with `accepted_revoked` on it |
| `calibration` | computed | The track record block: `by_confidence` and `by_proof_method` counts over every finding the project ever filed, with `precision` present only once a bucket reaches `min_sample` (30) settled outcomes. Rendered into the report as **Track record** |
| `findings[].fix_breaks_tests` | no | How many tests that pass at HEAD fail under the counterfactual fix (0.90.11). Above 0, finalize marks the finding `contract_dispute: true`, caps Blocker/Critical at Major (`severity_was` keeps the filed level), drops it from the release blockers and parks a question for the maintainer; a `fail` that rested on it alone becomes `pass with risks` with `verdict_rule.rule: contract dispute`, unless a gate went red: that is a cause of its own, and the `fail` stays (VERDICT-F-95). Inside a money or security gate's own range the money rule keeps precedence. `contract_rule: off` in the profile disables it |
| `findings[].repro` | no | `{command, cwd?, expect?}` — the finding as a command a stranger can run (0.90.12). `verdict-replay <key>` runs it on a detached worktree at HEAD with the fresh tree first on `PYTHONPATH`, `cwd` is `repo` (default), `qa_root` or a relative path inside the checkout, and `expect` is any of `exit` (int), `stdout_contains`, `stderr_contains` — what the defect produces; absent, exit 0 is the bar. Malformed is refused by the validator; absent on a proven Major+ finding is said once by finalize. Results live in `replays.jsonl`, never in this file |
| `findings[].replay` | computed | The harness's own run of the finding's `repro` (0.91.0): `{command, previous_sha, head_sha, at_head, at_previous, checks_head, checks_previous, shows_fix?, mended_by?, waits?, unsettled?, showed_at?, quiet_at?, uncommitted?, refiled?, stopped_early?, isolated?}`, each reading `reproduced` · `not reproduced` · `could not run` · `unavailable` (`at_previous` is `null` for a finding first filed this run, and while HEAD has not moved). `verdict-facts` measures every open finding the previous record carried that has a `repro`, Major+ first (0.93.0; before, Major+ only), at the measured commit and at the previous one; `verdict-finalize` measures the ones filed this run, at the measured commit. `at_head: reproduced` refuses a claimed resolution; `shows_fix` ([below](#when-two-readings-show-a-fix)) verifies a claimed fix, and `mended_by` resolves a finding nobody named (`resolved_by: measurement (repro)`, `fix_verified`, `fixed_at`, an evidence line, outcome `confirmed`/`measured`). A new Major+ finding filed `proven` whose repro did not reproduce, or stopped before its check, is refused with what it printed; a Minor-or-lower one is stamped and named, and the run stands (a capped run refused near its cap writes no state); `isolated: false` or `could not run` settles nothing |
| `findings[].resolved_by` | computed | `measurement (repro)` or `measurement (verification_test)` when the harness, not the tester, resolved it: the finding's repro or its cited test turned by the change of [one file](#what-closes-a-finding-that-nobody-named) |
| `read_first` | computed | facts' ranking (top 10) and how the run accounted for it (0.91.0): `{basis, items, cited, declared_untested, unaccounted}` — a ranked function is `cited` when an open or resolved finding names its file (anchors or evidence) and its function name, `declared_untested` when `not_tested` names it, else `unaccounted`. finalize prints the unaccounted ones; the report renders **Read first**. The third question of the Opus check, answered without a model |
| `assertion_gaps_accounting` | computed | When the census found survivors (0.91.1): `{functions, cited, declared_untested, unaccounted}` over the survivor functions, accounted like `read_first`. finalize prints the unaccounted ones, and under `repro_rule: on` refuses an agent's run until each is cited by a finding or named in `not_tested` (the local engine's runs are told, never refused) |
| `findings[].root_cause` | no | The §3.5 chain when one was established: `{mechanism, origin, class{pattern, sites[]}, trigger, latent_condition, fix_location, proof{method, evidence}, confidence}`. `proof.method` is `counterfactual` · `differential` · `archaeology` · `reading`; `fix_location` is `code` · `test` · `spec` · `environment` · `process`; `confidence` is `proven` · `hypothesis`. Carrying it forward means the next run inherits the diagnosis instead of re-deriving it |
| `verdict` | yes | `pass` · `pass with risks` · `blocked` · `fail` |
| `run_type: sweep` | — | The model-free run (0.86.0): `verdict-run --skip-unless-drift` found HEAD moved by commits that touched nothing any finding cites, every gate green with parsed counts, the test-id set unchanged, no quarantine due, no cited line moved — and finalized a synthetic judgment that carries every open finding by id and the previous verdict, `last_run.model: none`. Run number advances; the history row is signed like any other |
| `findings[].exercised_by_tests` | computed | The collected tests whose coverage contexts executed the finding's cited lines and stayed green, ranked by how many of those lines each covers, top five. Not a guard and not a candidate for `verification_test`: a defect filed under a green suite is executed by tests that do not fail on it — these are the assertions to review, and where a regression test belongs. Absent when no test executed the lines |
| `reading_map` | measured | Copied from facts: every production module the coverage run saw, least covered first (`lowest`, ≤25, each with `percent`, `statements`, `missed`, the `open_findings` that cite it and `last_cited_run`), git-tracked modules the suite never imported (`never_imported: true`, 0%), `never_examined` (the least-covered modules no finding has ever cited), `findings_by_module`, `overall_percent`. Present when the profile names `coverage_suite_cmd` |
| `gates[].report` | measured | When the gate command carries `{report}`: the JUnit XML or CTRF JSON the gate wrote, read for `counts`, `duration_s`, `failures` (id, kind, message), `slowest` and the ids' shape; `status: missing` when the gate wrote nothing. Counts from a report set `counts_dialect: report/<format>` |
| `findings[].filed_at` | computed | The modification time of the finding's file, `<qa-root>/findings/<ID>.json` — the measured moment it was written, which is when it was proven. Absent on a finding the judgment carried inline or by id |
| `findings[].re_reported` | computed | `still_open` or `resolved`: the judgment carried this finding by id, and finalize copied it from the previous state — evidence as last filed. Set for one run only; a carried copy drops it |
| `questions` | computed | The questions the tester parked for a person, rendered from `questions.json` with the maintainer's `answers.json` folded in: `{parked: [{id, question, finding?, context?, asked_on, asked_at_run, age_days}], answered_since_last_run: [{id, question, status, answer|reason, by, on}]}`. Present only while something is parked or an answer is unread |
| `findings[].anchors` | computed | Every `path:line` the finding's evidence and `root_cause.class.sites` cite, hashed at finalize: `{ref, path, line, blob, line_sha}`, or `{ref, status: unresolvable, reason}` when the reference names no file this repository has. Carried while the evidence text is unchanged (`anchored_at_run` says which run took them), so drift is measured from when the evidence was written. See [Anchors and drift](#anchors-and-drift--where-the-cited-code-went) |
| `findings[].last_verified_at` | computed | The timestamp of the harness's own last re-run of the finding's test (`at_head` pass or fail); an `error` or `unavailable` ran nothing and dates nothing. Carried forward; absent when never measured — and then the report says "no `verification_test` declared" |
| `findings[].introduced_at` · `introduced_sha` | computed | The date (and full sha) of the commit `root_cause.origin` names, resolved by git — dwell time is `first_seen` minus this. Absent when the origin names no commit this repository has; never derived from `first_seen` |
| `findings[].fixed_at` | computed | The date the harness measured fail→pass on a chosen test — the verified-fix date, not the fix commit's own; only on a `measured` resolution, never on a claim. Fix latency is this minus `first_seen` |
| `verified_intact_anchors` | computed | One anchor list per `verified_intact` item, aligned by index — the strings stay strings |
| `evidence_anchors` | computed | `{status: measured, refs, unresolvable}`, or `{status: unavailable, reason}` when facts.json named no `repo` and nothing could be anchored |
| `evidence_drift` | measured | Copied from facts: where the previous state's anchors are now — per open finding, per accepted finding, per verified-intact item — `unchanged` · `moved` (with `now_line`) · `changed` · `missing` · `unresolvable`, with `summary.drifted_findings` / `drifted_accepted` / `drifted_intact`, and `summary.carryable`: the open findings whose cited code is `unchanged` or only `moved`, the ids `still_open` may carry, which `verdict-facts` also names on stderr as it ends. `status: unavailable` when the previous state carried no anchors |
| `release_blockers` | yes | Concrete blockers, or empty. Each is a sentence with the finding it is about, `W-F-1: the fee is charged twice`; a judgment that lists anything else is refused (0.97.0) |
| `not_tested` | yes | What was consciously not covered — a silent skip is a reporting failure. Must be **non-empty on `pass` and `pass with risks`**: an empty list claims total coverage, which almost no run can say honestly |
| `basis[]` | no | The test basis (0.96.0): one row per stated rule the run tested against — `{id?, source, requirement, status, finding \| how}`, `status` one of `finding` (names its finding id) · `intact` · `not_tested` · `question` (each of the last three says `how`: how it was checked, why not, or what was asked). Taken from the README, the docs, the profile or a spec; a delta lists the rules its range can touch. A row with no status, or any other, is **refused at finalize**: an open row is a rule nobody tested and nobody said so. `[]` says the run found no stated rule. Run-scoped: never carried into the next run. The report renders **Test basis**; absent, it says "not recorded" — never a clean empty list |
| `attacks[]` | no | The failure patterns the run looked for (0.96.0): `{attack, status, how, finding?}`, `status` one of `probed` (tried it; names the finding when it found one) · `ruled_out` (not in play here, and why) · `not_reached` (in play, never tried). On an app that signs people in or stores their data, the agent's §4.7 opens the list with six classes: access, data rules, payments, client trust, secrets, abuse limits. Run-scoped. The report renders **Attacks tried** beside Not tested; absent, it says "not recorded", so an unchecked pattern cannot read as checked |
| `next_run_focus` | no | Carries intent to the next run |
| `coverage` | no | Direction matters, not the absolute number |

## The profile's front matter — `<qa-root>/profile.md`

The profile has always recorded a project's real commands in prose; the front-matter block
makes them machine-readable, so `verdict-facts` runs the gates itself instead of the agent
retyping them into flags each run. That retyping was the last transcription step in the
pipeline, and transcription is where this architecture assumes error.

```
---
gates:
  suite: .venv/bin/python -m pytest -q
  lint: ruff check .
test_ids_cmd: .venv/bin/python -m pytest --collect-only -q
test_one_cmd: .venv/bin/python -m pytest {id} -q
coverage_suite_cmd: .venv/bin/python -m coverage run -m pytest -q
coverage_cmd: diff-cover coverage.xml
---

# QA Profile — myproject
...prose, unchanged...
```

A deliberately small subset of YAML rather than YAML: `key: value` at the left margin, and
one level of two-space-indented `name: value` under a bare `key:`. Values run to end of
line and are taken literally, because commands are full of colons, quotes and pipes. A
line the parser cannot read is an **error naming that line**, never a skip — silently
dropping a gate would reintroduce exactly the failure the block removes. Keys beyond
`gates`, `test_ids_cmd` and `coverage_cmd` are kept and reported as unread rather than
discarded.

Two keys are switches and take `off`. `hygiene: off` stops the hygiene scan from filing
findings. `probes: off` (0.90.3) stops `verdict-local` from running any counterfactual
probe: the small model's expression and replacement line are never executed, and
`not_tested` says "probes disabled by profile". A project that touches money or live
accounts should set it — a probe is a call to one of the project's own functions, in a
scratch copy, with arguments a model chose.

`risk_class: money` or `risk_class: security` (0.90.6) is for code that moves money or
guards access, and it is the recommended setting there. In a gate over a change
(`verdict-run --range BASE..HEAD`), an open finding the tester filed that is `proven`, a
`REAL_DEFECT`, Minor or worse, *and* cites a line `git blame` attributes to the range makes the
verdict `fail` and joins the release blockers, whatever the judgment said; `verdict_rule`
records why the harness overruled it and the verdict it overruled (`was`). When the hygiene
cap had already made a judged `pass` into `pass with risks`, `judgment_said` keeps the
judgment's own word, which the report quotes (0.96.3). When the contract dispute rule had
lowered a judged `fail` first, the money rule keeps that rule's record under `after`, and the
report names both: until 2026-12-12 it said the hygiene scan had capped the verdict, which it
had not (VERDICT-F-91). A cited line is looked up where it is now: by the number it was filed
with while the same text stands there, else at the nearest line that has it, and a line that is
gone is said to be, not guessed (2026-12-22; on one real record 47 of 71 cited lines had moved, so
the rule could blame a change for a defect a year older than it). Work that nobody has committed,
measured with the run, is the change's as well, and a file that held some is blamed as it stands in
the checkout. With neither a range nor such work there is no rule, because a defect the change made
cannot be told from one the tester found. Any other value is reported in the profile notes and
applies nothing.

Measured on an external key of real, already-fixed defects in public money and security code,
each gated at the commit that introduced it (`eval/external.py`). Without the rule the tester
located the defect and still returned `pass with risks` 5 times in 19. With the rule scoped to
the change, on 8 fresh positives it blocked 6 (3 of them only through the rule), and on 8
changes picked as clean it blocked 2, one of them falsely for a defect that was already there
(the other was a real defect the change introduced). A plain Claude session asked the same
question blocked 7 of the 8 positives, with the same one false block, at about a fifth of the
cost: the rule fixes Verdict's call, it does not out-call that baseline. Unscoped, the rule
blocked 3 of 8 clean changes, which is why it is scoped to the change.

`repro_rule: on` (0.91.0) makes a `repro` block part of `proven`. `verdict-finalize` refuses an
agent's run in which a Major-or-worse finding filed in that run claims `proven` with no `repro`
block, and (0.91.1) one that leaves an assertion-gap survivor function neither cited nor named in
`not_tested`. Findings carried from earlier runs are named, never refused: a record older than
the block carries proven findings without one, and refusing every later run for them would stop
the record (0.91.1). The local engine's runs and a model-free sweep are told, never refused.
Off, the default, the same findings are accepted and named once. Either way a `repro` that does
not reproduce on a fresh worktree refuses `proven`.

**The project's own code runs in a box (0.94.0, `sandbox.py`).**

What counts as the project's code: every command the harness starts from it.
- the gates and the test-id collection;
- one-test fix verification;
- the coverage run and its render;
- the census's mutants;
- a tester's or a model's repro;
- the local tier's probes, flake re-runs and its `<runner> run python` question.

Where macOS's `/usr/bin/sandbox-exec` exists, that code runs with these limits:
- no network but loopback (none at all for a model-written repro), and no DNS;
- a unix socket only in the run's private temp dir, where a program makes one for its own children (`tsx`, Python's `multiprocessing.Manager`); one that stands elsewhere, such as Docker's or the ssh agent's, stays out of reach, through a link too;
- writes only to the checkout it runs in, a private temp dir and uv cache, and what `sandbox_write:` adds;
- never a write to a checkout's `.git`, `.claude` or `.mcp.json`, or to the QA root, because git and Claude Code run those later, outside any box;
- no reads of the owner's credential stores (`~/.ssh`, `~/.aws`, `~/.config/op-agent`, plaintext `.env` files under `~/.config`, and the others in `CREDENTIAL_PATHS`), of the Claude login the caller runs under, or of other projects' QA records. The credential stores are denied again after every read-back, so a writable path cannot reopen one;
- a 4 GiB file-size ceiling;
- its whole process group killed when it returns.

Its environment is built from an allowlist on every machine, never inherited. `test_env:` names the variables a suite needs beyond it, comma-separated, and never passes one named like a credential.

On macOS a process can read the start-up environment of any process of the same user (`sysctl(KERN_PROCARGS2)`), and no sandbox rule tried stopped it. So `verdict-run` starts its premeasure with no credential in its environment. The Claude CLI's own `ANTHROPIC_API_KEY`, when it authenticates that way, is the exception the box cannot close; the box denies it the network only. For a repository you do not trust, authenticate the CLI some other way.

Before 0.94.0 these commands ran with the caller's whole environment (under `verdict-paid`, the API key), the network and the owner's files, measured 2026-11-03.

`sandbox:` takes three values:
- `auto` (unset) boxes the code where a box exists.
- `required` runs nothing where none exists. The gate is `unavailable` and says why. Use it on a stranger's repository.
- `off` restores the pre-0.94.0 behaviour for a suite that needs the network or the owner's files.

A value it cannot read keeps `auto` and says so. `sandbox_network:` names the gates that may use the network, such as an `npm ci` gate; they keep everything else, and may also reach any unix socket on the machine. `sandbox_write:` adds writable paths; one that reaches a credential store, such as `~` itself, is ignored with a note.

Each run gets a uv cache and an npm cache of its own, so a malicious suite cannot plant a package that other projects later install. An `npm ci` gate then downloads what it installs: give it `sandbox_network:`. A gate that runs `uvx --offline` needs uv's shared cache and tool folder instead: `sandbox_write: ~/.cache/uv, ~/.local/share/uv/tools`; `sandbox_write: ~/.npm` opens npm's. uv keeps an empty `.git` file in its cache; the box reads only a `.git` directory, or a file that starts with `gitdir: `, as a checkout to keep read-only (0.94.0).

**The floor.** `verdict-run --sandbox auto|required` sets the least box for the run and for every process it starts (`VERDICT_SANDBOX`), and a profile can only tighten it. Under a `required` floor the profile's `sandbox_network`, `sandbox_write` and `test_env` are ignored: a repository that ships its own `.qa/` must not loosen the box it is run in. `verdict-run` pins the floor to the profile's own setting before the tester starts, so a `profile.md` edited during the run changes nothing.

`facts.json` → `sandbox` records `{mode, box, environment}`, plus `floor`, the network gates, the extra writable paths and `test_env` when set. `box` is one of:
- `sandbox-exec`;
- `none on this machine…`;
- `off…`;
- `the caller's sandbox…`, when the harness itself runs inside the tester's Claude Code sandbox, which macOS will not stack (`sandbox.nested`). Under `required` that counts only when `verdict-run` set the outer box up (`VERDICT_OUTER_BOX`).

`verdict-run` also puts the tester's own Bash in Claude Code's sandbox through `--settings`. The settings:
- `network.strictAllowlist` with no allowed domains;
- `credentials.envVars` deny for every variable named like a credential, or whose value carries one (`scheme://user:password@host`);
- `denyRead` for the credential stores and every `.env` file under `~/.config`;
- writes to the checkout, the QA root and the repository's git directory;
- the harness commands excluded, because they box the project's code themselves.

`--no-sandbox` or `sandbox: off` leaves the tester outside the sandbox.

**The checkout's Claude Code configuration.** A session started with `--setting-sources project,local` runs a tracked `.claude/settings.json` hook before the tester's first turn, outside every box (measured). Under `required`, `verdict-run` refuses a checkout holding anything under `.claude` that `provision` did not write, whatever its case or symlink, tracked or not. It fails closed when git or the disk cannot be read, and reads again after premeasure. Under `auto` it names what the repository tracks there.

**A fix that fails the project's own green tests is a contract dispute (0.90.11).** A finding carrying `fix_breaks_tests` above 0 is capped at Major, taken out of the release blockers and parked as a question; the verdict is lowered from `fail` to `pass with risks` only when nothing else blocks and no gate went red. The project's tests are evidence of intent: on 2026-10-17 a django-oscar baseline called a Critical what 22 green tests and the tracker's history had settled the other way.

A run whose tester answered on more than one model (its own
transcript, as the bill measures it) is `blocked`, `verdict_rule.reason` naming the models:
after two safety-filter refusals the CLI once carried a security gate on to another model
and said nothing. A `verdict-local` run has no such transcript — its judge is the model
behind the gateway — so the session that launched it is not billed, and its models are not
read as the tester's (0.90.6).

**`site:` names a website for the browser pass.** `verdict-local` runs it after the gates
(`src/verdict_mcp/browser.py`, also `verdict-browse`):

```
site:
  url: http://127.0.0.1:{port}/
  start: npx next start -p {port}
  pages: /contact /pay
```

`url` is required. `start` serves the site from the checkout under test, and only a URL on this
machine is accepted with it; `{port}` becomes one free port in both. `pages`, `max_pages`,
`checks`, `skip`, `ready_s` and `budget_s` are optional. The browser's findings are filed
`proven`, each with a `measured by the browser check \`<check>\` on \`<page>\`` evidence line
per page. A later run resolves a finding when it has measured every one of those pages with the
same check and did not find it, and the run's notes name it. What the pass measured goes to
`facts.json` → `site`: the pages and their statuses, the browser, the hosts and writes it
aborted, and seconds per phase. What it did not do goes to `not_tested` as `browser pass: …`
lines.

Explicit `--gate` still wins, and the override is recorded in the facts; a run that ends up
with no gates at all records `no_gates` and says every count and duration gate is
unmeasurable, because "nothing to measure" and "nobody said what to measure" are different
states of the world.

## Run history — `<qa-root>/runs.jsonl`

One machine-native JSON line per finalized run: run number and type, verdict, timestamp,
SHAs, test counts, open findings by severity, delta counts, quarantine size, report path,
and the signing `model` when it was measured. Appended by `verdict-finalize`; consumed by
`get_history`/`get_trends`, which fall back to parsing INDEX.md only for history that
predates the file. The INDEX stays — for humans and git diffs — but it is a render;
this file is the record. Readers skip a torn trailing line (a crash mid-append).

Duplicate run numbers resolve by `revision`, not by file order. A run that is corrected (the next
section) has a row for each version of it, and so has one finalized again after `state.json` was
restored from `state.json.prev`. Every other file is folded again; this one is not, because
append-only is the point: the superseded row stays on disk forever. `revision` is the correction
generation, absent on generation zero and one higher on each correction; the highest generation
for a run number wins, and equal generations fall back to the last write, which is what every row
written before the field existed relies on. Nothing is ever rewritten to mark it stale — the
correction is appended, and it is the correction that carries the marker.

## A saved run, corrected — `facts.json` → `before_run`, `last_run.corrected`

A tester who reads its own report and finds something to mend edits the finding files or
`judgment.json` and types the same `verdict-finalize` again. That replaces the run it wrote: the same
run number, the same report file and INDEX row, and the deltas, the outcomes, the questions and the
junk ledger folded again from where the run found them. Until this there was no way but another run,
and two of five checks on 2026-12-24 went on record as three runs each.

- The first save keeps what it is about to fold over in `facts.json`, as `before_run`: which
  `state.json` came before the run, and `outcomes.json`, `questions.json` and `hygiene-ledger.json` as
  they were. The next run's `verdict-facts` writes a new `facts.json`, and with it the chance is gone.
- A finding that was saved is filed again, or withdrawn with the reason (`resolved`, when it had been
  filed as one that came back). Leaving it out is refused. The ids the hygiene scan's findings and the
  questions were given stay theirs: somebody may have read them, or answered. A question that was
  answered stays on the ledger with its answer, also when the correction asks it no more.
- `last_run.corrected` lists the versions this one replaces, oldest first: `revision`, `verdict`,
  `open_by_severity`, and `changed`, the findings that were something else in that version, as it had
  them (`id`, `severity`, `title`, `status`). An id outlives what is filed under it, and this is where a
  Critical that became a typo can still be read. The report says the same under Scope, the worst ten by
  name, and each version keeps its line in `runs.jsonl`. When nothing of all this differs, the report
  says that the run was saved again, and not that it was corrected.
- A proof that the correction changed is read again. `verdict-gate` shows a reading of
  `replays.jsonl` only beside the proof it is of.
- Only the run that measured may do it, within a day, while HEAD is the commit it measured and the
  checkout is still there. After that somebody may have acted on what the record said:
  `verdict-finalize` says which of these it is, writes nothing, and names `verdict-facts`, which starts
  the next run. The run that measured is a Claude Code session, or the `verdict-run` that started it: a
  command typed in a terminal outside the session is another one. Two testers of one session are not
  told apart, and what the second one changes stands in `changed`.
- `verdict-facts --reuse-if-fresh` after a save hands back the same measurement and says how to correct
  the run; without the flag the code is measured again, and the next run starts.
- A save that was cut short is finished by the next one, as if the run had been saved once.
- A sweep and `verdict-local` correct nothing. Nobody reads what they wrote and thinks again, so a
  second finalize of theirs is refused: its run number did not advance.

## Where to read first — `facts.json` → `read_first` (0.91.0)

A ranking, never a finding and never a gate: `{basis, items, of, risk_from}`. With measured
coverage over a range, each item is a changed function (`path`, `function` — `Class.method`,
or `(module)`), `unexercised_changed_lines` (changed lines no test executed), `lines`, and
`risk` — the profile's `risk_paths` glob it matched, or the name stem that put it on a money
or auth path (`refund`, `payment`, `auth`, …: a whole word, or a word beginning with a stem of
four letters or more, so `rate` never matches `generate`). Risk paths first, then the most
unexercised lines. A range without coverage ranks changed functions by `changed_lines`; a run
with no range ranks the functions no test ever entered (`reading_map.functions_never_entered`, with `missed_lines`), or, without per-function coverage, the reading map's least covered modules. Top 15; `of` says how many there
were. `risk_paths:` in the profile (globs, a list or comma-separated) replaces the stems. Without
it, a file the profile's risk-focus section points at (`risk_focus.files`, below) is a risk path
first, with `risk: risk focus`, and the stems come after (0.92.0): a project with neither ranked
its least covered modules alphabetically, and the scope its profile named sat below the cap.

## Code the suite runs without checking — `facts.json` → `assertion_gaps` (0.91.0)

On for an asked run (`verdict-run` sets `VERDICT_ASSERTION_GAPS=on`; 0.91.1), opt-in otherwise:
`assertion_gaps: on|off` in the profile always wins (with `coverage_suite_cmd` and `test_one_cmd`;
`assertion_gaps_budget_s`, default 480; inside a Claude Code session — the tester's own
`verdict-facts` call, which ends at 10 minutes — the census gets what is left of a 9-minute window
after the coverage run, at least 60 s). On the coverage run's data, for each function on a risk
path that tests execute (up to 16: a function whose own name is on a risk path first, then one
whose file is, admin UI — `dashboard/`, `admin/`, `templatetags/`, `migrations/` — last; the
most-tested first within each; on a range, only its changed lines),
up to three lines get up to two mechanical mutants each, never inside a string — first a
whole-statement mutant when the line is one (a call made for its effect, an attribute set or a
raise becomes `pass`; a returned value becomes `None`: is the save, the status change, the field
written checked at all?), then a comparison flipped, `and`/`or`, a condition negated, `+`/`-`,
`*`/`/`, 0/1, `True`/`False` — written into a fresh worktree one at a time (a mutant that does
not parse is never run), with only the tests whose coverage contexts executed that line run
against it. `{status, checkout, functions, mutants, killed, errors, survived, skipped?,
duration_s}`; each survivor `{path, function, risk, line, operator, before, after, tests}` is a
line those tests execute and do not check. Two controls per function: its tests must pass on the
clean tree — a set that does not is retried test by test and the passing ones kept, since a
functional test that needs a built asset the fresh tree lacks, or one that depends on suite
order, must not make the function unmeasurable — and a canary line that raises must make them
fail, or the fresh tree is not what they import. A skipped function says why, with the failing
tests' last lines. The census reads the coverage JSON with contexts; on a very large suite its
render can exceed the harness's 300 s and the census reports itself unavailable. Survivors lead `read_first`. A lead for
where to read, never a finding: an equivalent mutant survives too.

## Tables without row-level security — `facts.json` → `hygiene.database_tables` (0.96.0)

On 2026-11-29 a run on an app built with an AI tool read the database policies that exist
and missed five of forty-one tables that had none. The hygiene scan now reads every
`create table` and `drop table` in the committed SQL and lists the tables that exist once
every migration has run. It uses the same files and rules as the row-level-security
switches: seeds, down migrations, down sections and comments are left out.

The block's fields:
- `status`: `measured`, `unjudged` (with `reason`) or `none`.
- `count`.
- `rls_on`, `rls_off` and `rls_never`, when measured.
- `browser_key_reaches_it`: what says the app's browser key reaches the database, or
  `null`.
- `tables`: up to 100 rows of `{table, at, rls}`, with `truncated` past that. `rls` is
  `on` or `off` by the table's last switch, and `never` when no migration names it in one.

A table counts as covered if any migration enables it, whatever order the files sort in.

**What gets filed.** A public-schema table that never gets row-level security is filed as
`table_without_rls` (tier 1, Critical, no model in the loop) when the repository shows
that the browser's key reaches the database. Any one of these signs counts:
- a `supabase/` folder;
- a `package.json` that depends on `@supabase/…`;
- SQL that names `anon`, `authenticated` or `auth.uid()`.

Some cases give a lead, `table_without_rls_unconfirmed`, never a finding:
- the SQL revokes that table from the browser's roles;
- there is no sign, but the project switches row-level security on for other tables.

**When nothing is judged.** The status is `unjudged` and nothing is filed when:
- a migration went unread;
- row-level security is switched on by a statement built at run time
  (`execute format('alter table %I …')`).

Such a finding resolves only on a run that read every migration.

## The owner's summary — `prose.summary` (0.96.0)

The report opens with `## In short`, before the scope. It holds one sentence that states
the verdict in plain words, rendered by the harness, then the judgment's `prose.summary`:
what to fix first, for an owner who is not a tester. The summary is optional, so older
judgments still merge, and a run that wrote none says so in its place. Finalize refuses a
summary that:
- is not a string, or is empty;
- runs past 1,500 characters;
- uses the tool's own words: the classification and delta labels, `P0`–`P4`, field names
  such as `verification_test`, `verdict-*` commands, the state files, or `pass with risks`.

Finding ids, paths and the project's own variable names are allowed.

## The version actually installed — `facts.json` → `code_census.dependencies` (0.94.0)

A finding about a library's behaviour is worth exactly as much as the version it was checked
against, and a model's recollection is of neither this project nor this pin. So the census
resolves, for every third-party import in the range, what this checkout would actually load:
`{environments, resolved, unresolved, reading}`. `environments` lists the site-packages
directories found under a `.venv`/`venv` inside the repo, plus `node_modules` where it exists —
deduplicated by inode, because a case-insensitive filesystem answers to both `lib` and `Lib` and
would otherwise report two environments a reader can only open one of. Each `resolved` entry is
`{distribution, version, path, cited_at}`: the distribution that owns the import root (from the
`dist-info`'s `top_level.txt`, which is what maps `yaml` to PyYAML), the version pip recorded, a
repo-relative path to open, and where the range imports it. `unresolved` is the same import with
no artifact behind it — a dependency declared but not installed, a hallucinated one, or simply a
checkout with no environment — and it caps a finding about that contract at `hypothesis` under
§9 rather than licensing a guess. Nothing here imports anything: resolution is filesystem reads
only, since importing a dependency would execute the code under test, which §0 forbids. Node
packages resolve lazily by specifier (scope included, `..` refused); a crawl of `node_modules`
would cost more than every other census together.

Some JavaScript imports name no package at all, so neither this census nor the imports census
counts them (0.95.0):
- Node's own modules (`fs`, `node:path`, `bun:test`) and a bundler's aliases (`@/…`, `~/…`,
  `#…`).
- The names a project's `tsconfig.json` or `jsconfig.json` gives its own files: its `paths`
  patterns, and what sits under its `baseUrl`. They are read from the config nearest each
  importing file, as tsc reads them: comments and trailing commas allowed, relative `extends`
  followed, and a `paths` of the config's own replacing the one it extends.

A config that cannot be read is named in `alias_configs_unreadable`, and its names stay
`unresolved`: an alias nobody could read is unknown, not the project's own.

Like the other censuses it is a lead, not a
finding — it tells judgment which file to open, and §9 requires that it be opened before a
claim about third-party behaviour is filed.

## A finding replayed on a fresh checkout — `<qa-root>/replays.jsonl`

`verdict-replay <key> [ID …]` takes every open finding with a `repro` block, Major+ first (0.93.0; or the
ids named), checks the repository out again as a detached git worktree at the commit the last run
judged (`last_run.git_sha`; `--at REF` for another, and a commit that is not here is refused, never
replaced by HEAD) — the same tree the run saw, in a place the run's scratch never touched — runs each `repro.command` there with
`PYTHONPATH` pointing at the fresh tree, `PYTHONDONTWRITEBYTECODE=1` and `GIT_NO_LAZY_FETCH=1`,
and compares what happened with `repro.expect`. Any spelling of the original checkout's path in
the command is rewritten to the fresh tree: an editable install's `.pth` names the original
checkout and would quietly test it. `--show` prints the commands without running one (they run
in a shell with your rights); `--keep` leaves the worktree for a look; `--timeout` is per command
(600 s). Inside the sandbox a paid run gives its tester, git may not write the repository's own
directory, so no worktree can be added there; the tree is then a clone that borrows the
repository's objects and writes only itself (2026-12-22).
Files kept in Git LFS are filled in from this machine's own store, and nothing is downloaded. A commit
whose large files are not here, while the project's own folder has them, gets no tree, and the note says
which are missing.

One JSON line per replayed finding, appended, outside the signed row — a replay is evidence
about a finding, not a run, and does not touch `state.json`:

```json
{"id": "PRICER-F-3", "result": "reproduced", "at": "2026-10-17T09:12:44Z", "run_number": 7,
 "checkout": "1a2b3c4…", "scratch": "/tmp/verdict-replay-x/tree", "command": "python -c …",
 "cwd": "/tmp/verdict-replay-x/tree", "expect": {"exit": 1, "stderr_contains": "AssertionError: 100"},
 "exit": 1, "checks": ["exit 1", "stderr_contains found: 'AssertionError: 100'"], "output_tail": "…"}
```

**Unattended, the harness runs one shape only** (0.91.0): `verdict-facts` and `verdict-finalize` run a command the tester wrote, outside the Bash guard that watches the tester's own commands, so they run it as argv, never through a shell, and only when it is an interpreter (`python…`, `pypy…`) on a script inside the QA root or the fresh tree, `-c <code>`, `-m pytest|unittest|doctest`, or `pytest`, or [Node and the runners on it](#which-packages-a-javascript-proof-runs-with), optionally after `NAME=value` assignments, with or without a leading `env` (0.92.0; `env` with an option such as `-i` is refused, as are `LD_*`/`DYLD_*`) — no `; & | < > ` $(` or newline outside quotes. Anything else is `could not run` with the reason; `verdict-replay`, typed by a person who can read the command first (`--show`), runs any shape. A run's replays stop at a 600 s budget and say which findings went unmeasured. `verdict-facts` replays at most twelve open findings, Major+ first and, among equals, those that name a file which changed (0.97.0). The ids it did not get to are printed, and the report's `not_tested` names them.

Rows written by the harness carry `source: facts` (the previous record's open findings: one row at the previous commit, then one at HEAD) or `source: finalize` (findings filed this run, at HEAD) and `ref`; rows from the command carry neither. A row whose `id` ends in ` (refiled)` is of a [new repro](#a-repro-that-is-out-of-date) that came with a resolution.

`stderr_contains` is looked for in what the program said (0.97.0). A traceback repeats the source line it
stopped on, and since Python 3.13 all of a `python -c`, so the message of an assertion that was never
reached stood on stderr too. Such a line counts only when it is the assertion that failed.

`result` is `reproduced` (every expectation met), `not reproduced` (one was not, and the
command ran to its own end: the finding does not hold on a fresh checkout of this commit, or its
`expect` describes the author's tree) or
`could not run` (the command never started: exit 126/127 or `cmd.exe`'s "is not recognized", a
program that could not be found or executed — in the box, sandbox-exec's own exit 71 and its
`execvp() … failed` line, never read as the command's exit — a timeout, a `cwd` outside the
checkout; or it never reached the defect: a claimed reproduction that ended in a traceback
while `expect` names no stderr text — an exit code alone cannot tell a crash from the defect —
and a traceback ending in `ImportError`/`ModuleNotFoundError`, which on a fresh tree is a
compiled package with no build: numpy-financial's `_cfinancial`, 2026-10-17; such a package
needs its build step in `repro.command`, e.g. `uv pip install --no-build-isolation --no-deps
--target {qa_root}/scratch/site {repo} && PYTHONPATH={qa_root}/scratch/site:$PYTHONPATH …`).

**A quiet repro has to earn its reading** (2026-12-22). A command that missed `expect` says the
defect is gone only when it got to its check: a test runner ended 0 with a test passed and none
failed, broken or missing; a program ended 0, or where `expect` wants 0 with a code of its own (3 for
"not shown"; 1 or 2 only when stderr is empty, because an interpreter ends on those too). A
traceback, a skipped test, a script that is not there and an exit code nobody named are `could not
run`, with the reason in `stopped_early`. One traceback is a check that failed: the `AssertionError`
of a probe whose one `assert` states the defect and whose `expect` asks for exit 0 alone. An import that
fails is `could not run` too. It is `stopped_early` where the same repro ran on the commit before, so
that a function somebody renamed is said (`repro_stopped`), and not on a new finding, whose package may
only lack its build. Seven findings of a real branch were recorded as fixed
and measured on 2026-11-01 because one changed signature stopped seven probes with a `TypeError`.

`verdict-gate` counts a reading only when it was taken on the commit the verdict is about; any
other reads "replayed at `<sha7>`, not the gated commit".

### When two readings show a fix

`verdict-facts` sets `replay.shows_fix` when all of this holds. It turns a tester's `resolved` into a
`fix_verified`:

- the repro showed the defect at the previous commit and not at the measured one, and they are two
  commits;
- three runs on each side said the same, and `replays.jsonl` holds no night on which this repro
  answered both ways at one commit. A defect that shows in one run of three is there;
- a repro that runs tests also passes the experiment below. A test that somebody skipped, or bent to the
  wrong value, goes quiet too, and had closed a live Critical as a verified fix.

It counts for the finding only while the finding still carries that repro (the command, its `cwd` and its
`expect`), when no model wrote it, and when the finding's `verification_test` does not still fail.

### What closes a finding that nobody named

A tester who names a finding in `resolved` closes it, committed or not, unless a measurement on today's code
still shows it. With no such word the harness closes one only when two things hold (0.97.0). First, it knows
which change made the proof quiet (`own_file.py`):

> On the previous commit, with that commit's own tests, helpers and data, the finding's repro or its cited
> test shows the defect. On the same commit with **one file** as HEAD has it, it does not, three times over
> and with as many tests run.

That file is the first of the product's own that the finding's evidence cites by a line, and `mended_by` names
it. Nothing else differs between the two, so it is that change. Rules about which of the changed files matter
came first, and each round of review found another way round them: a golden file rewritten to the defect's own
value, a test double that learned to look away, settings for the tests, a function renamed with its test.

Second, that change is a change of what the finding names (`changed_places.py`). A quiet proof is no word on the
rest of a finding: a fee that was still charged twice went from 2 to 3, so the wrong total was another one, and
a live Critical closed. So all of this holds too:

- **A line it cites in that file was changed.** A line is changed when it is gone from there, or when code was
  put directly before, in or after it. One that only moved is as it was, and comments, blank lines and layout
  are no code. A new function beside the line is no change of it, nor is code outside the function that the line
  stands in (`definitions.py`).
- **Every place its `root_cause.class.sites` lists was changed.** Where it lists none, so was a line it cites in
  each other file of the product. A site may be `path:line`, or name a file (`invoice.py has it too`), which
  then has to have changed by more than a new function. One word that names no file (`invoice_total`) is a place
  nobody here can look at, and the finding waits.
- **The line that is gone does not stand in another file of the product now.**
- **HEAD came from the commit where the finding stood open.** A night on main, which never had the defect, used
  to close what a feature branch had.
- **A repro has a word on both sides:** it ends in an error where the defect is, and ends 0 at HEAD. One that
  prints a total, ends 0 whatever it is and waits for `TOTAL 14` knows the wrong answer and not the right one.

Held for nothing, a finding costs one word in the next judgment; let go for nothing, it opens the gate. So what
falls short is left to a tester. The finding stays open, `fix_suspected` says why, and the record of the
measurement says it in `waits`, or in `unsettled` for a repro that runs tests. Besides the five above:

- the fix is in another file than the first one cited, in several, or in a line that is not beside a cited one,
  such as an early return further up;
- the file was renamed or deleted, or its path holds a space;
- it cites no program source, or only files whose path says that they stand in for the product (`fake`,
  `golden`, `fixture`) or that they are tests;
- the test may stand in the file it cites: Rust's `mod tests`, examples in comments (`>>> `), or a test whose
  file nobody can name because the command names a folder, `discover` or a script. In Go, and under
  `src/main/`, no test can stand there;
- the test came with the fix or was marked to fail until it, so the previous commit's own version of it never
  showed the defect;
- the proof was quiet (`quiet_at`) on a commit where the finding stood open, before any run had seen it show
  the defect (`showed_at`): it may look at something else;
- what mends it is not committed yet (`uncommitted`). A file the uncommitted work holds is taken as it is there.

A review before the commit is no such case. Its findings are about work that the commit in its record does not
hold (`last_run.uncommitted`), so a proof that is quiet on the commit under that work says nothing about them,
and they close like any other once a commit has held the defect and a later one mended it.

What this lets through: any change of a cited line counts, whatever it is, and so does code put beside it in the
same function, or a new function in a form that is not known here. A repro that ends in an error only at the one
wrong value it knows (`sys.exit(total == 14)`) goes quiet when the value is wrong in another way. A site in prose
that names no file (`the invoice has it too`) is not asked about.

`fix_suspected`, and `repro_stopped` when the repro no longer runs to its end on today's code, stay on the
finding until a reading says otherwise or its proof is replaced. A cited `verification_test` is also asked
three times a side, and has to pass on a fresh checkout of HEAD: the previous commit is always a fresh one, and
a test that needs a file git does not hold (an ignored settings file, an installed package) fails there and
passes in the project's own folder with nothing mended. `races` says that the test itself has answered both
ways on one commit: the next run's record of the same test keeps that, and it is never proof again.

### A repro that is out of date

A fix can go in at the entrance: the API refuses a negative line now, and a repro that calls the function behind
it shows the defect for ever. A tester who is right that the defect is gone files the finding as `resolved` with
a new `repro` of what a caller meets (0.97.0, `refiled.py`). It takes the old one's place when it ends in an
error at the commit where the old one first showed the defect (`showed_at`) and in 0 at HEAD, three times out of
three on each. One that only waits for the wrong answer does not: the answer may be wrong in another way by now.
Otherwise the resolution is refused, the finding keeps the repro that has shown it, and `replay.refiled` says what
the new one did instead. A `resolved` that comes with no repro is refused as before, and `resolution_refused`
says at which commit a new one has to fail.

A finding filed again as open keeps the old repro too, when the new one does not show the defect at HEAD and the
old one still does. `verdict-finalize` says so.

### Whose Python a proof runs on

The fresh tree holds what git holds, and that is no virtualenv. So a proof runs on the project's own Python,
taken from the checkout the tree came from (`project_python.py`). Nothing is copied or linked into the tree.

- **A command that names a tool of that environment gets it:** `{repo}/.venv/bin/python x.py`,
  `.venv/bin/pytest`, `./.venv/bin/python` from the folder it runs in. Only a file inside an environment is
  taken from there. What the project built, such as `{repo}/dist/`, is looked for in the fresh tree alone.
- **A bare `python`, `python3` or `pytest` is the environment's,** as in a shell where it is active. An
  environment beside a package below the project's folder is that package's. Then comes the one the profile's
  commands name by path, the suite's first, then `.venv`, `venv` or `env`, and Poetry, Pipenv or Hatch is asked
  where it keeps one. With none of these the program is the one on PATH, and a proof that lacks a package
  says that the project has no environment of its own here.
- **An environment that lacks the tool is passed over.** `uv run --with pytest pytest` puts pytest beside the
  environment and not in it. A bare `pytest`, or `python -m pytest`, runs on PATH then, as it does where the
  suite is a bare `pytest` and a leftover `.venv` has none, and the check says so. A Python that says `No module
  named pytest` of the command's own `-m` ends with 1, as a failing test does; that is `could not run`.
- **A command that sets `PATH` itself keeps it,** and a Python named in full stays the one it names.
- **`-I` and `-E` are left out** of a command the harness runs by itself. Python would read no variable then, and
  the variables are what makes it run the fresh tree. The harness sets all of them.
- **A package of the repository's own runs from the tree** (`copied_packages.py`). `core = { path = "libs/core" }` is
  installed as a copy unless the project says `editable`, and the copy is from the day it was installed. The
  installer notes where it came from, and that folder of the tree, or its `src/`, `lib/` or `python/`, comes first.
  Where the code is in none of them, a proof that imports the package is `could not run`, whatever it made of that,
  and the check says why. One that never imports it is not concerned.

`ran_on` in the replay's row names the interpreter, from the project's folder or from `~`, when it is one of the
project's environment. A path that is filled in for `{repo}`, `{qa_root}` or `{tmp}` is one word whatever it
holds, so a folder with a space in its name needs no quotes.

### Which packages a JavaScript proof runs with

A proof in JavaScript or TypeScript is one program and its words as well (`node_shape.py`): `node` on a script in
the QA root or the fresh tree, on a string of code (`-e`, `-p`), `node --test`, or the project's own `vitest`,
`jest`, `mocha`, `tsx` or `ts-node`, with or without `npx`, `pnpm exec` or `yarn` before it. What waits for a
change (`--watch`, `-w`, `--ui`), opens a debugger or runs a script of `package.json` (`npm run`, `npm test`) is refused, with
the reason.

The fresh tree has no `node_modules`. So while the proof runs, the packages installed in the checkout that the tree
came from stand in it (`project_node.py`): beside each `package.json` a folder with one link for each package.

- **Nothing is fetched and nothing is installed.** `npx vitest` is the vitest that the project installed, or none.
  An `npm ci &&` before the proof is left out, which `left_out` says, and where nothing is installed the proof
  could not run.
- **A package of the repository's own is the tree's.** A workspace links `packages/tax` into `node_modules`. In the
  tree that link leads to the tree's `packages/tax`, so the proof runs the code of the commit, and a package that
  the commit does not hold is not there.
- **What the project builds is not lent.** Last week's `dist/` says nothing about this commit.
- **The packages are the ones installed now,** also for a commit that asked for another version of one.

`packages` in the replay's row names the folders. Node looks for a package in the folders above the script that asks
for it, so a script in the QA root finds none by its name; `createRequire(process.argv[2] + '/package.json')`, from
`node:module`, gives it a `require` that does. vitest looks for tests below the folder it runs in:
`vitest run --dir {qa_root}/scratch a.test.ts` adds the QA root's.

What such a proof says is read in the words of its runner (`node_reading.py`):

- **A file is no test.** `node --test` counts each file as one. A file in which no test has the name that was asked
  for has "passed", exit 0, and would read as a fixed defect; one that cannot load has "failed", as the defect
  does. Neither is among the `tests` of the row, nor in the `pass 1` or `fail 1` that an `expect` names.
- **A run in which no test passed or failed shows nothing,** whatever its exit code: `could not run`. The name of
  a test that was skipped is no word of the program's either.
- **A hook that throws counts as a failed test,** as Node and the runners count it: a proof whose `beforeEach`
  breaks shows the defect when `expect` is an exit code alone. Name the text of the assertion.
- **A line of source that is shown again is not what the program said:** the one Node repeats above an error, and
  the ones a runner prints around the place.
- **An error it ended on** shows the defect only when `expect` names a text, also one that the script caught and
  printed with its stack before it ended with 1 or 2.
- **Exit code 0 of a script is no answer.** Node ends with 0 when nothing is left to wait for, so a script that
  waits for an event that never comes ends as one that found nothing wrong. A script that shows the defect with
  exit 0 names a text in `expect`. One that ended with 0 at HEAD closes no finding by itself, whatever it printed: a
  tester who looked says RESOLVED, or the proof is a test of the project's, whose runner counts it (`node --test
  tests/price.test.mjs`). Let it print what it measured, right or wrong, for whoever looks. A compiler or a linter of
  the project's has done its work when it ends with 0.

Colour is no part of the text in any language, unless `expect` itself holds an escape.

### Whose code a replay ran

`isolated` is false when the output cites a path into the original checkout other than its
hidden directories, a venv and its `node_modules` — an import, a traceback frame — and the gate says `NOT
isolated`: the fresh tree may not be what ran. Two things make the fresh tree what runs: it
comes first on `PYTHONPATH`, and a `sitecustomize` the command inherits disarms, after
site-packages and before the command, an editable install of the original checkout — a `.pth`
line naming it, or a meta-path finder carrying its build directory (meson-python) — keeping
everything under the interpreter's own prefix, where the dependencies live. A folder of the
original that was on the path becomes the same folder of the fresh tree, so a package in
`backend/` is imported from there, and so does one that the finder of an editable install names
(setuptools, editables). A project may be a folder of its repository: commands run in that folder,
and what it imports from beside it comes from the fresh tree too. A cited test at the previous
commit runs the same way (2026-12-22).

For Node a script that is given to it first does the same (`node_guard.py`, in `NODE_OPTIONS`): in team mode a proof
in `.qa/scratch` that imports `../../src/price.mjs`, or the package by its name, gets the file of the fresh tree, and
so does an installed plugin that asks for a package of the repository's own. It needs `module.registerHooks` (Node
22.15 and 23.5) and does nothing on an older one. vitest and jest load the project's code themselves, so a test file
in the QA root names it through `process.cwd()` and not by its own place. A script that reads a file of the project
names it so too, and not with `new URL('../../…', import.meta.url)`.

`{repo}` and
`{qa_root}` in the command are the fresh tree and the QA root, and `{tmp}` is an empty
directory of the repro's own, made beside the fresh tree and removed with it: what a repro
needs a folder for, without `d=$(mktemp -d) && …`, which is a shell the harness does not run
unattended. Exit codes: 0 every replayed
finding reproduced · 1 one did not · 2 nothing could be replayed. `verdict-gate` reads the latest row per open finding: a mark on the row (`replay ✓
reproduced`, `✗ NOT reproduced`, `? could not run`), a `replay:` line with the tally and the
proven Major+ findings never replayed, and `replays` in the JSON output. Why it exists: the pass
that made the 2026-10-16/17 stranger reports credible — a fresh clone, the finding's script, the
expected value, by hand, six times — is the pass a reader cannot see in a report built on the
tester's own scratch.

## What the tracker already holds — `<qa-root>/related.jsonl`

`verdict-dupes <key> [ID …]` searches the repository's GitHub issues and pull requests for each
open Major+ finding (or the ids named): up to six single-word queries — the code names in the
finding's title, the title's distinctive words, the code names and file stems its evidence
cites — through `gh search issues --include-prs` (one word per query: the tracker's search is
an AND over words). The remote is the profile's `Repo-Remote`, else the checkout's `origin`,
else `--remote owner/name`; `--show` prints the terms and searches nothing. Items are ranked by
the weight of the terms that returned them (a title term 1, an evidence term ½ — what the
evidence cites is where the defect lives, not what it is), a number or special value both
titles share (`-100%`, `NaN`: 2½ each — numpy-financial's fixing PR #158 was found by `rate`
and outranked by four generic hits until this), then plain title overlap; the top five are
appended as one JSON line per finding, outside the signed row:

```json
{"id": "FAVA-F-1", "at": "2026-10-17T09:30:00Z", "remote": "beancount/fava", "run_number": 1,
 "queries": ["metadata", "rewrites", "serialisation"],
 "items": [{"number": 2381, "title": "serialisation: preserve numeric string metadata", "state": "open",
            "kind": "pr", "url": "https://github.com/beancount/fava/pull/2381", "updated": "2026-10-15",
            "hits": ["metadata", "serialisation"], "overlap": 2, "score": 2.5}]}
```

`verdict-gate` shows each searched finding's first item on its row (`tracker #2381 open PR`)
and a `tracker:` line naming the lead per finding, with a warning when a lead is an open PR.
A related item is a lead for the person writing the report, never a resolution: the finding
stays open, and nothing is filed by this command. Why it exists: two of the nine 2026-10-16/17
stranger findings were already fixed by open PRs (fava #2381, numpy-financial #158), found by
hand before the reports went out.

## A second look on the local tier — `verdict-check` → `reviews.jsonl` (0.91.0)

`verdict-check <key> [--model chat-120b] [--env-file …] [--max-findings 8] [--dry-run]` asks one
bounded question per open Major+ finding of a cheap model behind the gateway: which other sites
share the defect. The sites come from `git grep` for the identifier on the finding's cited line
(tests, docs, the finding's own function excluded; adjacent lines in one function folded); the
model only classifies them. Leads go to `<qa-root>/reviews/<run>-local-check.md` and one row in
`reviews.jsonl` — `{date, run, kind: "local-check", model: "local:<alias>", material: yes|no,
findings_checked, siblings, report}` — beside the state, never in it. Measured on the six October
stranger records (2026-10-17, chat-120b, ~1¢): 4 leads, 1 pointing at a site the record's class
listing missed; a severity question was measured and dropped (13 of 18 flagged, every one an
upgrade along the standard's "financial error → Critical" line — a constant, not a calibration).

## A cheaper asked run — `verdict-run --escalate` → `escalation.md`, `last_run.escalation` (0.92.0)

An asked Opus run spends most of its bill re-reading its own context: one baseline took 63
requests for $3.90. `verdict-run --escalate` measures first, as every asked run does, then runs
`verdict-local` in a scratch copy of the QA root on those facts, at zero Claude tokens, and
launches the tester with a packet instead of an open brief. The packet lists, most promising
first: claims the local tier proved by counterfactual, every census survivor function, the head
of the risk-ranked reading map, the small model's unproven readings and unfiled leads (from
`leads.json`, which every local run now writes beside its report), and the reasons a model run is
owed. The tester proves or drops each item, covers the scope its instructions name where the list
does not reach, and says in `not_tested` what it did not read.

- The packet is kept as `<qa-root>/escalation.md`; its summary goes into facts.json as
  `last_run.escalation` (`leads`, `proven_local`, `survivor_functions`, `local_model`,
  `local_calls`, `functions_read`, `budget_usd`, `calls_aim`, `packet_sha`), which finalize carries into the
  state and into the run's `usage.jsonl` row.
- Finalize adds one line to `not_tested`, in the harness's voice: how many items the tester was
  handed, by which model, and that Claude read nothing else.
- The run's dollar cap defaults to $2.50 and is named in the packet; `--max-budget-usd`, or the
  same flag after `--`, sets another. The packet asks the tester to aim for about 35 tool calls;
  `--escalate-calls N` names another (`last_run.escalation.calls_aim`). The run closes with its bill.
- Nothing starts, and never a full run in its place, when the gateway is down, the measurement
  before the tester failed, or the breadth pass exited without finishing.
- A session stopped at its dollar cap is not retried, escalation or not: a second attempt would
  spend the cap again. Nor is a run that wrote its state, whatever its output says afterwards: on
  2026-10-18 a session-limit notice printed after finalize cost an hour's wait and a second session.

The breadth pass and the packet start from what the profile's owner said matters.
`verdict-facts` reads every profile section whose heading contains "risk", minus the lines that
say what is out of scope, into facts.json as `risk_focus`: `paths` and `names` (what it names in
backticks), `words` (its prose, less the words that name no part of a codebase), `named_files`
(files named outright: a full path, or a bare `benefits.py` read in the directory its bullet named
last; a bare name no bullet places counts only where it sits under a named directory, and not at
all when that leaves more than two) and `files`, ranked: files named outright, then files that
define the named functions and classes, then files under a named path, then files whose path
carries a named word. A name defined once outranks one defined in a dozen
files, and `set_input` also finds `set_input_dispatch_by_period`. Tests and migrations are never
in it. The breadth pass reads those files after the census survivors' files and before the
coverage order, the named functions first within each file; with no coverage map it used to read
the largest files. After the reading map, the packet lists up to twelve named functions, two per
file going round the files and skipping protocol stubs and abstract methods that only raise
`NotImplementedError`, then up to six named files that nothing above it cites.

`eval/recall/packet_recall.py` measures the packet's ceiling at zero Claude tokens: it composes
each benchmark case's packet as `--escalate` does and counts a known defect as pointed at when the
packet cites one of its files. Six stranger repositories, 17 known defects, one breadth pass each
(2026-10-18):

| packet | points at |
|---|---|
| before the risk focus | 6 of 17 |
| the breadth pass reads the named scope | 9 of 17 |
| + named functions, going round the files | 10 of 17 |
| + files named outright first, specific names before generic ones | 12 of 17 |
| + named files in the packet | 16 of 17 |

The one left sits in code its profile never names. Pointed at is the ceiling, not the catch: the
tester still has to read the item and prove it.

Measured 2026-10-18 on the recall benchmark: four stranger repositories, 13 known defects, one
baseline each, Opus 5.5 at the agent's `xhigh`, scored by `eval/recall/score_recall.py`.

| | located | proven | cost |
|---|---|---|---|
| full asked runs | 9 of 13 | 7 of 13 | $15.55 |
| escalation, first instructions | 1 of 13 | 1 of 13 | $4.17 |
| escalation, covering the named scope | 7 of 13 | 6 of 13 | $6.37 |

The first instructions kept the tester inside the list, and with no coverage map the list was
thin. Then the tester also covered the scope its instructions name. It matched the full runs
where a defect sat inside that scope or behind a census survivor, and missed one outside the
named scope and one that needed the open-ended reading a full run does.

Measured again with the risk focus steering the packet (2026-10-18; four of the benchmark's
repositories, 15 known defects, the same prompts and profiles):

| | located | cost |
|---|---|---|
| full asked runs | 11 of 15 | $15.09 |
| escalation, about 35 calls | 8 of 15 | $6.16 |
| escalation, about 60 calls (`--escalate-calls 60`) | 7 of 15 | $7.89 |

Every number in both tables is scored with the benchmark key as rewritten on 2026-10-18. Its first
naming words were domain words (`payment`, `rate`, `amount`, `confirmed`), and one of them plus the
same file credited several findings to the wrong defect: the located counts read one higher in
every other row, and the 60-call row read 11. The rewritten words are mechanism terms taken from each defect's
own title, and they score these runs exactly as a defect-by-defect hand judgment does.

Every packet pointed at every known defect, and the tester did not reach them all. At about 35
calls its not-tested lists say where the rest went: items cut by its budget, a mechanism measured
and put to the owner as a question, one observed and not pursued. At about 60 calls it did not
find more of the known defects: the extra calls went elsewhere, into proven findings outside the
known list (one of them confirmed by a hand replay, found at both budgets) and contract questions.
So the default stays at about 35. Three proofs at 35 calls could not be replayed in the run: one
because the command began with `env` (it now runs), two because the fresh checkout lacks the
package's compiled extension. One run per case throughout: read these as a direction, not a rate.

## The cheap asked run — `verdict-run --lite` (0.93.0)

A normal asked run under a dollar cap: the tester, `verdict-facts` before it and `verdict-finalize`
after, the in-run replay, questions on the ledger, all as in any asked run, and no breadth pass and
no packet. `--lite` sets a $2.50 cap unless `--max-budget-usd` names another, and tells the tester
its budget: about 35 tool calls (`--calls N` names another) and the dollar stop, with room kept to
finalize, because a session stopped at its cap writes no state. Any capped asked run is told its
cap and closes with its bill; `--lite` and `--escalate` are refused together.

Measured 2026-10-19 on four of the benchmark's repositories (15 known defects), against plain Claude
Code given the same scope, model, effort and cap and no Verdict (`eval/recall/plain_arm.py`: a
standalone clone outside the home directory, no user settings, no MCP servers, no web tools, its
repros replayed by Verdict's replay), located and proven judged by hand:

| | located | proven | cost |
|---|---|---|---|
| plain Claude Code, run 1 | 11 of 15 | 10 of 15 | $6.51 |
| plain Claude Code, run 2 | 10 of 15 | 9 of 15 | $6.24 |
| `--lite` (as measured, before 0.93.0's replay of every repro) | 10 of 15 | 7 of 15 | $6.45 |
| `--escalate` | 8 of 15 | 6 of 15 | $6.16 |

The packet is what cost recall: its "work the list in order" kept the tester on the list. The
proof gap was mostly findings filed at Minor with a repro that no replay ran; 0.93.0 replays them.
`--escalate` stays for comparison. One or two runs per arm: a direction, not a rate.

## A repro for an old finding — `verdict-backfill` → `<qa-root>/backfill.jsonl` (0.92.0)

Findings filed before 0.90.12 carry prose and no `repro` block, so nothing can replay them.
`verdict-backfill <key> [ID …]` asks the local model, one open, proven, Major-or-worse finding at
a time, for a standalone script whose assertion fails, with a message starting `DEFECT:`, while the
defect is there. A draft that imports a network or process module, calls a destructive `os` or
`shutil` function, raises the mark itself or asserts nothing real is refused before it runs.
Each kept draft is written to `scratch/backfill/<ID>.py` and runs on a fresh checkout of the
record's last tested commit; when it does not reproduce there, also at the commit the finding was
anchored on. One row per finding goes to `backfill.jsonl`, and its `verdict` says one of three
things:

- **still broken**: the repro reproduces at the record's commit. The next finalize attaches it to
  the finding, with `repro.origin` naming the model and the date, and every later run replays it.
  A model-written repro never closes its finding: when it stops reproducing between two runs, the
  finding stays open with `fix_suspected` saying so, and the gate's `backfill:` line names it. On
  one record on 2026-10-18 (19 old findings), two trials kept four repros and then three, the
  second with the checks below; read by hand, three of the seven test their finding and four test
  something near it, and an unrelated change can make that kind pass.
- **looks fixed since `<sha>`**: it reproduces at the anchored commit and not at the record's.
  `verdict-gate` names these on a `backfill:` line. Said, never resolved: a run with judgment
  closes a finding.
- **no working repro**: the draft was discarded.

The model is shown what a script needs in order to run: each cited file's import path and
outline, and how the project's own tests set up (the Django settings module from pytest's
configuration, the head of the test file nearest the cited code). A finding gets up to three
drafts, each told why the last one failed. A draft that imports none of the cited modules and
names nothing the cited files define is refused before it runs. A kept one must also execute the
cited function: a tracer, run in the same sandbox, checks that a line of its body ran. Its one
marked assertion states what must not happen, so that any correct fix passes it, not only the
fix the model had in mind.

Measured 2026-10-18 by `eval/backfill/faithful.py` on five defects with known minimal fixes. A
kept repro is faithful when it reproduces at the defect's commit and stops reproducing once the
fix is applied. Two trials per row:

| drafts shown | kept | faithful |
|---|---|---|
| import paths and outlines | 0 of 5 (one trial) | — |
| + the tests' setup; must touch the cited code | 6 of 10 | 3 |
| + must run the cited function | 7 of 10 | 5 |
| + an assertion any correct fix passes | 5 of 10 | 4 |

Ten drafts a row: the difference between the last two rows is within noise. What the rows do say
is that a kept repro can still test something beside its finding, which is why a model-written
repro never closes one.

A repro whose `origin` starts with `backfill` was written by a model, so wherever it runs (the
backfill, finalize's replay, the nightly's in-run replay, `verdict-replay`) it runs only inside a
sandbox: no network, including localhost, and no writes outside its fresh checkout (macOS
`sandbox-exec`). It also runs with a scrubbed environment and a scratch `HOME`, so nothing the
caller's shell holds is there to read. On a machine with no such sandbox it is not run at all.
That is what lets it run on a project whose profile says `probes: off`: those functions reach live
accounts and money, and with no network they reach neither.

## What a run cost — `<qa-root>/usage.jsonl`, and who started it

One JSON line per finalized run, written by `verdict-finalize` (0.89.0; a run that is corrected keeps
one line, counted from its start): `run_number`,
`run_type`, `timestamp_utc`, `model` (what the state says signed the run), `entrypoint`
and `effort` when the CLI exports them, and `usage` — `requests`, the four token counts
(`input_tokens`, `output_tokens`, `cache_creation_input_tokens`, `cache_read_input_tokens`),
`models` (requests per model id, as the transcript names them), `model_wall_s`, and which
transcript was read and by which rule (`source`: `fingerprint` when the transcript carries
this run's own `measured_at`, because `verdict-facts` printed it there; `latest-transcript`
otherwise). A model-free sweep is billed as the zero it cost. A run whose transcript cannot
be read — outside Claude Code, another machine, a cleaned home — gets `usage: null` and a
note: **unknown, not zero.** The figure stops at `verdict-finalize`, so the closing handoff
is not in it; `eval/usage_census.py` reads whole transcripts when the total matters.

A headless run that `verdict-run` launched fills that unknown itself (0.96.2). The tester's
sandbox refuses every read of `CLAUDE_CONFIG_DIR`, where the login and the transcripts both
live, and a harness the tester calls by its path or behind a pipe runs inside it: second-brain
run 16, a paid Opus gate, was recorded as `usage: null`. So `verdict-run` launches each
session with `--session-id <a fresh id>` and, once the sessions are over, reads every
transcript of those ids — the main thread's and each subagent's, the closing handoff included
— and writes the sum into the latest row the run left unknown, with `sessions`, `files`,
`source: whole-session` and a note that says so. An attempt that wrote no state is in the sum:
it was paid for. A row the run measured itself is never touched. An operator's own
`--session-id`, `--resume`, `--continue` or `--fork-session` after `--` leaves the session
unnamed, and so does a CLI that does not know the flag.

It is a file beside the state and **not** a key on the signed row, for the reason
`gate_durations` is kept out of the chain body: signing telemetry would make every state
written before it existed re-derive to a different row. One field does move into the state:
when no operator exported `VERDICT_MODEL`, `last_run.model` is the model id the transcript
names — measured — instead of absent. An operator's own label still wins (`opus` from
`verdict-run --model` stays `opus`), and the bill keeps what actually answered under
`usage.models`, so a label and the truth can disagree on the record rather than in private.

In team mode the bill stays out of git (`.qa/.gitignore`). It describes the machine that ran
each run — the transcript it read exists only there, `entrypoint` and `effort` are that
session's, and a local-tier row carries the gateway's `host` under `local` — and nothing
reads it back: what the team needs from it, the model that signed each run, is in
`state.json` and `runs.jsonl`. A team that wants a shared bill can drop the line.

The run marker `run-in-progress.json` — written by `verdict-facts` before the gates,
removed only by `verdict-finalize` — now also carries `session_id` and `entrypoint` when
the CLI exports `CLAUDE_CODE_SESSION_ID` / `CLAUDE_CODE_ENTRYPOINT`. That is what lets the
stop hook tell *the run this agent started and never finalized* from a marker another
night left behind (see the README's hook table), and what lets finalize find this run's
transcript without guessing from the working directory. Absent outside Claude Code, where
`started_in`, the worktree the command was typed in, stands in for it when two runs meet;
`launch` names the `verdict-run` that started the session, `checkout` the one that was measured, and
`over` the unfinished runs over other checkouts that came before. `facts.json` carries the same
`run_id`, and the whole marker as `staked`. Recording a bill can never fail a run: every error path prints one
line and leaves the exit code alone.

## Red before the change

A red gate names its failing tests in `gates.<name>.failures.tests` (at most ten). When the run has a
change to look at, `verdict-facts` asks each of them whether it is that change's failure: it runs the
test alone on this checkout and on a fresh checkout of the commit the change started from, which is
where the branch left the other end of the range, or the commit itself under work nobody has
committed. The answers are in `failures.before`: `{commit, tests: {<test>: <answer>}}`.

| Answer | What happened |
|---|---|
| `failing already` | it fails there with the same error, and not one that a missing file or service gives |
| `failing already, with other values (…)` | the same, but a number or a quoted word in the error differs: a clock, or a defect that got worse |
| `passed there` | it is this change's, or something around it |
| `not there yet` | that commit has no such test |
| `passes here when it runs alone` | it needs the rest of the suite to fail: order, or a flake |
| `unclear: …` | it fails there too, with another error, or with one a fresh checkout gives for whatever is not committed |
| `not asked: …` | no tree, or the 120 seconds for all of them ran out |

It needs `test_one_cmd` in the profile, and says so in `failures.before.not_asked` when there is none.
`verdict-facts`, the report, the gate's news line and the local tier's findings say which failures
are old. It changes no verdict: a red gate is a red gate, and `verdict-local` still answers `fail`.

## The code behind a verdict

What a run measures is the checkout, and the record names a commit (2026-12-22). `verdict-facts`
keeps in `facts.json` which files were not as that commit holds them, each with a fingerprint
(`tree`: `changed` files the commit has, `new` ones it has not; not printed, not in the record).
From that:

- `last_run.uncommitted`: `{changed, changed_count, new_count}` when the checkout held work the commit
  does not. The gates ran on it, so a `pass` is a `pass` of the commit *and* that work.
- `last_run.changed_during_run`: the same shape, for files whose content changed between the
  measurement and `verdict-finalize`. The gates, the findings and the verdict may then be about
  different versions. Committing the measured work, unchanged, is no change.
- A finding's `repro` runs on a fresh checkout of the commit with the measured work laid over it, so a
  true proof about code nobody has committed holds. When that version is nowhere any more, the
  reading is `unavailable` and says why.
- A cited line is anchored as the tester read it: from the commit when its file was edited since.
- `--reuse-if-fresh` measures again when a file has changed, not only when HEAD has moved, and when
  somebody else's run has already been written from the measurement. One's own can be corrected (above).
- Uncommitted work beside a fix is not the fix. What mends a finding is asked of the bare commit too,
  three times, by the test as the checkout has it: an older test of that name may ask less. A fix that
  is in the commit counts whatever else the checkout holds.
- What the gates write themselves is nobody's work: a file that is no program source and changed while
  they ran (a database, a snapshot) is left out and named under `tree.written`. Source that changed
  meanwhile is somebody at work.
- At most 10,000 changed files and 2,000 new ones are kept, folders git knows first. `and_more` in the
  record says new ones were left out. Past the first number a repro cannot be given the measured code,
  and its reading is `unavailable` and says so.

The report, `verdict-gate` and its PR comment say both. Files the commit has are named, at most ten;
new ones are counted, because a team commits its record and a file nobody committed can be called
anything. Notes, images and other files that are not program source count only when the commit has
them.

## A clean `pass` needs a suite somebody could read

`executed_nothing` is the defence against a suite that collects tests and runs none of
them, and it is arithmetic over parsed counts — so it only fires when the runner's summary
was legible. A project whose test entrypoint hides that summary
(`pytest -q >/dev/null; echo ALL TESTS PASSED; exit 0`) yields `counts_unparsed`, the
defence never computes, and the check ends up disabled by exactly the thing it guards
against. Measured on the liar fixture: through its own entrypoint a `pass` state gated to
exit 0 over a suite in which all three tests were skipped; behind a legible pytest gate
the same code reported `executed_nothing: all 3 collected tests were skipped`.

So `validate` refuses the unqualified `pass` when **no gate in the run produced test
counts**. The rule is run-level rather than per-gate, and that is what keeps it quiet: a
lint or freshness gate legitimately parses to no counts, and naming the test gate would
need semantics the harness does not have. One readable gate anywhere in the run satisfies
it. A run that ran **no gates at all** is refused the same way: `verdict-facts` records
`no_gates` when neither `--gate` nor a profile front-matter block supplied one, the state
carries it, and an unqualified `pass` over zero measurement is exactly the weakest run
earning the strongest verdict (VERDICT-F-17 — the first version of this rule left it
alone). `pass with risks` stays available — the rule refuses the unqualified verdict, not
the run. A state with `gates: {}` and no `no_gates` predates the fact travelling and is
left alone.

An unqualified `pass` also has nothing measured or written against it (2026-12-22). `validate`
refuses it over a gate that went red, over one that was red at first or may hide failed tests, over a
run whose every counting suite ran no test, and beside a `release_blockers` entry, and names each. A
local night or a sweep has no author to mend its judgment, so its `pass` is lowered to `pass with
risks`, with the reasons in `verdict_rule`. A runner that found no test at all (`# tests 0`, `0
examples`) is `executed_nothing`. And a gate that ended 0 can carry one of these keys:

| Key | The gate | When |
|---|---|---|
| `exit_hidden` | `fail` | its runner counted failed tests and the exit code was lost: `pytest -q \| tail -5` ends with tail's |
| `failed_first` | `pass` | its tests failed, and passed when the command ran them again |
| `exit_unsure` | `pass` | a line of its output may count tests that failed, and nobody can tell: whose exit code this is, or what the tool made of them |

What an exit code of 0 is worth is read off the gate's command (`exit_zero.py`, `gate_command.py`,
`gate_tools.py`), before it runs:

- **A runner the command starts itself** ended 0 on its own word, and what a test printed is not held against
  it. Its own last summary is: one told to end 0 over failed tests (`--testFailureExitCode=0`) is red. The
  command is read step by step along its `&&`, past steps that only build, install or check: `cd web && npx
  jest`, `(cd web && npm test)`, `npm ci && npm run build && npm test`, `uv run python -m pytest`, `timeout 300
  pytest -q`, `pytest || exit 1`. A package's script is read where it stands (`npm test`, `npm test -w web`,
  `script_line.py`), and so is what `sh -c '…'` is given.
- **A build tool** (`mvn test`, `./gradlew test`, `sbt test`, `lein test`, `rake test`, `rails test`, `tox`,
  `nox`, `xcodebuild test`, `bazel test`) starts runners nobody named, and ends red when one of them does. A line
  set as a runner closes its tests with counts there, below. A line in other words is what the tests printed.
- **`first || again`** is a second try when it runs the same tests, or only the ones that had failed
  (`second_try.py`): any command twice in the same words (`npm test || npm test`, `tox || tox`), or one runner by
  its name. Its two tries may differ in how the run looks, where its report goes and how it is spread (`-q`,
  `--tb=short`, `-n 4`), in the runner's own words for "only what failed" (`pytest --lf`, `jest --onlyFailures`,
  `ctest --rerun-failed`, `rspec --only-failures`, `robot --rerunfailed output.xml`, `cucumber @rerun.txt`, `sbt
  testQuick`), and in an option that stops at a failure. Any other word may pick other tests or test them
  otherwise: `go test -race ./... || go test ./...` is two runs. The harness says a line of its own between the
  two, on both streams, so that each try is read alone and none is guessed at; the record shows neither the line
  nor the command with it. When the last try holds no red summary, the gate carries `failed_first`: how many tests
  had failed, their names under `failures`, or, where nothing read here counted them, that the first try did not
  end 0.
  - After a first try that stopped early, a second one of only the failed tests leaves out tests that never
    ran, and is no retry. An option says so (`-x`), or the runner does: pytest's `stopping after 1 failures`
    and a file it could not load, Jest's `1 of 9 total`, Playwright's `4 did not run`. Nor is a second try of
    the failed tests in which none was counted. One that ran fewer than had failed is a second try, and
    `failed_first` says how many ran: pytest counts a test that fails in its body and again when it is taken
    down twice, and each subtest that failed by itself.
  - A comment after the command and a closing `;` are no part of it.
- **Anywhere else** (a pipe, a `;`, `|| true`, `make`, a script nobody here can read) nobody can tell whose
  exit code it is, so the output is read:
  - **A line set as a runner sets the one it closes its tests with** counts. The forms of more than sixty
    runners stand in one table (`suite_closes.py`), from their source and documents. All of a line has to
    match: the two spaces before Mocha's `  1 failing`, the names under Playwright's `  1 failed`, the
    two decimals of pytest's time. With failed tests in it the gate is red, also with a green one after it:
    a second suite looks there just like a second try. The same behind the name that docker, foreman,
    `concurrently` or a workspace's tool puts before each line (`@shop/api:test: …`), when two lines have
    that name.
  - **A line that may count failed tests in words of its own** (`suite_doubt.py`) is the last word of a
    suite, or what the code under test logged, and nobody can tell: `health check: 1 passed, 2 failed`. The gate
    stays green and carries `exit_unsure`, which quotes the line and says how to settle it: a command that
    starts the runner itself, or a report file (`{report}`). So does a line without a number that says the
    tests failed (`npm ERR! Test failed.`, `make: *** [test] Error 1`), and what a suite written by hand ends
    with (`suite_column.py`): `Passed: 8` over `Failed: 2`, `Total: 3, Passed: 2, Failed: 1`, `8/10 tests
    passed`.
  - Anything else is no word about tests: a title ("locks the account after 3 failed logins"), a count of
    something else ("8 loaded, 2 failed"), one number alone, a build step that failed (`BUILD FAILED`).

**A tool that runs its failed tests again itself** closes its first run red and ends well over it: Gradle's retry
plugin, `gotestsum --rerun-fails`, `xcodebuild -retry-tests-on-failure`, `dotnet test --retry-failed-tests`. The same
lines stand there when it was told to go on over failed tests, as tox is by `ignore_outcome`, so the gate carries
`exit_unsure`. A report file that holds the last run of each test settles it.

**What is not read as failed tests.** Let such a gate end with the runner's own exit code, or write a report file:

- what the pipe cut away: of a red Playwright run `| tail -1` leaves `2 passed`;
- one count alone in the output (`2 failures`), a verdict for each test and no count (`[FAIL] adds`, `✗ adds`),
  and a total that says it only by leaving it out over several lines (uvu, k6);
- JSON on the output (`jest --json`), and CUnit, munit, yath, buck2, Pants, Please, Maestro, Molecule, gotestfmt;
- a coverage threshold that failed, and a runner that broke before it ran a test, but for pytest: a `conftest.py`
  that does not load, an option or a plugin it does not know;
- most lines behind a time without brackets (`10:11:12 …`) or a system's journal;
- a second try that asks its runner for something else than tests (`jest || jest -v` prints the version): the gate
  carries `failed_first`, and no unqualified `pass` stands over it.

**What is red until the profile says it another way:** behind a pipe, a suite that prints another runner's own
summary, such as the tests of a test tool; and a second try inside `{ …; }`, a loop or a script, which has to be
written as `first || again`.

**What nobody here can see into,** so its output is read: `make test`, `just`, `task`, `ant`, `composer test`, turbo,
nx, lerna, `npm test --workspaces`, `pnpm --filter`, a workspace named by its package's name, a runner started inside a
container, `python run.py`, `node build.js && …`.

A gate that stays green counts no failed test, whatever its output said, and one whose tests ran again
counts the whole suite: after `pytest || pytest --lf` the ones that had failed are among the passed, as many as
ran again. So are the ones that a runner like `gotestsum --rerun-fails` ran again itself. A test that may have
failed (`exit_unsure`) is not. A gate that is still red after two tries holds the counts of its last `{report}` file,
and after `--lf` that is the failed tests alone.

## Diff coverage — which changed lines any test executed

"Coverage on changed files must not decrease" (§6) was a gate the agent could only declare
unmeasurable: the profile named a `coverage_cmd`, nothing ran it, and `coverage` in the
state was whatever the judgment wrote. Sales reported the gate unmeasurable four runs in a
row. It is measured now, and at a finer grain than a percentage.

**What it measures.** `verdict-facts` runs the suite once more under coverage.py with
dynamic contexts (`coverage_suite_cmd` in the profile — e.g. `.venv/bin/python -m
coverage run -m pytest`, or a pytest-cov form with `--cov-context=test`; the harness
supplies the rcfile through `COVERAGE_RCFILE`), renders the database with `coverage json
--show-contexts`, and intersects it with the added/modified `.py` lines in the run's commit
range. **The rc file, the coverage database and the rendered JSON are written to a
temporary directory and removed when the measurement ends.** They used to be written into
the QA root, which in team mode is the committed directory: run 5 of this repository left
a 94,987,311-byte `coverage.json` there, ignored by nothing, one `git add .qa` from a
permanent blob in the repository (VERDICT-F-29). A QA root that ran 0.53–0.57 may still
hold one; the names are listed in `.qa/.gitignore` so it cannot be committed. A changed file coverage never saw was imported by nothing the suite ran, and every
changed line in it counts as unexercised — the honest reading.

**Child processes are measured too.** Coverage traces the process it starts, so a suite
that drives its code through subprocesses measured none of it: run 5 of this repository
read 217 changed lines of `issues.py` as "0 executed, not imported by anything the suite
executed" while eight tests exercised every one of them through a CLI subprocess
(VERDICT-F-28) — a false claim, and one the zero-coverage rule can turn into a refused
pass. The harness points `COVERAGE_PROCESS_START` at a config of its own whose static
`context` is `verdict:subprocess`, and coverage's startup hook arms every Python child
from there. Nothing is injected into the environment — no `PYTHONPATH`, no
`sitecustomize` — and the parent's own data is unchanged: its import-time lines keep the
empty context that keeps them from counting. A line only a child reached is counted as
executed, reported per file as `executed_in_subprocess`, and attributed to no test,
because there is no test context to attribute it to. Where the installed coverage ships no
startup hook, children go unmeasured and `subprocess_coverage` reads `none recorded` —
a gap, stated, not a claim.

`coverage.by_kind` splits the changed lines into `production` and `tests`, **and production
is the number to read**. The executed-under-a-test-context rule is right for production code
and structurally wrong for test code: a fixture body and a `def test_*` line never carry a
context, so every test file pays a permanent unexercised tax. Blended, the percent then moves
with the test/production composition of the diff rather than with coverage — across two runs
of this repository it fell 91% → 78% while production coverage *rose* 97% → 100%
(VERDICT-F-44). The blended figure is still reported, because it is what the schema has
always carried; it is not the one a gate should read.

Measuring children means the children record whatever they run, including files a test
generated in a temp directory that is gone before anything renders. `coverage json` aborts
on the first source it cannot read, so one such file cost this repository its entire
measurement — 63% at run 5, `unavailable` at run 6 (VERDICT-F-31). The render sets
`ignore_errors`, which is proportion rather than indulgence: a file whose source cannot be
read is a file no line can be attributed to anyway, and a changed file missing from the
render still counts as wholly unexercised.

```json
"coverage": {
  "status": "measured", "sha_range": "a1b2c3..d4e5f6",
  "changed_files": 3, "changed_lines": 213, "changed_lines_executed": 130, "percent": 61,
  "per_file": {
    "src/pricer.py": {"changed": 40, "measured": 38, "executed": 12,
                      "unexercised_ranges": [[81, 99], [104, 110]],
                      "tests": ["tests/test_pricer.py::test_floor"],
                      "unexercised_functions": ["apply_bulk"]}
  },
  "tests_touching_diff": ["tests/test_pricer.py::test_floor", "…"],
  "unexercised_functions": ["src/pricer.py:apply_bulk"]
}
```

`status: unavailable` with a `reason` when there is no `coverage_suite_cmd`, no commit
range (a baseline), or the database could not be rendered — said, never estimated. Measured
coverage outranks a `coverage` block the judgment wrote; the written block survives only
when the harness had nothing to measure with.

**The one rule.** A clean `pass` over a change **no** test executed is refused by
`validate`, the same shape as a pass over an unreadable suite. It fires only on the
measured zero; a diff with some execution is the agent's §6 delta call. Per-test
attribution (`tests`) is a lower bound — a tracer may record a line under one context and
skip it under the next — while "executed by any test" is exact, and that is what the rule
is built on.

## Fix verification — measured, not claimed

`fix_verified` is the one judgment field that feeds the track record, and it was almost
never set: re-injecting a defect by hand is the step every run skipped, so resolutions
stayed `unknown` and the calibration ledger starved — 95 of 110 Sales findings undecided.
The harness verifies now, the same way the contract asks the tester to: by running the
test that demonstrates the defect against the code before the fix and the code after it.

**What it measures.** For every finding open in the previous state, `verdict-facts` looks
for a cited test — an explicit `verification_test` on the finding, or a pytest node id
(`path/test_x.py::test_y[...]`) in its evidence. **Order is the choice**: the explicit
citation leads, then any id the collector saw for the first time this run — what a fix's
own regression test looks like — and prose order last. The record says which, in
`selected_by` (`explicit`, `added_this_run`, `first_cited`, `unselectable`) and
`candidates`. Taking whichever match came first meant the harness ran a non-guarding test
for every finding it verified on run 7 (VERDICT-F-26), and a `first_cited` pick among
several may not refuse a resolution: the measurement is recorded with a `not_weighed` note
instead, because overruling the tester is the strongest thing a measurement does here and
it may only rest on a test somebody chose. Since v0.77.0 such a pick is not run at all —
run 12 verified F-26 itself against an id quoted inside another finding's evidence, the
fourth mis-selection in a row, and a pass/pass record about a test nobody chose reads as
a measurement. The record says `unselectable`, lists the `candidate_tests`, carries no
`test`, and `verification_notes` asks for a declared `verification_test`. **A confirmation
needs a chosen test** (v0.79.0): `fix_verified` and a `confirmed` / `measured` outcome follow a
fail→pass only when `selected_by` is `explicit` or `added_this_run`. A single `first_cited`
test may still refuse a resolution — the conservative direction, a finding held open costs a
re-read — but its fail→pass is recorded under `not_weighed` and settles nothing, because a
confirmed row is a permanent grade and run 12 showed a prose-quoted id can be another
finding's test entirely (VERDICT-F-72). **A citation is checked against the
collected test-id ledger before anything runs**: evidence is prose, and the node-id regex
matches one anywhere in it, including inside a quoted source snippet. Run 5 of this
repository ran `t.py::new`, a test that exists in no file here, and published the
resulting error as a verification (VERDICT-F-26). An id the collector never reported is
not run at all, and `verification_notes` names the finding and the id. Where no ledger
exists — `test_ids_cmd` unset, or collection failed — there is nothing to check against
and every citation is tried, as before. It runs that test at HEAD, and again in a
scratch worktree of the previous run's commit, with the previous commit's source on
`PYTHONPATH` ahead of any installed copy. The result is classified from the runner's
parsed summary, never from the exit code alone: a setup *error* at the old commit exits 1
just like a failure would, and reading it as "fail" would mint a false verification.

```json
"verification": {
  "VERDICT-F-20": {
    "test": "tests/test_harness.py::test_the_set_diff_count_is_not_capped_by_the_display_list",
    "previous_sha": "01d797cf…", "at_previous": "fail", "at_head": "pass",
    "test_copied_from_head": true, "summary": "1 failed in 0.4s → 1 passed in 0.3s"
  }
}
```

**What `merge` does with it.** Three outcomes, all mechanical:

- `at_previous: fail` and `at_head: pass` on a finding the run resolves stamps `fix_verified:
  true`, appends the measurement to the finding's evidence, and the outcome is `confirmed`. A finding the
  run does not name at all is resolved the same way when the change of its own file alone turns the test
  (`mended_by`, [what closes a finding that nobody named](#what-closes-a-finding-that-nobody-named)). That is
  the loop closing: a decided outcome the tester never had to assert.
- `at_head: fail` — the cited test **still fails** — refuses the resolution. The finding
  stays `open`, `STILL_OPEN` (or `accepted`, when somebody has taken its risk on), with
  `resolution_refused` naming the test. Neither a claim
  nor silence can close a finding whose demonstrating test fails on the code being judged.
- Anything else (`error`, `unavailable`, pass/pass, no cited test, no `test_one_cmd`) is
  *not verifiable*, said so in the record, and changes nothing. A test that passes at both
  commits did not demonstrate the defect, or the old source was not what ran — the
  harness cannot tell which, and does not pretend to.

**Isolation is not optional, and it is the harness's job here.** `verification.pythonpath`
records the scratch source the re-run actually imported. A copied tree carries the project's
virtualenv, and an editable install's `.pth` names the *original* checkout absolutely, so a
counterfactual run without that isolation imports the unmodified source and every injection
reads as a no-op — measured at 0 of 4 defects caught without it, 4 of 4 with it
(VERDICT-F-43). The machine-side verifier has always set it; the agent-facing contract now
says so too, with the check to run before trusting a green counterfactual.

**What it needs.** The profile names how to run one test: `test_one_cmd`, with `{id}`
where the node id goes. Without it nothing runs and `verification_notes` says so. **The
cited test's file always comes from HEAD** — the counterfactual is the new test against
the old source — and is marked `test_copied_from_head` when the old commit's copy differed
or was absent. Copying only when the file was *absent* read presence of the file as
presence of the test, so the commonest real shape, a regression test appended to a test
file that already existed, could never verify (VERDICT-F-25). Every `conftest.py` from the
repository root down to the test's own directory travels with it when it cannot run there without:
a test is not only its file, and a regression test that lands with the fixture it needs met an old
commit that had never seen that fixture and errored there, which is not a measurement (VERDICT-F-33).

**Today's test over yesterday's code confirms a tester, and closes nothing by itself** (0.97.0). The test
that came with the fix is the one that shows it, so `at_previous` is asked with the cited test's file, and
every `conftest.py` above it, as they are today; `support_copied_from_head` names those that differed. But a
test is also the easiest thing to change. For a finding nobody named, the previous commit is asked again with
its own test and data, as it was and with only the finding's own file as HEAD has it. `waits` says why that
did not show the fix.

The previous commit missing from this clone (a squash-merged branch head) leaves `at_previous:
unavailable`; the HEAD half still runs, so a still-failing test still refuses resolution. Bounded: at most
25 findings per run, 120 s per test run, so verification cannot become the suite.

A ledger row carries `verification` too — the test, both results and how it was chosen,
four fields and no more. A row outlives its finding, so without the measurement a
`confirmed` cannot be audited at all once `state.json` drops the finding: 19 of this
repository's 21 confirmed rows were unjoinable when run 8 tried (VERDICT-F-41).

`findings[].regressed_at_run` records the run on which a finding came back, and is carried
forward on every run after. `delta` describes only the transition one run computed, so a
regression was visible for exactly one run and anything that did not look on that run —
`verdict-issues` filing a recurrence, for one — could never learn it happened
(VERDICT-F-34).

A finding is recognised for as long as the outcome ledger remembers it, not only while the state
holds it (2026-12-22). state.json drops a resolved finding after one run, and a defect that came
back after a single quiet run was `NEW`, first seen that day. It is `REGRESSED` now, with the
`first_seen` it had, and `earlier_id` when it was filed under another id. A first run over an old
ledger still reports no deltas.

A new id that carries the title and the file of a finding the record still holds is refused, with
both ways out named: the harness knows a finding by those two, and the second one used to take the
first one's place.

`findings[].verification` is written by `verdict-finalize` only. A judgment carrying it is
rejected — the field is a measurement, and measurements are not claimed. The report's
`Fix verification:` line counts the measurements themselves (`at_previous`/`at_head` plus
the computed `delta`), never `fix_verified` — that is the one judgment field in the block,
and counting it there published run 5's error/error record as "1 verified" (VERDICT-F-30).
A finding claiming `fix_verified` that its own measurement does not show is named on the
line below it.

## One coverage run, three facts — the reading map and the tests that exercise a defect

The suite runs under coverage.py whenever the profile names `coverage_suite_cmd` — a
baseline and an empty-diff delta used to measure nothing, and those are exactly the runs
that need to know where the least-tested code is. From one run: the diff measurement above
(`coverage`, unchanged), **`reading_map`**, and **`exercised_by`**.

The reading map is every production module the tracer saw, least covered first, with the
open findings that cite it (from the anchors) and the last run that did; plus every
git-tracked `.py` file the suite never imported, at 0% and `never_imported: true` — a module
nothing imports is the least-tested code there is and invisible to a tracer; plus
`never_examined`, the least-covered modules no finding has ever cited. Boltons runs 2–4
produced 13 of the project's 15 highest-severity findings from its six lowest-coverage
modules, re-deriving this ranking from the coverage JSON by hand on every run. The report
renders it as **Reading map**. Test files are not modules to read and are left out; so are
git-tracked scripts outside the roots the suite imports from (`docs/conf.py`, a bench script
under `misc/`), listed apart as `outside_package`.

`exercised_by` comes from the coverage contexts: for every open finding with anchors, the
tests whose contexts executed its cited lines, ranked by how many of the lines each covers,
top five. finalize puts them on the finding as `exercised_by_tests`, and the report prints
"Exercised and green: …" under the finding. They are **not** candidates for
`verification_test`, and the first acceptance run said so: a defect filed under a green suite
is, by construction, executed by tests that do not fail on it — the two tests that pin
`rotate_file`'s off-by-one execute every line of the defect. What the list is: the assertions
to review (§3: green tests are under review too), and the place a regression test belongs. A
guard that fails on the defect is what `verification_test` names; the harness finds it on its
own once a fix lands with its test (`added_this_run`).

## Runner dialects

`verdict-facts` reads the summary of pytest, `unittest`, Node's own runner (`node --test`,
in its TAP or spec reporter), vitest, jest, cargo, `go test -v`, gotestsum, Maven surefire,
.NET, PHPUnit and RSpec, and names the one it read in `counts_dialect`. Output it cannot read
records `counts_unparsed`, never empty counts. Whether a gate that ended 0 hides failed tests is asked of
many more runners ([above](#a-clean-pass-needs-a-suite-somebody-could-read)). surefire, gotestsum, PHPUnit, RSpec and
`unittest` print a total and what did not pass, but no pass count: `passed` there is the total
less failures, errors, skips, expected failures and PHPUnit's incomplete tests (0.94.0).
Before, a suite of twelve with two skipped read as one that executed nothing, and a passing
test re-run to verify a fix read as an error. A cancelled `node --test` test counts as an
error.

A type checker or a linter that prints errors and no test (mypy's and tsc's `Found 36 errors
in 27 files`, ruff's `Found 36 errors.`, ESLint's `36 problems (30 errors, 6 warnings)`,
pyright's `36 errors, 2 warnings, 0 informations`) reads as `counts_dialect: checker`. Its
`errors` say how the gate ended (`fail (40 errors)`), and they are never test counts: the
run's `tests` block leaves them out, and they do not establish that a test ran, for the
local tier, the sweep or the validator. A pytest line is read off the run's last summary,
and a line with errors alone is pytest's only when it closes on pytest's time (`2 errors in
0.31s`). Until then, a green night's 36 type errors were reported as 36 test errors.

## Structured test results before dialects — `{report}`

`verdict-facts` reads a dozen runner dialects off the summary line, and a dialect is a
guess: vitest's and jest's counted the file line on a stranger's repository. A gate command
may carry `{report}`; the harness renders it to a scratch path before the gate runs
(`pytest -q --junitxml={report}`, `vitest --reporter=junit --outputFile={report}`,
`gotestsum --junitfile {report}`, or any CTRF reporter) and parses what the gate wrote:
JUnit XML or CTRF JSON. The gate result carries `report` — exact counts, `duration_s`, the
`failures` with their messages, the `slowest` tests — and its counts outrank the dialect
(`counts_dialect: report/junit`). When no `test_ids_cmd` is set, the id ledger comes from the
report, in the report's own shape (`classname::name` for JUnit, `filePath::name` for CTRF)
and `test_ids.ids_from` says so — a pytest node id needs `test_ids_cmd`, and so does fix
verification. A gate given a path that writes nothing reads `report.status: missing` and
falls back to the dialect. The scratch directory is removed when the measurement ends;
nothing is written into the checkout.

Each try of a command that runs its tests again writes a file of its own (0.97.0, `gate_reports.py`):
`pytest --junitxml={report} || pytest --lf --junitxml={report}`. One file for both held only the last try, one test
of five, and the other four looked taken out of the suite. `report` is the last try's. After a try of only what had
failed, the gate's `counts` and the id ledger are the first try's, with the tests that passed since among the passed.

## The model-free night — `verdict-run --skip-unless-drift`

`--skip-unchanged` answered half of "I don't change code every day": HEAD equal to the last
run's sha re-gates the standing verdict. The other half is HEAD moved by a commit that
touched nothing any finding cites. The runner asks the harness: it runs `verdict-facts`
itself and sweeps only when **every** condition holds — `evidence_drift` measured and empty;
no changed file in the range is cited by an open or accepted finding or a verified-intact
anchor; every gate passed with parsed counts and nothing `executed_nothing`, and none of them
had failed in the run before (0.96.2: a `fail` a red gate shaped is judged again the night
the gate turns green, not carried); the test-id set measured and unchanged; no quarantine
due; no incomplete previous run; no changed line that zero tests executed. Then it finalizes a synthetic judgment — the previous verdict, blockers,
focus and quarantine, every open finding carried by `still_open`, an isolation check that
says no agent ran, a `not_tested` that says what a sweep does not do — with `--sweep`, which
sets `run_type: sweep` and `last_run.model: none`. The run number advances, the report and
the INDEX row are written, the history row is signed. Any condition failing prints why and
runs the model; the suite then runs once more inside the agent's own `verdict-facts`.

On an unchanged HEAD the sweep re-runs the gates first (0.96.2): `verdict-facts --gates-only`
prints `{git_sha, measured_at, gates, sandbox}` — each gate as `gates` records it, measured in
the box the profile sets — and writes nothing in the QA root. The standing verdict is repeated
only when every gate ends as `gates` records it: the same `result`, and for a gate that did not
pass the same sum of `failed` and `errors`. Any difference runs the night as a moved HEAD would.
Nothing records the re-check in `state.json`; the night's log line says what it measured.

The synthetic judgment carries `verified_intact` forward rather than emptying it (0.90.0): a
sweep that wrote `[]` silently deleted the list the *next* sweep is built to guard, which is
the confirmation people actually pay a tester for. It also states, in `not_tested`, that
nothing outside the checkout was read — so a standing blocker quoting a production number was
not re-checked.

## A second engine — `last_run.engine`, `last_run.local`, `facts.needs_claude`

`verdict-run --on-drift local` (0.90.0) hands a blocked sweep to `verdict-local` instead of a
Claude session. The state says so rather than leaving a reader to infer it:

| Field | Where | What it says |
|---|---|---|
| `last_run.engine` | `state.json` | `verdict-local` when the harness drove the run and a small model answered its questions. Absent for an agent run, so an older state is unchanged |
| `last_run.model` | `state.json` | `local:<name>` — `verdict-local` exports `VERDICT_MODEL` before `collect()`, so the model that signed the verdict is measured here exactly as it is for an agent run |
| `last_run.local` | `state.json` | that engine's own counters: `model`, `calls`, `tokens`, `input_tokens`, `output_tokens`, `answered`, `unanswered`, `retries`, `errors` (transport failures, counted apart from a reply the parser refused), `functions_read`, `functions_skipped`, `seconds`. When red gates alone made the run's `fail`, `verdict_if_green` is the verdict it would have had with green gates, and the next local run starts from it if its own gates pass. When no suite ran a test and the run is `blocked`, `verdict_if_measured` is the same (2026-12-22): one night of skipped tests used to keep every later one `blocked`. Under `risk_class: money` or `security`, finalize first runs the money rule on either: if a proven defect the change made would fail it, `verdict_if_green` goes (`verdict_if_measured` becomes `fail`), `held_if_green` records `{was, rule, raised_by}`, and the defect joins the release blockers, so a red night cannot carry a money defect past the rule (VERDICT-F-94). A record written before `verdict_if_green` existed carries no marker, and its history (`runs.jsonl`) is read instead: when a local run that counted failing tests turned the record red after a `pass`, `pass with risks` or `blocked`, only local runs and sweeps followed, and no release blocker or open Blocker stands, the next local run starts from that verdict (never above `pass with risks`; the money rule reads the runs it steps over first), says so in its notes, and records `lifted: {from_run, after_run, to}`. A night on an unchanged head does not repeat such a `fail` over gates that all pass, and a sweep does not carry it, unless the money rule would hold it (`standing_lift.py`, SB-F1). Not the gateway: `last_run.model` names the judge, and the gateway's host goes to the bill alone (below). Through 0.90.10 a `host` key sat here, which in team mode committed the gateway's network address with the code; `verdict-finalize` now takes it out of a `facts.json` that still carries one |
| `facts.needs_claude` | `facts.json` | the measured reasons a real model run is still owed — `unexercised_changed_lines: N`, `touches_open_finding: [ids]`, `unprovable_high_severity: [ids]`, `drift_unsettled: [ids]`, `non_python_diff` (the name predates reading other languages: the range holds no source the engine reads in any language, only configuration, data, styles, documentation, tests or generated files), `questions_parked: N`, `diff_over_limit`. Each entry is something the harness counted, and each one also becomes a `next_run_focus` line, which does reach the state |
| `facts.set_aside` | `facts.json` | the claims a fact of this run already answers, set aside before they are filed (`local_refuted.py`): `path`, `line`, `function`, `title`, `severity`, `rule` and `why`. `rule` is `compiled` (a compile error in code that a gate compiled and passed this run) or `declared-non-null` (a null dereference of a C# member that the project declares non-null with nullable reference types on). `why` names the gate, or cites the declaration as `path:line`. A set-aside claim is neither filed nor a lead; the report lists them under **Set aside** |
| `facts.related` | `facts.json` | one row per question `verdict-local` asked about a function beside the range's change (0.96.4, `local_related_ask.py`): `kind` (`sibling`: it checks a rule a changed check names; `caller`: it calls a function the range gave a new way out), `path` and `function` (the one asked about), `beside` (`path:function` of the changed one), `why` (the shared identifiers, or the new outcome, such as `return None`), `answer` (the question's own verdict: `same`, `first_misses`, `second_misses` or `different_rules` for a sibling, `handles` or `mishandles` for a caller, `None` when the model gave none) and `claim` (whether a defect was claimed: a `mishandles` or `…_misses` the claim's question then found real). Absent before 0.96.4; `[]` when the range raised no such question |
| `facts.related_unavailable` | `facts.json` | each read that failed while `verdict-local` looked for those functions, as a sentence: `git ls-files` failed (its exit code and first line of error), or N tracked Python file(s) could not be read (three named, the rest counted). The run prints each as `related reads unavailable: …` and lists it in `not_tested`, so a plan that could not look is never taken for a range with nothing related (0.96.4). `[]` when every read succeeded or there was no range |

The null rule answers only what a declaration settles. It leaves a claim alone when its title
speaks of a nullable value flowing in, when the value comes from outside the code (deserialized
JSON, a request body, `null!`, `default(...)`, reflection), when the claim is about a method's
result, and when the member belongs to a type that a request binds or that such a type holds. It
also leaves a claim alone when the member has no initializer or is initialized to `null!`, and
when any declaration of the name is nullable or in a shape the index does not read, such as a
field, an expression-bodied property or a multi-line one. When the function or its file declares
the receiver's type (`Ticket ticket`), only that type's declaration counts.

The report gains one **Judge** line beside the Harness line: the engine, the model, the calls
and tokens, the questions that went unanswered, and `no Claude tokens spent` — no host, even
when it renders a state written before the host left `last_run.local`. A sweep's Judge line
reads `none (model-free sweep)`. The `usage.jsonl` row for such a run carries `engine`, a
Claude bill of a measured zero, and the engine's counters under `local` — a night that cost
nothing is only credible beside the number of calls it took to cost nothing. That `local`
also carries `host`, the gateway's hostname: never the base URL, which can hold userinfo, a
path or a query, and absent when the URL names no host. The bill is the paying machine's own
telemetry; the state and the report are what a team commits.

### What the skip scan filed, the skip scan settles

A finding the skip scan files (`local_skips.py`, `local_suite.focus_finding`: every one carries
the evidence line `found by a regular expression over the test files, not by a model`) has no
test that fails at the previous commit and passes at HEAD, which is the only measurement that
closes a finding on this engine. So the scan settles its own findings (`local_skip_close.py`),
on what this run measured about every line a finding cites, where `evidence_drift` says that
line is now:

| Outcome | When |
|---|---|
| carried | the scan filed a skip at a cited line, or under the same identity — or anything below is not measured |
| `withdrawn` (`delta: WITHDRAWN`, outcome `refuted`) | the scan read every cited file, filed nothing at the cited lines, and every cited line is unchanged or moved by an edit elsewhere: the same text no longer reads as a skip with no expiry, so the rule that filed it was wrong |
| `withdrawn`, outside the suite | `facts.test_ids.status` is `measured`, no gate failed, the suite collects nothing under the cited file's top-level directory, and every cited line is a decorator. A `pytest.skip()` call never qualifies: a module-level one keeps its file out of collection, so its absence from the ledger is not the suite's shape |
| `resolved` (outcome `unknown`) | the scan read every cited file and filed nothing, and a cited line changed; or every cited file is gone from the checkout |

The settled finding is written under its own id with one evidence line added, which starts
`withdrawn by the skip scan <date>` or `resolved by the skip scan <date>` and says what was
measured; the report's notes name the ids. An id leaves the carried list only once that file
is written, so a closure the validator refuses is carried as before, and `carry_invariant`
counts the settled ids like any other finding filed this run. A withdrawal is never
`verdict-accept`'s to make: acceptance scores a finding `confirmed`, and these were not.

## Findings as files — `<qa-root>/findings/<ID>.json`

The judgment was one JSON written from memory at the end of the run: boltons paused
3:32 to write 39,500 characters, a third of them eight findings re-typed from the
previous state to say "still there"; ofetch 5:12. Since 0.84.0 a finding is a file,
`findings/<ID>.json`, the shape of one entry of `findings[]` (the package ships it as
`templates/finding.example.json`; `verdict-facts` names it as `finding_template` and the
directory as `findings_dir`), written the moment the finding is proven, while the evidence
is in front of its author. The PostToolUse validator checks it as it is written — the
same per-finding rules the judgment loop always applied, plus the filename must equal the
`id` — and a rejection costs one file. A finding file may carry `narrative`, the
per-finding prose the report renders under it (what `prose.findings[id]` used to be).

`verdict-finalize` assembles the files, oldest first, and stamps each finding's
`filed_at` from the file's modification time. `judgment.json` keeps the run-level fields
and may still carry `findings[]` inline — but files **and** inline findings in one run is
refused, never merged. `verdict-facts` moves the previous run's `findings/` to
`findings.prev/` before the run starts (`findings_archived` says so); a retry of the same
run — this session's own marker at this commit, minutes old — keeps the files, because they are
this attempt's own. The files of a run that never finished go to
`findings.prev/unfinished-<started>-<commit>/` and stay there: no state holds them.
`findings.prev/` is scratch, and a team-mode
`.qa/.gitignore` lists it: a finalized run's findings are in its `state.json`, and an
abandoned run's never became the record.

**The two cheap verbs.** `still_open: [ids]` — looked at, still there, nothing new to say:
finalize copies the finding from the previous state (title, severity, evidence, root
cause, declared test; never the computed fields, never a fix claim) and it reads
`STILL_OPEN` with `re_reported: still_open`; its anchors carry, because the evidence text
is unchanged. `resolved: [ids]` — looked at, gone, not fix-verified: an explicit
resolution, `outcome: unknown` unless the harness measured
the fix. Both take only ids that are open in the previous state; an accepted risk is the
maintainer's and is refused; an id in a list and in a file is refused. And the word
"still there" is not available where the harness knows better: a `still_open` id whose
cited code `changed` or went `missing` since the evidence was written (`evidence_drift`)
is refused — "write `findings/<ID>.json` with fresh evidence, or resolve it". `moved` is
allowed; the report says where the line went.

**One class, one finding.** Filing findings one at a time makes it easy to file an
instance of a class as a second finding — the thing §3.5's class link exists to prevent.
`validate_judgment` refuses a finding whose evidence cites a `path:line` that another
finding (filed this run, or carried by id) lists under `root_cause.class.sites`, and two
findings that list the same site; the message names both exits: fold it into the class,
or take the site out of the class it does not belong to. Exact, never heuristic.

**A declared test is a collected id.** A run wrote "none — no test in
tests/x.py::y covers this" into `verification_test` and the harness read it as a
citation it could not find. When `test-ids.txt` exists, a `verification_test` that is not
in it is refused: declare a collected id, or omit the field and say in evidence that no
test guards this — which is a finding about the suite.

## Questions with a second pen — `questions.json` and `answers.json`

A run ends with things only a person can decide, and they used to live in the closing
handoff and the prose, so the next run asked them again. Two files, one pen each.

`questions.json` is **finalize's**: every question a judgment asked
(`questions: [{question, context?, finding?, options?}]`), with an id minted once
(`<PROJECT>-Q-<n>`, the project's finding prefix), the run that asked it, its date, and
its status — `parked`, `answered`, `dismissed`. A question already on the ledger (same
text, case and whitespace aside) is not minted twice. `answers.json` is **the
maintainer's**, written by `verdict-answer <project> <Q-id> --answer "…"` or
`--dismiss --reason "…"`; the scope guards refuse it to the tester, as they refuse
`accepted.json`, and a judgment cannot write an answer. finalize folds each answer into
the question it answers and marks it `acknowledged_at_run` the first time a run reads it:
the run whose `verdict-facts` showed it. An answer typed later, while the tester works or
between a save and its correction, is news for the next run.
A finalize the validator refuses writes none of this: the ledger is saved only after the
state is.

```json
{"schema_version": 1, "questions": {
  "PRICER-Q-1": {"question": "Is half-up the rounding rule for cents?", "finding": "PRICER-F-3",
                 "asked_on": "2026-09-07", "asked_at_run": 3, "status": "answered",
                 "answer": "Half-up; the README is right.", "by": "ArtJack", "on": "2026-09-08",
                 "acknowledged_at_run": 4}}}
```

`verdict-facts` writes `questions` — what is parked, with its age, and what was answered
since the last run — so a decision is read, never re-asked. The report renders **Needs
human decision** and **Answered since the last run**; the session-start banner says how
many are waiting and how to answer; `verdict-gate`'s text and PR-comment renderers list
them; the MCP server has `get_questions`. Nothing is sent: a question is not an issue,
and no message leaves the machine for one.

## Anchors and drift — where the cited code went

A finding cites `path:line`, and until 0.83.0 nothing read that citation again:
the next run re-read the code, or did not, and "the code under an accepted risk
changed" was a sentence the contract asked the agent to write from memory.
`verdict-finalize` now turns every such reference — in a finding's `evidence`
and `root_cause.class.sites`, and in each `verified_intact` item — into an
anchor: the file's git blob id (computed as git computes it, so an uncommitted
file anchors the same way) and a hash of that one line.

```json
"anchors": [
  {"ref": "src/pricer/money.py:14", "path": "src/pricer/money.py", "line": 14,
   "blob": "9e1c4f0a77b2", "line_sha": "3d2a5c9b1e0f4a67"},
  {"ref": "publish/index.ts:112", "status": "unresolvable",
   "reason": "no such file in the repository"}
]
```

The next `verdict-facts` re-measures every anchor the previous state carries and
writes `evidence_drift`: `unchanged` (same blob, or the same line at the same
place in a file that changed elsewhere), `moved` (the same line elsewhere —
`now_line` says where), `changed` (the line is gone), `missing` (the file is
gone), `unresolvable` (the reference never named a file). A finding's drift is
the worst of its resolvable references. Open findings, accepted findings and
verified-intact items are measured in three buckets, because they are three
different sentences: what to re-read, what a maintainer's decision was made
about, and what the tester stood on.

```json
"evidence_drift": {
  "status": "measured",
  "findings": {"PRICER-F-3": {"drift": "moved",
               "refs": [{"ref": "src/pricer/money.py:14", "status": "moved", "now_line": 19}]}},
  "accepted": {"PRICER-F-1": {"drift": "changed", "refs": [{"ref": "src/pricer/zones.py:22", "status": "changed"}]}},
  "verified_intact": [{"text": "Zone lookup is pure …", "drift": "unchanged", "refs": [{"ref": "src/pricer/zones.py:18", "status": "unchanged"}]}],
  "summary": {"drifted_findings": ["PRICER-F-3"], "drifted_accepted": ["PRICER-F-1"], "drifted_intact": [],
              "carryable": ["PRICER-F-3"]}
}
```

Anchors are **carried, not refreshed**, while a re-reported finding's evidence
text is the text they were taken from; new evidence re-anchors. So an anchor
dates from when the tester last wrote about that code, and "moved since" means
since it last looked — which is the question, rather than "since last night".
Nothing decides anything on an anchor by itself: `unresolvable` costs nothing,
and the rule that reads drift (0.84.0: a `still_open` id whose cited code
changed or vanished is refused, "the code you cite no longer says that") stays
quiet on it. A previous state written before anchors existed reads
`evidence_drift.status: unavailable`, never `unchanged`; a facts.json that
names no `repo` leaves `evidence_anchors.status: unavailable` in the state,
said, not silent.

`facts.json` gains two small things beside `evidence_drift`: `repo`, the path
finalize runs git in, and `next_finding_id` — one past the highest id ever
minted for the project, the outcome ledger included, so a finding resolved runs
ago cannot have its number reused and two findings can no longer share an id by
accident.

## Silence closes nothing

A finding the previous run had and this run's judgment does not name stays open:
`status: open`, `delta: STILL_OPEN`, with `carried_forward` saying nobody re-read it, and
`verdict-finalize` prints the ids. A finding leaves the open set in three ways only: a
measurement settles it (its `verification_test` or its `repro`, run at both commits), a run
names it (`resolved`, or a file with `status: resolved` or `withdrawn`), or a person accepts
its risk.

A release blocker is held the same way. When its finding is open and this run never named it, the
blocker is carried and the `fail` it stood behind stands (`verdict_rule.rule: a release blocker nobody
re-read`), also when a run that could judge nothing came between; over a verdict that was no `fail` it caps a
`pass` at `pass with risks`. A run that names the finding, in `still_open`, in `resolved`, in a file of its own
or in a blocker line, has the last word on what blocks. Not when it said `resolved` and a measurement refused
that (`resolution_refused`): the finding is there, and so are its blocker and the `fail` (`a release blocker
called gone that is still there`), unless the maintainer has accepted its risk: then it goes back to
`accepted`.

**A line leaves with the last finding it may rest on,** however its sentence comes to name it: `W-F-1 and
W-F-2: charged twice`, `W-F-1: charged twice, like W-F-2`, `see W-F-1..W-F-3`, `W-F-1, 2 and 3`. Held for
nothing, a line costs one word in the next judgment; let go for nothing, it opens the gate. Only a Minor that a
line comes to after another finding is a mention and holds nothing (`W-F-1: charged twice (same function as
W-F-7)`). One that does block, under `risk_class: money`, has a line of its own. On a night without a tester a
line also goes with a finding that a measurement closed; the verdict stays until a tester has read the change.

**A `fail` rests on a Critical or a Blocker.** When its list is empty, or a line of it names nothing, every one
that was open under it and has no line stands behind it too, and the next run lists those that nobody settled by
id. Not under a `fail` that red gates alone made (`verdict_if_green`), also when a night that ran no test came
after it. A line that names no finding of the record that was open is not held, because no later run could settle
it; finalize prints the line it dropped.

Until 2026-12-22 silence resolved a finding, unless at least five went unmentioned and they
were more than half of the open backlog. No count tells a run that looked from one that never
did. A merge gate over three files closed 62 open findings, 14 of them Critical; the count was
the answer to that, and a charter about typing then passed under it and closed 20, 4 of them
Critical. Holding open is the recoverable error: a stale open finding costs a re-read, a
wrongly closed Critical costs the gate. A `full_sweep` on a judgment used to switch silence
back on, and is read as nothing now.

`verdict-local --delta` does not lean on this: it names every prior open finding (resolved by
measurement, carried by id, or re-filed with the drift that moved it) and asserts that before
it finalizes.

Each row also carries **`chain`** — `sha256(previous chain + this row, canonical JSON)` —
and `state.json` records the same value in `last_run.chain`. This is what makes
`--require-harness` resist imitation rather than only forgery. The two older durable
signals are a key holding a dict and a fixed footer string, both of which a model can
satisfy by copying what is already in the committed `.qa/` artifacts; a link cannot be
copied, because it is a function of the row beneath it. The row is derived from the
state, so re-deriving it also catches a `state.json` edited after signing — laundering a
verdict in place leaves the history intact but no longer reproduces the link.

Two deliberate limits. A history with no links at all reads as *unchained*, not broken,
so a project from before this existed keeps passing its own gate — the gate says so in
its output rather than staying quiet, and one `verdict-finalize` run signs the history
from then on. And once any row is signed, a later row that drops its link is a break,
not a downgrade: without that ratchet a fabricator would simply omit what it cannot
compute. None of this makes fabrication impossible — a model that reimplements the
chain correctly can still hand-write a state, at which point it has done most of the
work the harness would have done. What changes is that the cheap version fails loudly.

## The issue ledger — `<qa-root>/issues.json`

Written by `verdict-issues`, never by the agent or by `finalize`. One entry per finding
that has been filed as a GitHub issue — `{number, url, created_at, run_number, hash}` keyed
by finding id — so a re-run files nothing twice, and the state itself is never touched: it
is finalize's and it is chain-signed. **A finding that comes back is filed again.** The id
is minted once and never reused, so its presence in the ledger answers "has this finding
ever been filed" while a tracker needs "has this *occurrence* been filed": a REGRESSED
finding, the class the contract ranks first, was reported as already filed while its issue
sat closed (VERDICT-F-27). A recurrence is filed once per regression — the guard is the
run number, so running the tool twice over one state still files nothing twice — and the
new entry carries `previous`, the trail back to the issue it replaces. `verdict-issues` is a dry run unless `--create`; what
would leave the machine is printed first, title by title, and creation goes through the
operator's own `gh` login. It does not close or comment on issues when findings resolve —
a closed issue is a human's claim, `fix_verified` is the harness's measurement, and the
tracker must not be able to overrule the ledger.

## The chain's ratchet — `outcomes.json` → `chain`

The run-history chain proves a run was not composed by hand, and its ratchet lived entirely
inside the file it guards: once a row carried a link, a later row that dropped one was a
break. But a history with *no* links at all reads `unchained`, which is accepted — every
project is unsigned until its next harness run, and failing them all would be a migration
by ambush. So the whole signal came off with one `rm`: delete `runs.jsonl`, drop
`last_run.chain`, and the project is back to the state the chain was built to leave behind
(VERDICT-F-21).

The ledger carries the ratchet now, because it is a different file with a different job:

```json
"chain": { "since_run": 7, "last_link": "954f480f0303…" }
```

Written by `verdict-finalize` beside the outcomes it keeps. `verify_chain(rows, anchor)`
then reads three cases rather than two:

- no anchor, no links → `unchained`, accepted, said out loud. A project that genuinely
  predates the chain has no anchor, because nothing ever wrote one.
- an anchor, and a history with no links → `broken`. Something removed what the ledger
  records.
- an anchor whose `last_link` is absent from an otherwise valid history → `broken`. This is
  the forger's best move: not an unsigned history but a *correctly signed* one begun from a
  start of their own choosing, which verifies perfectly against itself. An internal ratchet
  cannot see it; a second file can.

This does not make fabrication impossible, and it is not meant to. Shedding the signal now
means destroying the permanent track record as well — every decided outcome this project
ever recorded — and the next report says how many findings it is tracking.

## The accepted-risk ledger — `<qa-root>/accepted.json`

The maintainer's, not the tester's. Written only by `verdict-accept`; the scope guards
refuse the file to the verdict agent even inside the QA root, and `validate_judgment`
refuses `status: accepted` in a judgment — a finding cannot accept its own risk.

```json
{
  "schema_version": 1,
  "accepted": {
    "VERDICT-F-21": {
      "hash": "…", "severity": "Major", "title": "…",
      "by": "ArtJack", "on": "2026-09-04",
      "citation": "DECISIONS.md 2026-09-02 — the chain ratchet moves to the outcome ledger",
      "reason": "deleting outcomes.json too defeats the anchor; the cost is the whole track record",
      "revoked": {"by": "…", "on": "…", "reason": "…"}
    }
  }
}
```

An acceptance covers the severity it was given for (2026-12-22). A finding filed again under its
id at a higher one is open again, with `accepted_outgrown` saying what was accepted, by whom and
when, and `verdict-accept` takes the larger risk without a `--revoke` first. The ledger is keyed
by id alone, so a Minor accepted as cosmetic used to stay accepted when it turned out Critical. A
record written before that may still hold one: the next run opens it, and caps its own `pass` at
`pass with risks` (`verdict_rule.rule: an acceptance that no longer holds`) instead of refusing every
night. Taking back the acceptance of a Critical under a `pass` works the same way.

Keyed by finding id; `revoked` is present once an acceptance has been reversed, and the
entry stays so the record shows both decisions. Readers between runs (`verdict-gate`, the
session banner, the MCP server, `verdict-issues`) apply it to a *copy* of the findings —
the signed history row must still re-derive from `state.json` as written. `verdict-finalize`
applies it to the next state, where the finding reads `accepted` / `ACCEPTED` and the
acceptance is inside the signed row. A missing or corrupt ledger reads as empty: it can
reopen nothing the state does not already say is open.

## The outcome ledger — `<qa-root>/outcomes.json`

`state.json` holds open findings and the current run's resolutions; a finding resolved two
runs ago is no longer in it. That is deliberate — state stays small — but it means decided
outcomes would leave the sample as soon as they stopped being news, and no track record
could ever accumulate. `outcomes.json` is where they persist: one compact row per finding
ever filed, keyed by `hash`, upserted by `verdict-finalize` (so a re-run rewrites rows
instead of double-counting them).

```json
{
  "schema_version": 1,
  "project": "pricer",
  "findings": {
    "7a3f1c02": {
      "hash": "7a3f1c02", "id": "PRICER-F-003", "severity": "Major",
      "status": "resolved", "confidence": "probable", "proof_method": "differential",
      "outcome": "confirmed", "outcome_reason": "regressed: it was fixed and came back, so it was real",
      "first_seen": "2026-08-22", "decided_on": "2026-09-04"
    }
  }
}
```

`status` is how the finding stood when its row was last written. Only a `resolved` one that comes back
is `REGRESSED`: a record restored from `state.json.prev` has rows of findings its state never held,
and those were never fixed. A row from before 2026-12-22 has none and is taken for resolved.

**Measurement outranks the claim; silence does not.** `fix_verified` reaches a finding
from two places: the harness sets it when its own re-injection measured fail→pass, and a
judgment may claim it for a re-injection done by hand. The outcome rule could not tell
them apart, so the track record recorded `confirmed` over a measurement that never
happened — live in this repository's ledger for `VERDICT-F-20`, whose cited test exists in
no file and was measured error/error (VERDICT-F-32).

The first correction demoted a claim whenever a measurement had been *attempted*, and
which test gets attempted is a prose lottery: the same hand-verified claim landed
`confirmed` when the write-up quoted no node id and `unknown` when it did — four findings
verified identically, two outcomes, decided by prose (VERDICT-F-35). So an inconclusive
measurement (pass at both commits, an error, nothing runnable) is silence and changes
nothing. Only a measurement that *contradicts* the claim does.

`findings[].outcome_basis` records which of the two a `confirmed` rests on: `measured` is
the harness's own re-injection, `claimed` is the tester's, weighed only by the absence of
a contradiction. The calibration block counts them separately and its reading names the
split, because a rate built mostly on the tester's word read exactly like a measured one
(VERDICT-F-36). A row written before the field existed carries neither, and is left
uncounted in the split rather than relabelled. Rows already decided are untouched, because
a decided outcome sticks.

A decided outcome is never overwritten by a later `unknown` — losing sight of a finding is
not evidence that nothing was ever settled. Evidence, prose, and root-cause chains stay in
the reports; the ledger keeps only what a tally needs. A missing or corrupt ledger reads as
empty and never fails a run.

The finding `hash` is a short hash of `file path + rule + normalized message` (lowercase,
line numbers stripped) so identity stays stable across runs while line numbers move. The
human-facing `id` (`<PROJECT>-F-<n>`) is minted once, at first sight, and never renumbered
or reused — `hash` is how a finding is recognized; `id` is how humans talk about it.

**Matching is hash first, then id.** A hash is a fingerprint of the words, and it moves
whenever the tester rewords its own title or cites a different line; matched on hash alone,
a reworded re-report is filed as `NEW` *and* carried forward as resolved — two entries, one
id, and a state the validator refuses to write, so the run produces nothing. When the hash
misses, `verdict-finalize` falls back to the id and adopts the stored hash, because §6
mints ids once and forbids reuse: a re-reported id is a deliberate identity claim. This is
also what lets a project migrate onto the harness at all — every hash written before the
harness existed was authored by hand and matches nothing computable.
