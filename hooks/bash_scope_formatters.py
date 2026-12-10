"""Formatters and fixers, in the shape in which they rewrite files: `black .`,
`ruff format`, `prettier --write`, `python -m isort` and the rest.

Split out of enforce_bash_scope.py by the structure pass (2026-12-09) as a pure move:
every block below is byte-identical to what it was there. The guard runs as a bare
script, so its parts import each other by bare name, the way it imports qa_paths.
"""
from __future__ import annotations

import os

from bash_scope_lex import _getopt
from bash_scope_paths import _anchor


# Formatters and fixers, in the shape in which they rewrite files (K-D-1, T0-8).
# Every one of these was an unknown command, and unknown commands are allowed:
# `black .`, `ruff format`, `gofmt -w`, `prettier --write`, `eslint --fix`,
# `isort .` and `pre-commit run` all passed. A tester running the project's own
# format step rewrites the code under test, and of every mutation this guard
# exists to stop it is the likeliest to happen by accident. The same commands
# asked only to report — `black --check`, `ruff format --diff`, `gofmt -l`,
# `prettier --check`, `cargo fmt --check` — are the lint gates of a QA run and
# stay allowed.
#
# (tool, sub-command or None): (how its options are spelled,
#     options that make it write — () for one that writes unless told not to,
#     options that make it only report,
#     value letters, value longs — for _WORDS, the bare names that take a value)
_GETOPT, _WORDS = "getopt", "words"
_RUFF_VALUES = ("--config", "--select", "--ignore", "--extend-select", "--extend-ignore",
                "--fixable", "--unfixable", "--line-length", "--target-version", "--exclude",
                "--extend-exclude", "--per-file-ignores", "--output-format", "--output-file",
                "--cache-dir", "--stdin-filename", "--range")
_BIOME = (_GETOPT, ("--write", "--apply", "--apply-unsafe", "--fix"), (), "",
          ("--config-path", "--max-diagnostics", "--indent-style", "--indent-width",
           "--line-width", "--files-max-size", "--stdin-file-path", "--colors",
           "--log-level", "--log-kind", "--diagnostic-level", "--reporter", "--since"))
_FORMATTERS = {
    ("black", None): (_GETOPT, (), ("--check", "--diff", "-c", "--code"), "ltWc",
                      ("--line-length", "--target-version", "--include", "--exclude",
                       "--extend-exclude", "--force-exclude", "--config", "--workers",
                       "--stdin-filename", "--required-version", "--code")),
    ("isort", None): (_GETOPT, (),
                      ("-c", "--check-only", "--check", "--diff", "--df", "-d", "--stdout",
                       "--show-files", "--show-config"), "abfijlmopstw",
                      ("--profile", "--settings-path", "--sp", "--settings-file", "--settings",
                       "--src", "--src-path", "--line-length", "--line-width", "--skip",
                       "--skip-glob", "--sg", "--multi-line", "--python-version", "--py",
                       "--jobs", "--filename")),
    ("autopep8", None): (_GETOPT, ("-i", "--in-place"), ("-d", "--diff"), "jp",
                         ("--max-line-length", "--ignore", "--select", "--exclude",
                          "--global-config", "--jobs", "--pep8-passes", "--indent-size")),
    ("yapf", None): (_GETOPT, ("-i", "--in-place"), ("-d", "--diff"), "el",
                     ("--style", "--exclude", "--lines")),
    ("ruff", "format"): (_GETOPT, (), ("--check", "--diff"), "", _RUFF_VALUES),
    # `--add-noqa` writes the suppression comments into the files it judged.
    ("ruff", "check"): (_GETOPT, ("--fix", "--fix-only", "--add-noqa"), ("--diff",), "o",
                        _RUFF_VALUES),
    ("gofmt", None): (_WORDS, ("w",), (), "", ("r", "cpuprofile")),
    ("goimports", None): (_WORDS, ("w",), (), "",
                          ("local", "srcdir", "cpuprofile", "memprofile", "trace")),
    ("prettier", None): (_GETOPT, ("--write", "-w"), (), "",
                         ("--config", "--ignore-path", "--parser", "--plugin", "--print-width",
                          "--tab-width", "--log-level", "--stdin-filepath", "--end-of-line",
                          "--quote-props", "--trailing-comma", "--arrow-parens",
                          "--prose-wrap", "--cache-location", "--cache-strategy")),
    ("eslint", None): (_GETOPT, ("--fix",), (), "cfo",
                       ("--config", "--ext", "--rule", "--rulesdir", "--plugin", "--parser",
                        "--parser-options", "--env", "--global", "--ignore-path",
                        "--ignore-pattern", "--format", "--output-file", "--max-warnings",
                        "--fix-type", "--cache-location", "--resolve-plugins-relative-to",
                        "--stdin-filename")),
    ("biome", "format"): _BIOME,
    ("biome", "check"): _BIOME,
    ("biome", "lint"): _BIOME,
    ("rustfmt", None): (_GETOPT, (), ("--check", "--print-config"), "",
                        ("--edition", "--style-edition", "--config", "--config-path", "--emit",
                         "--color", "--file-lines")),
    ("cargo", "fmt"): (_GETOPT, (), ("--check",), "p",
                       ("--package", "--manifest-path", "--message-format")),
    ("clang-format", None): (_WORDS, ("i",),
                             ("n", "dry-run", "output-replacements-xml", "dump-config"), "",
                             ("style", "assume-filename", "lines", "offset", "length", "files",
                              "fallback-style", "cursor")),
    ("swiftformat", None): (_GETOPT, (), ("--lint", "--dryrun"), "",
                            ("--config", "--swiftversion", "--rules", "--disable", "--enable",
                             "--exclude", "--indent", "--cache")),
    ("dart", "format"): (_GETOPT, (), (), "ol",
                         ("--output", "--line-length", "--language-version", "--page-width")),
    ("terraform", "fmt"): (_WORDS, (), ("check",), "", ()),
    ("shfmt", None): (_WORDS, ("w", "write"), (), "",
                      ("i", "indent", "ln", "language-dialect", "filename")),
    ("pre-commit", "run"): (_GETOPT, (), (), "cso",
                            ("--config", "--source", "--origin", "--from-ref", "--to-ref",
                             "--hook-stage")),
}
_FORMAT_TOOLS = {tool for tool, _verb in _FORMATTERS}
_FORMAT_VERBS = {tool for tool, verb in _FORMATTERS if verb}
_FORMAT_HELP = {_GETOPT: ("--help", "-h", "--version", "-V"), _WORDS: ("help", "h", "version")}


