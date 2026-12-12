
## 2026-08-30 — "three vacuous tests" was two (VERDICT-F-8)
Judged at run 2: three test_mutate.py tests asserted only inside a loop.
Actually: two. `git show 062feed:tests/test_mutate.py` shows
test_census_separates_killed_equivalent_and_survivors already asserted at lines
53-55, before its loop. I counted a loop-with-inner-assert as vacuous without
checking whether a pre-loop guard existed.
Discriminator: read the whole function body, not the loop. An AST sweep that
flags "all assertions inside a loop" answers this in one pass and was what
finally settled it.

## 2026-08-30 — absence of a fix is not the same claim as a verified fix
Four findings arrived at this run marked "claimed fixed in vX". Three of the
four could be settled by re-injection or differential in a scratch tree at
trivial cost (old-vs-new on the same tree for F-5; generate()->[] for F-8;
a string prose through finalize for F-9). Doing that turned four RESOLVED
findings into four fix-verified ones, and the same probes are what surfaced
F-13's five residual gaps in the F-5 fix. Cheap; do it by default.

## 2026-09-02 — a re-derived finding got a new id for a defect already tracked
An unrecorded run minted VERDICT-F-19 for "the stale-command-name sweep misses
standards/ and templates/". That defect was already VERDICT-F-15, filed
2026-08-30, whose own recorded title names `standards/* and templates/*`
explicitly. F-15 had been *partially* fixed in between — the sweep was widened
to README-pypi.md and docs/ — and the partial fix made the remainder read as a
new problem. Filing it again would have double-counted one defect under two ids
and reset a known gap's age to zero.
Discriminator: before minting an id, grep the existing findings' titles AND
evidence for the file path, not for the wording of the symptom. The wording
changes when a fix lands halfway; the path does not. Id F-19 is left unused.

## 2026-09-02 — verify the artifacts you wrote, not just the code you reviewed
The pre-handoff self-check (§13) is what caught VERDICT-F-23 and VERDICT-F-24 —
the state's `project` silently re-keyed from `verdict` to `verdict-clone`, and
an INDEX row dated a day off the state's own UTC timestamp. Both were defects in
the harness, and both were sitting in the artifacts this run had just produced.
Neither would have been found by reading source; both were obvious the moment
the written files were read back and compared against each other.
Discriminator: after finalize, diff the state, the INDEX row, the runs.jsonl row
and the report filename against each other. They describe one run and must
agree; where they disagree, the harness composed a value instead of measuring it.

## 2026-09-02 — evidence prose is executable input, not just narrative
Run 4 wrote VERDICT-F-20's evidence with a test's source quoted verbatim,
including the literal node id `t.py::new` from an assertion's expected value.
Run 5's harness (new in v0.53.0) scrapes pytest node ids out of evidence text
to choose which test to re-run, took that fabricated id as F-20's demonstrating
test, and could not fix-verify a finding that was genuinely fixed. A probe then
showed the worse case: a cross-reference to another finding's still-failing
test, quoted in evidence, force-reopens a correctly-resolved finding.
Discriminator: after any run that resolves findings, read each finding's
`verification.test` back and check it against test-ids.txt. An id that is not a
collected test was scraped from prose. When writing evidence, put the
demonstrating test id first and paraphrase quoted test source rather than
copying node ids out of it. Filed as VERDICT-F-26.

## 2026-09-02 (run 6) — "this is the only site" was wrong in three of four class links
Run 5 closed each finding with a `root_cause.class` link asserting the search
for the same shape found nothing else. Three of the four were incomplete, and
each incompleteness became this run's residual: F-30 searched *renderers* and
missed `_stamp_outcome`, where the same claim/measurement confusion still lives
(now VERDICT-F-32); F-25 searched the copy-back and not what the copied test
imports (now VERDICT-F-33); F-27's fix keyed on `delta`, a per-run transient,
and the search for other transient-as-durable uses was never run (now
VERDICT-F-34). The fixes themselves were sound — eight re-injections, eight
caught — so the failure was not in the repair but in the sweep.
Discriminator: a class link must name the search that was run (the pattern, the
tree, the hits) rather than assert its conclusion. "Searched `fix_verified`
across src/: four call sites, three benign" is auditable; "this is the single
site" is not, and it reads identically whether the search was thorough or
imagined.

