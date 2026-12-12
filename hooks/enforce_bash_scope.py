#!/usr/bin/env python3
"""Verdict Bash guard (PreToolUse hook) — armed by VERDICT_STRICT, or by the caller.

Closes the obvious Bash write channels — output redirection, `tee`, `sed -i`,
`rm`/`mv`/`cp` and friends, mutating `git` verbs, formatters in their writing
shape — when the target lies outside a QA root. Complements
enforce_write_scope.py, which guards the Write/Edit tools; together they
enforce "read-only on the code under test" at the tool boundary.

Armed in two ways:

  1. VERDICT_STRICT=1: every Bash command of the session is judged, whoever
     issued it. For headless / CI / scheduled QA runs, where the whole session
     IS the QA run.
  2. Otherwise, only when the event names the Verdict agent as its caller
     (`qa_paths.caller_is_verdict`; Claude Code sends `agent_type` with every
     hook input fired inside a subagent). Until 0.90.3 this hook returned
     before it had read the event, so in every interactive session the
     tester's Write and Edit were refused while its `rm`, `sed -i` and
     `git checkout` went through (T0-4). An event that names no agent is the
     user's own shell command and is never judged: write heuristics on those
     would be intolerable.

This is a deny-HEURISTIC, not a sandbox:

  - Unknown commands are ALLOWED — a QA run must be able to run pytest,
    coverage, linters, git reads, and whatever else the project's gates need.
  - Package installs are deliberately not denied: the published eval run
    legitimately provisions pytest out-of-tree.
  - A program that writes through its own code is not seen at all: an
    interpreter (`python3 -c`, `node -e`, `awk '… > f'`), a build step, a
    script the shell reads from a file or a pipe, a function, an alias.
  - A determined command can evade string analysis. OS sandboxing remains the
    real boundary; this guard raises the cost of the *accidental* mutation.

Fail-open rules: malformed hook input exits 0 (a broken hook must never brick
a session), and a command that cannot be parsed is only denied when a deny
pattern is positively visible in the raw string. A target that still contains
an unresolved `$variable` after environment substitution is denied — strict
mode is strict; use literal paths inside the QA root.
"""

# Lazy annotations, so this module IMPORTS on the interpreter it is actually
# invoked with. `hooks.json` and the agent contract both spell it `python3`, and on
# a stock Mac that is /usr/bin/python3 = 3.9, where `str | None` is evaluated at
# function-definition time and raises TypeError. The Bash guard died that way while
# the write guard beside it kept denying, so a strict session looked armed with half
# its controls missing (VERDICT-F-55). `requires-python` binds pip; a plugin is not
# installed by pip.
from __future__ import annotations


import json
import os
import sys

from qa_paths import caller_is_verdict, note_checkout_under_test, utf8_stderr
from bash_scope_copies import _check_copier, _check_ln
from bash_scope_editors import _check_awk, _check_stream_editor
from bash_scope_formatters import _FORMAT_TOOLS, _check_formatter, _python_module
from bash_scope_git import (_GIT_CLONE_OPTS, _GIT_DRY_RUN_N, _GIT_MUTATING_FLAGS, _GIT_MUTATORS,
                            _GIT_READONLY_BARE, _GIT_READONLY_FLAGS, _GIT_READONLY_SUBVERBS,
                            _GIT_REFLOG_WRITES, _GIT_TREE_FLAGS, _GIT_VALUE_FLAGS, _git_operands,
                            _git_outputs)
from bash_scope_lex import (_HEREDOC, _UNKNOWABLE, _Words, _command_string_flag, _getopt,
                            _mask_quoted, _redirect_targets, _tokens, _unquote_nested)
from bash_scope_gitslots import _environment, setting, slot_commands, toplevel
from bash_scope_paths import _SCOPE, _anchor, _is_relative, _target_ok
from bash_scope_pens import _PEN, _PENS, _check_pen, _python_pen
from bash_scope_scripts import awk_found, sed_found
from bash_scope_tables import (_COPIERS, _MAX_DEPTH, _MODE_FIRST, _MOVERS, _MUTATORS,
                               _MUTATOR_VALUE_OPTS, _PYTHON, _RUNNERS, _SHELLS, _SHELL_VALUE_FLAGS,
                               _WRAPPERS)
