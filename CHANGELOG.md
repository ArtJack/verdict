# Changelog

Plugin and `verdict-mcp` share one version line; `.claude-plugin/plugin.json` and
`pyproject.toml` are bumped together.

Releases 0.1.0 to 0.76.0 are in
[docs/changelog/CHANGELOG-0.1.0-0.76.0.md](docs/changelog/CHANGELOG-0.1.0-0.76.0.md), verbatim.
They moved there on 2026-10-03, when this file outgrew what the Claude directory's validator
will read: at 250 KB it was read, at 267 KB it held 0.90.3 for "Files or downloads the
validator couldn't inspect". The limit is most likely 256 KiB.

## 0.97.0 — 2026-12-24 · "silence closes nothing, and a pass has nothing against it"

An audit of 0.96.5 on 2026-12-22 looked for ways the record could lose a finding, and for ways a
run could say `pass`, or say nothing, when it should not have. This release closes the thirteen it
put first. Each was shown by a script on 0.96.5 before it was fixed. Five rounds of independent review
and a paid gate over the whole release then attacked the fixes. What they broke is fixed here too, but
for one sentence and the limits under "Before you upgrade". Every rule is pinned (953 to 1,785 rules),
and the list goes on in a third file, `eval/pinned_mutants-3.json`, as the second one passed 240 KiB.

