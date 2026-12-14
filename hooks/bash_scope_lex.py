"""Reading a command line the way the shell does: quotes and heredoc bodies masked,
simple commands split apart, and words, redirections and options read off them.

Split out of enforce_bash_scope.py by the structure pass (2026-12-09) as a pure move:
every block below is byte-identical to what it was there. The guard runs as a bare
script, so its parts import each other by bare name, the way it imports qa_paths.
"""
from __future__ import annotations

import os
import re
import shlex

from bash_scope_tables import _PREFIX_WORDS


# A target that cannot be read off the command line at all: `xargs` taking its
# list from stdin, `tar --remove-files -T` taking it from a file. Distinct from
# a path so it can never be mistaken for one — "-" was, and _target_ok waved it
# through as a flag.
# Backslash is an escape character on POSIX and a path separator on Windows,
# and this module has to pick one. `_tokens` already picked: it runs shlex with
# posix=False on Windows because "posix=True would eat path backslashes as
# escapes, mangling every target it is supposed to judge". The masker and the
# redirect-target reader below must make the same choice or they mangle the
# targets shlex was careful to keep — which is exactly what they did, turning
# `C:\Users\...\repo\src` into `C:Usersreposrc` and reading an absolute path
# as a relative one.
_POSIX = os.name != "nt"
_UNKNOWABLE = "\x00stdin"


# The head of a segment the walker made up: a heredoc body about to be read by
# a shell (`bash <<EOF`), handed on as the script it is.
_HEREDOC = "\x00heredoc"
_ASSIGNMENT = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*=")
# `>`, `>>`, `2>`, `&>`, `>|` — locates the OPERATOR only. The target used to
# be captured by the same regex out of the raw command line, which read a `>`
# inside a quoted string or a heredoc body as live syntax: a `{rc:>3}` format
# spec, a `->` in a docstring and a quoted `"<tmp>"` each denied a read-only
# command in one QA run (VERDICT-F-22). Operators are now found in a masked
# view and targets read from the original, so quoting decides both.
# `>|` leads the alternation: when operator and target were one pattern, a
# failed target match backtracked into it, and splitting them took that away.
_REDIRECT = re.compile(r"(?:^|[^<>])(?:>\||&>{1,2}|\d?>{1,2})")
# `<>` opens its target for reading AND writing, with or without a descriptor
# in front. The `>` in it follows a `<`, which is exactly what the pattern
# above refuses to start on, so `echo x 1<> src/app.py` was no redirect at all
# — measured, it wrote the file (K-D-10).
_REDIRECT_RW = re.compile(r"\d?<>")
# Every redirection operator, input ones included — not to judge them, but to
# take them OUT of a command before it is read as words. The tokenizer used to
# be handed the redirections along with the command, so `rm -f .qa/x
# 2>/dev/null` gave `rm` an operand called `2>/dev/null`, which resolved into
# the checkout and refused a deletion inside the QA root.
_REDIRECTION = re.compile(r"(?:(?<![^\s;|&(])\d+)?(?:&>>?|>\||>>?&?|<<<|<<-?|<>|<&?)")
_HEREDOC_OP = re.compile(r"(?<!<)<<(?!<)")
# One character standing in for text the shell would not read as syntax.
_MASK = "\x01"
# …and one for a heredoc body, which is not quoted text: it is a line of its
# own, and the walker has to be able to tell it from a command made only of
# quoted words (`"rm" "src/app.py"` is still an rm).
_BODY = "\x02"
# The `|` of a `>|` clobber-redirect is part of the operator, not a pipe. The
# whole command used to be scanned for redirects before it was split, so this
# never came up; scanning per segment made the split able to cut a redirect in
# half and lose its target.
_SEPARATOR = re.compile(r"(?:&&|\|\||[;\n]|(?<!>)\|)")
# A lone `&` ends a command too. Left in, `true & rm src/app.py` was one
# command called `true`. Not the `&` of `&&`, `&>`, `>&`, `<&` or `|&`.
_BACKGROUND = re.compile(r"(?<![<>&|])&(?![>&])")
_VAR = re.compile(r"\$\{?([A-Za-z_][A-Za-z0-9_]*)\}?")


# `$(pwd)` and its backtick spelling: the one command substitution whose value
# the guard knows, because it is the directory the guard is tracking.
_PWD = re.compile(r"\$\(\s*pwd\s*\)|`\s*pwd\s*`")