from bash_scope_tar import _check_tar
from bash_scope_trail import _Trail, _unwrap
from bash_scope_writers import _HANDLERS


def _strict() -> bool:
    return os.environ.get("VERDICT_STRICT", "") not in ("", "0", "false")


def _check_shell(args, cwd, depth):
    """`bash -c "rm x"` is shell inside shell, and this module parses shell:
    declining to look would be a choice, not a limit."""
    trail = _Trail(cwd)
    for what, target in _shell_hits(args, trail, depth):
        # A nested shell does its own `cd`. Its targets leave pinned to the
        # directory it had reached, or the caller reads them against its own.
        yield what, _anchor(target, trail.base)


def _shell_hits(args, trail, depth):
    skip = False
    for i, t in enumerate(args):
        if skip:
            skip = False
            continue
        if _command_string_flag(t) and i + 1 < len(args):
            nested = args[i + 1]
            # _tokens runs shlex with posix=False on Windows (so path
            # backslashes survive), and that mode *keeps* the quotes around a
            # token. Without stripping them the nested command arrived as the
            # single token '"rm f.txt"' and parsed as nothing at all — the
            # recursion worked on POSIX and was dead on Windows.
            nested = _unquote_nested(nested)
            # The nested string's own redirects are found here or nowhere: the
            # outer scan reads a masked view, in which everything between these
            # quotes is text.
            for _sep, seg, seg_view in trail.walk(nested):
                cwd = trail.base
                for target in _redirect_targets(seg, seg_view):
                    yield "output redirection", target
                yield from _check_segment(_tokens(seg), cwd, depth + 1)
            return
        if t in _SHELL_VALUE_FLAGS:
            skip = True
        elif not t.startswith(("-", "+")):
            return          # a script file: what follows are its arguments, not the shell's


def _check_eval(args, cwd, depth):
    """`eval` re-enters the parser with its arguments joined — a shell by
    another name, and this module parses shell.

    It earns its own branch because of how redirects are found now: the outer
    scan reads a masked view, where everything inside `eval "... > file"` is
    quoted text. The raw scan used to catch that by accident; nothing else
    would.
    """
    yield from _check_shell(["-c", " ".join(args)], cwd, depth)


def _check_xargs(head, args, cwd, depth):
    """`xargs CMD` runs CMD on operands that arrive on stdin.

    Those operands cannot be read off the command line, which is the case the
    unresolved-$variable rule refuses. But whether that MATTERS is a question
    about CMD, and it used to be answered by its name: `rm`, `git`, `sed` and
    `perl` were refused whatever they were asked to do, and nothing else was.
    So `git ls-files | xargs git log --` and `xargs sed -n p` were refused —
    reads — while `xargs bash -c 'rm $0'` went through (K-D-6).

    Now CMD is read the way any command is, with the sentinel standing where
    stdin's words will land: after the last argument, or wherever `-I {}` puts
    them. A target that turns out to BE the sentinel is refused; one the
    command line spells out is judged as written.
    """
    values = "jNnLSaI" if head == "parallel" else "adEILnPsJRS"
    options, command = _getopt(args, values, ("--max-args", "--max-procs", "--delimiter",
                                              "--arg-file", "--max-chars", "--jobs"),
                               stop=True)
    if not command:
        return
    slot = "{}" if head == "parallel" else None
    for name, value in options:
        if name in ("-I", "-J") and value:
            slot = value
        elif name in ("-i", "--replace"):
            slot = value or "{}"
    for tok in args[:len(args) - len(command)]:
        if tok.startswith("-i") and len(tok) > 2 and not tok.startswith("--"):
            slot = tok[2:]          # GNU's `-i{}`: the replacement string rides on the flag
    if slot and any(slot in tok for tok in command):
        command = [tok.replace(slot, _UNKNOWABLE) for tok in command]
    else:
        command = command + [_UNKNOWABLE]
    for what, target in _check_segment(command, cwd, depth):
        if _UNKNOWABLE in target:
            yield (f"{head} {what} (targets arrive on stdin and cannot be checked)",
                   _UNKNOWABLE)
        else:
            yield f"{head} {what}", target


