"""The directory each simple command of a command line runs in: `cd`, `pushd` and
`popd`, subshells and pipelines, the line's own assignments, a heredoc that a shell
reads as its script, and the command a wrapper such as `env`, `sudo` or `timeout`
runs, with the directory it runs it in.

Split out of enforce_bash_scope.py by the structure pass (2026-12-09) as a pure move:
every block below is byte-identical to what it was there. The guard runs as a bare
script, so its parts import each other by bare name, the way it imports qa_paths.
"""
from __future__ import annotations

import os
import shlex

from bash_scope_lex import (_ASSIGNMENT, _BODY, _HEREDOC, _HEREDOC_OP, _PWD, _VAR, _Words,
                            _command_string_flag, _getopt, _segments, _tokens, _unquote_nested,
                            _without_redirections, _word_at)
from bash_scope_paths import _SCOPE, _anchor, _expand
from bash_scope_tables import _SHELLS, _SHELL_VALUE_FLAGS, _WRAPPERS


def _cd_target(toks, cwd: str):
    """Where a `cd` in this segment leaves the shell, or None to keep `cwd`.

    A relative redirect belongs to the directory the same command line changed
    into: `cd <scratch> && cat > note.py` writes into the scratch, and reading
    it against the tool's own cwd refused a temp-file write as a write to the
    checkout (VERDICT-F-22).
    """
    if not toks or os.path.basename(toks[0]) != "cd":
        return None
    rest = [t for t in toks[1:] if not t.startswith("-")]
    if not rest or _VAR.search(rest[0]):
        return None
    return os.path.normpath(os.path.join(cwd, os.path.expanduser(rest[0])))


def _own_shell(toks):
    """Past the words that still run a builtin in THIS shell: `command cd x`,
    `builtin cd x`, `time cd x`. No other wrapper is one of them — `sudo cd x`
    and `env cd x` move a process that then exits, and the line stays where it
    was."""
    while toks and os.path.basename(toks[0]) in ("command", "builtin", "time"):
        toks = toks[1:]
        while toks and toks[0].startswith("-"):
            if toks[0] in ("-v", "-V"):
                return []           # `command -v cd` asks about cd; it does not run it
            toks = toks[1:]
    return toks


def _moves(toks) -> bool:
    toks = _own_shell(toks)
    return bool(toks) and os.path.basename(toks[0]) in ("cd", "pushd", "popd")