def _mask_quoted(command: str) -> str:
    """Blank out quoted text, escapes and heredoc bodies, preserving offsets.

    The result is the same length as the input, so an offset into it is an
    offset into the original — the guard decides *where* syntax is on this
    view and reads *what* it says from the real string. The second value is
    False when the command left a quote or a heredoc open, which is the
    module's fail-closed case: a string that does not parse must not be able
    to hide a visible deny pattern behind a quote it never closes.
    """
    out = list(command)
    i, n, heredocs, balanced = 0, len(command), [], True
    while i < n:
        ch = command[i]
        if ch == "\\" and _POSIX and i + 1 < n:
            out[i] = out[i + 1] = _MASK
            i += 2
        elif ch in "\"'":
            j = i + 1
            while j < n:
                if ch == '"' and _POSIX and command[j] == "\\" and j + 1 < n:
                    j += 2
                    continue
                if command[j] == ch:
                    break
                j += 1
            else:
                balanced = False        # an unterminated quote parses as nothing
            for k in range(i, min(j + 1, n)):
                out[k] = _MASK
            i = j + 1
        elif command.startswith("<<", i) and not command.startswith("<<<", i):
            j = i + 2
            if j < n and command[j] == "-":
                j += 1
            while j < n and command[j] in " \t":
                j += 1
            quote = command[j] if j < n and command[j] in "\"'" else ""
            j += 1 if quote else 0
            start = j
            while j < n and (command[j].isalnum() or command[j] in "_-."):
                j += 1
            delimiter = command[start:j]
            j += 1 if quote and j < n and command[j] == quote else 0
            if delimiter:
                heredocs.append(delimiter)
            i = j
        elif ch == "\n" and heredocs:
            j = i + 1
            while heredocs:
                delimiter = heredocs.pop(0)
                while j < n:
                    end = command.find("\n", j)
                    end = n if end == -1 else end
                    if command[j:end].strip() == delimiter:
                        j = end
                        break
                    j = n if end >= n else end + 1
            for k in range(i + 1, min(j, n)):
                out[k] = _BODY
            i = max(j, i + 1)
        else:
            i += 1
    return "".join(out), balanced and not heredocs


def _segments(command: str, view: str | None = None):
    """Split into simple commands, yielding (separator-before, text, masked).

    Where to split is decided on the masked view — a `;` inside quotes is text,
    not a separator — while the text handed on is the original, so the
    tokenizer still sees real quoting.
    """
    view = _mask_quoted(command)[0] if view is None else view
    out, start, sep = [], 0, ""
    cuts = sorted([*_SEPARATOR.finditer(view), *_BACKGROUND.finditer(view)],
                  key=lambda m: m.start())
    for m in cuts:
        if command[start:m.start()].strip():
            out.append((sep, command[start:m.start()], view[start:m.start()]))
        start, sep = m.end(), m.group(0)
    if command[start:].strip():
        out.append((sep, command[start:], view[start:]))
    return out


def _word_at(text: str, i: int):
    """Read one shell word out of `text` starting at `i`, honouring quotes:
    (the word, the index just past it).

    A `)` ends the word unless the word opened it: `(echo x > src/app.py)`
    names `src/app.py`, while `$(pwd)/out` and `>(tee f)` are one word each.
    """
    n = len(text)
    while i < n and text[i] in " \t":
        i += 1
    out, depth = [], 0
    while i < n:
        ch = text[i]
        if depth == 0 and (ch in " \t\n;|&<>" or ch == ")"):
            break
        if ch in "\"'":
            i += 1
            while i < n and text[i] != ch:
                out.append(text[i])
                i += 1
            i += 1
            continue
        if ch == "\\" and _POSIX and i + 1 < n:
            out.append(text[i + 1])
            i += 2
            continue
        depth += (ch == "(") - (ch == ")")
        out.append(ch)
        i += 1
    return "".join(out), i


def _token_after(text: str, i: int) -> str:
    return _word_at(text, i)[0]


def _redirect_targets(text: str, view: str):
    for m in _REDIRECT.finditer(view):
        end = m.end()
        if text[end:end + 1] == "&":
            # `>&` is two things. `>&2` and `>&-` duplicate or close a
            # descriptor; `>&file` is `&>file` spelled the csh way, and
            # truncates the file. Every `&…` target used to be waved through
            # as the first kind, so `echo x >& src/app.py` wrote the file —
            # measured (K-D-10). A word that is a number or `-` is a
            # descriptor; anything else is a file.
            word = _token_after(text, end + 1)
            if word and word != "-" and not word.isdigit():
                yield word
            continue
        target = _token_after(text, end)
        if target:
            yield target
    for m in _REDIRECT_RW.finditer(view):
        target = _token_after(text, m.end())
        if target:
            yield target