def _check_git(args, cwd, depth=0, config=()):
    repo, verb, it, config = cwd, None, iter(args), list(config)
    for t in it:
        # A global flag that takes a value must have that value eaten, or the
        # value becomes the "verb" and every mutator hides behind it:
        # `git -c core.editor=true commit -am x` read as verb
        # "core.editor=true", which is in no mutator set, and passed.
        if t in _GIT_TREE_FLAGS:
            repo = next(it, repo) or repo
        elif t == "-c" or t == "--config-env" or t.startswith("--config-env="):
            config.append(setting(t, it))
        elif t in _GIT_VALUE_FLAGS:
            next(it, None)
        elif t.startswith("--work-tree="):
            repo = t.split("=", 1)[1] or repo
        elif t.startswith("-"):
            continue              # boolean flag, or --flag=value
        else:
            verb = t
            break
    rest = list(it)
    there = _anchor(repo, cwd)
    yield from _check_git_slots(config, verb, rest, there, depth)
    if verb is None or rest[:1] == ["--help"]:
        # `git commit --help` opens the manual, and was refused as a commit
        # (T3-9). Only as the first word after the verb, which is where git
        # itself turns it into `git help <verb>`: further along it can be a
        # value — `git commit -m "--help" -a` really commits, measured.
        return
    yield from _git_outputs(verb, rest, there)
    if verb not in _GIT_MUTATORS:
        return
    if verb in ("clone", "init"):
        # Both make a repository: in the directory they are given, or in the
        # one they stand in. Judged by where it lands, because cloning INTO
        # scratch is how a run gets a copy it may change.
        values = _GIT_CLONE_OPTS if verb == "clone" else (
            "b", ("--template", "--separate-git-dir", "--object-format", "--initial-branch"))
        operands = _getopt(rest, *values)[1]
        where = operands[1:2] if verb == "clone" else operands[:1]
        yield (f"git {verb} (creates a repository)",
               _anchor(where[0], there) if where else repo)
        return
    flags, operands = _git_operands(rest)
    if verb == "submodule" and operands[:1] == ["foreach"]:
        # Runs a command in every submodule. What that command does is its own
        # business, and it is read like any other: `git submodule foreach git
        # status` was refused as a mutation (T3-9).
        command = rest[rest.index("foreach") + 1:]
        while command and command[0] in ("--recursive", "-q", "--quiet"):
            command = command[1:]
        if len(command) == 1:
            yield from _check_shell(["-c", command[0]], there, depth)
        else:
            yield from _check_segment(command, there, depth)
        return
    # A dry run is a flag in a flag's position, and only for the verbs that
    # have one. `--check` belongs to `apply`/`am`; elsewhere git rejects it,
    # and reading it as an exemption made `git push origin main --check` an
    # allowed push-shaped command (VERDICT-F-75).
    #
    # And a dry run can be taken back. git spells the option `--[no-]dry-run`:
    # measured on 2.50, `git clean -n --no-dry-run -f` deletes, and so does the
    # abbreviation `--no-dry`. Either one anywhere on the line and this is not
    # a dry run, whatever else it says.
    if not any(len(f) > 5 and "--no-dry-run".startswith(f) for f in flags):
        if "--dry-run" in flags or ("--check" in flags and verb in ("apply", "am")):
            return
        if "-n" in flags and verb in _GIT_DRY_RUN_N:
            return
    mutating = _GIT_MUTATING_FLAGS.get(verb, set())
    if not any(f in mutating for f in flags):
        # A sub-verb exemption must be the FIRST operand: `git stash list`
        # reads, and `git stash push list` does not.
        if operands and operands[0] in _GIT_READONLY_SUBVERBS.get(verb, set()):
            return
        readonly = _GIT_READONLY_FLAGS.get(verb, set())
        if readonly and any(f in readonly for f in flags):
            return                # `git branch --show-current`, `git tag -n`
        if not operands and verb in _GIT_READONLY_BARE:
            return                # `git branch`, `git tag`: listings
        if verb == "config" and len(operands) <= 1:
            return                # `git config user.name` reads; a value writes
        if verb == "symbolic-ref" and len(operands) <= 1:
            return                # `git symbolic-ref HEAD` reads; a second name writes
        if verb == "reflog" and operands[0] not in _GIT_REFLOG_WRITES:
            return                # `git reflog HEAD`, `git reflog -n 5`: the default is `show`
    yield f"git {verb} (mutates the checkout)", repo


