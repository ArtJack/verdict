"""Copies, moves and links: the destination is written, a move removes its sources,
and a link can give code under test a second name.

Split out of enforce_bash_scope.py by the structure pass (2026-12-09) as a pure move:
every block below is byte-identical to what it was there. The guard runs as a bare
script, so its parts import each other by bare name, the way it imports qa_paths.
"""
from __future__ import annotations

import os

from qa_paths import is_allowed_path
from bash_scope_tables import _TARGET_FLAGS


def _check_ln(args, cwd):
    """`ln [-s] SRC... DST`: the destination is written, as for any copier — and the
    source is judged too, whenever the link is a way to write it.

    A link is a second name for a file somewhere else. Two cases matter here:

    * **A hard link, wherever it lands.** Every other rule in this file judges a
      write by its path, and a hard link gives a file in the checkout a path in
      scratch: `ln src/app.py /tmp/x/alias && echo junk > /tmp/x/alias` was a
      write to the code under test that named only scratch. No `realpath` can
      see it, so the link itself is the write.
    * **A symlink inside a QA root.** The harness writes the root's files by
      name: `ln -s ../src/app.py .qa/facts.json` followed by `verdict-facts` put
      the facts over the code under test (the release's own Opus gate,
      2026-10-03). The harness refuses such a root now; this refuses to build
      one. A symlink in scratch is left alone — `_target_ok` resolves a later
      write through it — and a relative source is read against the link's own
      directory, which is how the filesystem reads it.
    """
    symbolic = any((a.startswith("-") and not a.startswith("--") and "s" in a[1:])
                   or a == "--symbolic" for a in args)
    destination = None
    for what, target in _check_copier("ln", args):
        yield what, target
        destination = target
    if destination is None:
        return
    sources = [a for a in args if not a.startswith("-") and a != destination]
    if not symbolic:
        for source in sources:
            yield "ln (a second name for the same file)", source
        return
    base = os.path.join(cwd, os.path.expanduser(destination))
    dst_dir = base if os.path.isdir(base) else os.path.dirname(base)
    if not is_allowed_path(dst_dir):
        return            # scratch, or already refused as a destination out of scope
    for source in sources:
        if not os.path.isabs(os.path.expanduser(source)):
            source = os.path.join(dst_dir, source)
        yield "ln (a link out of the QA root)", source


def _check_copier(head: str, args: list, moves: bool = False):
    """`cp SRC... DST` writes DST and reads the rest. With an explicit
    `-t DIR`, DIR is the destination and every operand is a source.

    `moves` says the command also *removes* what it read, which makes every
    source a target as well — `mv`, and `rsync --remove-source-files`."""
    operands, target, expect_dir = [], None, False
    for a in args:
        if expect_dir:
            target, expect_dir = a, False
            continue
        if a in _TARGET_FLAGS:
            expect_dir = True
            continue
        for flag in _TARGET_FLAGS:
            if a.startswith(flag + "="):
                target = a[len(flag) + 1:]
                break
        else:
            if not a.startswith("-"):
                operands.append(a)
            continue
    if target is None:
        # Nothing to write without a destination; a lone operand is the target
        # (`ln -s x` and friends land beside the cwd).
        if not operands:
            return
        target = operands[-1]
        operands = operands[:-1]
    yield head, target
    if moves:
        for source in operands:
            yield head, source