class _Trail:
    """The directory each simple command of one command line runs in.

    The guard used to follow `cd DIR` and nothing else, and to forget even that
    at every `|` (K-D-8). Both directions were measured. A relative write that
    really landed in the checkout was allowed — `cd .qa && cd - && echo x >
    src/app.py`, `pushd .qa && echo x > ../src/app.py` — because the guard
    still believed it stood in `.qa`. And a write into `.qa` was refused: `cd
    .qa && pytest 2>&1 | tee report.log` put `report.log` in the checkout,
    because a pipe reset the directory to the tool's own.

    What it follows now: `cd DIR`, `cd -`, bare `cd`, `pushd` and `popd`; `$PWD`
    and `$OLDPWD` as it has tracked them; a `( … )` subshell, which puts the
    directory back when it closes. Every stage of a pipeline runs in the
    directory in effect where the pipeline starts, and a `cd` inside one moves
    nobody — except in the LAST stage, which zsh runs in the current shell and
    bash does not; that leaves the directory unknown.

    Unknown is a state, not a guess. A `cd "$(git rev-parse --show-toplevel)"`
    or a `cd $VAR` the environment cannot resolve leaves `here` as None, and
    from there a relative target is judged against `root` — the directory the
    line started in: the tool's cwd, or for a nested shell the directory of the
    command that started it. Denied if that resolution is outside scope,
    allowed if it is inside. The alternatives were to keep believing the last
    directory that was known, which is how `cd .qa && cd "$X" && echo x > f`
    would be judged a write into `.qa`, or to refuse every relative target
    after such a `cd`, which refuses `cd "$(git rev-parse --show-toplevel)" &&
    pytest > .qa/out.txt` — the commonest way a run gets to the top of a
    repository.

    A `cd` is taken to succeed, as it always was: this is the directory the
    command line asks for, not the one it gets.
    """

    def __init__(self, root):
        self.root = root            # where the line starts, and where it is judged once lost
        self.here = root            # None once a `cd` could not be followed
        self.old = None             # $OLDPWD: where `cd -` goes
        self.stack = []             # pushd / popd
        self.scopes = []            # an open `(`: what its `)` puts back
        self.base = root            # the directory of the segment in hand — always a real one
        _SCOPE.clear()              # one command, one scope of its own assignments

    def walk(self, command, view=None):
        """Yield (separator-before, text, masked) for each simple command,
        with `base` set to the directory that command runs in."""
        segments = _segments(command, view)
        script = False
        for i, (sep, segment, seg_view) in enumerate(segments):
            if _BODY in seg_view and not seg_view.strip(_BODY + " \t\r"):
                # A heredoc body, and nothing else. It used to be tokenized as a
                # command: main() scanned redirects on the masked view and then
                # handed the RAW text to the tokenizer, so `cat > .qa/notes.md
                # <<'EOF'` whose body began with `rm` or `cp` was refused for a
                # deletion it only quoted (K-D-4, the half of VERDICT-F-22 that
                # was not fixed). A body is data — unless the command it feeds
                # is a shell, and then it is the script.
                if script:
                    self.base = self.here or self.root
                    yield sep, _HEREDOC + _heredoc_script(segment), ""
                script = False
                continue
            toks = _tokens(segment, seg_view)
            feeds_shell = "<<" in seg_view and _reads_script_from_stdin(toks, self.root)
            if feeds_shell and _HEREDOC_OP.search(seg_view):
                script = True
            opened = 0
            for ch in seg_view:
                if ch == "(":
                    opened += 1
                elif ch not in " \t":
                    break
            for _ in range(opened):
                self.scopes.append((self.here, self.old, list(self.stack)))
            self.base = self.here or self.root
            yield sep, segment, seg_view
            if feeds_shell and "<<<" in seg_view:
                # `bash <<<'rm f'`: the same script, handed over as one word.
                word = _word_at(segment, seg_view.index("<<<") + 3)[0]
                yield sep, _HEREDOC + word + "\n", ""
            piped_on = i + 1 < len(segments) and segments[i + 1][0] == "|"
            if sep != "|" and not piped_on:
                self._step(toks)
                self._assign(segment, seg_view)
            elif not piped_on and _moves(toks):
                self.here = None    # the last stage: the current shell in zsh, a subshell in bash
            net = seg_view.count("(") - opened - seg_view.count(")")
            for _ in range(net):
                self.scopes.append((self.here, self.old, list(self.stack)))
            for _ in range(-net):
                if self.scopes:
                    self.here, self.old, self.stack = self.scopes.pop()

    def _assign(self, segment, view):
        """Record `S=value` and `export S=value` for the segments that follow. `FOO=x cmd`
        sets FOO for `cmd` alone, and a pipeline stage is a subshell (the caller skips it),
        so neither reaches the scope. A value that is itself unresolved stays unresolved.
        Read from the raw words: `_tokens` takes a leading assignment off as syntax."""
        if segment.startswith(_HEREDOC):
            return
        try:
            words = shlex.split(_without_redirections(segment, view), posix=(os.name != "nt"))
        except ValueError:
            return
        if words and os.path.basename(words[0]) == "export":
            words = words[1:]
        elif any(not _ASSIGNMENT.match(w) for w in words):
            return
        for word in words:
            if not _ASSIGNMENT.match(word):
                continue
            name, _, value = word.partition("=")
            _SCOPE[name] = _expand(_unquote_nested(value), self.base)   # None: unresolved

    def _step(self, toks):
        """Follow one `cd`, `pushd` or `popd`."""
        if not _moves(toks):
            return
        toks = _own_shell(toks)
        head = os.path.basename(toks[0])
        # (unquoted: the Windows tokenizer leaves the quotes on `cd "…"`)
        words = [_unquote_nested(t) for t in toks[1:]
                 if t == "-" or not t.startswith(("-", "+"))]
        if head == "popd" or (head == "pushd" and not words):
            # `popd` returns to the top of the stack; a bare `pushd` swaps with
            # it. `pushd +2` rotates, and that arithmetic is not followed.
            there = self.stack.pop() if (self.stack and len(toks) == 1) else None
            if head == "pushd":
                self.stack.append(self.here)
        else:
            if head == "pushd":
                self.stack.append(self.here)
            if not words:
                there = os.path.expanduser("~")     # a bare `cd` goes home
            elif words[0] == "-":
                there = self.old
            else:
                there = self._follow(words[0])
        self.old, self.here = self.here, there

    def _follow(self, word):
        """Where `cd WORD` lands, or None when the command line does not say."""
        def known(m):
            name = m.group(1)
            if name in ("PWD", "OLDPWD"):
                return (self.here if name == "PWD" else self.old) or m.group(0)
            return os.environ.get(name, m.group(0))
        word = _VAR.sub(known, _PWD.sub(lambda m: self.here or m.group(0), word))
        if "$" in word or "`" in word:
            return None             # a substitution only the shell can make
        if self.here is None and not os.path.isabs(os.path.expanduser(word)):
            return None             # relative to a directory already lost
        return _cd_target(["cd", word], self.here or self.root)