def _check_find(args, cwd, depth=0):
    """Which paths does this find command delete, write, or hand to a command
    that does?

    `-delete` aside, this used to ask one question: is the word after `-exec`
    a known mutator? So `find src -exec sed -i s/a/b/ {} \\;` went through —
    measured, it rewrote the file — and with it `-exec sh -c …`, `-ok`, which
    is `-exec` with a prompt, and `-fprint FILE`, which writes a file without
    running anything (K-D-6). The command after `-exec` is a simple command
    and is read as one. Where it names `{}`, the file is whatever find
    matched: somewhere under its starting points.
    """
    i = 0
    while i < len(args) and (args[i] in ("-H", "-L", "-P", "-E", "-X", "-d", "-s", "-x")
                             or args[i].startswith("-O")):
        i += 1                      # find's own options come before its starting points
    roots = []
    while i < len(args) and not args[i].startswith(("-", "(", "!")):
        roots.append(args[i])
        i += 1
    roots = roots or [cwd]
    expr = args[i:]
    j = 0
    while j < len(expr):
        tok = expr[j]
        if tok == "-delete":
            for root in roots:
                yield "find -delete", root
        elif tok in ("-fprint", "-fprint0", "-fprintf", "-fls") and j + 1 < len(expr):
            j += 1
            yield f"find {tok} (writes the file it names)", expr[j]
        elif tok in ("-exec", "-execdir", "-ok", "-okdir"):
            end = j + 1
            while end < len(expr) and expr[end] not in (";", "+"):
                end += 1
            beside = tok in ("-execdir", "-okdir")      # runs in each match's own directory
            for what, target in _check_segment(expr[j + 1:end], cwd, depth):
                if "{}" in target or (beside and _is_relative(target)):
                    for root in roots:
                        yield f"find {tok} {what}", root
                else:
                    yield f"find {tok} {what}", target
            j = end
        j += 1


def _check_git_slots(config, verb, rest, there, depth):
    """The commands git takes from this line's settings, environment and options — a `!`
    alias, an external diff, a pager (bash_scope_gitslots) — judged as the commands they
    are, from the top of the working tree, where git runs them."""
    for what, kind, payload in slot_commands(config, verb, rest):
        if kind == "hidden" or depth >= _MAX_DEPTH:
            yield what, _UNKNOWABLE
        elif kind == "git":
            yield from _check_git(payload, there, depth + 1, config)
        else:
            yield from _nested_shell(what, payload, toplevel(there), depth)


def _check_script_text(found, cwd, depth):
    """The files a sed or awk script on the line writes and the commands it runs
    (bash_scope_scripts), judged as the writes and the commands they are."""
    for what, kind, payload in found:
        if kind == "write":
            yield what, payload
        elif kind == "hidden" or depth >= _MAX_DEPTH:
            yield what, _UNKNOWABLE
        else:
            yield from _nested_shell(what, payload, cwd, depth)


def _nested_shell(what, payload, cwd, depth):
    """`payload` judged as the script of the shell that the command `what` names starts."""
    saved = dict(_SCOPE)    # a nested shell starts a scope of its own; this line's stays
    try:
        for found, target in _check_shell(["-c", payload], cwd, depth + 1):
            yield f"{what}: {found}", target
    finally:
        _SCOPE.clear()
        _SCOPE.update(saved)


