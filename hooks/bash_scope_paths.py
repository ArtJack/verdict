"""Where a write lands, and whether the Bash guard lets it: `$VAR`, `$PWD` and `~`
expanded, links resolved, the QA root and scratch allowed, a checkout under scratch
and the maintainer's ledger refused.

Split out of enforce_bash_scope.py by the structure pass (2026-12-09) as a pure move:
every block below is byte-identical to what it was there. The guard runs as a bare
script, so its parts import each other by bare name, the way it imports qa_paths.
"""
from __future__ import annotations

import os
import tempfile

from qa_paths import is_allowed_path, is_maintainer_file, maintainer_pen
from bash_scope_lex import _PWD, _UNKNOWABLE, _VAR
from bash_scope_pens import _PEN


# Targets that are not paths. They pass through every resolver untouched: joined to a
# directory, `\x00pen` became a path with a NUL in it and `realpath` raised — exit 1,
# which Claude Code reads as "the hook broke", not as a refusal.
_SENTINELS = (_UNKNOWABLE, _PEN)


# What the command itself assigned before the segment in hand: `S=.qa/scratch; mkdir -p
# $S`. The walker resets it per command and records a value only when it expands to a
# literal, so `$S` after `S=$UNSET/x` stays unresolved. 21 of the 33 refusals in the
# 2026-10-15 trace were this shape — the tester's own shell style, refused every time.
_SCOPE: dict = {}


def _tmp_roots():
    # `/var/tmp` is as standard a scratch directory as `/tmp`, and a write
    # there was refused as a write outside every root (K-D-15). `/var/folders`
    # is not listed on purpose: the per-user directory under it is what
    # gettempdir() returns, and the rest of that tree is not scratch.
    roots = {"/tmp", "/private/tmp", "/var/tmp", "/private/var/tmp",
             tempfile.gettempdir(), os.environ.get("TMPDIR") or ""}
    return [os.path.realpath(r) for r in roots if r]


def _known(m) -> str:
    """What `$name` stands for: the command's own assignment first, then the environment.
    An assignment the command made with an unresolved value shadows the environment —
    `HOME=$UNSET/x; echo > $HOME/f` is not a write under the real home."""
    name = m.group(1)
    if name in _SCOPE:
        return m.group(0) if _SCOPE[name] is None else _SCOPE[name]
    return os.environ.get(name, m.group(0))


def _expand(target: str, cwd: str) -> str | None:
    """Substitute what can be known; None means an unresolved variable remains.

    `$PWD` is the directory the guard tracked to this command, not the one the
    hook process inherited: `cd .qa && echo x > $PWD/out` was judged against
    wherever Claude Code happened to start the hook.
    """
    expanded = _PWD.sub(lambda m: cwd, target)
    expanded = _VAR.sub(lambda m: cwd if m.group(1) == "PWD" else _known(m), expanded)
    if "$" in expanded:
        return None
    return os.path.expanduser(expanded)


def _resolve(target: str, cwd: str) -> str | None:
    """Expand env vars and cwd; None means an unresolved variable remains."""
    expanded = _expand(target, cwd)
    if expanded is None:
        return None
    if not os.path.isabs(expanded):
        expanded = os.path.join(cwd, expanded)
    return os.path.normpath(expanded)


def _anchor(target: str, base: str) -> str:
    """Pin a relative target to the directory its command ran in.

    A nested shell that has done its own `cd`, `env -C DIR` and `git -C DIR`
    all run a command somewhere other than where the line stands. Their
    targets leave already resolved, or whoever reads them next resolves them
    against its own directory: `cd .qa && bash -c 'cd .. && echo x >
    src/app.py'` was a write into `.qa/src/`. Anything that is not a path —
    the stdin sentinel, a flag, a device — passes through untouched.
    """
    if not target or target in _SENTINELS or target.startswith(("&", "-", "/dev/")):
        return target
    expanded = _expand(target, base)
    if expanded is None:
        return target                # still a $variable: _target_ok refuses it by name
    return expanded if os.path.isabs(expanded) else os.path.join(base, expanded)


def _in_checkout(path: str, stop_at: str) -> bool:
    """Is `path` inside a git working tree that lives below `stop_at`?

    Walks up only as far as the temp root, so the scratch tree itself stays
    writable while anything that is a repository inside it does not.
    """
    d = path if os.path.isdir(path) else os.path.dirname(path)
    while d and d != stop_at and d.startswith(stop_at + os.sep):
        if os.path.exists(os.path.join(d, ".git")):
            return True
        parent = os.path.dirname(d)
        if parent == d:
            break
        d = parent
    return False


def _target_ok(target: str, cwd: str) -> tuple[bool, str]:
    """(allowed, resolved-or-reason) for one candidate write target."""
    if target == _UNKNOWABLE:
        return False, ("a target this command reads from somewhere other than its "
                       "own arguments — name the paths on the command line")
    if target == _PEN:
        return False, ("the maintainer's ledger — a decision about the tester's findings, "
                       "made by the maintainer from outside any QA session")
    if not target or target.startswith(("&", "-")):
        return True, target  # fd duplication or a flag, not a file
    if target.startswith("/dev/"):
        return True, target  # POSIX device sink — check the raw token, before
        # path normalization turns it into \dev\null on Windows
    resolved = _resolve(target, cwd)
    if resolved is None:
        return False, f"{target} (unresolved $variable — use a literal path)"
    # realpath BEFORE the scratch check: a symlink sitting inside /tmp (or
    # inside .qa/) that points outside must not launder the write through the
    # allow-list — VERDICT-F-1, applied consistently.
    resolved = os.path.realpath(resolved)
    # QA scope first, and deliberately: a team `.qa/` inside a repository that
    # happens to live under /tmp is still QA state, and the tester must always
    # be able to write its own findings.
    if is_maintainer_file(resolved):
        # In scope, and still refused: the accepted-risk ledger is the
        # maintainer's decision about the tester's findings, written by
        # `verdict-accept` from outside any session.
        return False, (f"{resolved} (the maintainer's ledger — written by "
                       f"{maintainer_pen(resolved)}, never by the tester)")
    if is_allowed_path(resolved):
        return True, resolved
    for root in _tmp_roots():
        if resolved == root or resolved.startswith(root + os.sep):
            # Scratch under a temp root is fine — but a checkout under one is
            # code under test, not scratch. The eval harness builds its repo in
            # mkdtemp and CI commonly clones there, so blanket-allowing the
            # temp root left the guard with no jurisdiction over the very code
            # it exists to protect, and made "zero false-positive blocks" in a
            # temp-rooted eval a statement about nothing.
            if _in_checkout(resolved, root):
                return False, f"{resolved} (a git checkout under {root})"
            return True, resolved
    return False, resolved


def _is_relative(target: str) -> bool:
    return (bool(target) and target not in _SENTINELS
            and not target.startswith(("&", "-", "/dev/", "~", "$"))
            and not os.path.isabs(target))