def _getopt(args, shorts="", longs=(), stop=False):
    """Walk `args` the way getopt would and return (options, operands).

    `shorts` are the letters that take a value — attached (`-oFILE`) or as the
    next token — and `longs` the long names that take one as their next token;
    `--name=VALUE` always carries its own. An option that is not listed is
    read as a boolean, the same choice `_GIT_VALUE_OPTS` makes and for the
    same reason: left out, its value falls through as an operand, which can
    only add a denial, while one wrongly listed swallows the token behind it.

    `stop` ends the options at the first operand, which is how a wrapper reads
    its own line — everything from there on belongs to the command it runs.
    """
    options, operands = [], []
    i, n = 0, len(args)
    while i < n:
        tok = args[i]
        i += 1
        if tok == "--":
            operands.extend(args[i:])
            break
        if tok.startswith("--"):
            name, sep, value = tok.partition("=")
            if not sep and name in longs and i < n:
                sep, value, i = "=", args[i], i + 1
            options.append((name, value if sep else None))
        elif tok.startswith("-") and len(tok) > 1:
            letters = tok[1:]
            while letters:
                ch, letters = letters[0], letters[1:]
                if ch not in shorts:
                    options.append(("-" + ch, None))
                elif letters:
                    options.append(("-" + ch, letters))
                    letters = ""
                else:
                    options.append(("-" + ch, args[i] if i < n else None))
                    i += 1
        elif stop:
            operands.extend(args[i - 1:])
            break
        else:
            operands.append(tok)
    return options, operands


def _without_redirections(text: str, view: str) -> str:
    """`text` with every redirection — operator and word — blanked out.

    Where they are is decided on the masked view, so a `>` inside quotes stays
    text. A `<(…)` or `>(…)` is not a redirection: it is an operand that
    happens to be a pipe, and stays."""
    out, done = list(text), 0
    for m in _REDIRECTION.finditer(view):
        if m.start() < done:
            continue                # inside a word an earlier operator already took
        if m.group(0)[-1] in "<>" and text[m.end():m.end() + 1] == "(":
            continue
        done = _word_at(text, m.end())[1]
        for k in range(m.start(), done):
            out[k] = " "
    return "".join(out)


class _Words(list):
    """A simple command's words, and the `NAME=value` assignments written in front of it:
    the environment that command, and every command it starts, runs with."""

    def __init__(self, words=(), env=None):
        super().__init__(words)
        self.env = dict(env or {})


def _tokens(segment: str, view: str | None = None):
    """One simple command as words: its redirections taken out, and the
    syntax the shell allows in front of a command taken off."""
    if segment.startswith(_HEREDOC):
        return [_HEREDOC, segment[len(_HEREDOC):]]
    if view is None:
        view = _mask_quoted(segment)[0]
    text = _without_redirections(segment, view)
    try:
        # posix=True on Windows would eat path backslashes as escapes,
        # mangling every target it is supposed to judge.
        toks = shlex.split(text, posix=(os.name != "nt"))
    except ValueError:
        toks = text.split()
    # What a command word can hide behind (K-D-9). `(rm src/app.py)` made the
    # head `(rm`, `{ rm src/app.py; }` made it `{`, and `if true; then rm
    # src/app.py; fi` made it `then` — measured for the first: the file was
    # gone. `|&` leaves its `&` on the next command the same way.
    opened, env = 0, {}
    while toks:
        head = toks[0]
        if head in _PREFIX_WORDS or _ASSIGNMENT.match(head):
            if head not in _PREFIX_WORDS:
                name, _, value = head.partition("=")
                env[name] = value
            toks = toks[1:]
        elif head[:1] in ("(", "&"):
            opened += head[0] == "("
            toks = ([head[1:]] if head[1:] else []) + toks[1:]
        else:
            break
    # …and the `)` that closes a subshell, off the last word: as many as this
    # command closes without having opened them after its first word.
    closing = opened + view.count(")") - view.count("(")
    while closing > 0 and toks and toks[-1].endswith(")"):
        toks[-1] = toks[-1][:-1]
        closing -= 1
        if not toks[-1]:
            toks.pop()
    return _Words(toks, env)


def _unquote_nested(text: str) -> str:
    """Strip one enclosing pair of quotes from a nested command string.

    `_tokens` runs shlex with posix=False on Windows so path backslashes
    survive, and that mode *keeps* the quotes around a token. Left on, the
    nested command is entirely quoted text in the masked view and parses as
    nothing — the same platform split that once made `bash -c` recursion dead
    on Windows while it worked on POSIX.
    """
    if len(text) >= 2 and text[0] == text[-1] and text[0] in "\"'":
        return text[1:-1]
    return text


def _command_string_flag(tok: str) -> bool:
    """Is this the shell option that takes a command string — alone or bundled?

    `bash -lc 'rm f'`, `-ec` and `-xc` are how a command string is usually
    passed, and an exact match on `-c` read none of them: measured, the file
    was gone (K-D-9). One dash and letters only: a long option has a `c` in it
    too (`--norc`, `--rcfile`), and read as this flag it would take the word
    after it for the command and stop looking for the real one.
    """
    return tok[:1] == "-" and tok[1:].isalpha() and "c" in tok[1:]