def _check_wrapper(head, args, cwd, depth):
    """`sudo -n rm f`, `timeout 5 rm f`, `env -C src rm f`: the command behind
    a wrapper is a simple command, read in the directory the wrapper runs it
    in."""
    there, env = cwd, {}
    while True:
        stood = there
        command, there, writes = _unwrap(head, args, there)
        env.update(getattr(command, "env", {}))
        for what, target in writes:
            yield what, (target if stood == cwd else _anchor(target, stood))
        head = os.path.basename(command[0]) if command else ""
        if head not in _WRAPPERS:
            break                   # `sudo env nice timeout 5 …`: walked, not recursed into
        args = command[1:]
    for what, target in _check_segment(_Words(command, env), there, depth):
        yield what, (target if there == cwd else _anchor(target, there))


def _check_runner(head, args, cwd, depth):
    """`uvx ruff format`, `npx prettier --write`, `poetry run black .`: the
    program a runner starts, read as if it had been typed bare. A runner's
    other sub-commands (`uv pip install`, `npm test`) run nothing this guard
    can read, and pass."""
    verbs, shorts, longs = _RUNNERS[head]
    if verbs:
        i = 0
        while i < len(args) and args[i].startswith("-"):
            i += 1
        if i >= len(args) or args[i] not in verbs:
            return
        args = args[i + 1:]
    options, command = _getopt(args, shorts, longs, stop=True)
    values = dict(options)
    call = head == "npx" and (values.get("-c") or values.get("--call"))
    if call:
        yield from _check_shell(["-c", call], cwd, depth)
    elif command:
        # `ruff@0.6.9`, `@biomejs/biome@1.9`: a package, by the name it runs under.
        name = os.path.basename(command[0])
        yield from _check_segment([name.split("@", 1)[0] or name] + command[1:], cwd, depth)


def _command_behind(words, command, cwd, depth):
    """What `script` and `flock` run: the words after their file, or a `-c STRING`."""
    if not command and words[:1] == ["-c"] and len(words) > 1:
        command = words[1]
    if command:
        yield from _check_shell(["-c", command], cwd, depth)
    else:
        yield from _check_segment(words, cwd, depth)


def _check_script(args, cwd, depth):
    """`script FILE CMD…` records a session into FILE, and runs CMD.

    It was listed with the wrappers, whose arguments are all options: FILE was
    read as the command, and the command behind it not at all. So `script -q
    src/app.py pytest` wrote the file and `script -q /dev/null rm src/app.py`
    removed one (K-D-7). util-linux spells the command `-c STRING` instead.
    """
    options, words = _getopt(args, "FtcTOIBmEo",
                             ("--command", "--log-out", "--log-in", "--log-io", "--log-timing",
                              "--logging-format", "--echo", "--output-limit"), stop=True)
    values = dict(options)
    for name in ("-O", "--log-out", "-I", "--log-in", "-B", "--log-io", "-T", "--log-timing"):
        if values.get(name):
            yield f"script {name} (writes its log)", values[name]
    yield "script (writes the typescript)", words[0] if words else "typescript"
    yield from _command_behind(words[1:], values.get("-c") or values.get("--command"),
                               cwd, depth)


def _check_flock(args, cwd, depth):
    """`flock FILE CMD…` creates FILE if it is not there, and runs CMD."""
    options, words = _getopt(args, "wEc", ("--timeout", "--conflict-exit-code", "--command"),
                             stop=True)
    values = dict(options)
    if not words:
        return
    if not words[0].isdigit():      # a number is a descriptor that is already open
        yield "flock (creates its lock file)", words[0]
    yield from _command_behind(words[1:], values.get("-c") or values.get("--command"),
                               cwd, depth)


