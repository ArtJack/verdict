"""What a sed or awk script writes or runs, read off the script on the command line.

`sed -n 'w src/app.py' x` writes `src/app.py`, `sed 's/a/b/w src/app.py' x` the same, and
`awk '{print > "src/app.py"}' x` and `awk 'BEGIN { system("rm src/app.py") }'` write and
delete. The guard read sed and awk only for their in-place option, so it allowed every one
(V-5, the 2026-11-15 probes). The script is a word on the line, so it can be read:

- sed: the `w` and `W` commands and the `s///w` flag write the file named to the end of
  the line. GNU's `e` command runs its text as a command, and `e` with nothing after it,
  or the `s///e` flag, runs text sed computed. `--sandbox` turns all three off.
- awk: `print` and `printf` with `>`, `>>`, `|` or `|&` outside parentheses write a file or
  start a command. So do `system(…)` and `"cmd" | getline`. A target that is not a literal
  string, such as `print > $1 ".txt"`, is computed while awk runs and cannot be judged here.

Each finding is (what, kind, payload). kind "write" carries a path, kind "shell" a command
to judge like any other, kind "hidden" nothing: the guard refuses what it cannot read. A
script read from a file (`sed -f`, `awk -f`) is not on the line, and the README's limits
already say so.
"""
from __future__ import annotations

import re

from bash_scope_editors import _is_backup_suffix
from bash_scope_lex import _unquote_nested


# ── sed ───────────────────────────────────────────────────────────────────────

def _sed_scripts(args):
    """(scripts, sandboxed) for one sed command line."""
    scripts, from_file, sandbox, operands = [], False, False, []
    i, n = 0, len(args)
    while i < n:
        tok = args[i]
        i += 1
        if tok == "--":
            operands.extend(args[i:])
            break
        if tok.startswith("--"):
            name, sep, value = tok.partition("=")
            if name in ("--expression", "--file", "--line-length") and not sep:
                value, i = (args[i] if i < n else ""), i + 1
            if name == "--expression":
                scripts.append(value)
            from_file = from_file or name == "--file"
            sandbox = sandbox or name == "--sandbox"
            continue
        if not tok.startswith("-") or len(tok) == 1:
            operands.append(tok)
            continue
        letters = tok[1:]
        while letters:
            ch, letters = letters[0], letters[1:]
            if ch in "ef":
                value = letters or (args[i] if i < n else "")
                i += 0 if letters else 1
                if ch == "e":
                    scripts.append(value)
                from_file = from_file or ch == "f"
                letters = ""
            elif ch in "iI":
                if not letters and i < n and _is_backup_suffix(args[i]):
                    i += 1          # BSD's suffix word, as _check_stream_editor reads it
                letters = ""
            elif ch == "l":
                if not letters and i < n and args[i].isdigit():
                    i += 1
                letters = ""
    if not scripts and not from_file and operands:
        scripts.append(operands[0])
    return [_unquote_nested(s) for s in scripts], sandbox


def _skip_delimited(text, i, delim):
    """The index after the next unescaped `delim` from `i`."""
    while i < len(text):
        if text[i] == "\\":
            i += 2
            continue
        if text[i] == delim:
            return i + 1
        i += 1
    return i


def _to_line_end(text, i):
    """(the rest of the line from `i`, stripped; the index of its newline)."""
    end = text.find("\n", i)
    end = len(text) if end < 0 else end
    return text[i:end].strip(), end


def _to_label_end(text, i):
    while i < len(text) and text[i] not in ";\n":
        i += 1
    return i


def _sed_commands(script):
    """Yield (kind, payload) for what one sed script writes or runs."""
    i, n = 0, len(script)
    while i < n:
        c = script[i]
        i += 1
        if c in " \t\n;{}!0123456789$~+,IM":
            continue                            # separators, groups and line addresses
        if c in "/\\":                          # a regex address: `/re/` or `\cREc`
            delim = "/" if c == "/" else (script[i] if i < n else "")
            i = _skip_delimited(script, i + (c == "\\"), delim)
        elif c == "#" or c in "aic":
            # a comment, or text to append, insert or change: to the end of the line,
            # and on past every line that ends in a backslash
            while True:
                rest, i = _to_line_end(script, i)
                if not rest.endswith("\\") or i >= n:
                    break
                i += 1
        elif c in "=dDgGhHnNpPxzF":
            continue
        elif c in "qQlL":
            while i < n and script[i] in " \t0123456789":
                i += 1
        elif c in "btT:v":
            i = _to_label_end(script, i)
        elif c in "rRwWe":
            rest, i = _to_line_end(script, i)
            if c in "wW":
                yield "write", rest
            elif c == "e":
                yield ("shell", rest) if rest else ("hidden", None)
        elif c in "sy" and i < n:
            delim = script[i]
            i = _skip_delimited(script, _skip_delimited(script, i + 1, delim), delim)
            while c == "s" and i < n and script[i] in "gpiImMew0123456789":
                flag, i = script[i], i + 1
                if flag == "e":
                    yield "hidden", None        # runs the pattern space as a command
                elif flag == "w":
                    rest, i = _to_line_end(script, i)
                    yield "write", rest
                    break
        else:
            return                              # not a sed command: sed refuses the script