def _python_module(args):
    """`python -m black .` is black: [module, *its arguments]. None when python
    is running anything else — a script, stdin, `-c` — which is an interpreter
    at work, and this guard does not read those."""
    i = 0
    while i < len(args):
        tok = args[i]
        if (tok.endswith("m") and tok.startswith("-") and not tok.startswith("--")
                and tok[1:].isalpha() and i + 1 < len(args)):
            return [args[i + 1].replace("_", "-")] + args[i + 2:]
        if tok in ("-W", "-X"):
            i += 1
        elif not tok.startswith("-") or tok in ("-", "-c"):
            return None
        i += 1
    return None


def _word_options(args, valued):
    """Options the way Go's `flag` and LLVM's `cl` read them: one word each,
    one dash or two, never bundled. `-check` is one flag, not five letters."""
    options, operands = [], []
    i, n = 0, len(args)
    while i < n:
        tok = args[i]
        i += 1
        if tok == "--":
            operands.extend(args[i:])
            break
        if tok.startswith("-") and len(tok) > 1:
            name, sep, value = tok.lstrip("-").partition("=")
            if not sep and name in valued and i < n:
                sep, value, i = "=", args[i], i + 1
            options.append((name, value if sep else None))
        else:
            operands.append(tok)
    return options, operands


def _nearest(start: str, marker: str) -> str:
    """The closest directory at or above `start` that holds `marker`, else `start`."""
    d = start
    while True:
        if os.path.exists(os.path.join(d, marker)):
            return d
        parent = os.path.dirname(d)
        if parent == d:
            return start
        d = parent


def _check_formatter(head, args, cwd):
    """Is this formatter being run in the shape that rewrites files, and which?

    See _FORMATTERS. The files are its operands, or where it stands when it is
    given none — a run over a scratch copy, or over notes inside `.qa/`, is
    nobody's code under test.
    """
    verb = None
    if head in _FORMAT_VERBS:
        # The sub-command is the first word that is not an option (or cargo's
        # `+toolchain`).
        for i, tok in enumerate(args):
            if not tok.startswith(("-", "+")):
                verb, args = tok, args[:i] + args[i + 1:]
                break
    rule = _FORMATTERS.get((head, verb))
    if rule is None:
        return
    style, writes, reads, shorts, longs = rule
    if style == _WORDS:
        options, operands = _word_options(args, longs)
    else:
        options, operands = _getopt(args, shorts, longs)
    values = dict(options)
    names = set(values)
    if names.intersection(_FORMAT_HELP[style]) or names.intersection(reads):
        return
    if writes and not names.intersection(writes):
        return
    # Four that say "only report" through a value rather than a flag of its own.
    if head == "terraform" and values.get("write") == "false":
        return
    if head == "terraform" and values.get("chdir"):
        cwd = _anchor(values["chdir"], cwd)     # and that is where it formats
        operands = [_anchor(p, cwd) for p in operands]
    if head == "dart" and (values.get("-o") or values.get("--output")) in ("show", "json", "none"):
        return
    if head == "rustfmt" and values.get("--emit") not in (None, "files"):
        return
    if head == "cargo" and "--check" in args:
        return                      # `cargo fmt -- --check`: handed on to rustfmt
    what = f"{head}{' ' + verb if verb else ''} (rewrites files in place)"
    if head == "pre-commit":
        # Runs its hooks over the repository it stands in, wherever inside it.
        yield what, _nearest(cwd, ".git")
    elif head == "cargo":
        manifest = values.get("--manifest-path")
        yield what, ((os.path.dirname(manifest) or cwd) if manifest
                     else _nearest(cwd, "Cargo.toml"))
    else:
        paths = [p for p in operands if not p.isdigit()]
        if paths == ["-"]:
            return                  # stdin to stdout
        for path in paths or [cwd]:
            yield what, path
