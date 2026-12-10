"""What a git command writes: the verbs that change the checkout, their read-only
spellings, and the files a read verb can be told to write.

Split out of enforce_bash_scope.py by the structure pass (2026-12-09) as a pure move:
every block below is byte-identical to what it was there. The guard runs as a bare
script, so its parts import each other by bare name, the way it imports qa_paths.
"""
from __future__ import annotations

from bash_scope_paths import _anchor


# git verbs that mutate the working tree, index, refs, or config.
_GIT_MUTATORS = {
    "commit", "push", "checkout", "switch", "restore", "reset", "clean",
    "apply", "am", "rebase", "merge", "revert", "cherry-pick", "rm", "mv",
    "stash", "worktree", "config", "tag", "branch",
    # `pull` is `fetch` plus `merge`: it rewrites the working tree, and its
    # absence here was the widest git-shaped hole left after the 0.44.0 sweep.
    "pull", "submodule", "bisect", "update-ref", "update-index", "gc",
    "prune", "filter-branch", "sparse-checkout", "notes", "replace", "reflog",
    # The siblings the 0.44.0 sweep left out, each one a write to the working
    # tree, the index, the refs or the remotes (K-D-3): `git checkout-index -a
    # -f` and `git read-tree -m -u HEAD` rewrite the working tree outright.
    # `init` and `clone` are here for what they make possible as much as for
    # what they write: a `.git` in a subdirectory turns `<subdir>/.qa/` into a
    # QA root (qa_paths._in_team_qa_root asks only for a `.git` beside it).
    "checkout-index", "read-tree", "add", "mergetool", "fetch", "remote",
    "symbolic-ref", "clone", "init",
}
# What stays out, on purpose: the verbs that write only objects or packs under
# `.git` and never a file, ref or index entry a checkout would show —
# `hash-object -w`, `commit-tree`, `fast-import`, `unpack-objects`, `repack`,
# `pack-refs`, `maintenance`, `fsck --lost-found`, `lfs`.
# Read-only spellings that are a SUB-VERB: the word has to be the first
# operand after the verb. `git stash list` reads; `git branch list` CREATES A
# BRANCH CALLED list — measured, and the reason these two kinds had to be
# split (VERDICT-F-75). Denying `git submodule status` would still be the kind
# of false positive that gets strict mode switched off.
_GIT_READONLY_SUBVERBS = {
    "submodule": {"status", "summary"},
    "bisect": {"log", "view", "visualize", "help"},
    "notes": {"list", "show"},
    "sparse-checkout": {"list", "check-rules"},
    "stash": {"list", "show"},
    "reflog": {"show", "list", "exists"},
    "worktree": {"list"},
    "remote": {"show", "get-url"},
    # git 2.46's spelling of `git config --get` and `--list`. On an older git
    # both are an error (a key needs a section), so neither writes anywhere.
    "config": {"get", "list"},
}
# `git reflog` reads unless told to rewrite the log: its default sub-verb is
# `show`, so `git reflog HEAD` and `git reflog -n 5` name a ref and a count, not
# an action, and both were refused as mutations (T3-9).
_GIT_REFLOG_WRITES = {"expire", "delete", "drop"}
# Verbs whose bare form only reports: `git branch` lists, it does not create.
# `stash`, `gc` and `prune` are deliberately absent — bare, they all act.
# Read-only spellings that are a FLAG. For these verbs a bare operand is a
# name to create, so the word can never earn the exemption: `git branch --list`
# reads, `git branch list` does not. Measured against git 2.x before the model
# was written — the previous table gave `branch` and `tag` the word `list`,
# which is exactly backwards.
_GIT_READONLY_FLAGS = {
    "branch": {"--list", "-l", "--show-current", "-v", "-vv", "--verbose", "-a",
               "--all", "-r", "--remotes", "--contains", "--no-contains",
               "--merged", "--no-merged", "--points-at", "--format", "--sort",
               "--column", "-i", "--ignore-case"},
    "tag": {"--list", "-l", "-n", "--contains", "--no-contains", "--merged",
            "--no-merged", "--points-at", "--format", "--sort", "-i",
            "--ignore-case", "--column"},
    "config": {"--get", "--get-all", "--get-regexp", "--get-urlmatch", "--list",
               "-l", "--show-origin", "--show-scope"},
    "mergetool": {"--tool-help"},
}
# Flags that mutate whatever else is on the line. Present, the exemptions above
# do not apply: `git branch --list -D x` is a deletion with a listing flag on it.
_GIT_MUTATING_FLAGS = {
    "branch": {"-d", "-D", "--delete", "-m", "-M", "--move", "-c", "-C", "--copy",
               "-f", "--force", "-u", "--set-upstream-to", "--unset-upstream",
               "--edit-description"},
    "tag": {"-d", "--delete", "-f", "--force", "-a", "--annotate", "-s",
            "--sign", "-m", "--message", "-F", "--file"},
    "config": {"--unset", "--unset-all", "--replace-all", "--add", "--rename-section",
               "--remove-section", "--edit", "-e"},
    "symbolic-ref": {"-d", "--delete"},
}
# The verbs for which `-n` is `--dry-run`, measured against git 2.50 (`git
# <verb> -h`) rather than assumed: for `commit` it is `--no-verify`, for
# `fetch` `--no-tags`, for `merge` and `pull` `--no-stat`. `git clean -n` was
# refused as a deletion (T3-9).
_GIT_DRY_RUN_N = {"clean", "add", "rm", "mv", "push", "prune", "read-tree"}
# Options whose value is a separate token. Their value is a value, whatever it
# looks like: `git commit -m "--dry-run"` really commits, and the guard read
# that message as a dry-run flag and stood aside (VERDICT-F-75). Deliberately
# short and certain — an option left out is read as boolean, which can only add
# a denial, while one wrongly listed swallows the token behind it.
_GIT_VALUE_OPTS = {"-m", "--message", "-F", "--file", "-C", "--reuse-message",
                   "--reedit-message", "--author", "--date", "--cleanup",
                   "--fixup", "--squash", "-t", "--track", "--onto",
                   "--contains", "--no-contains", "--merged", "--no-merged",
                   "--points-at", "--sort", "--format", "--set-upstream-to",
                   "-b", "-B", "--exec", "--strategy", "-s", "--strategy-option",
                   # `git notes --ref x list`: the ref's name was read as the
                   # sub-verb, and a listing refused as a mutation (T3-9).
                   "--ref"}