def _heredoc_script(segment: str) -> str:
    """A heredoc body without its closing delimiter, as the script it is.

    The newline at the end is load-bearing: `_unquote_nested` strips a pair of
    quotes that wrap the whole text, and a script that merely starts and ends
    on a quote is not wrapped in them."""
    lines = segment.rstrip().split("\n")
    return "\n".join(lines[:-1]) + "\n"


def _reads_script_from_stdin(toks, cwd) -> bool:
    """Is this command a shell that will run what arrives on its stdin?

    `bash <<EOF` and `bash -s <<EOF` do. `bash -c '…' <<EOF` and `bash run.sh
    <<EOF` have their script already, and the heredoc is its input."""
    while toks and os.path.basename(toks[0]) in _WRAPPERS:
        toks = _unwrap(os.path.basename(toks[0]), toks[1:], cwd)[0]
    if not toks or os.path.basename(toks[0]) not in _SHELLS:
        return False
    args, stdin, i = toks[1:], False, 0
    while i < len(args):
        tok = args[i]
        if _command_string_flag(tok):
            return False
        if tok in _SHELL_VALUE_FLAGS:
            i += 1
        elif tok == "-s":
            stdin = True
        elif not tok.startswith(("-", "+")):
            return stdin
        i += 1
    return True


def _unwrap(head, args, cwd):
    """Read one wrapper's own arguments: (the command behind it, the directory
    it runs that command in, the files the wrapper itself writes)."""
    shorts, longs, positionals = _WRAPPERS[head]
    options, rest = _getopt(args, shorts, longs, stop=True)
    values = dict(options)
    there, writes, assigned = cwd, [], {}
    if head == "env":
        split = values.get("-S") or values.get("--split-string")
        if split:                   # `env -S 'rm f'`: the command, as one string
            split = _unquote_nested(split)
            try:
                rest = shlex.split(split) + rest
            except ValueError:
                rest = split.split() + rest
        while rest and _ASSIGNMENT.match(rest[0]):
            name, _, value = rest[0].partition("=")
            assigned[name] = value
            rest = rest[1:]
    if head in ("env", "sudo"):
        chdir = values.get("-C" if head == "env" else "-D") or values.get("--chdir")
        if chdir:
            there = _anchor(chdir, cwd)
    if head == "time":
        report = values.get("-o") or values.get("--output")
        if report:
            writes.append(("time -o (writes its report)", report))
    if head == "command" and ("-v" in values or "-V" in values):
        rest = []                   # asks where a command is; runs nothing
    return _Words(rest[positionals:], assigned), there, writes
