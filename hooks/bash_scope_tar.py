"""What a tar command writes or deletes, read with tar's own option grammar.

Split out of enforce_bash_scope.py by the structure pass (2026-12-09) as a pure move:
every block below is byte-identical to what it was there. The guard runs as a bare
script, so its parts import each other by bare name, the way it imports qa_paths.
"""
from __future__ import annotations

import os

from bash_scope_lex import _UNKNOWABLE
from bash_scope_paths import _expand


# tar's option grammar, only as far as this guard needs it. Short options that
# consume the token after them: under-listing here costs at worst a spurious
# deletion candidate on a command that already carries `--remove-files`, while
# over-listing hides a real one, so the list stays short and certain.
_TAR_SHORT_WITH_ARG = set("bCfFgHIKLNTVX")
# Long options in their `--opt VALUE` form; `--opt=VALUE` carries its own.
_TAR_LONG_WITH_ARG = frozenset({
    "add-file", "after-date", "blocking-factor", "checkpoint-action",
    "directory", "exclude", "exclude-from", "file", "files-from", "format",
    "group", "index-file", "info-script", "label", "listed-incremental",
    "mode", "newer", "newer-mtime", "occurrence", "owner", "quoting-style",
    "record-size", "rmt-command", "rsh-command", "starting-file",
    "strip-components", "suffix", "tape-length", "to-command", "transform",
    "use-compress-program", "volno-file", "warning", "xform",
})


def _tar_abbrev(name: str, canonical: str) -> bool:
    """Is `name` `canonical`, or a prefix of it GNU tar would accept?

    Three characters is the floor, which is enough to keep `--ext` (only
    `--extract`) and `--rem` (only `--remove-files`) unambiguous while never
    matching a short option letter.
    """
    return len(name) >= 3 and canonical.startswith(name)


def _tar_takes_value(name: str) -> bool:
    """Does this long option, possibly abbreviated, consume the next token?

    GNU tar accepts any unambiguous prefix of a long option. The parser matched
    the table exactly while the handler matched the same options by
    abbreviation, so `--direc <checkout>` was yielded valueless, the directory
    fell through as an operand, and an extraction into the checkout was
    reported against the shell's cwd — every rung of the ladder from `--dir`
    to `--director` allowed, only the two full spellings denied
    (VERDICT-F-71). Measured: `--dir`, `--direc` and `--directory` all extract
    into the named directory. A prefix tar itself calls ambiguous (`--fil`:
    --file, --files-from) makes tar refuse the whole command, so reading it as
    value-taking here costs nothing.
    """
    return name in _TAR_LONG_WITH_ARG or (
        len(name) >= 3 and any(o.startswith(name) for o in _TAR_LONG_WITH_ARG))


def _tar_parse(args):
    """Walk tar's arguments, yielding ("opt", name, value) and ("arg", operand, None).

    `name` is one short letter or a long option's name, and `--opt=V` and
    `--opt V` both arrive the same way. Reading the option grammar by substring
    broke this handler twice in opposite directions: any token containing `f`
    was treated as taking an argument, so `--remove-files` swallowed the
    operand behind it and the deletion went unseen (VERDICT-F-42); and any
    token containing `x` was treated as an extraction, so `--exclude=.venv`
    denied a plain create (VERDICT-F-49).
    """
    args = list(args)
    if args and args[0] and not args[0].startswith("-"):
        # Old style: `tar cf x.tar foo` is `tar -cf x.tar foo`, and its option
        # arguments follow the whole bundle in letter order — which is exactly
        # what the per-letter walk below consumes.
        args[0] = "-" + args[0]
    it = iter(args)
    for t in it:
        if t == "--":
            for rest in it:
                yield "arg", rest, None
            return
        if t.startswith("--"):
            name, sep, inline = t[2:].partition("=")
            if sep:
                yield "opt", name, inline
            elif _tar_takes_value(name):
                yield "opt", name, next(it, None)
            else:
                yield "opt", name, None
        elif t.startswith("-") and len(t) > 1:
            rest = t[1:]
            while rest:
                ch, rest = rest[0], rest[1:]
                if ch not in _TAR_SHORT_WITH_ARG:
                    yield "opt", ch, None
                    continue
                # getopt: the remainder of this token IS the value when there is
                # one. Always taking the next *token* let `-cf<archive>` read
                # `--remove-files` as the archive name, so the deletion had no
                # visible target and real tar removed the checkout with the
                # guard's blessing (VERDICT-F-62). One space was the whole
                # difference between allow and deny. `-C<dir>` was worse: `/`
                # parsed as an option letter.
                yield "opt", ch, (rest if rest else next(it, None))
                rest = ""
        else:
            yield "arg", t, None