## 2026-09-02 (run 6) — the whole `confirmed` column is self-graded, and I added to it
Auditing `.qa/outcomes.json` after this run's finalize: 19 rows read `confirmed`
with the reason "fix-verified: the guarding test failed on re-injection", and
not one of them has a harness measurement in the state to support it. Nine
belong to findings that have aged out of state entirely, so their claims can no
longer be audited from the record at all. Five are this run's own — legitimate
in that each cites a re-injection I actually ran, and indistinguishable in the
ledger from one I did not. `verification` was `null` this run, so the harness
measured nothing that could have contradicted me.
Discriminator: the check is a join, not a read — every `confirmed` row must be
matched against that finding's `verification` block showing at_previous `fail`
and at_head `pass`. A run that reports its own precision without performing
that join is quoting a number it produced. Filed as VERDICT-F-32; until it is
fixed, treat every published `proven` precision figure for this project as the
agent's self-assessment.

## 2026-09-02 (run 7) - a harness measurement that contradicts a hand re-injection may be measuring a different test

This run re-injected all four of run 6's findings and watched each guard fail.
The ledger recorded two of them (VERDICT-F-31, VERDICT-F-34) as "claimed
fix-verified, but the harness's own re-injection showed pass / pass, which
settles nothing", and the report's Fix-verification line reads "0 verified".
Both statements are about tests that are not those findings' guards: the
selector took the first node id in the evidence prose (VERDICT-F-26), which for
F-31 was ::test_a_line_only_a_child_process_executed_is_measured and for F-34
was another finding's ::test_a_finding_that_came_back_is_filed_again. A run that
reads "the measurement contradicts you" and downgrades its own verified fix
would be deferring to a measurement of something else.
Discriminator: before believing a verification record in either direction, read
`verification.test` and check it against the test named in the finding's own
evidence as its guard. If they differ, the record is evidence about a third
party, not about this finding. Filing the difference: VERDICT-F-35.


## 2026-09-02 (run 9) — a re-injection in a scratch copy measured the original checkout

Four defects were injected into a scratch copy's `src/verdict_mcp/` and all four
guard tests stayed green, which reads as four verified fixes. They were not
measurements at all: `cp -a` carries `.venv`, whose editable-install
`_editable_impl_*.pth` names the ORIGINAL checkout's `src` by absolute path, so
`import verdict_mcp` resolved to the unmodified original every time. Re-run with
PYTHONPATH pinned to the scratch tree's own `src`, all four bit. The tell was the
pattern, not any single result: four out of four passing is not four fixes, it is
an instrument reading zero. Hooks and `eval/*.py` are invoked by path and are
unaffected, which is why VERDICT-F-39 and VERDICT-F-13 verified on the first try.
Discriminator: before believing any re-injection, print the module's `__file__`
from inside the tree you think you are testing and check it is that tree. The
harness's own verifier already sets PYTHONPATH; the agent-facing contract never
says to. Filed as VERDICT-F-43.

## 2026-09-02 (run 9) — "the coverage gate is live in both directions" was premature

Run 8 declared the changed-files coverage gate live on the strength of two
consecutive measured numbers. Its first firing, this run, was a false alarm:
91% to 78% blended, while production changed-line coverage went 97% to 100%. The
percent includes test files, and test files pay a structural unexercised tax —
imports, `def test_*` lines, decorators and every fixture body execute outside
any `test_function` dynamic context, so the metric counts them unexercised
forever. The number therefore moves with how much of a diff is test code, which
for this project's mutation-campaign releases is most of it.
Discriminator: before reading a blended ratio as a trend, split it by the thing
that changed and check the parts move together. Two runs agreeing on a number is
not evidence that the number measures what its name says. Filed as VERDICT-F-44.

## 2026-09-03 (run 10) — a re-injection can measure the right file and the wrong bytecode