def _check_segment(toks, cwd, depth=0):
    """Yield (description, candidate-target) pairs for one simple command.

    A dispatcher: each command family reads its own arguments, because the
    combined form outgrew the complexity budget once wrappers, nested shells
    and six more git verbs went in — and a guard nobody can follow is one
    nobody extends.
    """
    if not toks:
        return
    if getattr(toks, "env", None):
        # `GIT_PAGER=… git log`: what is assigned in front of a command is the environment
        # it, and every command it starts, runs with.
        with _environment(toks.env):
            yield from _check_segment(list(toks), cwd, depth)
        return
    head = os.path.basename(toks[0])
    args = toks[1:]
    if head == _HEREDOC:
        # A heredoc body fed to a shell: the walker hands it over as a script.
        if depth < _MAX_DEPTH:
            yield from _check_shell(["-c", args[0]], cwd, depth)
    elif head in _SHELLS and depth < _MAX_DEPTH:
        yield from _check_shell(args, cwd, depth)
    elif head == "eval" and depth < _MAX_DEPTH:
        yield from _check_eval(args, cwd, depth)
    elif head in _WRAPPERS:
        yield from _check_wrapper(head, args, cwd, depth)
    elif head in _RUNNERS:
        yield from _check_runner(head, args, cwd, depth)
    elif head in _PENS:
        yield from _check_pen(head, args)
    elif head == "verdict-issues":
        # Posting findings to a tracker leaves the machine under the maintainer's
        # name. The dry run reads; `--create` is the maintainer's to run.
        if "--create" in args:
            yield "verdict-issues --create (the maintainer's pen)", _PEN
    elif head == "ln":
        yield from _check_ln(args, cwd)
    elif _PYTHON.match(head):
        pen = _python_pen(args)
        if pen:
            yield from _check_pen(pen, args)
        module = _python_module(args)
        if module and module[0] in _FORMAT_TOOLS:
            yield from _check_formatter(module[0], module[1:], cwd)
    elif head in ("xargs", "parallel"):
        yield from _check_xargs(head, args, cwd, depth)
    elif head == "dd":
        for t in args:
            if t.startswith("of="):
                yield "dd of=", t[3:]
    elif head in ("sed", "gsed", "perl"):
        yield from _check_stream_editor(head, args)
        if head != "perl":
            yield from _check_script_text(sed_found(head, args), cwd, depth)
    elif head == "git":
        yield from _check_git(args, cwd, depth)
    elif head in ("awk", "gawk", "mawk", "nawk"):
        yield from _check_awk(args)
        yield from _check_script_text(awk_found(head, args), cwd, depth)
    elif head in ("tar", "gtar", "bsdtar"):
        # By every name it is installed under. On macOS `/usr/bin/tar` is
        # bsdtar, which cannot `--remove-files` at all, and the GNU tar that
        # can is Homebrew's `gtar` — a name the exact match never read, so on
        # the one binary able to do the thing no tar rule fired (VERDICT-F-67).
        yield from _check_tar(args, cwd)
    elif head == "find":
        yield from _check_find(args, cwd, depth)
    elif head == "script":
        yield from _check_script(args, cwd, depth)
    elif head == "flock":
        yield from _check_flock(args, cwd, depth)
    elif head in _HANDLERS:
        yield from _HANDLERS[head](head, args, cwd)
    elif head in _FORMAT_TOOLS:
        yield from _check_formatter(head, args, cwd)
    elif head in _COPIERS or head in _MOVERS:
        # rsync only removes sources when told to; asked to, it is a move.
        moves = head in _MOVERS or "--remove-source-files" in args
        yield from _check_copier(head, args, moves=moves)
    elif head in _MUTATORS:
        # The first operand of some mutators is not a path: `chmod +x f` names
        # a mode, `chown user f` an owner, `truncate -s 0 f` a size. Resolved
        # as a path it became `<checkout>/+x` and the guard refused a chmod
        # inside the QA root it exists to permit (VERDICT-F-77).
        operands = _getopt(args, *_MUTATOR_VALUE_OPTS.get(head, ("", ())))[1]
        if head in _MODE_FIRST and operands and not any(a.startswith("--reference=") for a in args):
            operands = operands[1:]     # under `--reference=FILE` there is no mode to drop
        for t in operands:
            yield head, t


