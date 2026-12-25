# The project key — normative spec

The project key names a project's QA root (`$VERDICT_HOME/<key>/` in solo mode) and its
`project` field in `state.json`. If the key drifts, the delta memory fragments: two roots
for one repo means every run is a false baseline. This page is the single source of truth;
the agent's §0 carries the recipe, and `verdict_mcp.project_key` (from v0.5.0) is the
reference implementation. If they ever disagree, this document wins.

## Derivation

```bash
key=$(basename "$(git worktree list --porcelain | head -1 | cut -c10-)" | tr 'A-Z' 'a-z')
```

The **main worktree's directory basename, lowercased**. `git worktree list --porcelain`
lists the main worktree first regardless of which linked worktree you run it from;
`cut -c10-` strips the leading `worktree ` prefix. Then:

1. Strip a trailing `.git` (bare repos).
2. Replace every character outside `[a-z0-9._-]` with `-`.
3. If the git command fails (not a repository), fall back to the basename of the project
   directory, lowercased — and say so in the report.

Never append branch names, worktree names, or component names. A sub-scope ("the pricing
module", "the nightly branch") belongs inside the report, not in the key.

## Decision table

| Situation | Key | Why |
|---|---|---|
| Normal repo `/Users/a/Projects/Sales` | `sales` | main worktree basename, lowercased |
| Linked worktree `.../Sales/.claude/worktrees/qa-nightly` | `sales` | porcelain line 1 is the main worktree — the current directory name lies |
| Detached HEAD | unchanged | `git worktree list` does not depend on HEAD; only `last_run.git_branch` records `(detached)` |
| Bare repo `/srv/app.git` | `app` | first porcelain line is the bare path; `.git` suffix stripped |
| Not a git repository | directory basename, lowercased | stated explicitly in the report |
| Submodule | the submodule's own directory name | `git worktree list` runs in the submodule's repo — it is its own project |
| Repo renamed after a baseline exists | the **old** key | recorded key is authoritative (below) |
| `$VERDICT_HOME` set | root = `$VERDICT_HOME/<key>` | agent and MCP server honor the same variable; empty counts as unset, and `~` is the home folder |
| A project in a folder of its checkout, with `.qa/` at the top | team mode, `<top>/.qa/` | the record belongs to the checkout |

## The recorded key is authoritative

Once a QA root exists, derivation only *finds* it — it never overrides it:

- A root already present under the derived key is used as-is.
- If the derived key has no root, but some existing root's `profile.md` names this repo in
  its `Repo-Path:` or `Repo-Remote:` header, that root is used and the mismatch is reported
  (the repo was renamed or moved). The agent never mints a second root for the same repo.
  The commands go by the remote only when the folder in `Repo-Path:` is gone and one root alone
  names that remote: a second clone beside the first is not the project, and a gate on it would
  be saved over the project's own runs. `Repo-Path:` counts when it is a whole path: `.` would be
  whatever folder a command is typed in.
- Two projects may have folders of one name, and so one derived key. The root belongs to the one
  its `profile.md` names; the other gets a folder under another name, made once by hand, and is
  known by its own `Repo-Path:` from then on. The commands that would write in the first one's root
  refuse, and name the folder to make; `verdict-gate` and the session's opening line do not give the
  first one's verdict as the second one's.
- Renaming a key is a human decision. The agent surfaces it under "Needs human decision";
  the migration runbook below is the human's procedure.

For this to work, every `profile.md` starts with a machine-checkable header:

```markdown
# QA Profile — <key>

**Project-Key:** `<key>`
**Repo-Path:** `/absolute/path/to/main/worktree`
**Repo-Remote:** `<git remote get-url origin, or "none">`
```

## One folder for a run

`verdict-run`, `verdict-facts`, `verdict-local`, `verdict-gate` and the session hooks work the
folder out in one place (`record_folder.py`), by the rules above and by what is typed:

| Typed | What is tested | Where the record is |
|---|---|---|
| nothing | `--repo`, else the current folder | by the rules above |
| a name, `verdict-run shop` | `--repo`, else the current folder | `$VERDICT_HOME/shop` |
| a path to a checkout, `verdict-run ~/Projects/shop` | `--repo`, else that checkout | by the rules above |
| a path to a record's folder | `--repo`, else the checkout its `.qa/` is in, else the current folder | that folder |

`verdict-run` prints the folder in its first line and names it to every session it starts:
`VERDICT_QA_ROOT` is the record and `VERDICT_REPO` the checkout, both as whole paths. In such a
session `verdict-facts` without `--qa-root` uses that folder, and `verdict-facts` (exit 2) and
`verdict-finalize` (exit 1) refuse any other for the repository under test, write nothing, and print
the right one. Until 0.97.0 the runner went by the name and the tester by the checkout: with
`verdict-run webshop --repo …/repo` they were two folders, the run was saved in the one the runner
did not read, and the whole check was started again. Another repository is measured wherever a tester
likes, and another worktree of this one may have a scratch folder, for a comparison.

`verdict-run` and `verdict-local` refuse a record that is not this run's to write, before anything is
measured or paid for (exit 2):

- it is about another project on this disk: a `.qa/` is about the checkout it is in, any other record
  about the one its `profile.md` names. A worktree is the same project, and so is a clone or a fork:
  one with the same origin, or with a commit in common. `verdict-facts` refuses this too;
- there is no such folder, and the project has a record with a run in it under another name. Leave the
  name out, or make the folder first when a second record is what you want;
- for a run that starts Claude: it is neither under `$VERDICT_HOME` nor a checkout's `.qa/`, where the
  tester's guards let it write.

`facts.json` says in `project_key_source` where the name came from: `git` or `directory` (derived),
`profile` or `state` (recorded), `folder` (a first run in a folder that was named on purpose).

## Team mode and worktrees

In team mode the QA root is `<repo>/.qa/`, committed with the code. A committed `.qa/`
appears in every worktree of the branch that carries it — state follows the branch. That is
the intended semantics (the baseline travels with the code under review), not a bug. Solo
mode is per-repo, not per-branch, by design: the main-worktree key gives all worktrees of a
repo one shared memory.

A `.qa/` is the record from the moment it is there, before its first run too. When the project has a
record under `$VERDICT_HOME` as well, `verdict-run`, `verdict-local`, `verdict-gate` (still exit 4: the
run it waits for is not there) and the session's opening line name that one, with its last verdict,
until a run is saved in `.qa/`. To go on with it, copy its files into `.qa/` before that.

## Migration runbook (renaming a key)

Example: healing a drifted `sales-main` root whose correct key is `sales`.

1. Confirm no QA run is in flight for the project.
2. Back up the root **outside** the state home (a backup inside `$VERDICT_HOME` would be
   listed as a project itself):
   `cp -a "$VERDICT_HOME/sales-main" ~/.claude/verdict-backups/sales-main-<date>`
3. `mv "$VERDICT_HOME/sales-main" "$VERDICT_HOME/sales"`
4. In `state.json`: set `"project": "sales"`. Do **not** touch finding `id`s, `hash`es, or
   any unknown keys — ID stability outranks cosmetic consistency.
5. In `profile.md`: update the key, and add the `Project-Key:` / `Repo-Path:` /
   `Repo-Remote:` header if missing.
6. Leave historical `reports/INDEX.md` rows as written — history is history. New rows use
   the new key.
7. Verify: `list_projects` shows the new key; `get_verdict("<new>")` resolves;
   `get_verdict("<old>")` returns the unknown-project error listing the new key.