Re-measuring VERDICT-F-48's five mutants in a scratch copy, isolated exactly as
the contract 0.73.0 had just added says to, read 4 of 5: mutant M3 (validate.py's
state-validator `continue` becoming `break`) reported SURVIVED. It had not
survived. `cp -a` carries `__pycache__`, and CPython validates a cached .pyc on
the source's size and its mtime truncated to whole seconds. M2 and M3 both
replace a `continue` with a `break`, so both files are 31075 bytes, and both
landed at mtime second 1788400567 — so M3's import silently ran M2's bytecode
and the mutation was never executed. Swept the cache, and it was killed: 5 of 5.
The prescribed check did not help, and cannot: `verdict_mcp.validate.__file__`
printed the correct scratch path in both directions.
What stopped the false finding was the shape, not any single result. Four of five
biting where the two sibling mutants of the same kind both bit is an instrument
fault before it is a coverage gap — the same reasoning run 9 used when four of
four passing turned out to be an instrument reading zero.
Discriminator: before believing a re-injection, delete `__pycache__` (or set
PYTHONDONTWRITEBYTECODE) between injections. Path isolation and bytecode
isolation are two different claims, and only one of them is checkable by
printing a path. Filed as VERDICT-F-50.

## 2026-09-03 (run 10) — a guard fix verified only in the shape the finding quoted

VERDICT-F-42 was reported with a command in its title, 0.71.0 made that exact
command deny, three tests were written, and the changelog closed it. Moving
`--remove-files` after the archive name — legal GNU tar, and the way most people
would write it — is still permitted at HEAD, because the new loop treats any
option containing the letter `f` as taking an argument and `--remove-files`
swallows the operand behind it. All three new tests use the token order the
finding's title happened to use. I kept the id rather than minting a new one,
following the 2026-09-02 lesson: when a fix lands halfway the wording changes
and the file does not.
Discriminator: when verifying a fix to a parser or a guard, vary the input along
the axis the finding did not — argument order, long-form spelling, separated
flags. A fix that passes only the reported spelling has been tested against the
sentence, not the behaviour, and the diff-coverage report will usually say so
first: the two unexercised production lines in this range were the branch the
bypass walks through.

## 2026-09-03 (run 11) — "21 mutants, 21 killed" was true and meant less than it read

0.74.0 published "Every rule here is mutation-checked: 21 mutants, 21 killed".
The arithmetic is right and both scripts are disciplined — instrument control,
cache swept, anchors unique. What they measure is narrower than the sentence:
each mutant is run against ONE hand-named test, so the mutant set is enumerated
from the tests just written and a rule with no test cannot appear as a survivor.
mut2.py's own H7 makes the point — it mutates the BODY of `_drop_bytecode` and
dies, while deleting the only CALL SITE of the same function leaves all 721
tests green. A campaign chosen from the code instead left 11 survivors.
Discriminator: ask where the mutant list came from. Enumerated from the code
(mutmut, or reading the diff) it can find unwatched rules; enumerated from the
test list it can only confirm the rules already watched, and the kill rate is
then a statement about the author's test-writing, not about the suite.

## 2026-09-03 (run 11) — a mutant campaign where every arm reads the same is my instrument, not their code

First pass of this run's own campaign reported 21 of 21 killed against the fast
set — and every line read `no tests ran in 0.00s`. `sys.executable` was a python
without pytest, so every subprocess exited non-zero and `killed = rc != 0` read
each one as a kill. Third instance of this family in three runs (run 9: four of
four passing; run 10: four of five). The tell was the same each time: a uniform
result across arms, and a summary line that does not describe a test run.
Discriminator: control the instrument by running the unmutated tree through the
identical command first and asserting it PASSES with a countable summary — not
just that the tree is healthy. `rc != 0` also means "usage error", "no such
file", "collection error"; only a parsed summary tells those apart from a kill.

## 2026-09-03 (run 12) — a parser fix verified against its mechanism, while the symptom stayed live

