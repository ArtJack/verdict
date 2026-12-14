"""Tools whose writing shape the guard did not read (V-5, the 2026-11-15 probes).

Each one wrote a file in the checkout while the guard allowed it:

- `uniq IN OUT` writes OUT;
- `openssl … -out FILE` writes FILE, and so do `-keyout` and its kin;
- `sqlite3 DB` opens DB to change it unless `-readonly` is given. Its dot commands and a few
  SQL functions write other files or run commands;
- `xattr -w`, `-d` and `-c` change the files they name;
- an editor run from the shell (`ex -sc wq f`, `vim -c wq f`, `ed f`) writes what it opens,
  and a command given on its line can do anything a shell can.

Each handler takes (head, args, cwd) and yields (what, target), like the rest of the table
in bash_scope_writers. `_UNKNOWABLE` as the target refuses what cannot be read here.
"""
from __future__ import annotations

import re

from bash_scope_lex import _UNKNOWABLE, _getopt


def _check_uniq(head, args, cwd):
    operands = _getopt(args, "fsw", ("--skip-fields", "--skip-chars", "--check-chars"))[1]
    if len(operands) > 1:
        yield "uniq (writes its second operand)", operands[1]


_OPENSSL_WRITES = ("-out", "-keyout", "-certout", "-writerand", "-sess_out", "-keylogfile",
                   "-msgfile", "-outdir")


def _check_openssl(head, args, cwd):
    for i, word in enumerate(args[:-1]):
        if word in _OPENSSL_WRITES:
            yield f"openssl {word} (writes the file it names)", args[i + 1]


# sqlite3's options that take a value, spelled with one dash or two.
_SQLITE_VALUES = {"cmd", "init", "separator", "newline", "nullvalue", "vfs", "maxsize",
                  "mmap", "pagecache", "lookaside", "heap", "escape", "A"}
# What lets SQL reach past the database it was handed: a dot command at the start of a line
# (`.shell`, `.output FILE`, `.save FILE`, `.read FILE`…), and the shell's functions and
# statements that write another file or load code.
_SQLITE_REACH = re.compile(r"(?im)^\s*\.\w|\b(writefile|edit|load_extension|attach|vacuum)\b")


def _check_sqlite(head, args, cwd):
    sql, operands, readonly, i = [], [], False, 0
    while i < len(args):
        word = args[i]
        i += 1
        name = word.lstrip("-")
        if word.startswith("-") and len(word) > 1:
            if name in _SQLITE_VALUES:
                value = args[i] if i < len(args) else ""
                i += 1
                if name == "init":
                    yield "sqlite3 -init (runs the commands in a file)", _UNKNOWABLE
                elif name == "cmd":
                    sql.append(value)
            readonly = readonly or name == "readonly"
        else:
            operands.append(word)
    if operands and not readonly:
        yield "sqlite3 (opens the database to change it; -readonly does not)", operands[0]
    if any(_SQLITE_REACH.search(text) for text in sql + operands[1:]):
        yield "sqlite3 (a dot command or SQL that reaches past the database)", _UNKNOWABLE


def _check_xattr(head, args, cwd):
    letters = "".join(w[1:] for w in args if w.startswith("-") and not w.startswith("--"))
    operands = [w for w in args if not w.startswith("-")]
    skip = 2 if "w" in letters else 1 if "d" in letters else 0 if "c" in letters else None
    if skip is None:
        return                      # list or print: reads
    for path in operands[skip:]:
        yield f"xattr -{'w' if skip == 2 else 'd' if skip else 'c'} (changes the file)", path


_EDITORS = {"ex", "vi", "vim", "nvim", "view", "rvim", "rview", "vimdiff", "ed", "red",
            "emacs"}
# The options of each family that take a value.
_EDITOR_VALUES = {
    "ed": ("-p",),
    "vi": ("-c", "--cmd", "-S", "-u", "-U", "-i", "-T", "-t", "-q", "-w", "-W",
           "--servername", "--startuptime", "--log"),
    "emacs": ("--eval", "-l", "--load", "-f", "--funcall", "--script", "-x", "--insert",
              "-L", "--directory", "-u", "--user", "--chdir", "--dump-file",
              "--init-directory"),
}
# A command on the editor's line (vim's `-c`, `--cmd`, `-S` and `+cmd`; emacs's `--eval`,
# `-l` and `-f`), or a file list it builds itself (`-q`, `-t`). A command can write any
# file or start a shell, so none is read here.
_EDITOR_RUNS = {"-c", "--cmd", "-S", "-q", "-t", "--eval", "-l", "--load", "-f",
                "--funcall", "--script", "-x"}
_EDITOR_WRITES = {"-w", "-W", "--startuptime", "--log"}


def _editor_runs(word, family):
    if word in _EDITOR_RUNS:
        return True
    if family != "vi":
        return False
    if word.startswith("+"):
        return not re.fullmatch(r"\+\d*|\+/.*", word)     # `+12` and `+/re` move the cursor
    return word.startswith("-") and not word.startswith("--") and "c" in word[1:]   # `-sc`


def _check_editor(head, args, cwd):
    family = "ed" if head in ("ed", "red") else "emacs" if head == "emacs" else "vi"
    i = 0
    while i < len(args):
        word = args[i]
        i += 1
        if word == "--":
            for path in args[i:]:
                yield f"{head} (writes the file it opens)", path
            return
        if _editor_runs(word, family):
            yield f"{head} {word} (runs editor commands)", _UNKNOWABLE
        if word in _EDITOR_VALUES[family]:
            if word in _EDITOR_WRITES and i < len(args):
                yield f"{head} {word} (writes the file it names)", args[i]
            i += 1
        elif not word.startswith("-") and not (family != "ed" and word.startswith("+")):
            yield f"{head} (writes the file it opens)", word


TOOL_HANDLERS = {"uniq": _check_uniq, "openssl": _check_openssl, "sqlite3": _check_sqlite,
                 "xattr": _check_xattr}
TOOL_HANDLERS.update({name: _check_editor for name in _EDITORS})