def sed_found(head, args):
    """(what, kind, payload) for every file a sed command's scripts write or command they run."""
    scripts, sandbox = _sed_scripts(args)
    if sandbox:
        return
    for script in scripts:
        for kind, payload in _sed_commands(script):
            what = {"write": f"{head} w (writes the file its script names)",
                    "shell": f"{head} e (runs its text as a command)",
                    "hidden": f"{head} e (runs text it computes as a command)"}[kind]
            yield what, kind, payload


# ── awk ───────────────────────────────────────────────────────────────────────

_AWK_VALUE_OPTS = ("-F", "-v", "-i", "-l", "--load", "--include", "--assign",
                   "--field-separator")


def _awk_programs(args):
    programs, from_file, operands = [], False, []
    i, n = 0, len(args)
    while i < n:
        tok = args[i]
        i += 1
        if tok == "--":
            operands.extend(args[i:])
            break
        name, sep, value = tok.partition("=")
        if tok in ("-f", "--file") or (tok.startswith("-f") and len(tok) > 2) \
                or name == "--file":
            from_file = True
            i += 1 if tok in ("-f", "--file") else 0
        elif tok in ("-e", "--source"):
            programs.append(args[i] if i < n else "")
            i += 1
        elif name == "--source" or (tok.startswith("-e") and len(tok) > 2):
            programs.append(value if name == "--source" else tok[2:])
        elif tok in _AWK_VALUE_OPTS:
            i += 1
        elif not tok.startswith("-") or tok == "-":
            operands.append(tok)
    if not programs and not from_file and operands:
        programs.append(operands[0])
    return [_unquote_nested(p) for p in programs]


_AWK_TOKEN = re.compile(r'"(?:\\.|[^"\\])*"|[A-Za-z_][A-Za-z0-9_]*|\d+(?:\.\d*)?'
                        r'|>>|>=|<=|==|!=|\|\||\|&|&&|\n|[^\s]')
_OPERAND_END = re.compile(r'^(?:"|[A-Za-z_0-9)\]$])')


def _awk_tokens(program):
    """The program as tokens, with strings whole and regex literals and comments out."""
    tokens, i, n = [], 0, len(program)
    while i < n:
        if program[i] == "\\" or (program[i].isspace() and program[i] != "\n"):
            i += 1
            continue
        if program[i] == "#":
            end = program.find("\n", i)
            i = n if end < 0 else end
            continue
        if program[i] == "/" and not (tokens and _OPERAND_END.match(tokens[-1])):
            i = _skip_delimited(program, i + 1, "/")     # a regex literal, not division
            tokens.append("/re/")
            continue
        m = _AWK_TOKEN.match(program, i)
        tokens.append(m.group(0))
        i = m.end()
    return tokens


def _literal(tokens):
    """The string a run of tokens stands for, when it is one literal; else None."""
    if len(tokens) == 1 and tokens[0][:1] == '"' and len(tokens[0]) > 1:
        return tokens[0][1:-1].replace('\\"', '"').replace("\\\\", "\\")
    if len(tokens) == 1 and tokens[0][:1].isdigit():
        return tokens[0]
    return None


def _statement(tokens, start):
    """The tokens of one statement from `start`: to `;`, a newline or an unmatched `}`."""
    depth, end = 0, start
    while end < len(tokens):
        t = tokens[end]
        if t in ("(", "[", "{"):
            depth += 1
        elif t in (")", "]", "}"):
            if depth == 0:
                break
            depth -= 1
        elif depth == 0 and t in (";", "\n"):
            break
        end += 1
    return tokens[start:end]


def _runs(head, what, command):
    """A command awk runs: judged when it is a literal string, refused when it is computed."""
    if command is None:
        return f"{head} {what} (a command computed while awk runs)", "hidden", None
    return f"{head} {what} (runs a command)", "shell", command


def _print_target(head, word, stmt):
    """What `print … > "file"` and its kin write or run, read off one statement's tokens."""
    depth = 0
    for j, s in enumerate(stmt):
        if s in ("(", "["):
            depth += 1
        elif s in (")", "]"):
            depth -= 1
        elif depth == 0 and s in (">", ">>", "|", "|&"):
            target = _literal(stmt[j + 1:])
            if s in ("|", "|&"):
                return _runs(head, f"{word} {s}", target)
            if target is None:
                return f"{head} {word} {s} (a file named while awk runs)", "hidden", None
            return f"{head} {word} {s} (writes the file it names)", "write", target
    return None


def awk_found(head, args):
    """(what, kind, payload) for every file an awk program writes or command it runs."""
    for program in _awk_programs(args):
        tokens = _awk_tokens(program)
        for i, t in enumerate(tokens):
            if t in ("print", "printf"):
                found = _print_target(head, t, _statement(tokens, i + 1))
                if found:
                    yield found
            elif t == "system" and tokens[i + 1:i + 2] == ["("]:
                yield _runs(head, "system()", _literal(_statement(tokens, i + 2)))
            elif t in ("|", "|&") and tokens[i + 1:i + 2] == ["getline"]:
                yield _runs(head, f"{t} getline", _literal(tokens[i - 1:i]))