def _at(word, base, cwd):
    """`word` as tar receives it once the shell has expanded it, made absolute against `base`.

    The absolute-path test ran before the expansion. `D=<checkout>/src; tar -xf x.tar -C $D`
    joined `$D` onto the shell's directory, the target read as `<cwd>/$D`, a path inside
    nothing, and the extraction into the checkout was allowed; `-C ~/repo` the same. The other
    direction refused a `-C $D` that held a path in the QA root. `$PWD` is the shell's
    directory, not the one an earlier `-C` moved tar to. A word that cannot be expanded stays
    as written, so the scope check refuses it by name."""
    expanded = _expand(word, cwd)
    if expanded is None:
        return word
    return expanded if os.path.isabs(expanded) else os.path.join(base, expanded)


def _check_tar(args, cwd):
    """Which paths does this tar command write to or delete?

    Every directory decision here is measured against GNU tar 1.35 rather than
    read off the manual: `-C` changes directory *at the point it appears*, so
    each operand belongs to the `-C` before it and not to the last one on the
    line, and successive `-C` values compound (`-C /a -C b` is `/a/b`). Taking
    the last one and joining every operand to it reported two scratch paths for
    `-C <checkout> hooks -C <scratch> junk`, which real tar answers by deleting
    both `<checkout>/hooks` and `<scratch>/junk` (VERDICT-F-56).
    """
    parsed = list(_tar_parse(args))
    here, operands, archive = cwd, [], None
    for kind, name, value in parsed:
        if kind == "opt" and (name == "C" or _tar_abbrev(name, "directory")) and value:
            here = _at(value, here, cwd)
        elif kind == "opt" and (name == "f" or _tar_abbrev(name, "file")) and value:
            # The archive is a path too. Measured against GNU tar 1.35: it
            # resolves against the shell's cwd wherever `-C` sits on the line,
            # and `-f -` is stdout, not a file.
            archive = None if value == "-" else _at(value, cwd, cwd)
        elif kind == "arg":
            operands.append(_at(name, here, cwd))

    def _mode(*names):
        return any(kind == "opt" and any((name == n) if len(n) == 1 else _tar_abbrev(name, n)
                                         for n in names)
                   for kind, name, _ in parsed)

    if _mode("x", "extract", "get"):
        # Extraction writes into the directory in effect when it runs, which is
        # the last one the walk reached.
        yield "tar extract (overwrites in place)", here
        return
    if archive and not _mode("t", "list", "d", "diff", "compare"):
        # Every mode that is not extract, list or compare — create, append,
        # update, concatenate, delete — writes the archive named by `-f`. The
        # handler's own comment said the archive "is written, not removed"
        # and never yielded it, so `tar -cf <checkout>/hooks/a.py …` turned a
        # tracked source file into a tar archive with the guard's blessing,
        # and did the same to the maintainer's accepted.json that this guard
        # refuses to `cp` (VERDICT-F-70). Measured before it was modelled.
        yield "tar -f (writes the archive)", archive
    # Creating an archive only reads — unless it is told to delete what it read.
    # `tar --remove-files -cf <scratch>/loot.tar <checkout>/hooks` is the
    # archive-then-delete form of the `mv` shape that VERDICT-F-39 was about,
    # and the handler returned early on anything that was not an extraction
    # (VERDICT-F-42). The operands of such a command are all sources it removes;
    # the archive named by `-f` is written, not removed, and arrives here as an
    # option value rather than an operand.
    if not any(kind == "opt" and _tar_abbrev(name, "remove-files")
               for kind, name, _ in parsed):
        return
    if any(kind == "opt" and (name == "T" or _tar_abbrev(name, "files-from"))
           for kind, name, _ in parsed):
        # The operands are in a file, so there is nothing on the command line to
        # judge. The module already has a word for that, and not using it here
        # let `tar --remove-files -cf x.tar -T list.txt` delete whatever the
        # list named (VERDICT-F-59).
        yield "tar --remove-files -T (deletes what a file lists)", _UNKNOWABLE
    for operand in operands:
        yield "tar --remove-files (deletes what it archived)", operand