# The same, as short letters that can be bundled: `-am wip` is `-a -m wip`.
_GIT_VALUE_SHORTS = set("mFCtbBu")
_GIT_READONLY_BARE = {"branch", "tag", "reflog", "notes", "worktree",
                      "submodule", "bisect", "sparse-checkout", "config", "remote"}
# `git clone`'s options that take a separate value. Its operands decide where
# the new checkout lands, so a value misread as one names the wrong directory.
_GIT_CLONE_OPTS = ("boucj", ("--branch", "--origin", "--upload-pack", "--config", "--jobs",
                             "--depth", "--reference", "--reference-if-able",
                             "--separate-git-dir", "--template", "--filter",
                             "--shallow-since", "--shallow-exclude", "--server-option",
                             "--bundle-uri", "--revision"))
# git global flags that consume the following token as their value. -C and
# --work-tree also re-point the checkout the mutation lands in.
_GIT_TREE_FLAGS = {"-C", "--work-tree"}
_GIT_VALUE_FLAGS = {"-c", "--git-dir", "--namespace", "--exec-path",
                    "--super-prefix", "--config-env", "--attr-source"}


def _git_operands(rest):
    """(flags, operands) after the verb, with option values consumed.

    A token is only a flag if it arrives in a flag's position. Scanning for a
    name in ANY role is what let `git commit -m "--dry-run"` through: the
    message was read as a dry-run flag and the whole authorization decision
    stood aside (VERDICT-F-75). Short options bundle and may carry their value
    attached, exactly as tar's do.
    """
    flags, operands = [], []
    it = iter(rest)
    for t in it:
        if t == "--":
            operands.extend(it)
            break
        if t.startswith("--"):
            name, sep, _ = t.partition("=")
            flags.append(name)
            if not sep and name in _GIT_VALUE_OPTS:
                next(it, None)
        elif t.startswith("-") and len(t) > 1:
            letters = t[1:]
            while letters:
                ch, letters = letters[0], letters[1:]
                flags.append("-" + ch)
                if ch in _GIT_VALUE_SHORTS:
                    if not letters:
                        next(it, None)      # the value is the next token
                    letters = ""            # …or the rest of this one
        else:
            operands.append(t)
    return flags, operands


def _git_outputs(verb, rest, there):
    """The files a READ verb is told to write (K-D-2).

    `git log --output=src/app.py` overwrites a tracked file — measured — and
    the handler returned before it looked, because `log` is in no mutator set.
    Every verb that can print a diff takes `--output`, and that includes `stash
    show` and `reflog show`, whose sub-verbs had earned them a read-only
    exemption: measured on git 2.50, both write the file. `shortlog` and
    `archive` have an `--output` of their own, `format-patch` writes a
    directory of patches, and `bundle create` writes a pack. So the option is
    looked for on every verb, before anything asks whether the verb mutates.
    """
    words = rest[:rest.index("--")] if "--" in rest else rest    # past `--`: pathspecs
    lettered = verb in ("format-patch", "archive")    # the two verbs whose `-o` is an output
    named = False
    for i, tok in enumerate(words):
        name, sep, value = tok.partition("=")
        if len(name) > 2 and ("--output".startswith(name) or (
                verb == "format-patch" and name.startswith("--output")
                and "--output-directory".startswith(name))):
            value = value if sep else "".join(words[i + 1:i + 2])
        elif lettered and tok.startswith("-o") and not tok.startswith("--"):
            name, value = "-o", tok[2:] or "".join(words[i + 1:i + 2])
        else:
            continue
        named = True
        if value:
            yield f"git {verb} {name} (writes the file it names)", _anchor(value, there)
    if verb == "bundle":
        operands = [t for t in words if not t.startswith("-")]
        if operands[:1] == ["create"] and len(operands) > 1:
            yield "git bundle create (writes the bundle)", _anchor(operands[1], there)
    elif verb == "format-patch" and not named and "--stdout" not in words:
        yield "git format-patch (writes its patches where it stands)", there