VERDICT-F-42 was "every token containing `f` is treated as taking an argument, so
`--remove-files` is swallowed and the deletion goes unseen". 0.74.0 replaced the
substring match with a per-letter walk, three tests were written, run 11 marked it
RESOLVED and fix-verified by re-injection, and the re-injection was honest: the
substring mechanism really is gone. The symptom is not. `tar -cf<archive>
--remove-files hooks` — the value attached to the letter rather than in the next
token — makes `f` swallow `--remove-files` again, and the guard allows a command
that real GNU tar 1.35 executes with exit 0 while deleting the checkout's directory.
Discriminator: when the fix is to a PARSER, re-injecting the named mechanism proves
that mechanism is gone and nothing more. A parser has more than one way to mis-read
the same token, so the acceptance evidence has to be the token's forms — attached,
separated, bundled, abbreviated, old-style — not the one form the finding quoted.
Filed as VERDICT-F-62; F-42 stays resolved, because its mechanism genuinely is.

## 2026-09-03 (run 12) — a 100% kill rate over a rule that is wrong

`eval/pin_check.py` reported 32 of 32 killed, and the number reproduces from a clean
tree. Entry 30 is "F-56: tar operands stop being read relative to -C" — KILLED, so a
test does watch that line. The same afternoon proved the line is bypassable five
ways. Mutation testing answers "would a test notice if this changed"; it cannot
answer "is this right", and a headline kill rate published beside a release's fix
list invites the reader to take the second meaning.
Discriminator: before reading a kill rate as evidence a fix holds, ask what the
mutant would have to break for a test to fail — if the answer is "the line as
written", the rate measures the test's grip on the author's model, not the model.
Filed as VERDICT-F-65.

## 2026-09-05 (run 13) — a matrix of spellings cannot find a rule that was never written

Run 12 asked for the tar guard to be proved by matrix: {-C before/after/twice/
attached/abbreviated} x {-f separated/attached} x {DENY owed, ALLOW that must
survive}. 0.76.0 built exactly that — nineteen shapes, half of them run against
real GNU tar — and it worked: all five of run 12's orderings are closed and
fix-verified. Two more bypasses were sitting inside the matrix's own blind spot.
Every cell varied WHERE THE DELETION LANDS, because that was the effect the last
five findings had in common. Neither new one has a deletion target: `tar -cf
<checkout>/hooks/a.py` overwrites a tracked file through the archive
destination the handler explicitly declines to check, and `--direc <checkout>`
loses its value in a parser that matches long options exactly while the handler
beside it matches them by prefix.
Discriminator: a matrix is indexed by the axes of the defects you already have,
so it can only re-find their family. Before accepting one as coverage, enumerate
the command's EFFECTS from its own manual — what does it write, what does it
delete, where does each path come from, including the paths that arrive as
option values — and check that every effect has at least one row. An axis with
no row is not a gap in the matrix; it is a rule nobody wrote.
Filed as VERDICT-F-70 and VERDICT-F-71.

## 2026-09-05 (run 14) — a lesson about one handler is a lesson about the dispatcher

Run 13 wrote the right lesson and filed it against the wrong scope: "a matrix is
indexed by the axes of the defects you already have, so it can only re-find their
family." That was recorded about `_check_tar`, and 0.79.0 applied it there
faithfully — 15 shapes, one row per EFFECT, half of them run against real GNU tar.
Twelve lines above it in the same file, `_check_git` had the identical blind spot:
its read-only escape hatches were enumerated from the false positives that prompted
them (`git config --get user.name`) and never by ROLE, so a token's presence
anywhere in the argument list proves read-only intent. `git commit -m "--dry-run"`
commits with the guard's blessing; the identical command with the message `wip` is
denied. Six more verbs go the same way.
Discriminator: when a lesson names a class of REASONING error rather than a bug in
one rule, the next run's first act is to sweep every sibling in the same dispatcher
for the same reasoning — not to check that the one handler that produced it was
fixed. Verifying the fix is confirmation; sweeping the siblings is the test.
Filed as VERDICT-F-75 (Critical), with VERDICT-F-76 and VERDICT-F-77 as the same
role-blindness pointing the other way.

## 2026-09-05 (run 14) — a survivor is not a gap until you have shown the two versions differ