def main() -> int:
    utf8_stderr()
    try:
        data = json.load(sys.stdin)
        command = (data.get("tool_input") or {}).get("command", "")
    except Exception:
        return 0  # fail open: never brick the session on malformed input
    strict = _strict()
    if not (strict or caller_is_verdict(data)):
        # Nobody's QA run. The same event fires for the user's own shell
        # commands, which name no agent, and for every other agent's; write
        # heuristics on those would be intolerable. This used to be decided
        # before the event was read, on VERDICT_STRICT alone — so an
        # interactive session's tester was never guarded at all (T0-4).
        return 0
    if not isinstance(command, str) or not command:
        return 0
    if "\x00" in command:
        # bash drops a NUL and runs what is left; every path function here raises on
        # one. `echo x > src/app.py\u0000` crashed the guard — exit 1, "the hook
        # broke" — and the write went through. Nothing a QA run types carries a NUL.
        sys.stderr.write(
            "verdict bash guard: this command line carries a NUL byte, which the shell "
            "drops and this guard cannot read past — retype it without one.\n")
        return 2
    cwd = data.get("cwd")
    if not isinstance(cwd, str) or not cwd:
        cwd = os.getcwd()
    note_checkout_under_test({**data, "cwd": cwd})

    view, balanced = _mask_quoted(command)
    # An unbalanced command is scanned twice: once as the shell would read it,
    # and once as raw text, so a deny pattern behind an unclosed quote is still
    # positively visible. Both passes only ever add denials.
    denials = []
    armed = "VERDICT_STRICT" if strict else "the caller is the verdict agent"
    try:
        for scan in ([view] if balanced else [view, command]):
            trail = _Trail(cwd)
            for _separator, segment, seg_view in trail.walk(command, scan):
                here = trail.base
                for target in _redirect_targets(segment, seg_view):
                    ok, resolved = _target_ok(target, here)
                    if not ok:
                        denials.append(("output redirection", resolved))
                for what, target in _check_segment(_tokens(segment, seg_view), here):
                    ok, resolved = _target_ok(target, here)
                    if not ok:
                        denials.append((what, resolved))
    except RecursionError:
        # `xargs xargs xargs …`, several hundred deep: each level is read by
        # the one before it, and Python runs out of stack first. Not malformed
        # hook input, which fails open — a command built so that it cannot be
        # read, which an interpreter's own exit 1 would have waved through.
        sys.stderr.write(
            f"verdict bash guard ({armed}): this command is nested too deeply to be "
            "read, so whether it writes outside the QA root cannot be told — "
            "run it in smaller steps.\n")
        return 2
    except Exception as exc:  # noqa: BLE001 — the reason is the next comment
        # The same rule for any other failure while a well-formed event's command
        # is being read. Malformed hook input fails open, above, before the guard
        # is armed; from here on the guard IS armed, and an uncaught exception is
        # exit 1 — which the platform reads as a broken hook and lets the command
        # run. A parser bug must cost the tester a retyped command, never the
        # checkout a write nobody judged (found on this guard's own new rule,
        # 0.90.3: a sentinel joined into a path).
        sys.stderr.write(
            f"verdict bash guard ({armed}): this command could not be read "
            f"({type(exc).__name__}), so whether it writes outside the QA root cannot "
            "be told — run it in simpler steps.\n")
        return 2

    if not denials:
        return 0
    what, resolved = denials[0]
    if resolved.startswith("the maintainer's ledger"):
        sys.stderr.write(
            f"verdict bash guard ({armed}): `{what.split(' ', 1)[0]}` is the maintainer's "
            "pen. It records the maintainer's decision about the tester's findings and "
            "questions, and a tester that could run it would be grading its own paper. "
            "Read a ledger with `--list`; put a question for the maintainer in "
            "judgment.json.\n")
        return 2
    sys.stderr.write(
        f"verdict bash guard ({armed}): {what} targets {resolved!r}, "
        "outside the QA root. A QA run may only write inside a .qa/ "
        "directory, $VERDICT_HOME (default ~/.claude/verdict), /dev/*, or scratch "
        "under a temp dir — but not a git checkout sitting in one. Findings "
        "are reported, never patched in place.\n"
    )
    return 2  # block the tool call and show Claude the reason


if __name__ == "__main__":
    sys.exit(main())