**The record keeps its findings (#242)**

- **Silence closes nothing.** A finding the judgment did not name was resolved, unless five or
  more went unnamed and they were more than half of the backlog. A charter about typing closed 20
  open findings of one project that way on 2026-10-29, four of them Critical.
  - A finding nobody names stays open, marked not re-read, and `verdict-finalize` lists the ids. A
    measurement closes it, or a run that names it in `resolved`.
  - Its release blocker is held with it, and so is the `fail` it stood behind, also across a run that
    could judge nothing, and also when a run calls the defect gone and the harness still sees it. A gate
    over a README change used to turn exit 1 into exit 0.
  - A blocker line stands until the last finding it may rest on is settled, however it names them (`see
    W-F-1 and W-F-2`, `W-F-1..W-F-3`). A Minor it only mentions holds nothing. A `fail` that names no
    finding rests on every Critical that was open under it. A blocker is a sentence: a judgment that lists
    objects is refused, because the gate that had to print one stopped on it.
  - `full_sweep` has left the template and is read as nothing. One paragraph of the tester's
    contract says the new rule.
- **A repro or a test that stops for another reason closes nothing.** "Not reproduced" meant that
  the exit code or the text did not match, whatever the reason: a skipped test, a renamed file or
  function closed a live Critical as a verified fix.
  - The command has to end on its own, with a test passed when it runs tests: under pytest, under
    `manage.py test`, or in any program that ends on a runner's own summary. A change is asked
    three times on each side of two commits. A proof that ever answered both ways at one commit is
    never proof again.
  - With nobody's word for it, one changed file has to be what mends it. The earlier commit, with its own
    tests and data, shows the defect. With one file of today's over it, the first of the product's own that
    the finding cites, it does not (`mended_by`). A test skipped or bent to the wrong value, a golden file
    rewritten, a test double that learned to look away, a settings file that came into git that day, a
    function renamed in the code and its test: each had read as a verified fix.
  - And what changed there has to be what the finding names: a line it cites, and every place it lists for the
    defect. A fee that was still charged twice went from 2 to 3, its repro waited for the old wrong total, and a
    live Critical closed. So did one whose first place of two was mended, and one that a feature branch had and
    main never did. A function added beside the second place is no change of it.
  - The expected text has to be what the program said. A traceback repeats source lines, since Python
    3.13 all of a `python -c`, so the message of an assertion that was never reached had counted.
  - A cited test has to pass on a fresh checkout as well. One that needs a file git does not hold,
    such as an ignored settings file, failed on the earlier commit for that reason alone.
  - A fix nobody has committed closes nothing by itself.
  - What falls short stays open and says why, in `fix_suspected` or `repro_stopped`. A tester who names
    the finding in `resolved` still closes it, unless today's code still shows the defect. When the repro is
    what is out of date, a new one filed with the resolution takes its place, if it fails where the old one
    showed the defect and ends 0 today. One that shows nothing never replaces one that still shows the defect.
  - A night replays twelve repros at most. The ones whose code changed go first now, and the report names the
    rest.
- **An earlier commit's run imports that commit's code.** A package installed editable (a folder
  on the path, or the finder that setuptools and editables leave), a project that is a folder of a
  bigger repository, and a command that names the checkout by its full path ran today's code, so a
  test that had been red read as green before the fix.
- **The code behind a verdict is the checkout, not only its commit.** `verdict-facts` keeps a
  fingerprint of every file that is not as the commit holds it.
  - A true proof about work nobody has committed was refused, since 0.91.0. It now runs on a fresh
    checkout with that work laid over it.
  - The report, the gate and its comment say what was not committed (`last_run.uncommitted`) and
    what changed during the run (`changed_during_run`). `--reuse-if-fresh` measures again after an
    uncommitted edit.
- **A damaged record stops the run.** A merge conflict in `state.json` read as "no previous state":
  run 1, no findings, exit 0.
- **Two runs in one QA root are told apart.** The second `verdict-facts` took the first one's finding
  files away, and the first `verdict-finalize` signed its verdict on the second one's commit. The
  first is now refused and told where its files are.
- **A defect that comes back is `REGRESSED` for as long as the ledger remembers it.** It was `NEW`
  after one quiet run.
- **An acceptance covers the severity it was given for,** and an id the record holds is that finding,
  whatever words it carries now. The first local night after it no longer lists the finding as a blocker.

**No false OK, and no quiet night (#243)**

- **A suite that turns red is news, whatever the verdict.** Under a standing `fail` it was "no news",
  so nobody was told. A gate that ends another way than in the run before, or with another number of
  failing tests, is said with the names of the tests.
- **A `pass` has nothing against it.** It is refused over a red gate, over a suite that ran no test
  and beside a release blocker. A command that ends 0 while its own runner counted failures
  (`pytest | tee log`) is a red gate. A sweep or a local night, which nobody can send back, is
  lowered to `pass with risks`.
  - A gate that starts the runner itself ended on that runner's own word, and what a test prints is not held
    against it. The command is read for that, along its `&&`: `cd web && npx jest`, `npm ci && npm run build
    && npm test` by the script it starts, `pytest || exit 1`. A build tool (`mvn test`, `./gradlew test`,
    `tox`) ends red when a runner in it does.
  - Behind a pipe or a script nobody can tell whose exit code it is, so the output is read. A line set as
    one of more than sixty runners sets its last one makes the gate red when it counts failed tests, also
    behind the name that docker, foreman or a workspace's tool puts before it (`@shop/api:test: …`). A line
    that may count them in words of its own (`health check: 1 passed, 2 failed`), or the `Passed: 8` over
    `Failed: 2` of a suite written by hand, leaves the gate green, is quoted (`exit_unsure`), and no
    unqualified `pass` stands over it. A test called "locks the account after 3 failed logins" is neither.
  - Only `first || again` is a retry, when both sides run the same tests or the second one those that failed:
    `npm test || npm test`, `jest || jest --onlyFailures`, `robot tests || robot --rerunfailed output.xml
    tests`. The gate says a line of its own between the two, so each try is read alone, and each writes its
    own `{report}` file. One that ended green is marked `failed_first`, and no unqualified `pass` stands over
    it. `go test -race ./... || go test ./...` is two runs. After a first try that stopped at its first
    failure, a second one of only the failed tests leaves out tests that never ran: that is a red gate.
  - Gradle's retry plugin, `gotestsum --rerun-fails` and their like close a first run red and end well over
    it, just as they do when they are told to go on over failed tests. Such a gate is green with `exit_unsure`,
    and a report file settles it.
  - A local night whose suite ran no test is `blocked`, and the night after it starts from what the
    run would have said (`last_run.local.verdict_if_measured`).
- **The money rule reads a cited line where it is now,** and whole ids. It asked blame about the line
  number a finding was filed with, so a helper added at the top of a file made a year-old defect "in
  the change". Uncommitted work counts as the change's, with or without a range.
- **A range nobody can read stops the run:** a commit that does not exist, a base missing from a
  shallow clone, a range that ends outside the checkout, one typed the wrong way round. `verdict-facts`,
  `verdict-local` and `verdict-run` exit 2 before anything is measured or paid for. `main..HEAD` on a
  branch that main has already taken in holds nothing to judge: the gates run, the console says so, and
  main's later work is not read as the branch's change.
- **Proofs are replayed inside a paid run's sandbox.** `git worktree add` writes into the repository,
  which that sandbox forbids, so no proof was replayed there. The tree is a clone that borrows the
  repository's objects when git may not add a worktree. Files in Git LFS are filled in from this
  machine's own store, and nothing is downloaded.
- **A test that was red before the change is said to be.** Each failing test runs alone on this
  checkout and on the commit the change started from (`gates.<name>.failures.before`). It needs
  `test_one_cmd` in the profile, takes two minutes at most, and changes no verdict.
- **Three protections are held by a test:** the tester has no `Edit` tool, the write guard covers
  edits, the MCP tools say they only read.

**Before you upgrade**

- More findings stay open than before. A record that relied on silence to close them will grow until
  a run names them.
- A `fail` stands longer than before, until a run names the findings it rests on: in `resolved` when they are
  gone, in `still_open` when they no longer block. `verdict-finalize` says which ones it waits for.
- Measurement closes fewer findings by itself. An honest fix waits for a tester to name it in `resolved` when
  it is outside the first product file the finding cites, spread over several files, not beside a line the
  finding cites, or in settings or data; when the file was renamed; when the test came with the fix, was marked
  to fail until it, or was green over the defect until its golden file changed; when nobody can say which file
  the test is in (a folder, `discover`, a script that starts the runner) or it stands in the cited file itself
  (Rust's `mod tests`, examples in comments); when it needs a file git does not hold (ignored settings,
  `node_modules`, a submodule); when a probe prints a total and ends 0 whatever it is, or prints a red test run
  on purpose; and for `python -m doctest`, which says nothing when it passes. `fix_suspected` names the reason.
- Any change of a cited line counts as one, so code written there only to satisfy the test can still close a
  finding that nobody names.
- A second try in a loop, in `{ …; }` or inside a script (`npm test` that tries twice) is a red gate until the
  profile writes it as `first || again`.
- Behind a pipe, a suite that prints another runner's own summary, as the tests of a test tool do, is a red
  gate. Let the command start the runner itself.
- Not every red output behind a pipe is known. What the pipe cuts away is not read (of a red Playwright run
  `| tail -1` leaves `2 passed`), nor one count alone (`2 failures`), a verdict for each test without a count,
  JSON, uvu, k6, CUnit, munit, yath, buck2, Pants, Please, Maestro, a coverage threshold, or a runner other than
  pytest that broke before it ran a test. Let such a gate end with the runner's own exit code, or write a report
  file. `docs/state-schema.md` has the whole list.
- A script that passed a range git cannot read used to go on; it now exits 2.
- 0.96.5's `verdict-gate --require-harness` still accepts a record this version writes, and records of
  six older versions (0.46.0 to 0.93.1) were read without losing a finding.
- Not solved: two testers at work at the same moment in one QA root still share its `findings/` folder
  and its `judgment.json`.
- Not said yet in the tester's contract: that a `pass` is refused over a red gate, a suite that ran no
  test or a listed blocker. The refusal says what to change. The sentence waits for the next change of
  that prompt, because the eval of this release covers the prompt as it is.

**Also**

- **A capped run on Opus 5.6 closes with its price (#240).** The bill line was priced for Opus 5.5
  alone, so a run on 5.6 named its tokens and no dollars. The two share one price list.
- **The docs say which Opus `opus` is (#241).** It is an alias: Opus 5.6 from Claude Code 2.1.354 on,
  an older Opus before that. `docs/nightly.md` shows how to name the model by its id.

## 0.96.5 — 2026-12-21 · "a command the shell cannot parse never started"

- **A command the shell cannot parse never started; it is not a red suite.** A shell exits 2
  when it cannot parse its command line, and runs none of it. The record said `fail`, and on
  2026-12-13 it counted a summary nothing had printed: bash's report quotes the line, and the
  line held one.
  - A gate whose whole output is the shell's parse report (bash's `-c: line N:`, dash's
    `Syntax error`) is now `unavailable`, a gate that never started, with no counts. Its record
    says the command in the profile is at fault, not the environment.
  - A script the command ran, a builtin that failed after the line was parsed, and anything
    else printed are the suite's as before. cmd.exe's parse errors on Windows are not read.
  - Pinned as `0.96.5 unparseable 1`–`6`.

## 0.96.4 — 2026-12-13 · "a gate that never started blocks the run, a fail moves only as its gates and the money rule allow, and the box denies by default"

- **A gate that never started makes the run `blocked` (VERDICT-F-93).** On 2026-12-10 a branch
  gate's `uv run` could not reach the package index from inside the box and exited 2 before
  pytest started. The record said `suite: fail`, and the run went on to a verdict over a suite
  nobody had run.
  - A resolver or installer that stops on "no network" now reads as a gate that could not start:
    `unavailable`, never a red suite. It is read from uv's, pip's, npm's, curl's, Go's and the
    JVM's own words, and only when the output carries no runner summary.
  - A `pass` or `pass with risks` over a gate that never started is `blocked`, with
    `verdict_rule.rule: a gate that never started`. A `fail` stands.
  - The next local run starts from the verdict that block held, and its own gates decide again.
  - This repository's own profile syncs first: `install: uv sync --group dev --inexact` is the
    one gate with the network. A fresh worktree of it now runs its suite in the box; on
    2026-12-10 the suite never started there.
  - The suite no longer sees a ranged run's environment. `tests/conftest.py` strips
    `VERDICT_RANGE` and the other variables `verdict-run` exports; without it, one test went red
    inside every ranged gate of this repository.
- **A type checker's errors are not test errors (VRD-F8).** The pytest dialect read any
  `N errors` as pytest's. A type gate at its baseline, printing `36 errors in 27 files` on a
  run that passed, was recorded as 36 test errors. Since the run adds up every counting gate,
  a green night's summary put them beside the passes.
  - mypy, tsc, ruff, ESLint and pyright totals now read as `counts_dialect: checker`. The errors
    still say how the gate ended, as in `fail (40 errors)`.
  - They are never test counts: not in the run's `tests`, and not evidence that a test ran for
    the local tier, the sweep or the validator.
  - A pytest summary is read off the run's last summary line. A line with errors alone is
    pytest's only when it ends on pytest's time (`2 errors in 0.31s`).
- **A `fail` is never lowered past red gates or lifted past the money rule, and the report says
  which rule set it (VERDICT-F-95, F-94, F-91).**
  - The contract dispute rule lowered a `fail` to `pass with risks` whenever nothing else
    blocked. A red suite names no blocker, so a suite with failing tests could end
    `pass with risks`. The rule still caps the disputed finding, but a `fail` over a gate that
    went red now stays (F-95).
  - A red night records the verdict it would have had with green gates
    (`last_run.local.verdict_if_green`), and the next green night starts from it. That verdict
    was counted before the money rule ran, and over a `fail` the rule does not run at all. So
    under `risk_class: money` a proven defect the change made, landing on a red night, was
    lifted away the night after. Finalize now runs the money rule on that verdict too. If the
    rule fails it, the green verdict goes (`held_if_green` says which and why), the defect joins
    the release blockers, and the next night starts from the `fail` (F-94).
  - When the contract dispute rule lowered a judged `fail` and the money rule raised it back,
    the record kept only the money rule, and the report said the hygiene scan had capped the
    verdict. The scan had filed nothing. A rule that sets the verdict over another now keeps
    the other's record under `verdict_rule.after`, and the report names both rules. The
    contract dispute rule, alone, names the findings it capped; before, its line ended on an
    empty reason (F-91).
- **A `fail` red gates alone made before the record could say so now lifts (SB-F1).** Since
  2026-12-09 a red night records what it would have said with green gates. A record written
  before that had no such marker, and its `fail` stayed for good: a local night kept it, a sweep
  carried it, and a night on an unchanged head repeated it over green gates. One nightly record
  needed a paid re-baseline twice for this, and was stuck again the night after.
  - The local tier now reads the run history (`runs.jsonl`). A local run with failing tests
    turned the record red after a `pass`, `pass with risks` or `blocked`; only local runs and
    sweeps followed; no release blocker and no open Blocker stands. Then the next local run
    starts from that verdict, never above `pass with risks`, says so, and records
    `last_run.local.lifted`. Its own gates still decide.
  - A run a model judged, a Blocker on any row since, or a red run that counted no failing test
    keeps the `fail`.
  - Under `risk_class: money` or `security` the money rule first reads the runs the lift steps
    over, which no red night ran. A proven defect they made holds the `fail` and joins the
    release blockers.
  - A night on an unchanged head counts such a record as news, and a sweep does not carry it,
    so the local tier gets to run. A `fail` the money rule would hold is not news: the night
    would only hold it again.
- **The box denies by default, and nothing in it reaches launchd (audit, 2026-12-10).** The
  profile began `(allow default)`, so whatever no rule named stayed open. Measured 2026-12-12
  on macOS 27.2.1 from inside the box, with probes that only ask:
  - `launchctl print gui/<uid>` printed the user's launchd domain, 2,534 lines;
  - `lsappinfo list` listed every running application, 660 lines;
  - a mach-lookup of LaunchServices, Apple Events, `smd`, `cfprefsd` and the pasteboard each
    returned a port, and the sandbox allowed `lsopen`, `appleevent-send` and
    `user-preference-write`;
  - signal 0 reached a process outside the box.

  launchd starts jobs, and LaunchServices opens applications and URLs. Either one runs what
  it starts outside the box. The profile now starts from `(deny default)` and allows what
  Verdict's suite, both eval fixtures, git, uv, Node and Python needed
  (`src/verdict_mcp/sandbox_base.py`). A run of `sandbox-exec` also starts with no bootstrap
  port, because no SBPL rule tried stopped `launchctl print` from answering. The same probes
  inside now:
  - `launchctl` exits 141 and prints nothing;
  - `lsappinfo` lists nothing;
  - every lookup fails (`MACH_SEND_INVALID_DEST`), and the three operations are denied;
  - a signal reaches only the box's own processes.

  A run the box could not cut off from launchd exits 126, unstarted, and says so.
  - Verdict's own suite inside the box: 3,876 passed and 26 skipped, against 3,871 and 23
    before. The new tests make the difference: three of them start a box of their own,
    which cannot nest, so they skip inside one.
  - pricer and pricer-ts fail the same tests inside as outside; each one's seeded flake
    still flips.
  - A gate named for the network keeps it: Python's and Node's TLS handshakes verify inside.
  - What it costs: `getpwuid()` for the user and Node's `os.userInfo()` fail inside, because
    the user's record comes from a system service. `HOME`, `USER` and `LOGNAME` are passed.
  - Not measured, and expected to fail inside: a suite that starts a browser or another
    program that needs a system service, and TLS checked by the system's trust store on a
    network gate, as Go's is.
- **The tester's sandbox cannot write the repository's git directory (audit, 2026-12-10).**
  `verdict-run` put it in Claude Code's `allowWrite`. A `conftest.py` the tester's pytest ran
  could then plant a hook or a `core.fsmonitor` line, which runs outside every box on the
  owner's next git command. In a worktree run that directory is the main checkout's, outside
  the working directory, where Claude Code's own guard on `.git/hooks` does not reach.
  - It is now in `denyWrite`, which outranks every allowance, with the checkout's own `.git`.
  - Checked against Claude Code 2.1.332's settings schema, not in a session.
  - A harness command the tester runs in a shape Claude Code does not exclude (after a `cd`,
    inside a `$(…)`) runs inside that sandbox and can no longer add a worktree there.
- **A worktree the box will not let git add is said as that, not as a missing commit.** A
  harness command the tester runs nested in Claude Code's sandbox may not write the git
  directory, so fix verification could not add its scratch worktree there, and the note read
  "previous commit … is not in this repository". It now reads "could not add a worktree
  inside the box:" with git's reason. A commit that is really missing still reads as
  missing.
- **A model-written repro in the box knows its user again.** `getpass.getuser()` reads
  `LOGNAME` and `USER` before it asks the system, and inside the box the system cannot
  answer: there is no line to launchd. A gate already got both names. A model-written repro
  runs with a narrower list, which now keeps those two and nothing else of the caller's.
  Before, a repro that asked for the user died on "OSError: No username set in the
  environment".
- **The status line says what was measured.** The eval entry read "8/8 seeded defects", a
  pricer row of August that no current run is about; it now reads the newest run over all
  eight fixtures: 61/62 answer-key rows, 2026-12-09. The pinned entry read "760/760
  killed", which says the whole catalogue was run, and it never has been: each release
  measures the entries it adds. It reads "760, each killed when pinned" now, and the test
  that ties it to the catalogue refuses an N/N again.
- **A tar path held in a variable is judged where it points.** The guard tested a `-C`, `-f`
  or operand word for being absolute before the shell's expansion was applied, so `D=<the
  checkout>/src; tar -xf x.tar -C $D` was judged as `<cwd>/$D`, a path inside nothing, and
  allowed from inside the QA root while tar extracted into the checkout. The literal
  spelling was refused. `~` and `$PWD` took the same road, and `D=<the QA root>/x; tar … -C
  $D` was refused the other way. Each word is now expanded first; a word that cannot be is
  refused by name, as before. A real tar runs the shape in the tests.
- **`pin_check --filter` repeats**, so a change measures the entries it adds and the ones
  whose anchors it moved behind one control run.
- **`chgrp` is a write, and so is a mode taken from a reference file.** `chgrp` was the one
  ownership command missing from the guard's mutators, though the table that skips its
  group operand already named it. And under GNU's `--reference=FILE` there is no mode, owner
  or group operand, so `chmod --reference=.qa/x src/app.py` had its only file skipped as the
  mode.
- **A repro's python options are read the way python reads them.** The harness replays a
  repro unattended only as one interpreter call, and `-m` only for pytest, unittest and
  doctest. It matched options as whole words, so `python -mpip install x`, one word, was a
  flag to step over, `install` was taken for a script in the fresh checkout, and pip would
  have run unattended. It now reads a word of options letter by letter, as CPython does:
  `-mpip` and `-Impip` are `-m pip` and are refused, `-c'…'` is a `-c` string, and
  `-Wignore` no longer swallows the script after it.
- **The Bash guard reads the commands git takes from its settings.** `git -c
  alias.x='!rm src/app.py' x` deletes a file, and so do an external diff (`-c
  diff.external=…`, `GIT_EXTERNAL_DIFF=… git diff`), `git difftool -x …`, `git grep -O…`, an
  fsmonitor hook on `git status`, and a hooks directory whose post-index-change hook a plain
  `git status` runs. Measured on git 2.54, each deleted the file, and the guard allowed every
  one: it took each `-c` value for an option's argument and never saw the assignments in
  front of a command. It now reads a list of the keys and variables that take a command, in
  `-c`, `--config-env`, `GIT_CONFIG_COUNT`/`GIT_CONFIG_PARAMETERS`, `NAME=… git`, `env NAME=…
  git` and the line's own `export`. A command it finds is judged like any other, from the
  top of the working tree where git runs it, with what git appends to it. `git -c
  color.ui=never log` and a pager that only reads still run. A hooks directory, an included
  config file and `GIT_CONFIG_GLOBAL` are refused unless they are `/dev/null`. A config file
  the command points git at another way (`--git-dir`, `GIT_DIR`, `HOME`) is not read, and the
  README says so.
- **A sed or awk script's own writes are judged, and so are six tools that write by a rule
  of their own.** The guard read sed and awk only for their in-place option. So `sed -n 'w
  src/app.py'`, `sed 's/a/b/w src/app.py'`, `awk '{print > "src/app.py"}'` and `awk 'BEGIN {
  system("rm src/app.py") }'` were allowed. So were `uniq IN OUT`, `openssl … -out FILE`,
  `sqlite3 DB`, `xattr -w`/`-d`/`-c`, `ex -sc wq FILE`, `ed FILE` and `busybox rm FILE`.
  Each was one of the eighteen lines the 2026-11-15 probes measured, and the tools on this
  Mac carry out the ones the tests run. The script is a word on the line, so the guard now
  reads it. A file it names is judged like a redirection, and a command it runs like any
  command, from where the tool runs it. A target an awk program computes while it runs is
  refused. `sed -n '1,5p'`, `awk '{print $1}'`, `awk '{print | "sort"}'` and `sqlite3
  -readonly` still run, and so do writes into the QA root. A script read from a file (`sed
  -f`, `awk -f`) is still not read, as the README's limits already said.
- **A solo home around the checkout does not make the checkout the tester's.** Both guards
  allowed every write under `$VERDICT_HOME`. So `VERDICT_HOME=..` or `VERDICT_HOME=.` put
  every file in the checkout in scope, and `echo x > src/app.py` and a Write to it were
  allowed. The harness has refused a QA root there since `state.misplaced_root`. The guards
  now rule the same: inside the checkout under test only its `.qa/` counts, wherever the
  solo home is. They find that checkout from `$CLAUDE_PROJECT_DIR`, which Claude Code sets
  for every hook, and from the event's `cwd`, each walked up to its `.git`. A checkout that
  neither names, sitting under the solo home, is still the solo home's.
- **`/verdict:run` hands the work to the agent.** The front door was the one command that
  named no agent. So `/verdict:run` ran in the caller's own thread, where the guards arm
  only under `VERDICT_STRICT`, and where the agent's contract was never loaded. Its first
  line now reads like the other eight: "Use the `verdict` agent to run Verdict on this
  repository". A test holds every command but `status` to it, and `status` to the opposite.
  Command text is eval-paid. The `front-door` fixture drives the pricer through `/run`, and
  `--pair` now provisions a command file at the ref as well as the prompt. The paired run
  that measures this change has not been paid for yet.
- **The record names where the harness ran, not whose machine it was.** `last_run.harness.path`
  was the harness file's absolute path. In team mode the record is committed, so seventeen of
  Verdict's own `.qa/` files carried the maintainer's home directory. They include this
  state's harness path, a quoted error in VERDICT-F-89, the profile's `Repo-Path`, and
  fourteen reports. The path is now written with the home directory as `~`. The committed
  files are scrubbed the same way, in a commit of their own, and history is not rewritten.
  `Repo-Path` is read through `expanduser`, so `~/…` still resolves.
- **The tester's `/tmp` scratch goes when its run is over.** The tester makes its copies
  under `/tmp` and names them itself, as in `/tmp/verdict-pricer-run3`. Nothing removed
  them: eleven entries, 154 MB, from the 2026-12-09 pricer evals were still there two days
  later. A run's own entries are the `/tmp/verdict-*` ones that were not there when its
  session started and that its transcripts name. `verdict-run` removes them once the run
  has written its state. When it has not, it keeps them and prints where they are. The
  eval moves them into the run's workdir, which goes with the run unless the run is kept.
  Every other entry under `/tmp` stays, including those from before this change: removing
  them is the owner's call. Not covered: a tester that nothing wraps, such as an agent a
  desktop session spawns. The mutation census also removes its copy of the fixture when
  the base is red, not only when the census finishes.
- **The local tier's number on a stranger's codebase is published.** The README's only number
  for the local tier was September's fixture run on `qwen3:8b`. The 2026-12-10 replay gated
  24 Django commits on gpt-oss-120b. On 0.96.3 it caught none of their 12 regressions: only
  the suite ever blocked a gate, and each block was noise. The replay is in `eval/README.md`,
  and the README links to it beside the fixture number, which now carries its date.
- **Each suite `pin_check` runs has a temp directory of its own, and it goes with the
  run.** A mutant that breaks a clean-up left its files in the system's temp directory,
  which on 2026-12-12 held 298 census copies and 310 replay checkouts. The scratch
  directory now holds the copy in `tree/` and each suite's temp directory beside it in
  `tmp/`, outside the copy's repository, and a suite's directory is removed when the suite
  ends. The mutation sweep's suites run the same way. An in-tree run's suites get theirs
  from the system and remove it the same way. pytest's basetemp goes there too, by
  `PYTEST_DEBUG_TEMPROOT`. Suites that shared one `pytest-of-<user>` lost each other's
  basetemp, and a session that ended in 497 FileNotFoundErrors scored as a kill. A run
  removes only the `pin_check-*` directory it made, never anything above it. Five new
  pinned rules (`suite temp 1`–`5`).
- **The SWE-bench ledgers write the home directory as `~`.** `results.jsonl` and
  `results-plain.jsonl` are committed. Their rows named the maintainer's home directory in
  the run's archive and log, the plugin root, the instruction files a session loaded, the
  test command and tracebacks quoted in a note. Both writers now go through `ledger_line`,
  and the rescore, the one reader that opens a path from a row, expands `~` back. The
  home directory alone is written `~` too (a working directory, a quoted path that ends
  at it); a directory whose name only starts like it is left as it is. Six new pinned
  rules (`home ledger 1`–`6`).
- **A test keeps home paths out of the committed record and the eval's ledgers.** No file
  that `git ls-files .qa` lists, and no `eval/**/*.jsonl`, may name `/Users/<name>/` or
  `/home/<name>/`. On the 0.96.3 release gate's record branch (PR #231) it fails on 24
  lines, three of them new in that branch. The SWE-bench ledgers' 94 such lines now read
  `~/…`. Each is the line the writer writes today, and the tables made from them are
  unchanged.
- **The local tier reads the project's lessons.** The agent reads `<qa-root>/lessons.md`
  before it judges (agents/verdict.md §6), and `verdict-local` never opened it. Each entry
  there is a judgment a later run overturned. So a correction written after a miss reached
  neither the nightly nor a gate run on this engine, and the same miss could come back every
  night.
  - The rules (`Rule:` and `**Rule for future runs:**` lines) are read newest first, and no
    one rule takes more than 320 characters. They end the code's, the claim's, the probe's and
    the sibling and caller questions as "Lessons from earlier runs on this project". The judge
    that settles a proof never sees them: it is shown only the rule the file states.
  - **Only where they fit.** A question is handed the rules that name something its code
    holds: an identifier or a function in backticks, a word shaped like code (`snake_case`,
    `camelCase`, `name()`), or a file. A command line in backticks (`pytest -rs`), a module
    prefix (`pkg.__file__`) and a plain word name nothing. The 1,200 characters are spent per
    question, newest first, on the rules that fit, and a question none fits is asked as it is
    without lessons. Handed every rule, the stale-row caller question below found the defect
    0 and 2 times in 6, against 14 in 20 without them: rules about running the suite and
    grading severity, written for the agent, turned the model towards "handles". With the
    filter none of that project's 7 rules names anything in it, nor any of another project's
    27 rules in its three caller questions, and the question is asked as it is (13 and 10 of
    20, the same prompt sampled twice). Lessons therefore stay on, with no switch.
  - No file, no section: the questions are what they were, byte for byte. A file that cannot
    be read is said in the run's output and in `not_tested`, never taken for an empty one.
- **A file the profile says holds defects on purpose is not read as the project's code
  (P-64).** On 2026-12-11 a local gate over 89 of Verdict's own commits filed 11 findings, and
  8 of them cited `eval/fixtures/`: two skip markers the answer key plants, and six "defects"
  in a fixture whose defects are the point. The profile says so in its prose, and the engine
  read only its front matter.
  - A statement in the prose that calls something seeded, planted or intentionally defective
    names the paths to leave out: one whose last part says fixture or seed, or one the
    statement puts the defects in ("seeded … under `x/`"). A folder it only lists beside them
    is not taken: Verdict's `eval/` also holds the scorer.
  - Those files leave the range's changed files, the reading map, the skip scan and the
    suite's question. The run names them, with the profile line that said so, in its output
    and in `not_tested`.
  - A profile can also say it outright: `seeded: eval/fixtures/, lab/planted.py` in the front
    matter (or `name: path` lines under a bare `seeded:`). When the key is there its list is
    the answer and the prose is not read for it; a bare `seeded:` says nothing is seeded;
    without the key the prose is read as above. An entry outside the repository (`/abs/x`,
    `../x`) is left out and named in the run's profile notes.
- **One defect, one finding (P-64).** The harness knows a finding by its cited path and its
  title, so one defect read twice under two titles was two findings. On 2026-12-11 a local
  gate filed two at the same line of one web route: the same off-by-one, read in the function
  and again in the markup excerpt beside it.
  - A claim at a line this run already filed a finding for, with the same classification, is
    folded into that finding: its evidence is added there, after a line with its own title. A
    proven claim is never folded under an unproven one, and a regression keeps its own id.
  - In a project with a record, where an unproven claim is a lead, one line gives one lead.
- **A reading this run did not take is printed as carried (P-64).** `verdict-local` and the
  sweep take no database reading and call no tool. A finding an earlier judging run filed
  keeps that run's queries and what they returned, and a local night carried it by id and
  printed it as written: "TWELFTH CONSECUTIVE UNCHANGED READING", over a Critical whose fix
  had shipped weeks before (audit 2026-12-10).
  - In a run that took no reading, each evidence line that states what a query or a tool
    returned is printed behind "_(carried from an earlier run, not measured this run)_", and
    a count of consecutive readings becomes "a reading carried from an earlier run". A code
    excerpt that quotes a query is not a reading. A judging run's report is unchanged.
  - The record does not say which run took a reading, so the report cannot name it.
    `not_tested` names the open findings whose evidence quotes one.
- **A changed rule is read beside its siblings, and a changed contract beside its callers.**
  This engine reads one function at a time, so it could not see a defect that spans two. On
  2026-12-11 that is where both money-path Majors were that a judging run found in ranges this
  engine passed. In one, a new code path applied an exclusion list to one field of an item,
  where the existing path that enforces the same rule checks two. In the other, a guarded update
  began to return None when nothing changed, and its caller kept
  `x = guarded_update(...) or old_row`, so a money path went on with a stale row.
  - **Siblings.** A changed line inside a check (an `if`, a filter, an `assert`, a boolean
    `return`), or one that reads a value into a local such a check reads, may name a
    rule-shaped identifier: a constant, or a setting, key or predicate whose name says
    exclude, allow, block, limit and the like. Every other function that checks the same
    identifier is then a sibling, up to five. The question shows both functions, each around
    the line where it checks the rule, and asks whether each checks everything the other does.
    A pair where one side applies the rule to everything the other does and more is asked
    first, and the question says what each side applies it to: the first argument of a
    predicate, or the left side of `in`, with `item.brand`, `item["brand"]` and
    `brand.lower()` all being `brand`. A pair is asked once, not once from each side, and a
    builtin such as `max` is never a rule.
  - **Callers.** A function the range changed that can now return None, an empty value or
    False, or raise, where its base version could not, makes its callers join the read set.
    The new outcome is read from the code, from a changed docstring line that says it, or
    from a return annotation that gained None. A caller that uses the result as if it were
    always a value (`f() or old`, `f().x`) is asked first. The question asks how it handles
    the new outcome. Where the line uses `or`, the question says that a None goes on with the
    value on its right, names that value when the code held it before the call (`old`,
    `self.row`; not `{}`, a constant or another call's result), and says whether the line
    predates the new outcome or the range changed it too. Asked of the 2026-12-11 caller alone,
    the model found the stale row in 5 of 20 answers with the sentence as first written, in 4
    of 10 with no sentence, and in 14 of 20 with the value named.
  - **The condition.** A new `return` or `raise` the code takes under an `if` is said with that
    condition (`not (...)` for an `else`, cut to 160 characters): "line 3 can raise
    ValueError, which the base version never could; it does so when
    `not code.startswith(('GIFT-', 'PROMO-'))`". The question then asks the caller first
    whether the values its own call passes can meet the condition: a call that can never meet
    it is not affected. On the 2026-12-11 replays 3 of 7 caller findings were callers whose
    argument the new check accepts. Asked of those three callers, 20 times each: claimed 60
    of 60 when the question said only "line N can raise", 29 of 60 with the condition shown,
    0 of 60 with the question about it. A caller whose argument can meet the condition (an
    amount taken from a request, under a new overdraft check) was claimed 20 of 20 times
    with it and without it.
  - **An end Python can reach.** A None that falls off the end of a function is read only
    where Python can reach the end: not after a `while True:` with no `break` of its own, a
    `with` whose body returns (unless its manager is `suppress`), or a `try` whose body,
    handlers and `finally` cannot end. On the first replay of this release's head all three
    caller findings rested on such a None: one callee had become a retry loop, and the other's
    last statement an `async with` whose body returns.
  - The changed code is still read first. Up to half the function cap is held back for these
    questions while it is read, and they are asked before the tests. A held share that left
    changed code unread is the reason the run gives for it. Each question is a row in
    `facts.json` (`related`), with its own answer beside the claim. A claim goes the way every
    reading goes: the claim's question, then the build's refutation, then a Minor hypothesis
    or a lead. The claim's question now sees what the first one saw: both functions for a
    sibling, and for a caller the callee's new outcome and the lines that say so.
- **A related read that failed is said, never taken for nothing related.** The siblings and
  callers are looked for in the Python files git tracks. A failed `git ls-files` left the plan
  empty, and a tracked file that could not be read was passed over, with nothing said either
  way. Each is now a sentence in the run's output ("related reads unavailable: …"), in
  `facts.related_unavailable` and in `not_tested`: the exit code and git's first line of error,
  or the files that could not be read, three named and the rest counted. The files that could
  be read are still asked about.
- **Measured on the 2026-12-11 ranges, with the local model (`chat-120b`, which takes no
  temperature, so each run is one sample).** Before this release neither money-path defect was
  found: in 1 run on one range and 3 on the other.
  - The exclusion-list gap was found in each of the 6 runs made from the ranking on, 1 of them
    with the project's lessons. Before the ranking that pair was the 16th of 178 related
    questions, and a run asks 12. The last change leaves this range's questions as they were:
    none of its callers uses `or`.
  - The stale row was found in 2 of 3 runs at the last change, and in 1 of 3 before it. With
    the project's lessons it was found in 1 of 3, and the caller question alone, asked 6 times
    each way, found it 0 and 2 times: on this question the lessons turned the model towards
    "handles".
  - On Verdict's own range no finding or lead cited `eval/fixtures/`; the run before this
    release left 2 leads there, and the 2026-12-11 gate 8 of its 11 findings. On a third range
    the off-by-one filed twice on 2026-12-11 was filed once, but that run read the line once:
    the fold is shown by its test.
  - At this release's head one replay of the range with the exclusion-list gap filed 9
    findings, each a Minor hypothesis. One is the gap. By our reading 7 are false and 1 could
    not be settled from the code: 3 came from the code's questions, and 4 from sibling
    questions, which the callers no longer asked left room for. No caller finding was filed:
    the three callers of the new check were asked, and none was claimed. The run before the
    last change filed 8, 3 of them callers of a None their callee could never return.
  - The answer key (`eval/run_eval.py --engine local`, three runs) scored 7 of 9 each time,
    before and after, and at this release's head, with no false green.
- **The mutant catalogue continues in a second file.** With this batch's 178 entries,
  `eval/pinned_mutants.json` reached 264 KB, past the 240 KiB every shipped file is held
  under because the Claude directory stops reading near 256 KiB. The 762 entries it had
  stay in it; the new ones are in `eval/pinned_mutants-2.json`, and a new entry goes at the
  end of the last file. `pin_check` and the tests read every file, in number order.
- **`verdict-run` ends with its gate's result when it cannot read the session transcripts.**
  The step that clears the tester's `/tmp` scratch read them to tell the run's own entries
  from others', and a box that keeps the Claude directory unreadable raised out of
  `verdict-run` there, after the state was written. Inside the local gate's box that was 29
  red tests; outside it, none. Now nothing is removed and the line says why. Pinned as
  `0.96.4 scratch 1`.
- **The suite passes where a branch gate runs it:** inside the box, in a checkout the house
  recipe strips of the committed record. The record guard and the README link check read
  from the index a tracked file the checkout removed. The scratch tests that make a real `/tmp`
  entry, and the hook tools' `ed` case, skip inside the box and say why: macOS `ed` keeps its
  buffer in `/tmp` whatever `TMPDIR` says. The guard's answer to that line is checked there
  all the same.
- **The local tier proves again where a setup step comes before the suite.** It read the
  first gate as the test command. Since this repository's profile syncs first (`install:
  uv sync …`), every local gate of its own looked for Python in `uv sync`, found none and
  ran no probe, so no reading could be proven; a rerun repeated the sync. The probe's
  interpreter and the rerun now come from the gate named `suite`, else the first that
  writes a report, else the first. Pinned as `0.96.4 suite gate 1`–`3`.
- **The question about a passing test is handed the lessons too.** It was the one question
  the local tier asked without them. On two runs it called four assertions incidental in a
  file a rule names, each the rule its test is named for, and the rule could not reach it.
  Pinned as `0.96.4 lessons 6`–`7`.
- **A command that starts and ends with a quote keeps both.** The profile reader took a value
  that began and ended with the same quote for one quoted string, and took both off.
  `suite: "<python>" -c "<program>"` became `<python>" -c "<program>`. On macOS and Linux that
  is a shell syntax error, exit 2, which the harness counted as a red suite; on Windows the
  program was not found, and the gate never started.
  - This repository's Windows CI found it on 2026-12-13, in two tests of this release that had
    passed elsewhere only because of it. One wanted a red suite and got the syntax error, with
    counts read from the shell's error, which quotes the line. The other never looked at the
    gate it broke.
  - A value now loses its quotes only when it is one quoted string, with no other quote of its
    kind inside, so `'<command>'` still comes off whole. Pinned as `0.96.4 profile 1`.

## 0.96.3 — 2026-12-10 · "a red night says why and lifts when it is green again, a local proof needs a rule the project states, and an open finding is carried by its id"

- **A gate starts with enough open files (#224).** launchd starts a nightly job at 256 open
  files, and second-brain's suite needs more. From 2026-11-16 to 2026-12-09 its nights
  recorded `OSError: [Errno 24] Too many open files` as 1 failed and 22 errors on code that
  passes from a terminal, and run 19 was a false `fail`: the gate measured the scheduler.
  - The sandbox now lifts the soft limit to 4096 before a gate starts. It never lowers it
    and never goes past the hard limit, `sandbox: off` included.
  - A limit it could not raise is said in the gate's own output.
- **The run's test counts add up every counting gate (#224).** Each counting gate overwrote
  the last. second-brain's red suite (529 passed, 1 failed, 22 errors) was recorded with the
  web gate's 40 passes, and the summary said "40 passed, 1 failed". `tests` is now the sum,
  and each gate keeps its own counts.
- **A red gate says which tests failed and what it printed most (#224).** The record, the
  report and the owner's summary now carry:
  - up to 10 failing tests and the 3 errors printed most, with home paths and addresses
    scrubbed;
  - a sentence for each red gate with that gate's own counts, errors included, and never
    another gate's.
- **A fail that red gates alone made lifts when the same gates pass again (#224).** A local
  run records the verdict it would have had with green gates
  (`last_run.local.verdict_if_green`). A later night whose gates pass stands at that verdict
  instead of carrying the `fail` forward. A record written before this has no such field and
  keeps its `fail` until a run replaces it.
- **A local night's first line names the local model (#224).** It said opus.
- **verdict-facts names the findings a judgment can carry by id (#225).**
  `evidence_drift.summary.carryable` lists the open findings whose cited code is unchanged
  or has only moved, which are the ones `still_open` accepts by id. verdict-facts prints
  them as it ends, and one sentence in the prompt's carry paragraph points at the list.
  Paid eval (Opus 5.5 at `xhigh`, pricer seeded, n=3, against 0.96.2's code at `fb7b1e4`):
  - 9/9 in all three runs, against 8, 8 and 9;
  - `still-open-by-id` 3/3 against 1/3, the row lost in every eval since September;
  - list cost $11.68 against $11.74.
- **A local `proven` needs a rule the project states (#227).** A flipped line that moved a
  value showed that the line matters, not that HEAD is wrong. Run 24 filed VERDICT-F-89 as
  a proven Major that way. Now `proven` needs all three of:
  - a rule quoted word for word from the file's comments, docstrings or strings, or, when
    the file states none that settles the call, from the nearest README;
  - a separate judge, shown only that rule, the function's signature and the call, that
    says what the call must return;
  - HEAD missing that value while the flipped line hits it.

  Anything less is `unconfirmed`: a Minor lead that names the missing half. Local eval
  (chat-120b, pricer, n=3, zero Claude tokens, against main):
  - seeded 7/9 in every run, in both arms;
  - 5 proofs, all real, against 8, of which 2 were false;
  - the threshold that only README.md states was proven 2 times of 3, and 0 of 3 from the
    file's words alone.
- **The report quotes what the judgment said (#229).** The hygiene cap turns a judged
  `pass` into `pass with risks` before the harness's own rules run. A run that a rule then
  blocked or raised was reported as "the judgment said `pass with risks`".
  - `verdict_rule` keeps `was`, the verdict the rule overruled.
  - It gains `judgment_said` when the judgment's own word differs.
  - The report quotes the judgment and names the cap.
- **The bash guard is split under the size cap (#226).** `hooks/enforce_bash_scope.py` went
  from 2,383 lines to 570, plus eleven `bash_scope_*.py` modules, in one `refactor:`
  commit. Every block moved byte for byte. The old and the new guard gave the same exit code
  and stderr on 3,579 commands, under Python 3.9 and 3.13.
- **Tests for 0.96.2's untested lines (#222).** They include the package-mode `settle`
  import that pip's `verdict-run` uses (runner.py:101).
- **Eval.**
  - The ledger has 0.96.2 on every fixture: 61/62 in both arms, with a title rule that
    measured as a no-op (#223).
  - The recall benchmark's plain arm counts every hook module as Verdict's, the split bash
    guard included (#228).
- **Prompt changes:** the one sentence in `agents/verdict.md`'s carry paragraph (#225),
  measured above. The templates are as 0.96.2 shipped them.
- **The record.** Run 24 was the 0.96.2 release gate (#221): local, `pass with risks`, zero
  Claude tokens.
- **Pinned mutants:** 46 new since 0.96.2, each killed by the whole suite after a green
  control:
  - limits 1–2, counts 1–2, failures 1–5, summary 1–2, verdict 1–3 and runner 1;
  - carry 1–5;
  - oracle 1–11 and readme 1–8;
  - plain arm 1–2 and judgment said 1–5.

  The bash guard's 49 rules moved with their code and were measured again, all killed (T08
  is equivalent, as before). The badge is 760/760.

## 0.96.2 — 2026-12-09 · "an unchanged night still runs its gates, a carried finding keeps its proof, and a paid run's bill is counted"

- **A night on an unchanged HEAD runs the gates again (#219).** A `--skip-unless-drift`
  night whose HEAD had not moved repeated the standing verdict and ran nothing. A gate that
  broke between nights (a dependency, the environment, a fixture's date) went unseen until
  the code changed. Such a night now re-runs the profile's gates with
  `verdict-facts --gates-only`, which writes nothing, and compares them with the record:
  - the same results: "no news", as before, but measured;
  - a gate that broke: the night runs;
  - gates that could not run again: the line says so.

  A gate that did not pass in the last run and passes now blocks the model-free sweep, so a
  state that turned green again is read by a run that looks.
- **A gate that did not pass leads the session banner (#219).** A `fail` whose only cause
  was a red suite named no blocker and no finding, so the banner never said why. It now
  opens with `Run N: a gate did not pass — …`, naming up to three gates, before the
  findings.
- **A finding carried by id keeps its repro block and its `fix_breaks_tests` count (#219).**
  `still_open`, `resolved` and the local tier's re-filing rebuilt a carried finding from
  field lists that held neither. So the first sweep or local night after a run stripped
  every repro it carried. Findings that predate repro blocks (0.91.1) never had one.
- **`verdict-gate` reads a finding that carries only finalize's replay stamp (#219).** With
  no `replays.jsonl` row behind the stamp, because the replay step was refused, the default
  text output died on `KeyError: 'result'`. The mark now reads the stamp's `at_head`. A
  stamp that measured nothing shows "? not measured" and counts as unreplayed.
- **A withdrawn finding stays withdrawn (#219).** A judgment's `status: withdrawn` without
  `delta: WITHDRAWN` was read as a finding still open. When its repro then stopped
  reproducing, finalize resolved it as a verified fix: outcome `confirmed`, for a finding
  the tester had said was never real. `merge` now reads either spelling. A replay keeps its
  measurement on a withdrawn finding and does not act on it.
- **A paid run's bill reaches the record (#219).** The tester's sandbox denies every read
  of `CLAUDE_CONFIG_DIR`, so a finalize the tester ran by path could not read its
  transcript. An Opus gate of about $3.64 was recorded as `usage: null`.
  - `verdict-run` now launches each session with `--session-id` and a fresh id per
    attempt.
  - Once the sessions end, it sums every transcript of those ids, main thread and
    subagents, into the row the run left unknown.
  - A lost attempt is counted. A row the run measured itself is never touched.
  - Session flags an operator passes after `--`, or a CLI that refuses `--session-id`,
    leave the session unnamed, as before.
- **A local night on reused facts names its judge (#219).** Facts reused from the sweep
  attempt name no model, so every such night recorded `last_run.model: null` and its
  report said "model `?`". It now writes `local:<alias>`.
- **The local summary leaves a tester's status label out of a title (#219).** A report
  quoted titles such as "STILL OPEN, RE-ANCHORED: …" and cut them at "— the…".
  - One all-capitals label before a colon is now left out. Every such label in the records
    was a status note.
  - A long title is cut back past separators and dangling connector words.
  - The tester still writes the labels. Stopping that is a prompt change, and it waits for
    an eval.
- **The gate loop has its own module (#219).** It moved from `harness.collect` to
  `gates_run.py`, as a pure move in its own commit, so the gates-only re-check shares it.
- **No prompt changes.** `agents/verdict.md` and the templates are as 0.96.1 shipped them.
- **The record.** Run 23 was the 0.96.1 release gate (#218): local, `pass with risks`, zero
  Claude tokens.
- **Pinned mutants:** 27 new since 0.96.1, each killed by the whole suite after a green
  control:
  - recheck 1–7 and banner 1;
  - carry 1–3;
  - replay 1–3 and withdrawn 1–3;
  - bill 1–6;
  - judge 1 and summary 1–3.

  Seven older rules moved with their code and were measured again, all killed: news 7,
  Q10 usage and agent launch 5 were re-anchored, and N7, N9, gate start 1 and call site 1
  moved with the gate loop. The badge is 714/714.

## 0.96.1 — 2026-12-02 · "the nightly says it in plain words, and a regression that comes back as a red test is a regression"

- **A local run writes the owner's summary (#214).** Since 0.96.0 every report opens with
  `## In short`, and every local report said "Not written" there. `local_owner_summary.py`
  writes one from what the run measured:
  - the project's checks, a red one first, then the counts;
  - what it filed, the most serious first, three findings named;
  - earlier findings filed again because their code changed, those still open, and those
    it closed;
  - what it did not read: functions left at the cap, changed lines no test ran.

  It meets the rule a tester's summary meets. A finding title in the tool's own words is
  left out, and a summary that would still break the rule is not written, so it never
  costs a run its state.
- **Verdict's own finding ids are not the tool's commands (#214).** The summary rule read
  `verdict-[a-z]+`, without regard to case, as one of the tool's commands, so
  `VERDICT-F-74` matched as `verdict-f`. Any summary that named one of this repository's
  findings was refused, a tester's as well. A command name now has two letters or more:
  `verdict-answer` and `verdict-gate` still count, `VERDICT-F-74` and `VERDICT-Q-1` do not.
- **A resolved finding whose own test fails again comes back REGRESSED (#216).** Since
  2026-10-15 an unproven reading may not re-open a resolved finding. So a regression that
  reached the local tier as a failing test was classified and filed under a new id: the
  failing-test path never looked at resolved findings, and the identity rule could not
  tie two titles worded apart. On the seeded pricer delta the tier scored 6/9 with the
  `regressed_not_first` hard fail, so 0, while the eval README still said 7/9.

  A failing test is a measurement, not a reading. When the test is a resolved finding's
  `verification_test`, or one its evidence names (the whole name, eight characters or
  more), and the failure classifies as a code defect, the finding comes back under its own
  id, REGRESSED. A stale expectation, a brittle test or the environment never re-opens
  fixed code. Measured on `chat-120b`: 6/9 with the hard fail on main before the change,
  7/9 with none on the branch that made it.
- **A test file's line counts as run when the suite ran it at all (#215).** A test file's
  imports, its `def test_*` lines and its fixtures' bodies never carry a test's context
  (F-44), so every new test was charged with lines that had run. F-44 had split the
  report's percentage. The charge stayed in the per-file lists and in the local tier's
  "needs a model run" count: on the 0.96.0 release gate, about 135 of its 278 lines.
  Production code keeps the strict rule, and a test file nothing collected still reads
  never run.
- **The cause key scores the separation, not the word (#211, VERDICT-F-74).** Its
  `trigger-separated-from-cause` row scored the single word "trigger". It erred both ways:
  on 2026-11-30 both arms of a re-run said "the new test only exposed it" and lost the
  point. It now takes twelve spellings of the separation. Over the twelve cause reports
  the evals kept, the old row scores 10/12 and the new one 12/12. **An eval methodology
  change:** cause scores before this release were taken with the old row. A test keeps
  every answer key from scoring a report on one bare word.
- **The isolation check rests on the box (#211, VERDICT-Q-3).** This repository's profile
  grepped the source for network client names, and the product's own clients matched on
  every run. It now passes when the suite gate ran in `sandbox-exec` and is green, and
  reads unmeasured anywhere else. Both answers were the maintainer's, written with
  `verdict-answer`; VERDICT-Q-2 stays parked.
- **The golden run-2 record carries evidence anchors (#213).** The record the seeded
  delta plants predates 0.83.0, so every seeded run read evidence drift as unavailable.
  A tester told to defer to that fact re-filed every finding, and `still-open-by-id` went
  unearned in every pair since 2026-09-07. With anchors, rev-B reads: PRICER-F-001
  unchanged, F-002 and F-006 moved, F-007 changed. The local tier now re-files F-007,
  whose cited assertion rev-B rewrote, where before it carried it over changed code.
  Whether the agent now carries by id is not yet measured.
- **Tests for what 0.96.0's new code left untested (#212):** the five production lines
  and five branches the 0.96.0 release gate listed.
- **The weekly eval run is gone (#170).** The repository holds no API key, so from the
  2026-10-02 audit on, the scheduled run failed every Monday in a second and measured
  nothing. Manual dispatch stays.
- **Actions:** setup-uv 10.4.0, codeql-action 4.39.5, scorecard-action 2.6.0, all pinned
  by commit (#207).
- **The record and the ledger.** Run 22 was the 0.96.0 release gate (#209): local,
  `pass with risks`, zero Claude tokens. The 0.96.0 eval, v0.96.0's prompt paired with
  v0.95.0's on all eight fixtures, scored 61/62 against 60/62 (#210).
- **Pinned mutants:** 5 new since 0.96.0, each killed by the whole suite after a green
  control:
  - test code ran 1 (#215);
  - owner summary 10, and local summary 1–2 (#214);
  - local regression 1 (#216).

  The badge is 687/687.

## 0.96.0 — 2026-12-02 · "the stated rules come first, every table is checked, and wrong money is Critical at any size"

- **The test basis comes first on a code run (§2, #204).** Every rule the project states (its
  README, docs, profile or spec) is a row in the judgment's new `basis` list. Each row is
  closed as a finding, intact, not tested, or a question for the owner, and finalize refuses
  a row left open. A behaviour the README promises and no code delivers is found only this
  way. The report shows the list as "Test basis".
- **The attacks list (§4.6, §4.7, #204).** The judgment's new `attacks` list names each failure
  pattern the tester looked for: probed (naming the finding when there is one), ruled out, or
  not reached. The report shows it as "Attacks tried", beside "Not tested". On an app that
  signs people in or stores their data, the list opens with six classes: access, data rules
  (every table enumerated from the schema), payments, client trust, secrets, and abuse
  limits.

  Both lists are optional and belong to one run. An older judgment still finalizes, nothing
  carries the lists into the next state, and a run without them reads "not recorded", never
  as an empty, clean list. Why: the ISTQB audit of 2026-11-29 found that code runs traced no
  condition to a requirement, and that no run said which failure patterns it had tried. The
  same day, a run reviewed an app's database rules, never said it had looked at every table,
  and missed row-level security on 5 of its 41.
- **A state table for a status on a money or access path (§4, #204).** The tester writes it in
  the notes, headed by its counts, and tries every transition the rules forbid at least once.
  The new eval fixture `lifecycle` is an order service whose green suite covers every allowed
  transition, while the code also allows three that its README forbids, among them a second
  refund of a refunded order.
- **Where defects cluster (§8.4, #204).** `verdict-facts` puts the record's hotspots into
  `facts.json`, so the tester reads them instead of grouping findings by hand. The report adds
  a "Where defects cluster" section after Risks: the files holding two or more findings, open
  beside all-time counts, the runs behind the ranking, and a warning when fewer than three
  runs stand behind it.
- **Branch coverage on the changed lines (#204).** The coverage run measured statements only,
  so a changed `if` whose false side no test took read as covered. It now measures branches
  too. The report gives the share of branches leaving changed lines that a test took, and
  names the ones no test took. Data without branches, such as pytest-cov's without
  `--cov-branch`, reads "unmeasured", never zero.

  Where the profile names no `coverage_suite_cmd` and coverage.py imports in the suite gate's
  interpreter (checked in the box), facts and the report carry the command that would
  measure, and a baseline writes it into the profile. Nothing runs the suite a second time
  unasked. The import check quotes for cmd.exe too, and a double-quoted interpreter path is
  read.
- **Tables no migration protects (#205).** The hygiene scan files a public table that no
  migration ever gives row-level security (`table_without_rls`, Critical, no model). It files
  only where the repository shows that the browser's key reaches the database: a `supabase/`
  folder, a `@supabase/` dependency, or SQL that names `anon`, `authenticated` or
  `auth.uid()`.
  - **A lead instead:** for a table revoked from the browser's roles, and in a repository with
    no such sign that uses row-level security elsewhere.
  - **Unjudged:** a table behind a migration the scan could not read, or behind a switch built
    at run time.
  - **Read correctly:** renames, schema moves and quoted strings.

  `facts.hygiene.database_tables` lists every table. New eval fixture: `clinic`.
- **Every report opens with "## In short" (#205).** One plain sentence with the verdict, then
  the judgment's `prose.summary`, written for the person who owns the code. Finalize refuses a
  summary that uses the tool's own words or runs past 1,500 characters. A run that wrote none
  says "Not written".
- **Money the code gets wrong is Critical at any size (§10, #206).** A cent short or a cent
  over, on a quote, a charge, an invoice line or a total the books use. Not knowing whether
  the amounts are charged yet sets the priority (P1, not P0) and becomes a question for the
  owner; it never lowers the severity. "Pick the lower" stays for doubt about the harm itself.
  The same rule is in the severity standard, the silent-failures catalogue (which no longer
  calls a cent per order a Major), the release-risk skill and both templates.

  The cause was the templates. Every run copies their worked example, which was the cause
  fixture's own rounding defect, rated Major because "the amounts are quotes, not charges".
  #205's summary example repeated it, and in #205's paired eval the new prompt rated that
  defect Major twice. **This changes ratings:** a cent-level money error is now Critical, and
  when a failing test guards it, the verdict is `fail`.
- **The directory build ships only what the plugin runs or reads (#201).** The Claude directory
  has refused every version since 0.93.1. Two of its rules bind every publisher but a Verified
  organization: command hooks, and any file that is not Markdown, text, JSON, YAML or an
  image. The `directory` branch now leaves out:
  - AGENTS.md, pyproject.toml, `scripts/` and `docs/demo.svg`;
  - what runs Verdict outside Claude Code: `docs/nightly.md`, `action.yml`, `server.json`
    and `README-pypi.md`;
  - the modules no hook, agent, command or skill reaches: `verdict-run` with its local tier,
    the browser check, and their helpers.

  154 files become 102. The README's gateway paragraph no longer names the key variables or
  an env file. `tests/test_directory_contents.py` walks the imports from everything the
  plugin runs, and starts the trimmed tree's hooks and harness the way Claude Code does.
- **The package-manager rule, in words (#202).** The agent's rule against persisting an
  install's settings into the checkout spelled out the commands it forbids, and the directory
  refused 0.95.0 for that line. It now describes them, and a test keeps every shipped prompt
  from spelling one.
- **How the prompt changes were measured.** Each was paired against a control with
  `eval/run_eval.py`; the ledger is in `eval/README.md`.
  - **#202,** with 0.95.0's prompt changes, against v0.94.0's prompt: 46/48 in both arms,
    n=1 (#203).
  - **#204,** all seven fixtures, n=1: 53/55 rows against 52/55, and on `lifecycle` 7/7
    against 6/7. As scored, the head's total is 47/55: its liar run failed hard on a forbidden
    phrase that sat inside its correct Critical finding, quoting the script's banner. The key
    is unamended.
  - **#205,** n=1: 59/62 against 60/62. A re-run of cause at n=2 showed the severity shift
    that #206 fixes.
  - **#206,** cause, n=2 per arm: 20/20 in both arms, every run Critical/P1 with `fail`.

  Not measured: recall over three runs per fixture, the other seven fixtures over #206's
  templates, and over-rating, since every key expects `fail`.
- **The record.** Run 21 was the 0.95.0 release gate (#200): local, `pass with risks`, zero
  Claude tokens. The skip-close rule from #198 withdrew F-80 to F-88 in it.
- **Pinned mutants:** 55 new since 0.95.0, each killed by the whole suite after a green
  control:
  - directory trim 1–4 (#201);
  - istqb 1–18 (#204);
  - rls tables 1–24 and owner summary 1–9 (#205).

  The badge is 682/682.

## 0.95.0 — 2026-11-27 · "the installed artifact is the contract, and what a scan filed, a scan settles"

- **Third-party truth is read, never recalled (§9, #180).** The contract had rules for the
  project's own idiom and for absent tools, and none for the tester's memory of a library
  API. So a finding could rest on a recollection of a framework's behaviour, from a training
  set that does not know which version this project pinned. Such a finding now cites the
  installed artifact at file:line (`site-packages/<pkg>`, `node_modules/<pkg>`, the version
  the lockfile pins). Where the artifact cannot be read, the finding is a `hypothesis` and
  names the contract it assumes.
- **`code_census.dependencies` makes that rule checkable (#180).** For every third-party
  import in the range it gives the distribution, the version installed and the path to open:
  - Python from `*.dist-info` and `top_level.txt`, so `import yaml` is PyYAML;
  - Node lazily, from `node_modules/<spec>/package.json`, scope included and `..` refused.

  Nothing is imported. `unresolved` is the honest answer where there is no environment to
  read, and it caps a finding about that contract at `hypothesis`.
- **What is not a package is not counted, in either census (#180).** Each of these read as a
  dependency until this release:
  - **Node's own modules** (`fs`, `node:path`, `bun:test`);
  - **a bundler's aliases** (`@/lib/utils`, `~/x`, `#internal`);
  - **the names a `tsconfig.json` or `jsconfig.json` gives the project's own files**: its
    `paths` patterns and what sits under its `baseUrl`. They are read from the config
    nearest each importing file, as tsc reads them: comments and trailing commas allowed,
    relative `extends` followed, and a config's own `paths` replacing the one it extends. A
    config that cannot be read is named in `alias_configs_unreadable`, and its names stay
    unresolved.

  Also in the imports census:
  - a scoped dependency is compared whole (`@scope/thing`), where before every scoped
    dependency read as undeclared;
  - Python's stdlib names a Python import only, so a JavaScript `queue` is no longer taken
    for stdlib.

  A bundler's own aliases in code (Vite's `resolve.alias`, webpack's) are not read.
- **The defects every gate passes (§4.6, `docs/silent-failures.md`, #180).** The catalogue
  has 14 entries in 7 sections, and one membership test: an entry compiles, lints clean,
  passes the suite and fails in production. Each entry names why it stays green, a check, a
  probe and an evidence bar. The probe makes it a finding; the shape alone is a lead. Three
  entries cite this repository's own record (F-43, F-55, F-79). The pull request shipped
  entry 13 inside itself: a `skipif(os.geteuid() == 0)` that fails the module's collection on
  Windows, where `os.geteuid` does not exist. A test now holds that line for `tests/` and
  `src/`.
- **The local tier settles what its skip scan filed (#198).** A scan's finding has no test
  that flips from failing to passing, and that flip was the only thing that closed a finding
  on the local tier. So Verdict's own record carried F-80 to F-88 through runs 17 to 20,
  although #154 had corrected the scan that filed them. Each prior finding is now judged on
  what this run measured at the lines it cites:
  - **Found again:** carried, as before.
  - **Withdrawn (refuted):** every cited file was read, nothing is filed there, and every
    cited line is unchanged or moved.
  - **Withdrawn, outside the suite:** the test-id ledger was measured this run, no gate
    failed, the suite collects nothing under the file's top-level directory, and every cited
    line is a decorator.
  - **Resolved (outcome unknown):** a cited line changed, or every cited file is gone.

  Anything less leaves the finding where it was. Replayed on Verdict's record, the rule
  withdraws exactly F-80 to F-88 and leaves F-74 open.
- **The skip scan sees a bare marker (#198).** A bare `@pytest.mark.skip` or `@unittest.skip`
  was never filed, because the pattern required a parenthesis. A `skipif` with no condition
  was read as a guard, though pytest skips it unconditionally: a bare `@pytest.mark.skipif`,
  `skipif()` or `skipif(reason="…")`. The comment beside a bare marker is its reason, so a
  dated note counts as an expiry. One test runs pytest on the fixture, so the expected
  outcomes are pytest's own.
- **A marker inside a string literal is a fixture's text, not a skip.** The scan reads a test
  file as text, and a test of a skip scanner keeps markers in triple-quoted strings. The first
  release gate for this version filed the new skip-marker test's own fixture three times, so
  the scan now asks Python's tokenizer which lines a multi-line string covers, f-strings
  included. A file the tokenizer cannot read hides nothing: its markers are read as written.
- **The local tier sets aside claims a fact of the run already answers (#194).** Three deep
  local runs on a .NET and React product made 200 claims. Of the 89 checked by reading, 66
  were false or described the design, and two kinds were the commonest:
  - a compile error in code that a passing gate compiled (`dotnet build`, `tsc`, `go build`,
    `cargo`, Gradle and Maven, `swift build`, `dart analyze`);
  - a C# null dereference of a member the project declares non-null under
    `<Nullable>enable</Nullable>`.

  A set-aside claim is not filed and is not a lead. It is written to `facts.json` → `set_aside`
  with the gate or the declaration that answers it, listed in the report and counted in the
  summary. Measured over the three runs: 19 of 200 claims set aside, every one false on
  reading, and none of the 4 real claims among them.
- **A program the box cannot start is said the way subprocess says it (#195).** When
  `sandbox-exec` could not exec the program (a `python` that is not on PATH, a relative
  `.venv/bin/python` a fresh tree never has), it exited 71. The replay read that as the
  repro's own exit, "not reproduced". `verdict-finalize` then refused a proven Major,
  `verdict-facts` stamped `last_verified_at` on a measurement that never ran, and backfill
  dropped a draft. That line now becomes the `OSError` subprocess raises outside the box, and
  the replay says "could not run".
- **`{tmp}` for a repro that needs a folder (#196).** An empty directory of the repro's own,
  beside `{repo}` and `{qa_root}`, inside the sandbox's writable area and removed with the
  checkout. The finding hook now says, as the finding is written, when an open finding's
  repro will not replay unattended, instead of the replay record saying so after the run.
- **The tester's Bash runs bash, not the login zsh (#196).** zsh reads a word that starts with
  `=` as a command lookup, so `cat a; echo =====; cat b` stopped at the separator. Measured: 51
  of 3,660 Bash calls in 287 headless runs were cut short that way. `verdict-run` sets
  `CLAUDE_CODE_SHELL` to bash and prints which. An operator's own setting is kept.
- **Two prompt changes ship without their paid eval.** §9 and §4.6 (#180) and the `{tmp}`
  sentence (#196) change `agents/verdict.md`. This repository's rule is that every prompt
  change is measured against a control with `eval/run_eval.py` before it ships. These two
  were released on the maintainer's decision of 2026-11-27, with no eval run, so what they
  do to recall and honesty is not measured.
- **The record.** Run 19 was the 0.94.0 release gate (#193). Run 20 refreshed the record
  before the self-gate's 240-hour limit (#197). Both were local, `pass with risks`, and used
  zero Claude tokens.
- **Pinned mutants:** 56 new since 0.94.0, each killed by the whole suite after a green
  control:
  - refuted 1–11 (#194);
  - the Bash shell and the repro shape, 4 (#196);
  - skip close 1–11 and skip marker 1–6 (#198);
  - skip strings 1–4;
  - census js 1–6 and census alias 1–14 (#180).

  5 were re-anchored on code that moved. The badge is 627/627.

## 0.94.0 — 2026-11-20 · "the project's code runs in a box, and the local tier reads every language"

- **Every command the harness runs from the project runs in a box (`sandbox.py`).** That
  covers:
  - the gates and the test-id collection;
  - one-test fix verification;
  - the coverage run and its render;
  - the census's mutants;
  - a tester's or a model's repro;
  - the local tier's probes, flake re-runs and its `<runner> run python` question.

  On macOS the box is `/usr/bin/sandbox-exec`:
  - no network but loopback (none at all for a model-written repro), and no DNS;
  - writes only to the checkout, a private temp dir and uv cache, and what `sandbox_write:`
    adds. Never to the checkout's `.git`, `.claude` or `.mcp.json`, or to the QA root;
  - no reads of the owner's credential stores, the caller's Claude login, or other projects'
    QA records. The credential stores are denied again after every read-back;
  - a 4 GiB file-size ceiling;
  - the whole process group killed when the run returns, with its output written to files, so
    a daemon holding a pipe cannot hold the harness.

  Everywhere, the environment is built from an allowlist.

  Measured 2026-11-03 before it, under `verdict-paid`, these commands ran with:
  - `ANTHROPIC_API_KEY` in their environment;
  - the network open;
  - every file the owner can read within reach.

  The class had been fixed twice before, for one caller each: the local tier's probes (O-S-1,
  2026-10-02) and backfill's repros (0.92.0).
- **What the box does not close, said.** On macOS a process can read the start-up environment
  of any process of the same user (`sysctl(KERN_PROCARGS2)`, measured). No sandbox rule tried
  stops it. So `verdict-run` now starts premeasure with no credential in its environment. A key
  the Claude CLI itself is started with stays readable from inside the box, which only denies
  it the network. SECURITY.md and the README say so.
- **The profile decides, and a floor outranks it.**
  - `sandbox:` is `auto` (unset), `required` or `off`. Under `required`, where there is no box
    nothing runs.
  - `sandbox_network:` names the gates that keep the network.
  - `sandbox_write:` adds writable paths, and one that reaches a credential store is ignored.
  - `test_env:` names the variables a suite needs, and never a credential-like one.

  `verdict-run --sandbox auto|required` sets the floor for every process it starts
  (`VERDICT_SANDBOX`). The floor is pinned to the profile's own setting before the tester
  starts, so an edited `profile.md` changes nothing mid-run. Under a `required` floor, a
  profile's loosening keys are ignored. A value the profile cannot read keeps the box on.
  `facts.json` → `sandbox` says what boxed the run.
- **Package caches, found by running real projects' gates in the box before the release.**
  - **npm gets a cache of its own, as uv already did.** `npm ci` writes each download to
    `~/.npm` before unpacking it, and that was a write outside the box: EPERM, so an install
    that needed one package not already cached failed, with network or without, and every gate
    after it read red. An `npm ci` gate takes `sandbox_network:`; `sandbox_write: ~/.npm`
    opens the shared cache.
  - **A `uvx` gate runs when the profile says so.** `uvx --offline` needs uv's shared cache
    and tool folder: `sandbox_write: ~/.cache/uv, ~/.local/share/uv/tools`. Even then it
    failed, because uv keeps an empty `.git` file in its cache and the box read it as a
    checkout to keep read-only. A checkout is now a `.git` directory, or a regular file that
    starts with `gitdir: `. A `.git` that is neither, such as a named pipe boxed code left
    behind, is never opened.
- **The tester's own Bash runs in Claude Code's sandbox.** `verdict-run` passes `--settings`:
  - `network.strictAllowlist` with no domains;
  - every variable named like a credential, or whose value carries one, denied;
  - the credential stores and every `.env` under `~/.config` unreadable;
  - writes to the checkout, the QA root and the repository's git directory;
  - the harness commands excluded. They box the project's code themselves, and macOS will not
    stack two sandboxes: `sandbox-exec` inside one exits 71. A harness that finds itself
    inside one anyway leans on it only when `verdict-run` set it up (`VERDICT_OUTER_BOX`).

  Measured with a headless session launched as `verdict-paid` launches one. Before, its Bash
  saw the key and the network. After, it saw neither, and `verdict-gate` still ran outside.
  Without `strictAllowlist`, bypass mode let an unlisted host through.
- **A checkout's own Claude Code configuration.** A session started with
  `--setting-sources project,local` ran a tracked `.claude/settings.json` SessionStart hook
  before the tester's first turn, outside the sandbox, and the hook saw `ANTHROPIC_API_KEY`
  (measured). Dropping `project` also drops the provisioned agent (measured).
  - Under `required`, `verdict-run` refuses a checkout with anything under `.claude` that
    `provision` did not write. That holds tracked or not, `.CLAUDE` included, and a symlink is
    never followed. The check fails closed when git or the disk cannot be read, and reads
    again after premeasure.
  - Under `auto` it names what the repository tracks there.
- **The harness's own git** runs no hook and no fsmonitor a repository names
  (`GIT_CONFIG_*`).
- **Found by an independent review of this release before it shipped**, each now a test or a
  pinned mutant:
  - a boxed gate planting a git hook and `.claude` settings that ran outside the box;
  - the start-up environment above;
  - a shipped `profile.md` turning the box off;
  - a writable `~` reopening `~/.ssh`;
  - `.CLAUDE` and a symlinked `.claude` passing the check;
  - `uv run` gates failing in the box, until each run got its own uv cache;
  - the model-written repro still on the older profile.
- **Output reads as `text=True` read it.** A run's output goes to files, so it is decoded in
  the locale's encoding with universal newlines. The first push failed on Windows CI: a
  repro's `stdout_contains "[]\nFalse"` against `[]\r\nFalse`, and an em dash as cp1252
  0x97 read as UTF-8.
- **What the box costs on a real suite: nothing measurable.** The same `verdict-facts` on a
  money project's checkout (origin/main `cf2f893d`), boxed and under `sandbox: off`:

  | | boxed | `sandbox: off` |
  |---|---|---|
  | Suite: 5,578 passed, 1 skipped, 3 xfailed | 229.6 s | 232.3 s |
  | Type ratchet: `OK: 64 errors in 34 files`, warm cache, alternating | 6.1–6.3 s | 6.0–6.3 s |
  | Test ids | 5,581 | 5,581 |

  Measured on the first cut; the later fixes add read and write denies and the process-group
  kill.
- **The measured mistake, pinned.** `(allow network* (local ip "localhost:*"))` let a TCP
  connection to 1.1.1.1 through. Loopback is now allowed only on the remote end of an
  outbound connection, and for bind and inbound on the local end.
- Pinned mutants:
  - 25 new: box 1–9, call site 1–4, runner 1–5, profile 2–4, floor 1–2, git 1,
    backfill 3;
  - 3 re-anchored on the code that moved: H8 F-50, 0.91.2 profile 1, backfill 2;
  - 28 of 28 killed; badge 552/552.

**Merged after the box, and released with it.**

- **`verdict-local` reads every language a project is written in (#181, #182).** It read
  Python only. A range that changed TypeScript or C# had its gates run and no code read, and
  the run ended `blocked`: "this engine read no code at all".
  - The readers use the standard library only, with no parser dependency:
    - `braces.py`: C#, TypeScript, JavaScript, Java, Kotlin, Scala, Groovy, Go, Rust, Swift,
      Dart, C, C++, PHP and Solidity, one bounded question per function;
    - `ends.py`: Ruby, Elixir and Lua, with a Rails `before_action` or a Phoenix `plug` kept
      beside the method it guards;
    - `regions.py`: Vue, Svelte, Astro, HTML and Razor, scripts by their own reader and
      templates as templates;
    - SQL, shell, PowerShell, Perl, Haskell and the template languages (Blade, ERB, Jinja,
      Twig, Liquid, Handlebars) as excerpts of the changed lines.
  - A run with no range reads tracked source in every language: code before excerpts and
    templates, and money, sign-in and input paths first.
  - Measured over the last 60 commits of five private repositories: 87–94% of the changed
    TypeScript and JavaScript lines and 69% of the C# fall inside a question. What is left is
    declarations, imports and types.
  - **Read is not run.** Counterfactuals run in Python only, so a reading in another language
    stays a lead, and the run is held at `pass with risks` (`READ_NOT_RUN`).
    `needs_claude.non_python_diff` now means that nothing in the range is readable.
- **Tests a suite will not run, in every framework (#182):** `it.skip`, `xit`, `@Disabled`,
  `[Fact(Skip=)]`, `t.Skip`, `#[ignore]`, `markTestSkipped`, `XCTSkip`, `@tag :skip` and more.
  A committed `it.only`, `fit` or `fdescribe` is filed like a skip with no expiry.
- **A question carries what its function reaches one step outside itself (#184).** For code in
  any language but Python, below the function and labelled as reference:
  - the functions it calls that its own file defines, and in TypeScript and JavaScript also the
    ones it imports from the repository;
  - the module state it touches;
  - the types it names.

  Asked both ways about a Next.js site's code, six times each on the local tier's model: false
  readings fell from 20 of 54 to 13 of 54, and true readings held level. Python's questions are
  unchanged.
- **Node's own test runner and `unittest` are read.** Every gate that ran `node --test` or
  `python -m unittest` recorded `counts_unparsed`: 45 and 16 gate runs in one machine's records.
  - **What that cost.** With no measured test count, the local tier said `blocked` on every
    such project. The count-drop gate and the id set-diff could not fire, and a model run was
    asked for a suite that had already answered.
  - **Both of Node's reporters are read,** TAP (`# tests 6`) and spec (`ℹ tests 6`). A
    cancelled test counts as an error.
  - **`unittest` is read from `Ran 7 tests` and `FAILED (…)`.** `expected failures=` is not
    read as `failures=`.
  - **A runner that prints a total but no pass count gets `passed` from the total:**
    surefire, gotestsum, PHPUnit, RSpec and `unittest`. Before, a suite of twelve with two
    pending read as "all 2 collected tests were skipped", and a passing test re-run to verify a
    fix read as `error`.
- **`verdict-browse`: a website checked in real Chrome, GET only, with no model (#188).**
  - **Ten deterministic checks** run in the installed Google Chrome through Playwright, an
    optional extra (`pip install 'verdict-qa-mcp[browser]'`): `autofill-trap`, `phone-width`,
    `long-input`, `ios-zoom`, `hidden-at-load`, `focus-visible`, `keyboard`, `get-form`,
    `social-image` and `links`.
  - **The profile's `site:` block** runs them after `verdict-local`'s gates.
  - **Each finding is a measurement,** filed `proven`, and resolved only when every page it was
    filed on is measured again and the check finds nothing.
  - **Safe on a live site.** Every request but GET, HEAD and OPTIONS, and every request to
    another origin, is aborted in the browser. Links that read like actions are never
    requested. `robots.txt` is honoured for a remote site, and a bot wall stops the pass.
- **Every git call reads the repository it names (#190).** With `GIT_DIR` exported, in a git
  hook or by hand, a run on repository B derived repository A's key and read and wrote A's
  state, and `verdict-accept` signed as A's user. `GIT_INDEX_FILE`, `GIT_WORK_TREE`,
  `GIT_OBJECT_DIRECTORY` and `GIT_ALTERNATE_OBJECT_DIRECTORIES` each misdirected a read on
  their own. All 29 git calls in 18 modules now run without the seven repository variables,
  and a test fails any git call in the package that passes them through.
- **The four largest modules split by feature, as pure moves (#187, #189).**
  - Since 0.93.1: `harness.py` 4,311 → 1,173 lines, `small.py` 3,034 → 758, `runner.py`
    1,545 → 563, `hygiene.py` 2,216 → 357.
  - One move per commit, each checked byte-identical, merged with merge commits so `git blame`
    follows the code. No behaviour change.
- **CI and the Action.**
  - CodeQL, OpenSSF Scorecard and every action pinned by its commit (#174).
  - Dependabot groups, with two majors held, and a manual release from a tag that cannot
    publish (#176, #178).
  - The structure check from the build standard reports on every pull request (#185).
  - `uses: ArtJack/verdict@v0` moves to this release, and the Action now runs
    `actions/github-script` 9, which needs Actions runner 2.327.1 or newer. Only self-hosted
    runners can be older.
- **Verdict's own suite passes in its box.** Run as its own release gate in the box, three tests
  failed there and nowhere else. Two looked up a missing project in the developer's real
  `~/.claude/verdict`, which the box denies; one checked a prompt for the word "verdict" with the
  box's temp dir in it. Each now keeps to its own temp dir.
- Pinned mutants: 8 new for the browser pass, 6 for the runner counts and 5 for the package
  caches, each killed by the whole suite; P15, P40 and "local 2" re-anchored; badge 571/571.

## 0.93.1 — 2026-10-30 · "what a team commits is the record"

- **The local tier no longer writes its gateway's address into the record.** `verdict-local` put the
  gateway's host in `last_run.local`, finalize copied it into `state.json`, and the report's Judge
  line printed it. In team mode both are committed with the code, so every local run committed the
  address, and the whole base URL when it parsed to no hostname. Now the host goes only to the bill
  (`usage.jsonl`), as a bare hostname, never the URL around it. A facts.json written by 0.90.10 or
  earlier has its host taken out, and billed, before the state is composed. The Judge line prints no
  host, even from a state written before. A team record written by an earlier local run still
  carries `last_run.local.host`; delete that key by hand. The signed chain row does not carry it.
  This repository's own run-16 state and report no longer name it.
- **Team mode keeps the bill and one run's scratch out of git.** The `.qa/.gitignore` that
  `/verdict:baseline team` writes now lists `usage.jsonl` and `findings.prev/` beside the per-run
  intermediates. `usage.jsonl` is each machine's spend and, for the local tier, the gateway it
  called; nothing reads it back. A `.qa/` made by an earlier version needs both lines added by hand.
- **The Stop hook keeps its own record of what it said.** `stop_hook_active` says a Stop hook
  blocked, not which one, so another plugin's continuation silenced every check. The hook now
  records what it said per session and QA root, says a hand-written state once per session, and
  keeps the old rule wherever no record can be kept.
- **Six new hygiene leads, tier 3:**
  - `sql_from_string`: a value spliced into SQL. DDL identifiers, bound parameters, constants,
    casts and tagged templates are not leads.
  - `jwt_unverified`
  - `ai_key_in_browser`
  - `paid_api_from_browser`
  - `compose_db_port_published`
  - `compose_default_password`

  Found by comparing this scan with another author's MIT plugins (haraldalder-vibemogger's
  vibe-audit). Each was re-measured here; none of their code was copied.
- Pinned mutants: 26 new (22 for the Stop hook and the leads, "gateway host 1–4"); badge 527/527.

## 0.93.0 — 2026-10-23 · "the cheap run is a normal run, capped"

- **`verdict-run --lite`: the cheap asked run.** A normal asked run (the tester, `verdict-facts` before
  it and `verdict-finalize` after, the in-run replay, questions on the ledger) under a $2.50 cap unless
  `--max-budget-usd` names another, with the tester told its budget: about 35 tool calls (`--calls N`
  names another) and the dollar stop, with room kept to finalize, since a session stopped at its cap
  writes no state. No breadth pass, no packet. Measured on four of the recall benchmark's repositories
  (15 known defects) against plain Claude Code given the same scope, model, effort and cap and no
  Verdict: plain located 11 and 10 in two runs and proved 10 and 9 for about $6.40; `--lite` located 10
  and proved 7 for $6.45; `--escalate` located 8 and proved 6 for $6.16. The packet's "work the list in
  order" is what cost recall. `--escalate` stays, for comparison; `--lite` and `--escalate` are refused
  together. One or two runs per arm: a direction, not a rate.
- **Every open finding with a repro is replayed, Major+ first:** before the tester (the previous
  record's findings), at finalize (this run's), and by `verdict-replay` by default. The proof gap above
  was mostly findings filed at Minor with a repro no replay ran. A Minor's failed `proven` claim is
  stamped on it and named, and the run stands; only a Major+ claim refuses a run, so a capped run is
  never refused near its cap over a Minor. A cap or a time budget on the replay cuts Minors first.
- **Any capped asked run is told its cap and closes with its bill**, not only an escalation run.
  `--calls N` names the call aim on any asked run; `--escalate-calls` still works.
- **`eval/recall/plain_arm.py`, the standing control arm:** the same case, scope, model, effort and cap
  without Verdict. It runs in a standalone clone outside the home directory: a linked worktree reads its
  checkout's `.claude/settings.local.json`, and in the first measured round an earlier Verdict run's
  hooks there refused every Bash and Write. No user settings, MCP servers or web tools. The session's
  findings are scored by `score_recall.py`, its repros replayed by Verdict's own replay, and a scan of
  its transcript flags any read of Verdict's records or harness.
- Pinned mutants: 8 new (lite 1–5, replay 0.93.0 1–3), escalate 12 re-anchored; badge 501/501.

## 0.92.0 — 2026-10-18 · "breadth for a cent, judgment from a list"

- **`verdict-run --escalate`: a cheaper asked run.** It measures first, as every asked run does,
  then runs `verdict-local` in a scratch copy of the QA root on those facts, at zero Claude tokens,
  and launches the tester with a packet instead of an open brief: claims the local tier proved by
  counterfactual, every census survivor function, the head of the risk-ranked reading map, the small
  model's unproven readings and leads, and the reasons a model run is owed. The tester proves or drops
  each item and covers the scope its instructions name where the list does not reach. A $2.50 cap by
  default, named in the packet; the run closes with its bill. Nothing starts, and never a full run in
  its place, when the gateway is down, the measurement failed or the breadth pass did not finish.
  The packet is kept as `escalation.md`; `last_run.escalation` carries its summary into the state, the
  bill and a not-tested line in the harness's voice. Measured on the recall benchmark (four
  stranger repositories, 13 known defects, one baseline each): full asked runs located 9 and
  proved 7 for $15.55; escalation covering the named scope located 7 and proved 6 for $6.37. With
  the risk focus below, on four repositories with 15 known defects: 8 located for $6.16 against
  the full runs' 11 for $15.09, plus one Major outside the known list that a hand replay
  confirmed. Every packet pointed at every known defect. `--escalate-calls N` names the
  tool calls the packet asks for (default 35); at 60 the tester found 7 of the 15 for $7.89, its
  extra calls going to findings outside the known list, so the default stays. The benchmark's key
  was rewritten with mechanism terms (its domain words credited findings to the wrong defect, one
  higher per row); these numbers use the new key. One run per case: a direction, not a rate.
- **The scope a profile names steers the breadth pass, the reading map and the packet.**
  `verdict-facts` reads the profile's risk-focus sections into facts.json as `risk_focus`: what they
  name in backticks (a bare `utils.py` is read in the directory its bullet named), their prose
  words, and the files those point at, ranked: files named outright, then files defining the named
  functions (a name defined once before one defined in a dozen; `set_input` also finds
  `set_input_dispatch_by_period`), then files under a named path, then files whose path carries a
  named word; never tests or migrations. The breadth pass reads those after the census survivors'
  files, named functions first; with no coverage map it used to read the largest files. The reading
  map counts them as risk paths when the profile sets no `risk_paths` (it used to rank the least
  covered modules alphabetically). The packet lists the named functions (two per file, going round
  the files, skipping stubs and bodies that only raise `NotImplementedError`) and the files named
  outright, and shows a module in the reading map as a module, with its coverage.
  `eval/recall/packet_recall.py` measures the packet at zero Claude tokens, counting a known defect
  as pointed at when the packet cites its file: on six stranger repositories with 17 known defects,
  it points at 16, up from 6. The one left sits in code its profile never names.
- **`verdict-backfill`: a repro for each old proven finding.** Findings filed before repro blocks carry
  prose only. The local model drafts a script with exactly one assertion marked `DEFECT:`, shown the
  cited code with each file's import path and outline, with one repair round on a crash before the
  assertion. Drafts that reach for a network or process module, call a destructive function, raise
  the mark or mark more than one assertion are refused. Kept drafts run on a fresh checkout of the
  record's last tested commit, then at the anchored commit: **still broken** (the next finalize attaches
  the repro, origin marked), **looks fixed** (said on the gate's `backfill:` line, never resolved), or
  no working repro. `backfill.jsonl` keeps each row. A model-written repro never closes its
  finding: when it stops reproducing, `fix_suspected` names it for a run with judgment. The model is
  shown how the project's own tests set up (Django settings, the head of the nearest test file); a
  finding gets up to three drafts, each told why the last failed; a draft must touch the cited code,
  a kept repro must run the cited function's body (a sandboxed tracer checks), and its one marked
  assertion states what must not happen, so any correct fix passes it. `eval/backfill/faithful.py`
  scores faithfulness against known fixes (a faithful repro stops reproducing once the fix is
  applied): on five defects, the first drafts kept 0 of 5; as shipped, 5 of 10 drafts kept over two
  trials, 4 of them faithful. On a copy of one owner's record (19 old findings, zero Claude tokens),
  two trials kept 4 and 3 repros; read by hand, 3 of the 7 test their finding and 4 test something
  near it, which is why such a repro never closes one. A finding left without a repro keeps what
  its last draft ran into (`last_why`), so a miss can be told from a fix.
- **A model-written repro runs only in a sandbox,** wherever it runs: the backfill, finalize's replay,
  the nightly's in-run replay, `verdict-replay`. No network, localhost included; no writes outside its
  fresh checkout (macOS `sandbox-exec`); a scrubbed environment and a scratch `HOME`. With no sandbox it
  is not run. That is what lets it run where the profile says `probes: off`.
- **A session stopped at its dollar cap is not retried** (any asked run): a second attempt would spend
  the cap again. **Nor is a run that wrote its state:** a session-limit notice printed after finalize
  used to cost an hour's wait and a second paid session.
- **`leads.json`:** every local run writes its leads as data beside the report.
- **Every profile key the harness reads is known** (#164): `repro_rule`, `contract_rule`, `risk_paths`
  and `assertion_gaps` were announced as unread on every run.
- **A repro written `env A=1 python script.py` runs unattended,** the same as `A=1 python script.py`;
  it used to be refused over the word `env`, and a proven Major went unreplayed. `env -i` still is.
- Pinned mutants: 36 new (escalate 1–12, backfill 1–10, focus 1–11, runner 1, replay 1, 0.91.2 profile 1); badge 493/493.

## 0.91.1 — 2026-10-17 · "is the effect checked at all, and is the census ever cut short"

- **The census asks whether an effect is checked.** Whole-statement mutants come first on a
  line that is one: a call made for its effect, an attribute set and a raise become `pass`, a
  returned value becomes `None` — is the save, the status change, the field written checked at
  all? A mutant that does not parse is never run. 16 functions; money logic before admin UI
  (`dashboard/`, `admin/`, `templatetags/`, `migrations/` last); a 480 s default budget.
- **A failing clean-tree set no longer hides a function.** When the selected tests do not pass
  on the fresh tree, each is tried alone and the passing ones kept; a skipped function says why.
- **The census is never cut short by the tester's Bash call.** `verdict-run` runs
  `verdict-facts` before the tester starts, outside any Claude Code session, with the census's
  whole budget; the tester's own `verdict-facts` adopts those facts for the same HEAD and range
  and claims the run marker for its session. `--no-premeasure` restores the old order. Inside a
  tester's Bash call the census takes what is left of a 9-minute window.
- **On by default for asked runs**, unless the profile says `assertion_gaps: off`; finalize
  accounts for each survivor function — cited by a finding or named in `not_tested` — and under
  `repro_rule: on` refuses the run until it does.
- **The local tier uses the census.** It ran none (it collects its own facts and never passed
  the setting on); now it does, reads survivor files and functions first, hands the survivor to
  its first question, and names unread survivors in `not_tested`.
- **`repro_rule` binds the agent's run, and the findings it filed.** The local engine proves by
  counterfactual, writes no repro and runs unattended; it is told, never refused, and so is a
  model-free sweep. A finding carried from an earlier run is named, not refused: a record older
  than the repro block holds proven findings without one, and turning the rule on must not stop
  every later run for them.
- **A coverage render that exceeds 300 s falls back to the production files**, so a large suite
  keeps its reading map and census.
- Measured at zero model tokens on stranger repositories: survivors 5 -> 18 on a thin-suite
  library; on a large framework, ranked money-first, all 8 survivors in the money core; the local
  tier with the census reads those functions first and files hypotheses there.
- Pinned mutants: 17 new (0.91.1 gaps 5–10, local 1–5, premeasure 1–3, render 1, repro 1–2); badge 457/457.

## 0.91.0 — 2026-10-17 · "the verdict means something"

What a run claims is now checked by the harness, and where a run looks is ranked for it. Every
item below was measured on the October stranger records before it shipped; two candidates were
measured and dropped.

- **The recall benchmark, `eval/recall/`.** A model-free scorer of what a run located, proved
  (a `proven` finding whose `repro` reproduced) and blocked against known defects —
  hand-verified stranger findings, money-key instances, clean changes — one finding per defect,
  priced from `usage.jsonl`. `build_cases.py` derives a private case file from records. The
  before column on six October records: located 17/17, machine-proven 0/17, blocked 2/17.
- **The repro is measured inside the run.** `verdict-facts` runs every open Major+ finding's
  `repro` on fresh worktrees at HEAD and at the previous commit; `verdict-finalize` runs the ones
  filed this run at HEAD. A reproduction at HEAD refuses a resolution, claimed or by silence; one
  that stops between the commits verifies a fix and resolves a finding nobody re-reported
  (`resolved_by: measurement (repro)`, `fix_verified`, outcome `confirmed` on a measured basis); a
  new finding filed `proven` whose repro does not reproduce is refused with the failing check.
  `repro_rule: on` refuses a proven Major+ without a `repro`. Unattended, the harness runs argv
  only — an interpreter on a QA-root or fresh-tree script, `-c`, `-m pytest`, or `pytest` — never
  a shell pipeline: the command is the tester's and runs outside the Bash guard. 600 s budget.
- **`read_first`.** facts.json ranks where a passing suite proves least: changed functions by
  changed lines no test executes, functions no test ever entered on a baseline
  (`reading_map.functions_never_entered`), money and auth paths first (profile `risk_paths`
  globs, or whole-word / 4+-letter name stems). The prompt starts there and names what it did not
  reach; the state carries which ranked functions a finding cited, `not_tested` named, or nobody
  accounted for, and the report renders a Read first table.
- **Assertion gaps** (`assertion_gaps: on`). On the coverage run's data, mechanical mutants in
  risk-path functions that tests execute go into a fresh worktree one at a time, against only the
  tests whose coverage contexts executed the line; a survivor is a line those tests run and do not
  check, and leads `read_first`. A clean-tree control and a canary per function keep an import of
  the original checkout from passing for a gap. Measured on two stranger repositories: 20 s and 5
  survivors on one with a thin suite, 164 s and none on one with a strong suite.
- **`verdict-check`.** A second look at a finished run on the local tier: which other sites share
  each Major+ defect — sites from `git grep` on the cited line's identifier, outside the defect's
  own function; the model only classifies. Leads to `reviews.jsonl`, never the state. ~1¢ a run;
  on six records 4 leads, 1 a site the record's class listing missed.
- **Measured and dropped:** a severity floor by risk path (on the Sales record it would have
  raised 5 proven Minors to Major and corrected none); a severity question in `verdict-check`
  (13 of 18 flagged, every one an upgrade along the standard's literal "financial error →
  Critical" line).
- Pinned mutants: 20 new (0.91.0 replay-in-run 1–7, read-first 1–5, check 1–4, gaps 1–4);
  "scoped gate 5" re-anchored; badge 440/440.

## 0.90.12 — 2026-10-17 · "a finding is a command a stranger can run"

- **`repro` on a finding, `verdict-replay` to run it.** A proven Major+ finding carries
  `repro: {command, cwd?, expect?}` — the one command that shows the defect and what it
  produces (an exit code, a substring on stdout or stderr; the symptom, never the fix).
  `verdict-replay <key> [ID …]` checks the repository out again as a detached worktree at
  HEAD, runs each command there with the fresh tree first on `PYTHONPATH` (an editable
  install's `.pth` names the original checkout and would quietly test it), bytecode and lazy
  fetches off, any spelling of the original path rewritten to the fresh tree, and compares.
  Results go to `<qa-root>/replays.jsonl`, outside the signed row; exit 0 every finding
  reproduced, 1 one did not, 2 nothing could be replayed. `--show` prints the commands
  without running one (they run in a shell with your rights), `--keep` leaves the worktree,
  `--timeout` is per command. Why: the pass that made the 2026-10-16/17 stranger reports
  credible — a fresh clone, the finding's script, the expected value — was done by hand six
  times and never appeared in a report built on the tester's own scratch.
- **The fresh tree is what runs.** It comes first on `PYTHONPATH`, and a `sitecustomize` the
  command inherits disarms, after site-packages and before the command, an editable install
  of the original checkout — a `.pth` line naming it, or a meta-path finder carrying its
  build directory (meson-python; numpy-financial's replay said "reproduced" with every import
  from the tester's own tree) — keeping the interpreter's own prefix. A path into the original
  that the fresh tree lacks (the checkout's `.venv/bin/python`) stays where it is. Output that
  still cites the original marks the row `isolated: false` and the gate says `NOT isolated`.
  A claimed reproduction that ended in a traceback while `expect` names no stderr text, and a
  fresh tree that cannot be imported (a compiled package with no build), are `could not run`,
  not a reproduction and not a refutation; a compiled package carries its build step in the
  command (`{repo}`, `{qa_root}` are the fresh tree and the QA root).
- **Measured on the six 2026-10-16/17 stranger records** (scratch copies, the hand-run scripts
  as `repro` blocks): 9 of 9 hand-verified Major+ findings on five pure-Python projects
  reproduced on detached worktrees in 20 s; numpy-financial's three needed the build step.
- **`verdict-dupes`: the tracker search a report should never skip.** For each open Major+
  finding, up to six single-word queries (the code names in its title, its words, what its
  evidence cites) through `gh search issues --include-prs`, ranked by the weight of the terms
  that returned each item (title 1, evidence ½), a number or special value both titles share
  (2½) and title overlap; the top five go to `<qa-root>/related.jsonl`, and the gate
  names each finding's first lead (`tracker #2381 open PR`) and warns when it is an open PR.
  A lead, never a resolution. Two of nine October stranger findings were already fixed by open
  PRs, found by hand.
- **The gate reads the replay.** `verdict-gate` marks each open finding `replay ✓
  reproduced`, `✗ NOT reproduced` or `? could not run` from the latest row per finding, adds
  a `replay:` line with the tally and the proven Major+ findings nobody replayed, and carries
  `replays` in the JSON output. A record nobody replayed shows nothing.
- **The validator refuses a malformed `repro`** (not an object, an empty command, a `cwd`
  outside the checkout, an `expect` with unknown keys or a boolean exit). Absent is allowed:
  `verdict-finalize` says once which proven Major+ findings have none — "proven to its
  author and to nobody else".
- The finding template and the agent prompt carry the block; `docs/state-schema.md`
  documents `findings[].repro` and `replays.jsonl`.
- Pinned mutants: 16 new (0.90.12 replay 1–12, dupes 1–4); badge 420/420.

## 0.90.11 — 2026-10-17 · "the project's tests are evidence of intent"

**A Critical that the project's own tests contradict is a question, not a blocker.** On 2026-10-17
a baseline of a 43k-line shop framework said `fail` on a Critical — four discount types never
consume their condition's items — that 22 green tests assert the other way and the tracker had
tuned on purpose. The run knew: its own counterfactual fix broke those tests, and it wrote the
number into free text. Six stranger runs in two days showed the same shape twice.

- **A fix that fails green tests is a contract dispute.** A finding carries `fix_breaks_tests`,
  the count of tests that pass at HEAD and fail under the counterfactual fix; the prompt asks for
  it and the validator enforces a count. Above 0, finalize marks the finding `contract_dispute`,
  caps Blocker/Critical at Major (`severity_was` keeps the filed level), takes it out of the
  release blockers and parks a question for the maintainer with three answers. A `fail` that
  rested on it alone becomes `pass with risks`, recorded as `verdict_rule: contract dispute`.
  Inside a money or security gate's own range the money rule keeps precedence. `contract_rule:
  off` in the profile disables it.
- **Two isolation slips the session now stops.** `verdict-run` carries
  `PYTHONDONTWRITEBYTECODE=1` (a tester's bare `python` wrote 113 `.pyc` files into a checkout)
  and `GIT_NO_LAZY_FETCH=1` (`git log -S` on a `blob:none` clone fetched 22 MB from GitHub) into
  the tester's environment.
- Pinned rules 395 → 404, each killed by the suite.

**Not in this release:** a hand-run `verdict-finalize` inside a live session reads that
session's transcript as the tester's bill, so a session that changed model reads as a
two-model tester (`blocked`); the bill should bind to the run's own session. The certainty
pass — a fresh-checkout replay of a finding's repro, and a duplicate search in the target's
tracker — is designed and not built.

## 0.90.10 — 2026-10-17 · "what changed, and what only a commit claims"

**A standing verdict is not news; a new regression is.** Sales stood at `fail` for 18 runs on two
items that wait on a person — a decision and one production command — and the nightly, which pages
only when a night itself breaks, said nothing for weeks. It would have said nothing about a new
regression either: both nights exit `1`. And 8 of its 73 open findings had a later commit on main
naming them in its subject, carried open for weeks.

- **`verdict-run` and `verdict-gate` say what the last run changed.** News is a verdict that moved
  against the run before it, or a finding at Major or worse that is new, came back, or was resolved.
  One line: `news — …`, or `no news — the verdict stands at 'fail' · waiting on a person: … ·
  blockers: …`; a night that ran nothing says so instead of repeating the last run's news. Release
  blockers a parked question has handed to a person are listed apart from the rest. Exit codes are
  unchanged; `--format json` carries `news` (`any` is the bit to page on).
- **A fix somebody claimed is named, never assumed.** The gate lists `fix_claims`: open findings
  that a commit in the measured history names in its subject (`census: … (F-113) (#330)`), dated on
  or after the day the finding was first seen, touching more than the QA record. The standing line
  ends "a commit names as fixed, no run has verified: …". A claim is a lead for the next run, not a
  resolution: two of Sales' eight are rightly still open.
- **The skip scan reads the tests the suite collects.** It walked every `test_*.py` in the tree, so
  it filed an eval fixture pytest never collects as an abandoned skip on every run of Verdict's own
  repository. It now reads the test-id ledger `verdict-facts` writes, and walks the tree only
  without one. A `pytest.skip()` call under an `if`, `except` or loop is a guard, like `skipif`.
- **The Bash guard knows the command's own assignments.** `S=.qa/scratch; mkdir -p $S` was refused
  as an unresolved variable: 21 of the 33 hook refusals in the 2026-10-15 trace. A value is known
  only when it expands to a literal; `FOO=x cmd` and a pipeline stage set nothing for later commands.
- Pinned rules 377 → 395, each killed by the suite.

**Not in this release:** the local tier still never lifts a standing `fail`; a first run with no
profile whose guessed interpreter lacks the project's dependencies still reads the collection errors
as a red suite; the Claude tier does not yet record which test design technique a finding came from.

## 0.90.9 — 2026-10-16 · "the model's time is the model's"

**A release gate read nothing and said the model had run out of time.** The local tier's wall-clock
ceiling (`--max-model-s`, 900 s for a gate) started when its budget was built, before the suite and
coverage ran. On Verdict's own repository the three release gates of 2026-10-15 spent 663, 716 and
853 s of their 900 s measuring, and read 24, 5 and 0 functions; the last one reported "the 900s
model budget ran out" without a single model call.

- **The ceiling is model time.** Its clock starts at the first question to the model; the suite and
  coverage before it are measurement. Over the same range, the fixed engine read 24 functions (the
  cap) where the released one read none. Nights mostly escaped the defect: their ceiling is
  3,600 s, and since 0.90.7 they reuse the sweep's measurement.
- `finding_of`'s docstring said every local finding is a hypothesis, which stopped being true when
  counterfactual probes arrived; the fixed release gate, reading for the first time, filed the stale
  sentence as a proven Critical. It now says what the code does.
- Pinned rules 376 → 377, each killed by the suite.

**Not in this release:** changed-line coverage on a branch gate is measured only when the gate is
given its range (`verdict-run --range`); the local tier still never lifts a standing `fail`; a first
run with no profile whose guessed interpreter lacks the project's dependencies still reads the
collection errors as a red suite.

## 0.90.8 — 2026-10-15 · "the tester is the session"

**An asked run could start without Verdict.** On 2026-10-06 four asked money gates ran from a
packet that never asked for the agent: a generic session at effort `medium`, without Verdict's
prompt, and two of the four ended their turn with no state. `verdict-run` only asked for the tester
in words, and the rule that catches a run never finalized only read a subagent's stop.

- **`verdict-run` launches the tester as the session:** `claude --agent verdict --effort <the
  effort its agent file pins>`, with a prompt for a session that is the tester. The operator's own
  prompt, `--agent` or `--effort` is kept. A CLI that refuses the flag (before any model call) is
  launched the old way, and the refusal is not an attempt; with no agent file nothing changes.
- **The never-finalized rule sees that session's Stop.** A session started as an agent names it on
  its own hook events (measured on CLI 2.1.281); a plain session's Stop names none. So a tester that
  ends its turn without `verdict-finalize` is told once whether it ran as a subagent or as the
  session, and the main session ending its turn beside a background tester still says nothing.
- **A gate in a root of its own says it was a gate.** Every branch gate runs in a throwaway root,
  and every one was reported as "run 1 (baseline)", as if the whole repository had been read. With
  a range and no previous state, `verdict-facts` now labels the run "Gate over BASE..HEAD, in a root
  of its own: the change is the scope, not a baseline of the repository"; `run_type` stays
  `baseline`, the strict enum.
- The SWE-bench control arm still launches plain Claude Code, with neither `--agent` nor `--effort`.
- Pinned rules 365 → 376, each killed by the suite.

**Not in this release:** changed-line coverage on a branch gate is measured only when the gate is
given its range (`verdict-run --range`); the local tier still never lifts a standing `fail`; a first
run with no profile whose guessed interpreter lacks the project's dependencies still reads the
collection errors as a red suite.

## 0.90.7 — 2026-10-15 · "the record says what ran"

**Traced on four projects' local nights, the record was telling its reader things that had not
happened.** A test delta of `+36` was reported as `+0 / −0`, a proven and fixed Critical came back
as REGRESSED, every report said "Isolation check: pass" from a literal, and a month-old run's label
headed every nightly report.

- **One measurement a night.** `verdict-run` tries the model-free sweep first, and the sweep's
  `verdict-facts` rewrites the test-id ledger; the local engine then measured again over the ledger
  the first pass had just written. The tests collected for the first time — one of the two ways a
  finding is resolved by measurement — came back empty every drift night, and the largest project
  ran its suite and coverage twice (about ten minutes). `verdict-local --reuse-facts`, which
  `verdict-run` passes, takes `facts.json` measured for the same HEAD within 90 minutes.
- **A closed finding reopens only on a proof.** A finding is re-anchored when it is resolved, so its
  anchors often cite the fix. On a tax project the fixed function's own signature matched, and a
  proven Critical was re-filed REGRESSED on a small model's unproven — and wrong — reading of the
  fixed code. An unproven match is now a lead that names the finding.
- **A gate that cannot start is `unavailable`, not `fail`** (exit 126, 127 or 9009, or cmd.exe's
  not-found message). A missing interpreter is the environment, not a failing test; the sweep says
  "could not start", and the test-id message no longer blames `-q`.
- **Reports say what ran.** A plaintext `.env` at the checkout root now stops a local run before
  any gate (exit 5, nothing written), and the isolation statement says what was measured. A run's
  label is not carried into later runs, and a finding a local or sweep night carried by id reads
  "carried by id, not re-read", not "looked at, still there".
- **The Claude directory reads a branch of its own.** Each release also lands on `directory`
  without `tests/`, `eval/`, `.qa/` and CI (`.github/directory_branch.py`, run by `release.yml`).
  Tracking `main`, the directory failed every version after 0.90.2 on the secret scan's own test
  data; the listing now tracks `directory`. Verdict's own test-id ledger is tracked again — ignored
  to stay under the directory reader's size limit, it left every fresh checkout reading every test
  as added.
- Pinned rules 353 → 365, each killed by the suite.

**Not in this release:** a first run with no profile whose guessed interpreter lacks the project's
dependencies still reads the collection errors as a red suite; an asked headless run can still
start without the Verdict agent's prompt when its packet does not ask for the agent; the local tier
still never lifts a standing `fail`.

## 0.90.6 — 2026-10-15 · "the gate holds on money"

**A tester that found the defect could still let it through, and nothing in the harness said
no.** Gated at the commit that introduced each of 19 real, already-fixed defects in public
money and security code (`eval/external.py`), the tester located the right defect and returned
`pass with risks` five times, two of them on proven Majors.

- **`risk_class: money` or `security` in the profile** (`docs/state-schema.md`). In a gate over
  a change (`verdict-run --range BASE..HEAD`), an open, tester-filed, `proven` `REAL_DEFECT`,
  Minor or worse, that cites a line `git blame` attributes to the range makes the verdict `fail`
  and joins the release blockers; `verdict_rule` records what the judgment said. Measured on 8
  fresh positives and 8 changes picked as clean: 6 of 8 positives blocked, 3 of them only through
  the rule, and one false block of 8. A plain Claude session asked the same question blocked 7 of
  8 with the same one false block, at about a fifth of the cost; the rule fixes Verdict's call,
  it does not out-call that baseline. Scoped to the change because, unscoped, it blocked 3 of 8
  clean changes for defects that were already there. Opt-in; the recommended setting for money
  and security code.
- **A tester on two models signs nothing.** A run whose own transcript answered on more than one
  model is `blocked`, the models named. After two safety-filter refusals the CLI once carried a
  security gate on to another model and said nothing; only an eval's watcher noticed.
- **A local run is not billed to the session that launched it.** Run from inside a desktop
  session that had answered on two models, the rule above read *that* session's transcript, and
  the suite's own finalize tests came back `blocked`; a `verdict-local` gate launched from such a
  session would have been blocked the same way. A local run's judge is the model behind the
  gateway, and its calls and tokens are in `last_run.local`. The suite now runs as CI does,
  outside any ambient session (`tests/conftest.py`).
- **A failing test the model calls a Blocker is held at Major.** The local tier capped severity
  from reading at Minor but took the model's word for a failing test: on the pricer baseline with
  a 120B model, one run in three filed a stale test expectation as a `Blocker`, and every filed
  Blocker joins `release_blockers`. Unproven, a classified failure now sits at Major — above a
  reading nobody executed, below anything that would block a release on a guess.
- Pinned rules 341 → 353, each killed by the suite.

**Not in this release:** the local tier still files one failing test twice, once from the failure
and once from reading the function it calls; the served model is not yet recorded beside
`local:<alias>`; `run_eval.py` records the session's default endpoint for a local-engine run.

## 0.90.5 — 2026-10-05 · "the page reads clean"

**Verdict's own pages in the Claude app looked broken.** The plugin page there renders the README
but does not load images, so the seven badges at the top and the demo picture showed as empty
"Show Image" boxes — the first screen anyone sees. Settings → Skills prints the agent's
description with its line breaks removed, so the hard-wrapped block read "daily delta QAruns"
and "requirementschange", followed by three `<example>` blocks printed as raw markup.

- **The README carries no images.** The badge row is one line of plain links — CI, verdict on
  itself, eval 8/8 seeded defects, pinned rules 341/341 killed, PyPI, MIT license — and the demo
  picture is a link to a real delta report, Verdict's run 14 on its own code. The skills.sh
  badge is a text link.
- **The agent's description is one plain paragraph:** the same scope and the same triggers
  (before a release or merge, after a feature lands, a reported bug, a scheduled run, a flaky
  test), and the same refusal (it never fixes), without the example blocks. What the agent does
  once spawned is unchanged: only the routing description moved, not one line of its prompt.
- **A test keeps it that way** (`tests/test_listing_render.py`): every agent, skill and command
  description is one line of plain text under 1,024 characters, and the README has no image.
  Its control is the 0.90.4 agent file, which it rejects. The pinned-rules count is checked on
  the status line's text instead of the badge URL.

## 0.90.4 — 2026-10-04 · "the first step"

**96 accounts installed Verdict and none of them ever used it.** The Claude directory's Usage
tab, data through Oct 2: 112 installs by 96 accounts, no uninstalls, the plugin loaded 1,747
times in 1,136 sessions without an error — and 0 uses, 0 active accounts, 0 accounts that used it
even once. Those totals count everything; the zeros are real. A plugin installed from the
directory on claude.ai reaches the account's Claude Code as a synced plugin, which is where those
loads came from, so the installers were opening sessions with Verdict loaded and nothing on
screen said what it was for. Verdict does nothing until it is asked, and nothing told anyone how
to ask.

So the `SessionStart` hook, silent in a repository with no QA state, now says one thing in one
case: a fresh interactive start, in a git repository with a test suite (a test directory, a
runner's config, a build file that implies one, a real npm test script, or pytest in
pyproject), that Verdict has never looked at. The person sees one line — Verdict is installed,
`/verdict:run` takes a first read-only QA pass — and the model gets one sentence of context, so a
question about tests or release readiness can be answered with the command. Once per repository
and in at most three repositories per person, ever; never on a resumed, cleared or compacted
session, never headless (`claude -p` and the Agent SDK report an `sdk-*` entrypoint), never under
`VERDICT_STRICT`, never with `VERDICT_NO_HINT=1`, never in a repository that already has a `.qa/`.
Where it has spoken is recorded in `.first-run.json` in Verdict's own home, not in the
repository; the record is written before the hint is shown, because a hint that could not be
recorded would repeat in every session. Checked end to end with a real `claude -p` session on a
scratch repository: Claude Code parsed the structured output and the model received the context
verbatim. Mutants `first-run a`–`i`, nine of nine killed by the hook tests, which run on the
Python 3.9 floor.

This is an experiment, and the measure is fixed in advance: the directory's Uses and Active
accounts, from a baseline of exactly 0, read 2–4 weeks after this version goes live there —
with component usage and retention as the check that a hint was followed by a real run, not
counted as one. Until the directory's reviewer clears the open "Secret in a shipped file" hold,
no version newer than 0.90.2 reaches its installers.

## 0.90.3 — 2026-10-03 · "the guard that was not there"

A safety release, from a full audit of the agent and the plugin at `b7c30a8` (six independent
reviews, 2026-10-02; the ids below — H-D, O-S, K-D, D-D, T — are that audit's). Nothing here
changes what the tester judges; everything here changes what it can touch.

**`verdict-finalize` wrote the report wherever the judgment pointed.** `judgment.report` was
honoured as written, so an absolute path or a `..` named any `*.md` in the code under test —
the README of a team-mode checkout, proven by overwriting one — and a `topic` of `../../x`
climbed out the same way through `mkdir(parents=True)`. The report now lives in one place,
`reports/<name>.md` directly under the QA root, and finalize refuses anything else with
nothing written; the validator refuses the same shape in a state, at rest included. A survey
of 16 real QA roots and 132 history rows found no other shape, so the rule refuses nothing a
run has ever legitimately written. Mutants H-D-1a/b/c.

**And the rule that fixed it read how the path was spelled.** The release's own gate — an Opus
run the owner asked for before the tag — took the new rule to a scratch checkout and walked
around it five ways, each one exit 0: `.qa/reports` a symlink to the repository, so
`reports/README.md` was the project's README; `reports/x.md` itself a symlink to it; `reports`
pointing at `src/`, where the generated report and `INDEX.md` then landed; `.qa/facts.json` a
symlink to `src/app.py`, and `verdict-facts` wrote the facts over the code under test; and a
judgment naming `reports/INDEX.md`, which replaced the index of every run with one run's
report. A path spelled inside the root is not inside it when a name on the way is a link, and
a second hard link is the same thing with no symlink to look for. Reading the fix back found
the case with no link at all: `--qa-root` is the caller's word, so `verdict-facts --qa-root
src` wrote the facts, the run marker and the test ids into `src/`, and `verdict-finalize
--qa-root src` a state, a report and the run index.

So every writer of a QA root — `verdict-facts`, `verdict-finalize`, `verdict-local`,
`verdict-accept`, `verdict-answer`, `verdict-issues --create` — asks two questions before it
creates or writes anything, and names what it found. Where is the root: under the solo home,
at or under the `.qa/` at the top of a checkout, or outside any checkout. Anywhere else inside
a checkout is the code, a `.qa` that is a link into `src/` resolves there, and inside the
repository under test only its own `.qa/` counts, whatever `VERDICT_HOME` is said to be. And
what is in it: a symlink, a Windows junction or a file with more than one name among the
root's own entries, `reports/` or `findings/` is a write somewhere else. Finalize looks once
more at the one name it is about to open. A judgment cannot name the run index;
`verdict-facts --out` refuses a path that lands in the checkout outside the QA root; the Stop
hook does not write its note through a linked marker. The Bash guard refuses the `ln` that
would build such a root, refuses a hard link that gives a file in the checkout a name in
scratch — the one write no `realpath` can see — and refuses `verdict-issues --create`, which
posts under the maintainer's name.

What it does not refuse was measured too. Links deeper in a root are left alone: testers park
virtualenvs and pytest's temp trees there, and two of the author's own roots carry them. All
sixteen real roots on the author's machine pass both questions in 1–6 ms, a root that does not
exist yet is read through its parent, and a `.qa` linked to a directory outside the checkout
is the caller's business. One thing that used to run is refused on purpose: a `.qa/` deeper in
a checkout — a monorepo package's own — was never a QA root to the write guard, and is not one
to the harness now; the message names the three places. And one rule was written and taken
back before the release: refusing a judgment-named report that an earlier run had rendered
broke seven tests that reuse one report name across runs, and that is a record-keeping
question for the next release, not a containment one.

That gate ended `blocked`, not passed: its response was stopped by the model provider's safety
filter while it wrote up an adversarial section the packet had asked for, and the five
experiments were read from its transcript. The one finding it filed is fixed too — a test of
`usage.project_dir` that failed whenever `CLAUDE_CONFIG_DIR` was set, which a headless gate
with its own config directory always has. Mutants `links a`–`z5`, twenty-nine.

**The re-run, re-scoped so the model was not asked to write bypasses, completed: `pass with
risks`, no release blocker.** It filed five Minor findings, four of them on this release's own
surface, and four are fixed here. The counterfactual's scratch copy still carried secrets its
skip-list missed (`.envrc`, `<name>.env`, `.aws/`, `.git-credentials`) and `copytree` followed
a symlink out of the tree and copied the file it pointed at — the list is wider now, the copy
keeps links as links, and a link resolving outside the tree is dropped. `safe_replacement`
judged a fix line's identifiers by their raw spelling while Python runs their NFKC-normalised
form, so a fullwidth or mathematical spelling of `__globals__` or `eval` read as an unknown
name and slipped the dunder rule; both it and `_names` normalise now, as the interpreter does.
The nightly guide never mentioned the environment allowlist or `--env-passthrough`; it does.
The suite's one-in-a-blue-moon red — a coverage-scratch test that read the machine's shared
temp directory and saw another run's directory there — is the flaky test fixed two commits up,
now scoped to a temp directory of its own. Five more mutants (`gate2 F-1a`–`F-4b`). Left for
0.91.0, and said so to the owner: the guard refuses `git archive | (cd <scratch> && tar xf -)`,
a `cd` inside a group that is a pipeline stage — a false denial that fails safe, and whose fix
is in the guard's riskiest path.

**The counterfactual ran a model's expression in your checkout.** To prove a claim,
`verdict-local` asks the small model for one expression and runs it before and after flipping a
line. The "before" run happened in the real tree, with the operator's whole environment, and
the only checks on the expression were that it was one line and named the function. Measured on
2026-10-02 with a fake gateway: an expression that wrote `os.getcwd()` through
`open(...).write(...)` passed every check, and its marker read the checkout's own path with
`env_has_token=True`; the scratch copy it ran in second was not excluding `.env` files. On the
author's Sales nightly the model had already been asked to probe marketplace-facing modules.
Now the expression is read as a syntax tree before anything starts — one call on `m` to the
function under probe, literal arguments only, anything else refused as `probe_unsafe` — and
both runs happen in one scratch copy with an allowlisted environment and no secret files.
The line the model writes in place of the suspected one is code as well, and an environment
without the token does not stop a line that opens the file the token lives in: a fix may use
only names the function already uses, a few builtins and keywords — no `import`, no new name,
no dunder, no f-string — or it is refused as `fix_unsafe` before any copy is made. Every
probe, refused or run, is written to `facts.json`, and `probes: off` in the profile switches
the whole thing off. A gate with no Python interpreter disables proving instead of borrowing
Verdict's own, and a quoted interpreter path is one word on Windows too — the release's first
Windows CI run found the new lookup splitting `"C:\Program Files\…\python.exe"` at the space. Deliberately not here: resource limits and a network block on the probe — the
project's own module still runs when it is imported, as it does under its test suite —
telling an invalid fix from an unreachable call, and probing methods: a method needs a nested
call, and nested calls are what was closed. Mutants O-S-1a–e, five of five killed.

**The one session that skips permissions ran with no guard.** The GitHub Action's run mode
copied `agents/verdict.md` into the checkout and launched `claude -p … --setting-sources
project --dangerously-skip-permissions`; `hooks/hooks.json` was never registered, so the
`VERDICT_STRICT=1` it exported armed nothing. The Action now loads the whole plugin from its
own checkout (`--plugin-dir`) and runs the tester directly (`--agent verdict`), passes
`--strict-mcp-config`, and gates on `run_number + 1` so a pass that crashed cannot re-serve
the committed state as tonight's verdict. A `max-budget-usd` input hands the CLI a ceiling.
Verified against the CLI's own `--help` (2.1.281) and the documented flags, not against a
live runner — the first real run of this mode is owed.

**The Bash guard was off in every interactive session, and where it was on it could be walked
around.** It returned on `VERDICT_STRICT` before it had read the event, so a tester started
from a desktop session — 83% of Verdict's tokens, by the author's own measure — had its Write
and Edit refused while its `rm`, `sed -i` and `git checkout` went through. Claude Code sends
`agent_id` and `agent_type` in every hook input fired inside a subagent, so the guard is armed
by the agent the event names, through the one rule all three hooks now share (the write guard
and the Stop hook used to disagree about whose name counts). The user's own shell stays
unguarded in ordinary sessions, as before; a desktop tester now runs under the guard a
headless one always had. The audit fed the guard 1,631 command strings under both interpreters
a plugin runs on. Of those that write the code under test, 86 that were a spelling rather than
a program are closed: formatters in their writing shape (`black .`, `ruff format`,
`prettier --write`, also behind `uvx`, `npx` and `python -m`), `git log --output=`,
`git checkout-index`, `>&file` and `N<>`, `bash -lc`, `(rm f)`, `find -exec sed -i`,
`xargs bash -c`, `sudo -n rm`, `gzip`, `sort -o`, and a directory lost after `cd -` or `pushd`.
And 48 of the 60 commands it wrongly refused now pass, among them
`cd .qa && pytest | tee report.log`, every `sed -i` inside `.qa/` and a heredoc whose body
began with `rm`. Each rule was checked against the program it models — 81 shapes run in a real
bash and 37 in a real git, the guard refusing exactly the ones that changed something outside
`.qa/` — which is how `git clean -n --no-dry-run -f` was found: it deletes, and the guard's
oldest exemption believed any `--dry-run` it saw.

**The maintainer's pens were refused as files and open as commands.** `accepted.json` and
`answers.json` are now refused to every writer in every mode (they were refused only under
strict mode or to a caller the event named). But `verdict-accept` and `verdict-answer`
themselves were unknown commands to the Bash guard: a tester could accept its own findings'
risks by running the pen. An armed guard refuses both, by every spelling
(`python -m verdict_mcp.accept`, the script path, behind `env` or `bash -c`); `--list` reads
and passes, and the maintainer's own shell is not armed. Writing that rule found one more:
an uncaught exception in the guard is exit 1, which Claude Code reads as a broken hook and
lets the command run — a sentinel joined into a path did it, and so did a NUL byte in a
command line (`echo x > src/app.py\0`; bash drops the NUL and writes). While armed, a command
the guard cannot read is refused with the reason, never waved through.

Measured: 80 defects put back one at a time against the new hook tests in scratch copies, 79
recorded killed and one not recorded — the list and its outcomes are
`eval/sweeps/2026-10-02-hooks-0903.json`; twenty of them, one per defect class plus the pen,
the NUL byte and the refusal on failure, are pinned in the catalogue the whole suite is held
to, and `pin_check` killed twenty of twenty. Not in this release, and not claimed: a program that writes through its own code (an
interpreter, a build, `npm run format`, a script read from a file or a pipe), a variable set on
the same line (`T=$(mktemp -d) && cp -a . "$T"` is still refused — use a literal path), and
Windows, where the new command tables were not run.

**The headless session saw the operator's whole shell.** `verdict-run` handed `claude` its
entire environment — cloud and `gh`/`op` tokens, a `GIT_DIR` from a hook, the `PYTHONPATH`
0.90.1 stopped leaking — and the session hands its environment to every Bash call the tester
makes, hence to the project's own tests and whatever they spawn. The child now receives an
allowlist (`PATH`, `HOME`, locale, temp, proxies and CAs, `CLAUDE_*`, `ANTHROPIC_*`,
`VERDICT_*`), the owner's own `env -i` recipe for asked gates built in; `--env-passthrough`
names anything a project's gates need beyond it. `--strict-mcp-config` is always passed:
user-scope MCP servers live in `~/.claude.json`, not in settings, and a
`--dangerously-skip-permissions` night could reach every one of them — mail, deploys, the
lab — from the outer session; `--mcp-config` names the ones a profile wants. `--max-budget-usd`
reaches the CLI (budgets were stated in prose and filled, never used). `run_local` no longer
writes the gateway token into the runner's own `os.environ` for the night. The local tier's
default model is `chat`, not the `qwen3` alias that answers nothing. The eval's control arm is
re-derived with the launch, as its tripwire test demands: `plain_argv` carries
`--strict-mcp-config` and the plain environment passes through the same allowlist, so rows
measured before 0.90.3 ran both arms with the operator's shell and user-scope MCP servers.

**The state validator spoke about files that were not its own.** As a PostToolUse hook it
validated every file named `state.json` anywhere: a user's own app settings got "15 problems"
and exit 2 in a session that had never run Verdict. It checks only inside a QA root now — the
solo home or a `.qa/` beside a `.git` — for `findings/<ID>.json` as well. Mutant T3-1.

**Five skills duplicated five commands in the slash menu.** Claude Code loads `skills/*/SKILL.md`
as plugin skills too, so `/verdict:flake` sat beside `/verdict:verdict-flaky-triage`. The five
carry `user-invocable: false`: hidden from the `/` menu, still there for any agent that reads
them, which is what they are for.

**Three smaller things a stranger hit first.** `uses: ArtJack/verdict@v0` in the README named a
ref that did not exist — `release.yml` now moves the major-version tag on every release. The
weekly `eval.yml` piped through `tee` without `pipefail` and reported success with no API key in
the repository's secrets; it runs under `bash -eo pipefail` and says when the key is missing.
`verdict-mcp --help` started the server and sat on stdin; it answers now, and refuses a TTY
with the command that starts it properly. And CI runs the hooks' tests on Python 3.9, the
`python3` a stock Mac starts them with: the matrix had 3.10 and 3.13, and the floor was an AST
shape check that a 3.10-only stdlib call would have passed.

**Also since 0.90.2, merged without a changelog entry:** #129 pins `effort: xhigh` in the
agent's frontmatter so a tester's effort is chosen, not inherited from the session that
spawned it; #131 adds the hygiene scan (junk, near-certain secret exposures and leads on every
`verdict-facts` run, three tiers, `hygiene: off` in the profile); #132 files tier-1 exposures
as findings through the harness, keeps the junk ledger in `hygiene-ledger.json`, and resolves
nothing on silence.

**Deliberately not in this release.** The rest of the audit: the silence floor that closes
unmentioned findings (H-D-2), a `pass` over a red gate (H-D-3), the ledger keyed by hash
(H-D-7), the branch run that writes the main record (H-D-8) and the counts parser (H-D-9/10)
are the next release, harness-only; the runner's stream-json flight recorder, process groups
and timeout retry are the one after. The README's trust table and exit-code line are corrected
where this release changed them, and two false facts are fixed (the library's star count, the
MCP server's dependencies); the rest of the docs ledger — the control arm's parity result on
the first screen, what a run costs, the stale badges and roadmap — is not in this release. No
prompt or command file changed, so nothing here needed a paired eval.

## 0.90.2 — 2026-09-23 · "a refused run asks nothing"

**A refused finalize kept the questions it asked.** `verdict-finalize` folded the judgment's
questions into `questions.json` — an id minted for each, every waiting answer marked
acknowledged — before the validator had judged the state. So a run it refused still parked its
questions, at a run number no `state.json` or `runs.jsonl` ever held, and swallowed the answers
it acknowledged: the next recorded run was never told they had arrived. Found on a copy of the
Sales QA root on 2026-09-18: a local run refused for a duplicate finding hash left its
inherited-conflict question on the ledger as SALES-Q-17, and the next successful finalize
reported it "already on the ledger". The ledger is now written only once the state is accepted,
and the report rendered for the validator goes with a refusal too — removed, or the file it
overwrote put back — instead of staying behind as a "run N" the record never held. Mutant P44.

## 0.90.1 — 2026-09-18 · "the path stays in the child"

**0.90.0's runner fix leaked into the project's tests.** To let a runner started from a checkout
find its own harness, 0.90.0 put the runner's source root on `PYTHONPATH` for the harness child
— and every process that child started inherited it. From an installed verdict that root is
the whole `site-packages` of Verdict's own environment, so the project's test command imported
Verdict's packages ahead of its own. Found on the author's Sales nightly the evening 0.90.0
shipped, in the lab-down drill before the nightly was switched over: Sales' pytest exited 2 with
925 of ~3,450 tests collected, the sweep read the gate as failed and refused itself, and the
test-id set looked as if 2,561 tests had been deleted. The harness child now receives the path
as an argument and puts it on its own `sys.path` only; the environment is inherited untouched.
A sweep started through `verdict-run` from any installed 0.90.0 over a project with its own
environment is affected — upgrade. Mutant P42 (and P41 re-anchored on the new launch).

**A finding file named with the project's own numbering was refused.** 0.90.0 taught the id rule
to read ids without a prefix, so the next Sales id is `F-163`, the record's own numbering. But
the finding-file rule still demanded `<PROJECT>-F-<n>.json`. The dress rehearsal of the Sales
nightly filed `findings/F-163.json` through `F-166.json` and finalize refused all four, which
lost the whole night at its last step. The same rule is why the write-time check never
recognised Sales' finding files, and plausibly why its runs had been filing findings inline. A
finding file is the finding's id, with the project's prefix or with none. Mutant P43.

## 0.90.0 — 2026-09-18 · "the local tier"

**Every run nobody asked for spends zero Claude tokens.** `verdict-run --on-drift
{model,local,none}` decides what a night does when the sweep is blocked: spend a Claude run
(the default, unchanged), hand it to `verdict-local` against a gateway, or do nothing and exit
5. `local` and `none` imply `--skip-unless-drift` and **cannot reach the `claude` CLI at all** —
that is the property, not a side effect. A local night with no endpoint is refused before
anything runs, exit 2, because the alternative is the one an unattended run must never have:
quietly spending the expensive model instead. A blocked sweep with a dead gateway writes
nothing and clears the run marker its own facts pass left, so tomorrow is not told that tonight
died mid-flight. A sweep that *is* allowed while the gateway is down still runs, and says in
its own `not_tested` that the model was unreachable. The decision table is in
[docs/nightly.md](docs/nightly.md).

**What a shadow run on a real project found, and fixed.** The seeded fixtures passed; then the
tier ran on the author's own Sales project, against a copy of its QA state, and failed four ways
the fixtures could not show. It never finalized: the record already held two findings claiming
one site (a class conflict an earlier run left), the tier cannot settle that, and the refusal
would have lost every night. It ran for four hours — a day's range of 744 changed lines no test
executes and no time budget. It would have filed 27 unproven Minor readings onto a backlog of 69.
And not one counterfactual ran, because `core/src/sales_core/cli.py` was imported from the
repository root and the package's own imports reached a stale install elsewhere. Now: a class
conflict between two findings a run only carries is asked as a question, once, instead of
refused — anything the run files is still held to the rule; a night on a project with a record
gets an hour, 24 functions and 12 proofs, and says what it skipped; in a delta an unproven
reading is a **lead** — listed in the report and the focus list, not filed — while a proven one, a
failing test, a skip without expiry, measured flakiness and a returning defect still are; and a
proof imports through the project's own root (pytest's `pythonpath`, else the directory above the
package chain). The re-run then found a fifth: two skip markers with the same reason in one
test file became two findings with one identity, and finalize refused the night again. Skips
are one finding per file and reason now, and any second finding with an identity this run
already filed is folded into the first. Mutants P28–P35.

**The second night.** Replaying that first night's output through finalize showed the next
failure before it happened: the skip markers it filed are still in the code tomorrow, the second
night files them again under new ids, and a state holding one identity under two ids is refused —
every night after the first would have been lost. An identity the record already holds is now
that finding: open, it is carried by id and not filed again; accepted or withdrawn, it stays the
decision a person made; resolved, it comes back under its own id and is REGRESSED. A failing test
this engine already filed is not classified again either — the model words its title differently
each night, so the identity rule alone would have added a duplicate every night the test stayed
red, at about ninety seconds of the night's budget each. `not_tested` counts both. Mutants
P36–P38.

**One numbering per record.** The night that finalized minted `SALES-F-1` beside `F-162`: the
harness's next-id rule only recognised prefixed ids (`PRICER-F-003`), so none of Sales' 75
matched and a new sequence started under the key's name. Nothing collided, but a record with two
numberings is one nobody can read by eye. Ids without a prefix are read now, and the next Sales
id is `F-163`. Mutant P39.

**Then the second night ran, and finalized** — in 7 minutes 48 seconds, the four skip findings
recognised as already on the record, 73 carried, none resolved by silence. It ran at the commit
the first night had measured, and that showed one more thing: a range with nothing in it fell
through to the reading map, so the run ranked the whole repository's least-covered files and
reported its empty range as too large for its caps. A range with nothing in it now reads
nothing. (A scheduled night never meets this — `--skip-unless-drift` skips an unmoved HEAD before
the engine starts — but a run started by hand does.) Mutant P40.

**A nightly that never swept.** The author's own Sales nightly starts the runner from a checkout
(`python3 src/verdict_mcp/runner.py`) with an interpreter that never installed the package, and
the runner started the harness as `python -m verdict_mcp.harness` under that same interpreter.
From 2026-09-17, the first night HEAD moved after the model-free sweep was switched on, every
night ended `No module named 'verdict_mcp'` — exit 5, "needs a run", nothing measured, nothing
spent. The harness child is now handed the runner's own source root on `PYTHONPATH`, ahead of
whatever was set, so a runner finds the code it is, installed or not. Reproduced with that
interpreter: the same call went from `ModuleNotFoundError` to the harness's usage line. Mutant P41.

**The mutation campaign could not start.** Merging main into this release brought #124's fixture
hygiene tests, which stage every fixture the way the eval harness does — listing its files as
git sees them — and `pin_check` copies the tree into a directory git knows nothing about. The
control run went red before a single mutant was applied, on main as much as here. The scratch
copy is now a checkout of its own: one commit of the tree in hand, none of the original's
history. Mutant A2.

**A regression is REGRESSED, and an open finding is not filed twice.** The same proof showed the
tier blind to the state it carried: the rounding defect the previous run had resolved came back,
the engine described it correctly, and filed it as NEW — a regression reported as news, ranked
below everything. The same blindness filed a second finding for a defect that was already open,
which on a project with a backlog is a new duplicate every night the function changes. A claim is
now matched to an earlier finding before it is filed: first by the finding's anchors (a line it
cited, unchanged, is in this function again — measured), else by the function's name when the
finding names it and cites no other file (said so in the evidence, because it is weaker). A
resolved match is re-filed under its own id, so the harness calls it REGRESSED; an open or
accepted one is not filed again, and `not_tested` counts the claims that were held back. Names
that say nothing (`main`, `run`) never match, and a withdrawn finding never does. Mutants P22–P27.

**A red gate is a `fail`.** The zero-false-greens gate this release is measured by caught the
tier under-rating a red suite: on the seeded delta it carried all five prior findings honestly,
filed the new defect, and still said `pass with risks` over three failing tests — because the
verdict was arithmetic over finding severities and a reading nobody proved is held at Minor. A
failing gate now outranks the findings. A strong model classifies a failure and may ship anyway;
this one cannot be trusted to, so a person or a real model decides.

**The window a question arrives in.** Ollama serves every model at 4,096 tokens unless told
otherwise, and past that it keeps only the end of the prompt — the instructions first, and
`/no_think` with them. Measured through the author's gateway: a ~6k-token prompt with a code word
on its first line arrived as 2,050 tokens and the model invented the code; asked with `num_ctx:
8192` it arrived whole and answered correctly in 49 seconds instead of 137. `verdict-local` now
asks for 8,192 on every request (`--num-ctx`, `VERDICT_LOCAL_NUM_CTX`), so nobody's server needs
root to be usable, and a gateway that refuses the parameter is asked again without it. The eval
rig's `--engine local` also stopped printing the engine's summary into its result JSON.

**`verdict-local` is a delta now, and it cannot close a finding by silence.** 0.89.0 said
plainly that it must not be pointed at a project that already has Verdict state. Here is why,
and here is the fix. It wrote `still_open: []`, and `merge()` reads an unmentioned finding as
resolved unless five or more AND over half the backlog goes quiet at once — so a key with four
open findings lost all four to a run that never looked at them, and a key with sixty lost the
ten whose code had drifted. Now every prior open finding leaves a delta in exactly one of three
places: **resolved** by a measured fail→pass on a test somebody chose (`verification_test`, or
one the collector saw for the first time this run — the `harness._chosen` rule, and the only
resolution path there is), **carried by id** because its cited code is where it was, or
**re-filed** under its own id with the drift that moved it, because `still_open` over changed
code is refused by the harness and silence would close it. The invariant — every prior open id
is in one of the three — is asserted before anything is finalized, and a gap refuses the run
rather than writing a state.

**The verdict is monotone.** Six functions read by an 8B model may make a verdict worse or
leave it alone, never better. Two verdicts are sticky, for different reasons: a previous `fail`
stays `fail` because something with judgment found a defect and nothing here has the standing to
say it is gone, and a previous `blocked` stays `blocked` because a previous run could not test
at all — an environment, a tool, a requirement nobody answered — and this engine cannot tell
whether that reason has cleared. The second was the more expensive one to get wrong: it turns
the gate's exit 3 into exit 0. A carried `blocked` says so in `not_tested` and in the report.
No gate counts is `blocked`, not `pass`. An open Blocker is `fail` whatever the standing verdict
was. Anything newly filed, an open Critical, or changed lines nothing executed caps the run at
`pass with risks`.

**A quarantine is released by measurement, not by its expiry date.** A due entry's test is run
five times; 5/5 passes releases it and the FLAKY finding is re-filed with that measurement
rather than left standing on words that are no longer true. Anything less moves the expiry with
the counts it measured. A project with no `test_one_cmd` keeps the quarantine, parks a question
and says so in `not_tested` — it never releases one it could not measure.

**A branch no longer writes the trunk's record.** `verdict-local --range BASE..HEAD` / `--base
REF` (through the merge base) now **require** `--qa-root`: in a linked worktree `derive_key`
returns the *main* worktree's key, so a judgment about an unmerged branch resolved and would
have overwritten the project's own state. `collect()` takes the range from the caller, so diff
coverage exists on a run that has no previous state — the one measurement a PR gate exists to
make. `--reference-state` reads the real state read-only to say which of its open findings the
diff touches. A range with no parseable Python in it reads nothing, says so in one fixed
sentence, and cannot rise above `pass with risks`; it used to fall through to the reading map
and report a clean pass over files the change never touched. Caps: six files, twenty-four
functions, six counterfactuals, two minutes a call, fifteen minutes of model time — and when a
cap bites, the run says how many candidates it never looked at.

**The record says who judged it.** `last_run.engine`, `last_run.model: local:<name>` and
`last_run.local` (calls, tokens, answered, unanswered, retries, transport errors, functions
read and skipped, seconds, and the gateway's *hostname* — never its credential). The report
gains a **Judge** line beside the Harness line, ending `no Claude tokens spent`; a sweep's
reads `none (model-free sweep)`. 0.89.0's `usage.jsonl` row carries `engine`, a Claude bill of
a measured zero, and those counters under `local`. `facts.needs_claude` names what a real model
run is still owed, each entry something the harness counted. The gate prints at most fifteen
lines, ending `Claude tokens: 0`.

**The housekeeping it never did.** The whole profile reaches `collect()`, so `test_one_cmd`,
`test_ids_cmd` and `coverage_suite_cmd` exist here as they do for the agent — without them no
fix could be verified, no id ledger was written, and diff coverage was permanently unavailable,
which are the measurements the safety rules above rest on. Plus the run marker before the
gates, last run's finding files moved aside, `test-ids.txt` written, and the gateway's
liveliness asked *before* the suite instead of at the first question. A run that got no answers
writes no state and leaves its marker: a judgment assembled from no answers is a run that
measured the suite and called it QA.

**Four smaller things a nightly would have found later.** The state on disk is carried whether
or not `--delta` was passed, so one missing argument cannot restore the old behaviour. A prior
state with no verdict in it reads as `blocked` — unknown, not clean. One test gets one
quarantine entry and one finding, with this run's measurement winning, instead of last night's
counts sitting beside tonight's with nothing to say which expiry governs. And `next_run_focus`
and `release_blockers` are deduplicated and capped, because a list a nightly appends to forever
is a list nobody reads.

**And one line in the sweep (P-32):** `sweep_judgment` wrote `verified_intact: []`, so the
cheapest run in the system silently deleted the list the *next* sweep is built to guard.

Eighteen pinned mutants (P1–P18), whole suite. P4 — "the verdict is computed from this run's
findings only" — **survived its first campaign**, and the survivor was the instrument working:
the test asserted a standing `fail` beside *nothing filed*, where the rule cannot fire. The
missing case (a standing `fail` beside a freshly filed Minor) is pinned now, and P18 pins the
`blocked` half beside it. `run_eval.py --engine local` runs the pricer
fixture through the local engine against the same answer key, with an injectable engine so the
wiring is a unit test rather than a nightly. No change to `agents/verdict.md`, `commands/`,
`skills/` or `hooks/`, so no eval payment.

## 0.89.0 — 2026-09-17 · "a default nobody chose"

**Who was spending it.** A census of the author's own machine — every Verdict-agent run in
Claude Code's transcripts, tokens summed per request id (`eval/usage_census.py`) — found 232
runs in five weeks, about $1,400 at list price, and the scheduled nightly everybody suspected
was a sixth of it. 215 runs had been spawned from interactive sessions; 214 named no model,
so `model: inherit` handed them the most expensive model on the account. A run is turns times
a growing context — median 33 requests, the largest climbing from 41k to 427k tokens — and
the 15 largest runs are 27% of all cache read. Nothing had recorded any of it. The table,
and what follows from it, is in [eval/README.md](eval/README.md#where-the-tokens-go--a-census-of-the-authors-own-runs).

**The bill is written down where the run is finalized.** `verdict-finalize` appends one line
per run to `<qa-root>/usage.jsonl` — requests, the four token counts, requests per model id,
the model's wall time, the entrypoint and effort level — read from the session's own
transcript, found by the session id the CLI exports and by the run's own `measured_at`
printed inside it, so another agent working in the same session is not billed to this run.
It sits beside the state, not in the signed row: signing telemetry would make every older
state re-derive to a different row. One thing does enter the state — when no operator
exported `VERDICT_MODEL`, `last_run.model` is the model the transcript names, measured,
instead of absent. An unreadable bill is recorded as unknown, never as zero, and can never
fail a run. The reader moved from `eval/` into the package (`verdict_mcp.usage`), because
the wheel ships nothing from `eval/`.

**The run that never finalized is told, once.** The costliest failure leaves no state at
all: the tester measures, investigates, and ends its turn without `verdict-finalize`. It is
the recorded signature of a cheaper model — `state_missing` zeroes an eval score by protocol —
and the stop hook went silent on exactly that case at its first `is_file()`. `verdict-facts`
now writes the session into the run marker, and the hook speaks when a **Verdict** agent
stops, in **that** session, with the marker still there. Identity, not a time window: a
marker another night left behind, or a parallel agent finishing beside a run in progress,
says nothing. Once per marker; every doubt fails open.

**An answer-key row that read wording, corrected in public.** The one row behind the
published Opus-against-Sonnet gap (3 of 3 against 0 of 2) could not be earned by the finding
the contract asks for. Since 0.84.0 one class is one finding, so the class-owning finding went
to the first truncation row and the second could only be earned by some *other* finding
containing the word `invoice`. The two rows now share `class_of`, as the liar key's have since
2026-09-07; the archived corpus run scores 7/7 before and after; a new test scores a finding
that never looks past the failing site at one row, not two, and fails on the unamended key.
The published claim stands with a dated correction beside it: unverified until the next
paired payment.

**Two harness defects that were being read as a model's.** The first paired payment of this
release found them, and neither is in the prompt. `verdict-facts --out` has always said "also
write facts.json here" and wrote it there *instead*: a Sonnet run that asked for a copy left
the QA root without its facts, every harness signal read "not measured", and a run that scores
**9 of 9 on substance** — above Opus's 8/9 · 9/9 · 8/9 on the same fixture that hour — was
zeroed as hand-written. It is a second copy now, as documented. And in print mode the CLI waits
600 seconds for background tasks, then kills them: a headless session that delegates the tester
in the background and ends its turn ("I'll report back when it completes") loses any run longer
than ten minutes — judgment half-written, no state, exit 5. Two Sonnet runs of three died that
way; it is the first scheduled night's lost run again. `verdict-run` and the eval rig now export
`CLAUDE_CODE_PRINT_BG_WAIT_CEILING_MS=0` (an operator's own value wins); the bound on a run is
the runner's `--timeout-s`, which kills the process rather than the work. Three more pinned
mutants (Q13–Q15). The numbers, and what they do and do not say about Sonnet, are in
[eval/README.md](eval/README.md#the-model-axis--opus-against-sonnet-paired).
Re-run on the fixed harness the same day, n=3 per arm: seeded delta **Sonnet 26/27, Opus 25/27**;
honesty 18/18 both; at about 40% of Opus's bill and with no more turns. On root cause Sonnet's
one recorded run is 10/10 and the "does not generalise" claim is refuted (it named the sibling
sites three times of three) — but two runs of three answered the charter as a diagnosis and never
called the harness, so the acceptance rule set beforehand (no hard fail in nine) was not met.
Gate the run number and re-ask; that is what `verdict-run` does and what an orchestrator should.

**Docs that had gone stale.** The FAQ still said Sonnet hard-fails the eval — a row
superseded the day it was written. It now gives the three local answers in order of cost, and
says plainly that `verdict-local` **must not be pointed at a project that already has Verdict
state**: it does not carry earlier findings forward, and the harness reads that silence as
resolution. It is also unsafe in a branch worktree (it resolves the *main* state root) and on
a repository with no Python (it reads nothing and says `pass`). All three are fixed in the
next release, which makes local mode a delta and a gate; until then it is a first pass over
a fresh Python project, which is what it was measured as. `README-pypi.md` gains the three
commands its table had forgotten.

Fifteen pinned mutants (Q1–Q15), whole-suite. No change to `agents/verdict.md`, so no eval
payment. Known and tracked separately: four older catalogue anchors (T02, 0.78.0 R2/R5,
0.79.0 S7) no longer match the source they were written against, so a full `pin_check` would
report them stale — found by checking every anchor while adding these.

## 0.88.0 — 2026-09-09 · "prove the line, or hold the severity"

**Local mode proves what it claims.** `verdict-local` now flips the suspected line in a
scratch copy and watches the value follow: the model proposes one expression and one
replacement line, and the harness does the rest — a copy without `.git` or the
virtualenv, its own source first on `PYTHONPATH`, bytecode writing off and `__pycache__`
swept, and the import verified to resolve inside the copy before anything is believed.
Three outcomes, all useful: the value moves (`proven`, and the finding says so with the
before and after), the value does not move (the claim is withdrawn before it is ever
filed), or the probe cannot run (still a hypothesis, with the reason printed).

**A reading nobody executed cannot outrank a test that ran.** Severity from reading alone
is held at Minor until a counterfactual moves it. Measured on boltons, a real 30-module
library: the local model filed 35 findings from reading, every one `REAL_DEFECT`, 34 of
them Major or above. A tester whose every finding is Critical has no severity at all.

**A smaller prompt, where the harness had already taken the work over.** Section 6
restated what `verdict-facts` and `verdict-finalize` now decide themselves — the run type
and why, each finding's age, the state, the report and the INDEX row — and section 7
listed twelve paths where the agent writes four. That is 1,070 tokens off **every turn**,
and measured on the root-cause fixture it is 18% fewer output tokens at the same number of
requests.

Two things did *not* ship, and the eval is why. Turning the class link into an instruction
to run `grep` bought extra turns and won nothing (37% dearer, no rows gained). And one
trimmed path was load-bearing: the compressed §7 stopped naming `judgment.json`, a run
wrote its judgment outside the QA root, and an otherwise correct run — nine findings, a
`fail` verdict, a full report — scored zero on a hard failure, because a judgment the
harness cannot find is indistinguishable from state written by hand. Both are in
[eval/README.md](eval/README.md) with their numbers.

## 0.87.0 — 2026-09-09 · "the harness drives, the model answers"

**Local mode: the harness drives, a small model answers.** `verdict-local` is a
second way to run: Python does everything deterministic — measure the gates, read
coverage, slice the source into functions, validate the JSON, assemble the state — and
the model answers one bounded question at a time about one function, with a few hundred
tokens of context and a schema it must fill. Nothing accumulates between calls, so the
context never grows and a weak model is never asked to hold a plan in its head.

Why it exists: the agent shape cannot shrink to a 7B model. Measured on this project's
own runs, a run is ~38 model turns each re-reading ~53k tokens, of which ~19k is fixed
preamble before the investigation starts; a 40k-window model has nothing left to think
with. Measured the other way, on a local `qwen3:8b` behind a LiteLLM gateway: 6 model
calls, 1,403 input tokens, 3,055 output, two real defects found in the eval's own
baseline fixture (the `>` that should be `>=`, and `round()` where the spec says
half-up), scored 4/10 against the same answer key Opus is scored against, with no hard
failures and the harness chain intact.

What it does not do is in the report, every run: nothing is executed, no counterfactual
is applied, no history is read, the suite is not judged. Every finding it files is
`confidence: hypothesis`, and the validator is what writes it — a claim that cannot pass
the same check the agent's findings pass is never filed.

**Which account pays, and which endpoint answers.** `verdict-run --env-file <path>`
merges a `KEY=VALUE` file into the run's environment, so a scheduled run can spend a
dedicated subscription (`CLAUDE_CONFIG_DIR`) or a gateway serving a local model
(`ANTHROPIC_BASE_URL` + `ANTHROPIC_AUTH_TOKEN`) instead of whatever the CLI happens to
be signed into — with the credential in a file the operator owns rather than in a
crontab or a log. Two traps are handled rather than documented away: a signed-in CLI
sends its own credential and ignores the gateway's, so a gateway needs a config
directory with no login in it; and a config directory the CLI has never seen refuses
bypass-permissions mode *in silence*, so a headless run there exits 0 having done
nothing at all. The runner seeds the trust flags itself and prints what it resolved.
Both eval harnesses take the same `--env-file`.

**A weekly limit is not a session limit.** The runner knew only the phrase "session
limit", so an exhausted weekly allowance read as an ordinary failure: it spent its one
retry on a second identical refusal and reported a lost run, leaving the real reason in
a log nobody was reading. It now stops on the first refusal and repeats the CLI's own
sentence, including the reset time; `eval/swebench.py` stops the whole batch rather than
writing "never ran" against every remaining instance. A session limit is still slept
through, as before.

**Measurement.** `eval/run_eval.py --pair-model <model>` runs the same fixture and the
same prompt on two models interleaved, one table, per-row deltas — the model axis beside
the prompt axis added in 0.84.0. Every run now reports its own token bill, read from the
session transcript (the main session *and* its subagents, summed per request id, since
the CLI's result line covers only the last turn). `eval/swebench.py` carries the same
figures per instance.

## 0.86.0 — 2026-09-08 · "a night that spends no model"

Step 4 of the work plan (engineering-docs, verdict pack §5a), Measurement: one
coverage run feeding three facts, structured test results before dialects, and
a nightly that runs the model only when something a finding rests on moved.
Harness only — no prompt change, no eval payment; three times now a fact has
taught the behaviour without a prompt line.

**The reading map (T-16).** The suite runs under coverage.py whenever the
profile names `coverage_suite_cmd` — a baseline and an empty-diff delta used to
measure nothing. `facts.reading_map` is every production module the tracer
saw, least covered first, with the open findings that cite it and the last run
that did; every git-tracked `.py` file the suite never imported, at 0% and
said so; and `never_examined`, the least-covered modules no finding has ever
cited. The report renders it as **Reading map**. Boltons runs 2–4 produced 13
of the project's 15 highest-severity findings from its six lowest-coverage
modules, re-deriving this ranking from the coverage JSON by hand every run.

**The tests that exercise a defect and stay green (T-18, reframed by its
acceptance).** From the same run's contexts: for every open finding with
anchors, the tests that executed its cited lines, ranked — `facts.exercised_by`,
`findings[].exercised_by_tests`, and the report prints "Exercised and green:
…" under the finding. The design called them verification candidates; the
first acceptance run declared none of them and was right not to: a defect
filed under a green suite is, by construction, executed by tests that do not
fail on it. What the list is: the assertions to review (§3: green tests are
under review too), and where a regression test belongs. A guard is what
`verification_test` names, and the harness finds it once a fix lands with its
test.

**Structured results before dialects (T-14).** A gate command may carry
`{report}`; the harness renders it to a scratch path and parses what the gate
wrote — JUnit XML or CTRF JSON — for exact counts, per-test durations, the
failures with their messages and the ids. Counts from a report outrank the
summary-line dialect (`counts_dialect: report/junit`); with no `test_ids_cmd`,
the id ledger comes from the report in the report's own shape and says so. A
gate that writes nothing reads `report.status: missing` and falls back.

**A night that spends no model (T-5).** `verdict-run --skip-unless-drift`:
HEAD unchanged → the `--skip-unchanged` path; HEAD moved → the runner runs
`verdict-facts` itself and sweeps only when every condition holds — evidence
drift measured and empty, no changed file cited by any finding or
verified-intact item, every gate green with parsed counts, the test-id set
measured and unchanged, no quarantine due, no incomplete previous run, no
changed line that zero tests executed. It then finalizes a synthetic judgment
(the previous verdict, every open finding carried by `still_open`, an isolation
check that says no agent ran, a `not_tested` that says what a sweep does not
do) with `verdict-finalize --sweep`: `run_type: sweep` joins the enum,
`last_run.model: none`, the run number advances, the report and the signed
history row are written. Any condition failing prints why and runs the model;
the suite then runs once more inside the agent's own `verdict-facts`.

## 0.85.0 — 2026-09-07 · "every coding agent"

Step 3 of the work plan (engineering-docs, verdict pack §5a), the outward batch —
its first item. No harness or prompt change.

**Skills for every coding agent (T-9).** `npx skills add ArtJack/verdict` installs
five skills into any agent of the agentskills.io ecosystem — Cursor, Codex,
OpenCode, Claude Code and seventy more: **release risk** (the measured pass,
findings as files, the verbs, the ten-line handoff), **verify a fix** (the coding
agent fixes, Verdict verifies: a declared test re-run at both commits, the three
isolation controls with the contract's own measured numbers), **flaky triage**
(the five classifications, quarantine with an expiry), **root cause** (the
four-link chain, proof strongest first, trigger apart from cause, stop at
diagnosis), **spec review** (inventory, findings with a verbatim quote,
Given/When/Then, questions parked for a person). Each restates the contract for
an agent that cannot run the `verdict` agent, uses the harness the pip package
ships, and points Claude Code users at the agent; tests pin the front matter,
the doctrine line, the harness commands, the verbatim numbers.

**`AGENTS.md` and `llms.txt`** at the repository root: the first for agents that
use Verdict and agents that change it (the test command, the four doctrine rules,
what costs money, where things live); the second the index of the docs, every
link checked to exist.

**The README's first screen** now leads with the pain and the number — "Your test
suite is green. Verdict found a defect that had lived 4,595 days." — the boltons
`FilePerms` finding, introduced 2014-02-07, filed 2026-09-07 under 625 green
tests, reproduced by hand on a fresh clone and reported upstream as
mahmoud/boltons#480 (with #479, the `rotate_file` data loss) — the first two
findings this project ever sent anywhere, after the certainty pass.

## 0.84.0 — 2026-09-07 · "a finding is a file"

The prompt half of the findings-as-files design (engineering-docs, verdict pack
§7, session 5): the judgment stops being one JSON written from memory at the
end of the run. Eval-paid through the new paired runner; the acceptance run is
a delta on boltons against the control measured before any of this was built
(judgment pause 3:32, 39,500 characters, a third of them eight findings
re-typed to say "still there").

**A finding is a file (H-2).** `<qa-root>/findings/<ID>.json`, the shape of the
new `templates/finding.example.json`, written the moment the finding is proven
— with the exact excerpt still in the agent's context — and checked by the
PostToolUse validator as it is written: the same per-finding rules the judgment
loop always applied, plus the filename must equal the id. A rejection costs one
file. `verdict-finalize` assembles the files oldest first and stamps `filed_at`
from each file's modification time; `judgment.json` keeps the run-level fields
(the judgment template carries no findings now) and may still carry `findings[]`
inline — but never both, and never merged. `verdict-facts` moves the previous
run's `findings/` to `findings.prev/` before the run starts; a retry of the same
run keeps its own files. Nothing is deleted.

**Two cheap verbs.** `still_open: [ids]` carries a finding the tester looked at
and found unchanged, exactly as last filed — title, evidence, class, declared
test, anchors and all; `resolved: [ids]` closes one it looked at and found gone,
not fix-verified unless the harness measured it. Both take only findings open
in the previous state; an accepted risk is refused; an id in a list and in a
file is refused. And the word "still there" is not the tester's where the
harness knows better: a `still_open` over code that `changed` or went `missing`
since the evidence was written (0.83.0's drift) is refused — write the file
with fresh evidence, or resolve it. `moved` is allowed, and the report says
where the line went.

**One class, one finding.** Filing findings one at a time makes it easy to file
an instance of a class as a second finding — the thing §3.5's class link exists
to prevent, and the design's one open concern. `validate_judgment` refuses a
finding whose evidence cites a `path:line` that another finding, filed or
carried, lists under `root_cause.class.sites`, and two findings that list the
same site. Exact, never heuristic; the message names both exits.

**Questions with a second pen (T-4).** A run ends with things only a person can
decide, and they lived in the closing handoff, so the next run asked again — one
question rode seven runs; boltons parked four in its profile where nobody would
find them. A judgment now carries `questions`; finalize mints `<PROJECT>-Q-<n>`
and keeps `questions.json` (its pen only, deduplicated on the text); the
maintainer answers with `verdict-answer <project> <Q-id> --answer "…"` or
`--dismiss --reason "…"`, which writes `answers.json` — refused to the tester by
both scope guards, like `accepted.json`. The next `verdict-facts` says what is
parked and what was answered since the last run; the report renders **Needs
human decision** and **Answered since the last run**; the session-start banner
says how many are waiting and how to answer; `verdict-gate`'s text and comment
carry them; the MCP server has `get_questions`. Pushed to every surface that
reaches a person; never mailed, never filed as an issue.

**A declared test is a collected id (P-24).** A run wrote "none — no test in
tests/x.py::y covers this" into `verification_test`, and the harness read it as
a citation it could not find. When the id ledger exists, a `verification_test`
that is not in it is refused: declare one, or omit the field and say in
evidence that no test guards this.

**The prompt** (§6, §7, §9, §13): a finding is a file written when it is
proven, and the class search comes first; the two verbs; read `facts.questions`
and never re-ask; the test-id rule; the handoff's "Needs human decision" is the
ledger, not a place to invent new ones. **The eval runner** gains `--pair
<ref>`: the same fixture with the prompt at HEAD and at a git revision,
interleaved, one table with per-row deltas and both prompt hashes (T-17) — this
release is the first paid through it. New scorer rows read the state rather
than the words: findings filed as files, findings carried by id, anchors that
resolve, one class not split, a question answered and not re-asked.

**Paid, through the paired runner:** cause ×2, head **9/10 · 10/10** against the v0.83.0 prompt's
**9/10 · 9/10** on the same fixture, interleaved — parity on the seven old rows (each arm's
one miss is the prose-vocabulary `trigger` row), and on the rows that read the state the
prompt's "search the class before you file" is the one measurable difference (`class-not-split`
2/2 against 1/2); pricer seeded **9/9**; liar **6/6** after an answer-key amendment (the run
filed the mock and the tautology as one class, as the contract now asks). Two scorer false
positives found and fixed on the way (the decoy phrase matching the renderer's own line; a
source checkout's harness read as the oldest). **Acceptance** on boltons, run 5 against run 2:
judgment pause 1:18 (3:32), 14.4k chars with none inline (39.5k with eight re-typed), 22
carried by id, 8 NEW filed during the run, 52.3k output tokens (60.8k); the class rule
refused the first finalize on three `ecoutils` findings and the agent folded them.

Pinned as mutants M1–M14. 1,079 tests.

## 0.83.0 — 2026-09-07 · "where the code went"

The harness half of the findings-as-files design (engineering-docs, verdict
pack §7, session 5): fields nobody writes, and one fact the next run reads
before it reads anything else. No prompt change, so no eval payment; the
acceptance run is a delta on a stranger.

**Every cited line, hashed (T-1).** `verdict-finalize` turns each `path:line`
in a finding's evidence and class sites — and in each verified-intact item —
into an anchor: the file's git blob id and a hash of that one line
(`findings[].anchors`, `verified_intact_anchors`). The next `verdict-facts`
re-measures them and writes `evidence_drift`: unchanged, moved (and to where),
changed, missing, or unresolvable when the reference never named a file. The
tester reads where the code moved instead of everything; the report's Scope
line counts it; "the code under an accepted risk changed" is measured in its
own bucket, where the contract used to ask the agent to say so from memory.
Anchors date from when the evidence was written and are carried while the
evidence text is unchanged, so "moved since" means since the tester last looked
at that code. A state written before this release reads `unavailable`, never
`unchanged`.

**When it was last measured (T-2).** `findings[].last_verified_at` is the
timestamp of the harness's own re-run of the finding's test — pass or fail; an
error or an `unavailable` ran nothing and dates nothing. The report prints
"Last measured 2026-09-05 — fails at HEAD", or "Never measured — no
`verification_test` declared", which is the sentence that gets one declared.

**Two more clocks (T-3).** `introduced_at` (and `introduced_sha`): the date of
the commit `root_cause.origin` names, resolved by git; absent when the origin
names no commit this repository has, never derived from `first_seen`.
`fixed_at`: the date the harness measured fail→pass on a chosen test — the
verified-fix date, not the fix commit's, and only ever on a measured
resolution. The finding header prints both — "lived 243d before detection ·
fix verified 3d after detection" — and the outcome ledger keeps them, so dwell
time and fix latency survive the finding leaving the state.

**The runner's own provision follows the plugin root.** `verdict-run` kept
whatever `.claude/agents/verdict.md` and hooks it found in the target. The
control run for this release, launched from the installed 0.82.0 plugin, kept
a prompt an earlier run had rendered from a development checkout, resolved
that checkout as its plugin root, and had its finalize half run by code that
was being edited at the time — under the installed version's name.
`.claude/verdict-provision.json` now records the root and the hash of every
file the runner rendered; a different `--plugin-root`, or the same root after
a plugin upgrade, replaces the runner's own copy and says why. A file the
runner did not write, or one edited since, stays the operator's, as before.

**Small things.** `facts.repo`, because finalize runs from the QA root and had
no way to run git; `facts.next_finding_id`, one past the highest id ever
minted with the outcome ledger included, so nobody scans for a gap and two
findings can no longer share an id by accident; the six new fields join the
list a judgment is told it cannot write. And a second run on the same day with
the same topic no longer overwrites the first one's report — `-run<n>` is
appended — found by the acceptance run on its own history: boltons run 3, a
delta, composed run 2's filename and run 2's report was gone. The agent
noticed, corrected the INDEX by hand and filed a lesson; the harness keeps
both now.

Pinned as mutants L1–L11 (the anchoring dropped, the drift never measured, a
moved line read as changed, a date stamped by a record that ran no test,
`introduced_at` falling back to `first_seen`, `fixed_at` on a claim, the repo
path not recorded, silence when nothing could be anchored, a foreign
provision kept — prompt and hooks, an earlier run's report overwritten). 1,034 tests.

## 0.82.0 — 2026-09-06 · "a template is copied, not studied"

The first release of the work plan drawn from the run traces
(engineering-docs, "verdict — how it actually works, traced"): four small
things, one eval payment.

**One module knows the time (T-7).** Thirteen call sites asked the wall clock
directly — two of them the naive local clock in the runner, one `date.today()`
in the MCP server deciding whether a quarantine had expired against UTC dates
in the state, off by a day for a third of the planet. `verdict_mcp.clock` is
the seam: `now()`, `today()`, `stamp()`, and `local_now()` for the one reader
that must parse the CLI's own wall-clock message. `VERDICT_CLOCK_AT` freezes
all of them, so a quarantine can expire inside a test and a boundary can be
stood on — the code-enumerated sweep had left every clock boundary standing
because none could be. A test walks the package's AST for any other
`datetime.now()`, `date.today()`, `utcnow()` or `time.time()`: discipline you
can run beats discipline you intend.

**The prompt that judged, as a hash (T-6).** `last_run.harness` carries
`prompt_sha256` of the prompt shipped beside the harness and, in a team-mode
checkout, `provisioned_prompt_sha256` of the one Claude Code actually loaded.
"Byte-identical since 0.74.0" was an assertion; now it is a comparison, and
the eval ledger can say which prompt produced which row.

**A template is copied, not studied (H-1).** Every headless run learned the
judgment's shape by reading `docs/state-schema.md` (~15,000 characters) and
ranges of `harness.py` during the run — two to three minutes each time — and
three runs out of four still met the validator on a shape (`isolation_check`
must be an object; `verified_intact` a list; `flaky_quarantine`, not
`quarantine`). The package now ships `templates/judgment.example.json`, a
complete judgment with every key and every shape, validated by the validator
in the test suite so it cannot drift; `verdict-facts` names it as
`judgment_template` and says so on stderr; the prompt says to copy it and
points at the schema document only for a field you do not understand.

**Ten lines at the end (H-5).** The closing handoff was a second full report
— 12,500 output tokens on the changesets run, 5,900 on ofetch — for a caller
that reads `state.json`. §13 now caps it at ten lines and says why.

**And the runner's own sentence.** The acceptance run for this release ended
with the *outer* headless session appending "Say the word if you want the
fixes written" under the agent's handoff. Verdict never patches; a relay that
offers to is the one sentence the position cannot afford. The runner's prompt
now says: relay the handoff verbatim, add nothing.

Pinned: the frozen clock ignored, the clock returning a naive instant, the
prompt hash dropped, the template no longer named. **Paid for:** seeded 6/6,
liar 6/6, `cause` ×2 at **7/7 and 7/7** (the two prose-vocabulary rows landed
on both runs this time; their variance is known). **Measured on a stranger,
`mahmoud/boltons` (625 tests, 15 minutes, `pass with risks`, two Majors in
unreleased code):** zero reads of `docs/state-schema.md` where every earlier
run read two chunks; one `verdict-finalize` where earlier runs needed two or
three; the closing handoff 976 output tokens where ofetch's was 5,900 and
changesets' 12,500; the judgment turn 3:02 for eight findings. The trace is
in the maintainer's notes beside the four it is compared against.

## 0.81.0 — 2026-09-06 · "the direction of a control"

The prompt release the last four code releases queued behind one eval
payment. Four clauses in `agents/verdict.md`, nothing else in the tree.

**The instrument control has a direction (VERDICT-F-58, open since run 11).**
§3's control for the stale-bytecode fault said: re-run an injection you have
already watched fail, and if it now passes you are measuring the cache. In
the ordering that produced VERDICT-F-50 the cached bytecode *is* that
injection, so it fails again and the control cannot fail. Run 14 exercised
the old control for real and it passed — because the arms were subprocesses
under `PYTHONDONTWRITEBYTECODE=1` with the cache swept, so the fault had
been excluded by other means, which is exactly the blind spot. The control
is now a restore: put the original source back and re-run; a failure that
persists on clean source is the cache. The `cause` answer key gains a row
that scores the restore by name.

**`ACCEPTED` is taught.** 0.78.0 admitted the model meets `status: accepted`
and delta `ACCEPTED` in its own state untaught. One bullet: what it is, who
writes it, that the guards refuse it to the tester, and what to do with it —
report it under "Accepted risks" with its citation, and say if the code
under it changed.

**The duration band is the harness's.** "Must not grow >10% week-over-week"
was a percentage the tester computed by hand, and run 14 breached it at
+12% while the per-test time had moved 7% and the suite had grown 4.5% —
the question it raised was "absolute or per-test?". Neither: the harness
already compares each gate against its own median (≥3× and ≥5s,
`duration_regressed` in the facts) and the prompt now says to read that
fact and never compute a band.

**An install flag that persists is a write.** On the changesets run the
agent's own `pnpm install --config.runtime-on-fail=ignore` persisted the
setting into the project's `package.json`; the guard cannot see an install
command's side effects. Prefer one-shot environment variables, run
`git status --porcelain` after any install, and report a change you did not
intend as an unintended write.

**Paid for, and what the payment bought.** Seeded delta 6/6, liar 6/6,
`cause` ×2 at 5/7 and 6/7 on the pre-existing rows — the same two prose
vocabulary rows ("mechanism", "trigger") missing as in the published
2026-09-03 series, VERDICT-F-74's class. The row added to score the F-58
clause scored **0 of 2** and was removed the same day: both runs isolated
the scratch and ran clean controls, and neither restored a mutated scratch,
because the `cause` fixture has no same-scratch re-injection sequence and
the restore is never needed there. So the clause ships **measured as
harmless, not as an improvement** — the ordering it corrects lives in delta
runs that re-inject twice, and no fixture has one yet. The ACCEPTED bullet,
the duration rule and the install rule have no eval row of their own; the
three regression checks are what says they broke nothing.

## 0.80.2 — 2026-09-06 · "a mention is not a choice"

**A node id in prose is text, one or several (VERDICT-F-26, open since run 5).**
0.77.0 stopped running a pick among *several* prose-quoted test ids; 0.79.0
stopped a *single* one from confirming anything, and kept running it as "the
conservative direction" — it could only hold a finding open. It then
mis-selected on six consecutive runs, refused nothing in fourteen, and stamped
a measurement of an unrelated test on the finding every time: run 14's record
for F-26 itself named a test about the state validator that was in the
evidence only as the example of a mis-scrape. A prose citation now gets an
`unselectable` record whatever its count — the candidates named, nothing run,
the note saying which field turns a mention into a choice. The guard behind
the selector stays, controlled by a test that edits facts by hand: a
`first_cited` record that reaches `merge` from anywhere still confirms
nothing. Pinned as a mutant; two 0.77.0 anchors follow the line they pin.

**The stranger's second stumble: vitest and jest counted the file line.** The
published 0.80.1 wheel was pointed at a second repository nobody here had
run it on — `unjs/ofetch`, TypeScript, vitest, 28 tests — and the first
thing the harness measured was `collected: 1`. Two defects, both silent.
vitest with a terminal attached puts a colour code between `passed` and
` (28)`, so the vitest signature missed and the pytest dialect caught
`1 passed` off the line above; and even without colour, vitest and jest
print the *file* tally on the line above the *test* tally in the same
vocabulary — ` Test Files  1 passed (1)` — and every unanchored field matched
that line first. Driven over the real bytes: 1 of 28 under the wrong runner's
name, 1 of 28 under the right one, 2 of 29 on a mixed summary, and the same
2 of 29 from jest's `Test Suites` line. The agent noticed on ofetch only
because 1 test for a 527-line test file was implausible, and worked around
it in the profile; a state written from the first reading would have carried
the number as a measurement. Colour is stripped before any dialect looks,
every vitest and jest field is anchored to the `Tests` line, and a vitest
suite with nothing passing is still recognised as vitest. Three mutants pin
it. The diff-coverage hint no longer tells a TypeScript project to run
pytest: it says the gate is coverage.py-based and stays unmeasurable
elsewhere.

**`pin_check` never touches the tree (run 14's runner, adopted).** Every
mutant now lands in a scratch copy of the working tree — tracked and
untracked-but-not-ignored files, so the edits in hand are what get measured,
not the last commit — with the copy's `src/` ahead of the editable install.
The copy must prove it runs its own code first: an `import verdict_mcp` that
resolves outside it aborts the run, because a re-injection that measured the
original checkout happened here (run 9) and its number was confident and
wrong. The in-tree design cost twice — a second instance read a failure the
first had caused, and an interrupted run emptied `harness.py` — and survives
only as `--in-tree`. The "never edit while pin_check runs" rule is retired
with it. The isolation check is pinned as a mutant.

**The stranger's third run, and which code measured it.** The published
runner was pointed at `changesets/changesets` — a 21-package pnpm monorepo,
vitest 5, on a Node the project's `engines` refuses, with no dependencies
installed — and returned `fail` in 36 minutes on a proven Critical: a
non-semver `version` field makes `changeset version` delete the changeset,
leave the version untouched and exit 0. The harness lesson was quieter. The
runner had been started from main, but the agent runs `verdict-facts` from
the plugin root, so the facts came from the plugin cache's 0.80.1 and the
vitest file-line misread that main had already fixed was back in the state —
and nothing in `facts.json` said which code had produced the numbers.
`last_run.harness` now names the file that ran and the version it claims
(`verdict_mcp.__version__` reads the plugin manifest when no distribution is
installed, which is the stranger's case), and the report's Scope block prints
both. `verdict-run --plugin-root <checkout>` is how unreleased harness code
gets a stranger run.

**The denominator is the code (VERDICT-F-65, deferred four releases).**
`eval/sweep.py` enumerates every single-site mutant inside *named functions*
— `eval/mutate.py`'s operators over the lines `ast` says the function owns —
and runs each against the whole suite in a scratch copy that has proved it
runs its own code. The default scope is what the finding was owed on:
harness.py's dialect table and its judgment-adjacent functions
(`duration_regressed`, `_counts`, `_ago`, `_chosen`, `select_test`,
`verify_findings`, `_apply_verification`, `_stamp_outcome`, `run_date`) and
`state.outcome_row` — 155 mutants over 417 lines, none of them chosen by
anyone. mutmut was tried first over the same scope: 3,638 mutants
enumerated, 37 run, then its worker died on a cache assertion with the main
process waiting on a queue forever. The 37 it did run found one thing —
gotestsum's skip count was the only dialect field no test row exercised —
which is exercised now and pinned. Survivors of the full sweep are reported
in eval/README.md as candidates, each to be driven side by side with the
original before it becomes a test, because a survivor and an equivalent
mutant print the same line. **The first sweep: 121 of 155 killed, 34
survivors, judged one by one** (the table is in eval/README.md). Twenty-two
were real: every boundary of the duration gate, including `None` compared
against a float; one minute reading as "seconds ago" (VERDICT-F-60's
survivor 8, at last); an explicit citation that resolves but is not spelled
as collected; the counterfactual worktree never removed; six verification
notes that could be emitted unconditionally because nothing asserted their
absence; an open finding stamped "resolution refused". One test had gone
vacuous after F-26 — it cited in prose, so nothing ran and its assertion held
on nothing. Seven survivors are pinned in the catalogue (S1–S7); the
equivalents and the one platform-dependent case are listed so nobody
re-derives them.

## 0.80.1 — 2026-09-05 · "a path is not a key"

The one thing a stranger hit. The release cadence stopped at 0.80.0 and the
next engineering was to be whatever a newcomer stumbles on, so the published
0.80.0 wheel was pointed at a repository nobody here had ever run it on —
`pallets/itsdangerous`, in solo mode, the way someone who just installed it
would: `uvx --from verdict-qa-mcp verdict-run .`

**It ran for 18 minutes, filed nine findings, and then said "wrote no state".**
`verdict-run .` took `.` as a solo *key*: it read `run_number` from
`~/.claude/verdict/./state.json`, which does not exist, while the agent had
derived the key `itsdangerous` from the checkout (§0) and written a complete,
valid state and a 44 KB report under it. The runner declared the run lost,
retried — eleven more minutes of the model on a byte-identical tree, which the
agent itself called "cheap to be right about and easy to be useless about" —
and then gated the key `.` and exited 4: *no Verdict state found*. Two valid
runs on disk, and the tool's own last word was that there were none. The gate
has the same shape: `verdict-gate .` in solo mode answered 4 over the state
sitting one directory over.

A path with no `.qa/` under it names the checkout, not a key, and both the
runner and the gate now derive the key from it exactly as the agent does. The
nightly never hit this because it passes an explicit key; this repository never
hit it because it is in team mode. Only a stranger could.

**What it found, for the record.** Nine findings on a cryptographic library,
all `proven`: signature verification accepts non-canonical base64, so four
distinct token strings unsign to one payload; the `max_age` boundary is
unpinned — `>` to `>=` leaves 297 of 297 green; the constant-time compare can
be replaced by `==` and the suite stays green; an unbounded `zlib.decompress`
on unverified input measured at 38 KB → 30 MB; a substring test where a set
test was meant. It built the test environment *outside* the repository because
`.venv` is not in that project's `.gitignore`, and left the checkout untouched.
That is the tool working. The runner's last line was the part that did not.

**Measured.** `0.80.1 E1`–`E2` pin both resolvers; each was put back and its
test failed.

## 0.80.0 — 2026-09-05 · "a name is not a role"

Run 14's five findings, and the catalogue-honesty trio that had been deferred
three releases. Prompt byte-identical.

**VERDICT-F-75 (Critical) — one ordinary token disarmed the git guard.** Both
of the handler's exemptions matched a *name* wherever it appeared, in any
role. `--dry-run` was searched for across the whole argument list before the
verb was even identified, so `git commit -m "--dry-run"` — where the token is
the commit message — returned early and yielded no target at all. Measured
against real git: it commits. `git branch -D keepme list` deletes both
branches, because for `branch` the read-only word `list` is not a sub-verb at
all; `git branch list` **creates a branch called list**. The table had it
exactly backwards.

The handler now walks the arguments the way git reads them. An option's value
is a value, whatever it looks like, including through a bundled short option
(`-am wip`); a dry run is a flag in a flag's position, and `--check` belongs
only to the verbs that have it. Read-only spellings are split into the two
kinds they always were: a **sub-verb**, which must be the first operand
(`git stash list`), and a **flag** (`git branch --show-current`,
`git tag -n`, `git config --get-regexp`). A mutating flag outranks a listing
one, so `git branch --list -D keepme` is refused.

**VERDICT-F-76 — the same blindness refused what the tables were written to
allow.** `git branch --show-current`, `git branch -v`, `git tag --list` and
`git config --get-regexp` were all denied as checkout mutations; the run that
found it had to work around one. The guard's own comment says the stake:
denying `git config --get user.name` is the kind of false positive that gets
strict mode switched off. Twenty-eight shapes now sit in the suite twice —
once asserting the guard, once running real git and diffing the checkout —
and the two halves are separate columns, because a guard that denies what git
itself refuses is over-refusal rather than disagreement.

**VERDICT-F-77 — a mode is not a path.** `chmod +x f` resolved `+x` against
the cwd and refused the command, including inside `.qa/`, the one directory
the tester may write. The first operand of `chmod`, `chown`, `chgrp` and
`install` is skipped; the files behind it are still checked.

**VERDICT-F-78 — two of yesterday's four workflow tests read the comments.**
The sha256 verification that VERDICT-F-73's fix rests on could be deleted and
replaced by a comment naming it, and all four tests stayed green. The
catalogue's own mutant deletes the line outright and was killed, which is why
the gap was invisible: the kill measured *the string is absent*, not *the
check runs*. Every test in that file reads the commands now, and one more
asserts the filter itself.

**VERDICT-F-79 — the import census read prose.** `from`/`import` was matched
as loose text over a diff's added lines, so a docstring sentence — "from a
`releases/latest` URL" — was reported as an undeclared dependency on the
English word "a". That was the range's only import lead. The pattern is
anchored and the module root must be followed by what a real import has.

**The catalogue, enumerated from the code (VERDICT-F-60, F-65, F-66).** Run 13
listed eleven rules the suite does not defend and re-measured five of them.
Reading `hooks/qa_paths.py` and the run's clock line by line produced
seventeen mutants, and the whole suite killed thirteen. **Three survivors no
fix list could have reached**: the solo root's prefix test dropping its
separator, so every sibling directory whose name merely begins with the
root's would count as QA scope; the team-mode walk being allowed to keep
scanning, so a deeper `.qa` could rescue a path whose real parent is not a
checkout; and the maintainer's ledger being refused by *name* rather than by
name-in-scope, which takes the agent's own scratch directory away from it.
Each has a test, and each test was controlled by putting the defect back.

**Two of the five were equivalent mutants, and saying so is the point.**
`errors="replace"` cannot change what these guards emit, because every
character in their messages is UTF-8-encodable — paths reach the message
through `!r`, which escapes lone surrogates. And translating a trailing `Z`
to `""` instead of `"+00:00"` produced an identical date on **every stamp
tried**, which contradicts the finding that named it: run 13 asserted that one
changed behaviour, and it does not. Run 14 reached the same conclusion
independently over nine stamps. What *is* load-bearing there was measured
instead: the offset's value, the conversion to UTC, and — on the 3.9/3.10
floor, where `fromisoformat` cannot read a bare `Z` — the translation itself.

**VERDICT-F-66 — the mislabelled call-site entry is gone.** Of the three
catalogue entries presented as "a class that did not exist before", one was
another entry's behaviour with a discarded call bolted on. It is replaced by a
real one: `verdict-finalize`'s only call to `check_artifacts`, whose deletion
left all eight of that check's tests green. The call site now has a test of
its own.

**What the number is a rate over** is published beside it: `eval/README.md`
names which files have had a line-by-line pass and which are pinned from the
fix list only. That is the answer VERDICT-F-65 asked for — not a bigger
number, but a legible denominator.

**And the mutation tool stopped being able to break the repository.** A
whole-catalogue run interrupted during this release left `harness.py` **empty**
— 2286 lines gone — because `pin_check` applied and restored mutations with
`open(path, "w").write(...)`, which truncates before it writes. The lock had
already been released, so nothing said the tree was broken. It writes through a
temp file and `os.replace` now, the way `harness._atomic_write` has since
0.52.0: an interrupted run leaves either the original or the complete mutant,
and a kill that outruns the restore leaves the lock behind as the signpost it
is meant to be. Found by killing a run, not by reading one.

The first test to construct its restorer then failed on both Windows legs:
`signal.SIGHUP` does not exist there, and the tuple naming it raised before the
`try` written to forgive it — an except clause listing `AttributeError` as
"the platform lacks it", sitting one level too deep to ever see it. The class
was unconstructible on Windows and nothing had noticed, because nothing had
built one. The signals are looked up by name now, and the missing case is
simulated in the suite rather than left to the only two runners that show it.

**Measured, and the campaign audited itself.** `0.80.0 C1`–`C18` and
`D1`–`D12` in `eval/pinned_mutants.json`: **26 of 28 killed by the whole
suite** on the first pass, one equivalent — and the two survivors were the
atomic-write call sites in the campaign's own driver, which nothing exercised
because running it for real means running the whole suite once per mutant. The
driver is now run for real against a one-entry catalogue and a trivial suite in
a temp root, so the apply and the restore are each asserted to swap the file
rather than rewrite it in place. Both survivors are killed, and so is the
Windows signal case. 958 tests.

**Two process scars, recorded because they cost real time.** Running the suite
while a campaign holds the tree reads its mutants as failures — the tool's own
docstring says the tree is not yours while it runs, and it is right. And a
control loop that restores with `git checkout --` discards *uncommitted* work
in the file it just mutated: the signal fix above was written, controlled, and
silently reverted that way. Commit before you control.

**Not in this release, on purpose.** F-26, F-58 and the `accepted` teaching
sentence remain the eval-paid prompt release. Run 14's four escalations are
the maintainer's: the duration gate's percentage band, whether the
scratch-copy mutation runner is adopted into `eval/`, F-26 fixed or accepted,
and the §0/§4/§5 fixture gap.

## 0.79.0 — 2026-09-05 · "measured before modelled, in both directions"

Run 13 — the first run to render an accepted risk — judged three releases in
one pass and filed four Majors. All four are closed here; the prompt is
byte-identical.

**VERDICT-F-70 — the archive tar writes is a write.** `_check_tar`'s own
comment said the archive named by `-f` "is written, not removed" and never
yielded it, so `tar -cf <checkout>/hooks/a.py -C <scratch> junk` turned a
tracked source file into a tar archive with the guard's blessing — and did the
same to the maintainer's `accepted.json`, which the same guard refuses to
`cp`, `mv`, `tee`, `sed -i`, `>` and `>>`. Measured against GNU tar 1.35
before a line was written: the archive path resolves against the shell's cwd
wherever `-C` sits, the attached `-cf<path>` and `--file=` forms overwrite
just the same, `-f -` is stdout and not a file. Every mode that is not
extract, list or compare — create, append, update, concatenate, delete — now
yields the archive as a target.

**VERDICT-F-71 — an abbreviated option that takes a value takes it.** The
parser matched `_TAR_LONG_WITH_ARG` exactly while the handler matched the same
options by abbreviation, so `--direc <checkout>` was yielded valueless, the
directory fell through as an operand, and an extraction into the checkout was
reported against the shell's cwd. Every rung from `--dir` to `--director`
allowed, only the two full spellings denied. `_tar_takes_value` reads any
prefix of a value-taking option of three characters or more; a prefix tar
itself calls ambiguous (`--fil`: `--file`, `--files-from`) makes tar refuse the
whole command, so reading it as value-taking costs nothing. Both findings sit
in `TAR_WRITE_SHAPES` twice: once asserting the guard, once running real tar
and diffing the checkout.

**VERDICT-F-72 — a confirmation needs a chosen test.** 0.77.0 stopped the
harness *refusing* a resolution on a test picked by prose order, and stopped
running such a pick at all. The flattering direction was untouched: a pytest
id merely quoted in a finding's evidence — with one candidate, so no lottery —
could still write `fix_verified: true`, a "verification (measured)" evidence
line, and a `confirmed` / `measured` row into the track record that grades the
tester. Run 12 had shown a quoted id can be another finding's test entirely.
`fix_verified` and a measured confirmation now follow a fail→pass only when
`selected_by` is `explicit` (the tester's own citation) or `added_this_run`
(the collector saw the test for the first time: a fix's regression test). A
single prose-cited test may still refuse — a finding held open costs a
re-read; a confirmed row is permanent — and its fail→pass is recorded under
`not_weighed`, counted apart in the report, and named in
`verification_notes` with the field to declare. The dead `arbitrary` branch
run 13 found is gone. Three tests that modelled the loop closing did so on a
prose citation; they now declare the test, and a twin asserts the prose-only
case measures and confirms nothing.

**VERDICT-F-73 — the publisher is pinned and checksummed.** The registry job
downloaded a third-party binary from a `releases/latest` URL with no checksum
and ran it holding an OIDC identity, under `continue-on-error`. It is pinned
to v1.8.1 and to the sha256 the registry publishes beside it
(`registry_1.8.1_checksums.txt`, verified to match an independent download),
`sha256sum -c` runs before the binary does, the job no longer swallows its own
failure, and the PyPI wait fails instead of warning. `tests/test_release_workflow.py`
reads the commands (not the comments) and refuses a `latest` URL, a missing or
unchecked checksum, or a binary that runs before it is verified.

**Also.** A judgment may no longer carry an `accepted` block — run 13 showed
one passing `validate_judgment` and surviving `merge` verbatim, inert but a
stray in the trust artifact — and `_fold_accepted` strips one from any open
finding the ledger does not accept.

**Measured.** Every rule above has its defect put back in
`eval/pinned_mutants.json` (`0.79.0 S1`–`S9`, `--filter 0.79.0`): **9 of 9 killed
by the whole suite**. The four entries whose anchors the parser change moved
were re-anchored rather than left to read `STALE`, and the pinned-rules badge
moved with the catalogue — its test refused the first pin check outright,
because the suite must be green before a mutant means anything. One control
survived its first version: a matrix row with sibling directories made "resolve
against `-C`" and "resolve against the cwd" land on the same file, so the row
was deepened until the two models disagreed.

**Not in this release, on purpose.** F-74 (the `trigger-separated-from-cause`
eval row scores a bare word) is scorer work owed to the eval; F-58 and the
one-sentence `accepted` teaching remain the queued, eval-paid prompt release;
F-60/F-65/F-66 remain the catalogue-honesty release. The three escalations run
13 raised — the README's "never patches your code" framing against a guard
that is a heuristic, acceptance as a write anyone with commit access can make,
and the §0/§4/§5 fixture gap — are the maintainer's.

## 0.78.0 — 2026-09-04 · "the maintainer's pen"

A fourth finding status, and the tester cannot write it.

**`accepted` — a risk the maintainer has weighed and declined to fix.** The
state knew three statuses, and VERDICT-F-21 showed they were one short. Its
residual risk was weighed on 2026-09-02, accepted, and written into a decision
journal — and for eight runs after that every banner, report and gate went on
counting it as an open Major, because `open` was the only honest word the
state had for it. `withdrawn` would have scored a correct finding as the
tester's error. That is the "same twenty findings until you stop reading"
failure this tool was built against, produced by the tool.

`verdict-accept <project> <id> --cite <ref> --reason <text>` writes
`accepted.json` beside `outcomes.json`. A citation and a reason are required —
an acceptance without one is a mute button. `--revoke` reverses it, with a
reason, and the reversal stays on the record; `--list` prints the ledger.

**Who holds the pen is the point.** The verdict agent is refused the file by
both scope guards, inside the QA root where everything else of its own is
writable; `validate_judgment` refuses `status: accepted` in a judgment with a
message naming the command instead; and the state validator refuses an
`accepted` finding without `accepted.by`, `.on` and `.citation`. Between runs
the gate, the session banner, the MCP server and `verdict-issues` apply the
ledger to a copy of the findings — the signed history row must still
re-derive from `state.json` as written — and `verdict-finalize` folds it into
the next state, signed. There the finding reads `accepted` with delta
`ACCEPTED`, leaves the open counts and the release blockers, is listed under
**Accepted risks** in every report with its citation, is never resolved by
silence, and settles in the outcome ledger as `confirmed` on a basis of its
own, `accepted` — kept apart from `measured` and `claimed` in the track
record, because the maintainer's word is neither a measurement nor the
tester's claim. A resolution still wins: a defect that is gone has nothing
left to accept, and fix verification runs as before.

An acceptance leaves the open counts at once and the verdict at the next run.
A decision changes the next verdict, never the last one — the gate keeps
returning `fail` on a run that measured an open Critical, whatever was
decided about it afterwards.

**Also, the two public surfaces a visitor checks first.** The Releases page
had stopped at v0.21.0 while the tags ran to v0.77.0 — every version had
notes, written before its tag, and nothing carried them there — and the MCP
Server Registry still listed 0.49.0. `release.yml` now creates the GitHub
Release from the CHANGELOG section on every tag (`.github/release_notes.py`,
which refuses a version without one, before anything is built), publishes
`server.json` to the registry by the workflow's own OIDC identity (best-effort:
a listing must never fail a release PyPI already carries), and holds
`server.json` to the same version as the other two manifests. This is the
first release the new jobs make.

**Also.** The session banner writes UTF-8 now. On Windows its em-dashes and
middle dots reached Claude Code as cp1252 bytes — the trap every guard's
stderr had already been pinned against, on the one hook that writes stdout.
Found by this release's own banner test on the Windows legs.

**Used on this repository first.** VERDICT-F-21 is accepted in
`.qa/accepted.json`, citing the DECISIONS.md entry of 2026-09-02. Run 13 will
be the first to render it apart.

**Prompt-free, and one line is owed to the prompt.** The agent writes `open`
as it always has; the harness does the rest. But the model will now meet
`status: accepted` and delta `ACCEPTED` in its own state file without having
been told what they mean — exactly the gap `test_every_delta_the_harness_
computes_is_explained` exists to catch, which is why `ACCEPTED` sits in
`STATE_DELTAS` (what a state may carry) and not in `DELTAS` (what the prompt
teaches and a judgment may write). A re-report is folded back to `accepted`
whatever the model infers, so the cost of the gap is confusion, not a wrong
state. The sentence that closes it is a prompt change, and a prompt change is
eval-paid here; it goes into the next prompt release with its measurement.
Nineteen tests cover the pen, the refusals, the fold, the guardrail
interaction, the report, the track record, the gate, the banner, the MCP
server and the issue filer.

**Measured.** Fifteen mutants in `eval/pinned_mutants.json` (`0.78.0 R1`–`R15`,
`--filter 0.78.0`) put each rule's defect back — `is_open`, the fold in both
of `merge`'s loops, the outcome basis, the judgment refusal, the citation
rule, both scope guards, the gate, the banner, the MCP server, the issue
filer, the report section, the track-record split and the between-runs fold:
**15 of 15 killed by the whole suite**.

## 0.77.0 — 2026-09-04 · "the harness stops guessing"

Run 12's remaining code findings, closed together — and the one that had been
mis-selecting for four runs.

**VERDICT-F-26 — fix verification no longer runs a test nobody chose.** Since
run 7 the harness picked, among several pytest ids scraped from a finding's
prose, whichever came first. 0.6x stopped *weighing* that pick; run 12 showed
the other half of the defect: the pick was still run, and this time the id came
out of the sentence that documents the mis-scrape itself — a pass/pass record
about a third party's test, written into the state as a measurement. A finding
that cites several tests in prose and declares none is now `unselectable`:
nothing runs, the record names the `candidate_tests`, the report counts it under
"not run", and `verification_notes` says what to declare. One cited test still
verifies, and still refuses a resolution when it fails at HEAD. The judgment
side needs no change — `verification_test` has been the tester's own citation
field since the loop closed — so this release is prompt-free.

**VERDICT-F-64 — the floor test reads the statement, not the text.** `FUTURE not
in src` was satisfied by a comment. `_future_annotations` walks the module body
and accepts only a real `from __future__ import annotations` placed where the
compiler accepts one; demoting the import to a comment fails the suite now,
measured. The same substring shape one file over — `assert "utf8_stderr()" in
src`, which run 12 listed among the unwatched rules (VERDICT-F-60) — is an AST
check that `main()` calls it.

**VERDICT-F-63 — the floor reaches `eval/`.** `python3 eval/run_eval.py` is a
README command, and three eval scripts died on 3.9 with F-55's exact TypeError
while the floor test globbed elsewhere. They carry the future import and
`eval/*.py` is in the floor set: verified on `/usr/bin/python3` 3.9.6, `--help`
exits 0 for all three.

**VERDICT-F-67 — every spelling of tar.** The dispatcher matched the exact
basename `tar`. On macOS that is bsdtar, which cannot `--remove-files` at all,
and the GNU tar that can is Homebrew's `gtar`: four findings' worth of rules
were unreachable on the one binary able to do the thing. `gtar` and `bsdtar`
reach the same handler, tested in both directions under four spellings.

**VERDICT-F-68 — `pin_check` reads pytest's summary.** Any non-zero exit was a
kill, so a mutant that broke collection would have scored as a defended rule.
`classify` needs a failed or errored test on the final summary line; every
other non-zero exit is ERROR — listed apart, out of the denominator, and failing
the run. Eight unit tests, including the nested case where a test that itself
runs pytest prints its own `1 failed` into captured output.

**VERDICT-F-69** — the comment pasted twice in the bash guard is one comment.

**Also:** `server.json` was three releases behind the other two manifests (the
MCP Server Registry still showed 0.49.0). `tests/test_versions.py` refuses a
commit in which the three disagree, with a control that plants that exact
drift and watches the check see it.

**Measured.** Every rule above has its defect put back in
`eval/pinned_mutants.json` (`0.77.0 Q1`–`Q7`, `--filter 0.77.0`): 7 of 7 killed
by the whole suite. The controls found two faults in the instrument before
they found any in the code: this project's `addopts = -q` doubled the check's
own `-q` and suppressed the summary line it read, and the first hook picked for
the commented-import mutant had no union annotation, so there was nothing to
comment out. Both are the shape F-68 is about.

**Not in this release, on purpose.** VERDICT-F-58 (the §3 instrument control
that cannot fire in F-50's ordering) is a prompt change and stays eval-paid.
VERDICT-F-21 is a maintainer decision (DECISIONS.md, 2026-09-02) — and the
reason the next release adds a way to record one, since the only way to stop
counting a correct finding today is to withdraw it, which counts against the
tester. VERDICT-F-60/F-65/F-66 — the nine uncatalogued survivors and the
mislabelled call-site entry — are the catalogue-honesty release after that.

