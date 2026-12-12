---
description: "Initialize Verdict for this repo: QA root, project profile, and a baseline run."
argument-hint: "[solo|team] [notes about risk areas, live services, money/data touched]"
---

Use the `verdict` agent to initialize QA for this repository:

`$ARGUMENTS`

Required flow:

1. Resolve the QA root per the agent's §0: `team` → create `<repo>/.qa/` (committed, shared
   baseline); `solo` or unspecified → `$VERDICT_HOME/<project-key>/` (default
   `~/.claude/verdict`), with `<project-key>` derived mechanically per §0 — main-worktree
   basename, never the current directory name. A team root also gets `.qa/.gitignore`, one
   name per line, for what a run leaves there that is not the record: `facts.json`,
   `judgment.json`, `state.json.prev`, `run-in-progress.json`, `findings.prev/`, and
   `usage.jsonl` — the bill, which carries one machine's usage and, for the local tier, the
   gateway's address. If the file is already there, add only the names it lacks and change
   nothing else.
2. Create `profile.md` in the QA root, **starting with the front-matter block** — the
   machine-readable half that `verdict-facts` reads, so no future run has to retype a
   command into a flag:

   ```
   ---
   gates:
     suite: <the project's real test command, from its own Makefile/CI>
   test_ids_cmd: <command printing one test id per line>
   coverage_cmd: <changed-files coverage command, only if such a tool is already present>
   seeded: <comma-separated folders or files that hold defects on purpose, only if there are any>
   ---
   ```

   Omit a key rather than guessing at it: a wrong command measures the wrong thing
   silently, while a missing one is reported as unmeasurable. Then the prose: what this
   project does, what it touches (money, live
   accounts, user data, external services), the isolation check to run before any command,
   commands that are forbidden, the real test/lint/coverage commands from the project's own
   Makefile/CI — including the changed-files coverage command and the mutation-testing
   command when such tools are already present (never install one; absent tools are
   recorded as "unmeasurable") — and known risk areas or incident history from
   `$ARGUMENTS`.
3. Run a **baseline run**: execute the project's own test gates, record suite counts and
   durations, file findings with stable IDs, and write `state.json` and the first report +
   INDEX row.
4. Return: verdict, findings by severity, what was not covered, and the artifact paths.

A baseline run reports no deltas — say so explicitly. Every later run is a delta against
this state.