Run 13 re-measured five of VERDICT-F-60's eleven survivors, found all five alive
against 850 tests, and ranked one of them first in the next-run focus: `run_date`'s
`stamp.replace("Z", "+00:00")`, on the reasoning that "dropping the offset makes a
timestamped-with-offset run fall back to `datetime.now(timezone.utc).date()`
silently, and nothing in 850 tests notices". Driven directly this run over nine
stamps, the two versions return the same date for every well-formed input:
`datetime.fromisoformat` parses a naive timestamp happily, so the ValueError branch
the reasoning depends on is never reached, and a `-07:00` stamp contains no `Z` to
drop. It is an equivalent mutant. It survives because no test CAN distinguish it.
A maintainer following that focus item would have spent a sitting writing a test for
a difference that does not exist.
Discriminator: "the suite did not notice" and "there is nothing to notice" produce
the identical SURVIVED line. Before promoting a survivor to work, run the original
and the mutant side by side over the input space and show one input where they
disagree. The mutation tool cannot do this for you, and a catalogue enumerated from
findings — VERDICT-F-65 — can never notice that one of its own entries is not a
defect.
Recorded against VERDICT-F-60; two of its five sampled survivors ((8) and (9), the
`_ago` boundaries) do survive a real gap and are the ones worth a test.

## 2026-12-12 — a gate whose suite never started is `blocked`, not red and not green

The branch gate on 2026-12-10 ran in a fresh worktree. `uv.lock` is not tracked here and the
box has no network, so the suite gate's `uv run --group dev` stopped while resolving, exit 2,
`failed to lookup address information`, before pytest started. The record said `suite: fail`.
The run went on to judge the change as if its tests had run, and the full suite was measured
only later, outside the box, on another checkout's environment (VERDICT-F-93).
Discriminator: before reading a red gate as red, look for its runner's summary. A non-zero exit
with no counts and a resolver's "no network" words means the environment kept the gate from
starting. Say what was missing, call the run `blocked`, and file nothing against the suite.
Since 2026-12-12 the harness does both: the gate is `unavailable`, and a `pass` or `pass with
risks` over it is `blocked`. This profile also syncs first (`install: uv sync --group dev
--inexact`, the one gate with the network), so a fresh worktree of this repository runs its
suite: 3889 passed, 23 skipped inside the box on 2026-12-12.

## 2026-12-12 — a suite red only inside the box was red, and mostly ours

The local gate on the audit batch (4484f7b..8083916) counted 29 failed tests inside the box and
none outside it. 22 were one defect in our code: `tmp_scratch.after_run` read the session
transcripts under `~/.claude/projects`, which the box keeps unreadable, `is_dir()` re-raised the
EPERM, and `verdict-run` ended in a traceback after it had written its state. The rest were tests
that could not run where the gate runs them: three made a real `/tmp/verdict-*` entry, macOS `ed`
keeps its buffer in `/tmp` whatever `TMPDIR` says, and a README link check read
`.qa/reports/INDEX.md` from disk, which a branch gate's stripped checkout removes.
Rule: a test red only inside the box is red until its traceback says otherwise: a `PermissionError` our own code raises (`after_run`, `session_transcripts`) on a path outside the repository and the QA root is that code's defect; one from a test's own setup is the test's to skip, saying why, or to read from the index.

## 2026-12-12 — seven of nine local findings on the audit batch misread the code they named

The same gate filed nine Minor findings. Two held: `run_once`'s docstring names three return
values where it returns four, and `ledger_line` writes the home directory as `~` only when a slash
follows it. Seven were the question's own misreading, each answered by a line the question was
not shown.
Rule: `config` in `slot_commands` and `_check_git` is a list of `(key, value)` pairs that `setting()` appends, never a dict; a claim about a parameter's type cites the line where its caller builds it.
Rule: `run_suite`'s `tmp_root` is a parent: each run makes its own `mkdtemp` under it and removes it when the run ends, so a fixed `tmp` under `scratch_base` is shared by nothing.
Rule: in tests/test_checker_counts.py each asserted count is the rule its test's name states (a checker's errors never count as tests); an assertion is incidental only when the test's name and docstring are about something else.
Rule: `args.instances or sorted(rows)` in `cmd_rescore` is the intended default: no instance named means every row.
