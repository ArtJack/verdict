"""What the Bash guard knows about commands, as tables: the mutators and copiers, the
wrappers and runners that start another command, and the shells it reads inside.

Split out of enforce_bash_scope.py by the structure pass (2026-12-09) as a pure move:
every block below is byte-identical to what it was there. The guard runs as a bare
script, so its parts import each other by bare name, the way it imports qa_paths.
"""
from __future__ import annotations

import re


# Commands whose non-flag arguments name files they (may) mutate.
_MUTATORS = {
    "rm", "rmdir", "unlink", "mv", "cp", "install", "touch", "mkdir", "ln",
    "chmod", "chown", "chgrp", "truncate", "shred", "rsync", "tee", "patch",
    # Three that write the file they are handed and were unknown commands, so
    # allowed (K-D-11): `sponge` soaks up stdin and then overwrites its
    # operand, `mkfifo` creates one, `ditto` is macOS's `cp`.
    "sponge", "mkfifo", "ditto",
}
# Of those, the ones that COPY: everything but the last operand is a source it
# only reads. Treating them all as targets refused `cp -a <checkout> <scratch>`
# — the re-injection step the agent contract asks for — in the same words as
# overwriting source, and the guard exists to tell those two apart
# (VERDICT-F-37). `-t/--target-directory` names the destination instead, and
# then every operand really is a source.
_COPIERS = {"cp", "install", "rsync", "ln", "ditto"}
# `mv` is NOT one of them: it writes its destination and *removes* its source.
# Reading it as a copy let `mv <checkout>/hooks/enforce_bash_scope.py /tmp/`
# through — the agent moving the guard itself out of the way — one commit after
# that exact command was denied (VERDICT-F-39). Both ends are targets here.
_MOVERS = {"mv"}
# Mutators whose FIRST operand is a mode, owner or size rather than a path.
# `chmod +x` was denied because `+x` resolved against the cwd (VERDICT-F-77);
# the files after it are the real targets and are still checked.
_MODE_FIRST = {"chmod", "chown", "chgrp", "install"}
_TARGET_FLAGS = ("-t", "--target-directory")
# Options of a generic mutator whose value is the next token, and so not a
# path: (letters, long names). `truncate -s 0 .qa/log` was refused because `0`
# resolved to `<checkout>/0` (T3-9). Read as an option's value rather than
# dropped as "the first operand" the way _MODE_FIRST drops a mode: that would
# let `truncate -s0 FILE` and `truncate --size=0 FILE`, whose size is attached,
# through with FILE unread.
_MUTATOR_VALUE_OPTS = {"truncate": ("sr", ("--size", "--reference")),
                       "mkfifo": ("m", ("--mode",))}


# What a wrapper reads before the command it runs: (letters that take a value,
# long options that take one as the next token, positional words of its own).
# A wrapper's own flags take values too — `sudo -u nobody rm x` left "nobody"
# as the head and the rm went unseen — but which flags is the wrapper's
# business. One set used to serve them all, and `-n` and `-p` were in it:
# booleans to sudo, time and command. So `sudo -n rm f`, `time -p rm f` and
# `command -p rm f` handed `rm` to the flag as its value, the FILE became the
# head, and no mutator was seen at all (K-D-7). An option left out of a row is
# read as a boolean, which can only add a denial; one wrongly listed swallows
# the command.
_WRAPPERS = {
    "env": ("uCPS", ("--unset", "--chdir", "--split-string"), 0),
    "sudo": ("ugCDhpRrTtU", ("--user", "--group", "--chdir", "--host", "--prompt",
                             "--chroot", "--role", "--type", "--other-user",
                             "--close-from", "--command-timeout"), 0),
    "doas": ("uC", (), 0),
    "command": ("", (), 0),
    "builtin": ("", (), 0),
    "nohup": ("", (), 0),
    "time": ("fo", ("--format", "--output"), 0),
    "exec": ("a", (), 0),
    "timeout": ("sk", ("--signal", "--kill-after"), 1),       # then DURATION
    "gtimeout": ("sk", ("--signal", "--kill-after"), 1),
    "nice": ("n", ("--adjustment",), 0),
    "ionice": ("cnpPu", ("--class", "--classdata", "--pid", "--pgid", "--uid"), 0),
    "stdbuf": ("ioe", ("--input", "--output", "--error"), 0),
    "setsid": ("", (), 0),
    "chrt": ("TPD", ("--sched-runtime", "--sched-period", "--sched-deadline"), 1),  # PRIORITY
    "taskset": ("", (), 1),                                   # then MASK, or after -c a LIST
    "caffeinate": ("tw", (), 0),
    # A multi-call binary runs its first operand as the applet: `busybox rm f` is `rm f`.
    "busybox": ("", (), 0),
    "toybox": ("", (), 0),
}
# Runners that start a program out of the project's own environment: (the
# sub-commands that run something — () when the runner itself does — then value
# letters and value longs, as above). A formatter is rarely typed bare: `uvx
# ruff format`, `npx prettier --write` and `python -m black` are the spellings a
# QA run uses, and this repository's own lint command is `uvx ruff check`. So
# the command behind a runner is read like any other.
_RUNNERS = {
    "uv": (("run",), "p", ("--python", "--with", "--with-editable", "--with-requirements",
                           "--project", "--package", "--group", "--extra", "--env-file",
                           "--index")),
    "uvx": ((), "p", ("--python", "--from", "--with", "--index")),
    "pipx": (("run",), "", ("--spec", "--python", "--pip-args")),
    "poetry": (("run",), "", ()),
    "pipenv": (("run",), "", ()),
    "pdm": (("run",), "p", ("--project",)),
    "hatch": (("run",), "", ()),
    "npx": ((), "pc", ("--package", "--call")),
    "bunx": ((), "", ()),
    "pnpm": (("exec", "dlx"), "", ()),
    "yarn": (("exec", "dlx"), "", ()),
    "npm": (("exec", "x"), "", ()),
}
_PYTHON = re.compile(r"^(?:python|pypy)[0-9.]*$")


# Shells re-enter the same parser: `bash -c "rm x"` is not opaque the way an
# interpreter's `-c` is, and refusing to look inside it would be a choice.
_SHELLS = {"bash", "sh", "zsh", "dash", "ksh", "ash"}
# A shell's own options that take a separate value. Everything else before the
# script or the command string is a flag.
_SHELL_VALUE_FLAGS = ("-o", "+o", "-O", "+O", "--rcfile", "--init-file")
# How deep a shell inside a shell is followed. It was 3, and four levels of
# `bash -c "sh -c …"` walked out past it (K-D-9). The recursion is bounded by
# the command itself — every level parses a strictly shorter string — so this
# is a ceiling on pathology, not a budget.
_MAX_DEPTH = 8
# Words the shell reads in front of a command without their being part of it.
# `if true; then rm f; fi` handed `then` to the dispatcher as the command's
# name, and `rm` hid behind it as an argument (K-D-9). The condition of an
# `if` or a `while` is a command too.
_PREFIX_WORDS = {"{", "!", "then", "do", "else", "elif", "if", "while", "until"}
