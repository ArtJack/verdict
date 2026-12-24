"""A gate's command, read as the shell reads it: which runners it starts itself, so that its exit code is
theirs, and whether it tries the same tests again.
"""
from __future__ import annotations

import os
import re
import sys
from itertools import takewhile, zip_longest
from pathlib import Path

try:
    from .repro_shape import _ENV_ASSIGN, _outside_quotes, _program, _split
    from .script_line import shell_line, tool_name
    from .suite_closes import GO
except ImportError:  # executed as a bare script
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from repro_shape import _ENV_ASSIGN, _outside_quotes, _program, _split
    from script_line import shell_line, tool_name
    from suite_closes import GO

# The shell a command may hold and still be read as steps: `&&`, `||`, `;` and a redirection.
_JOIN = re.compile(r"&&|\|\||;")
_REDIRECTED = re.compile(r"\d*>{1,2}\s*(?:&\d|[^\s;&|()<>`]+)")
_MORE_SHELL = re.compile(r"[&|`()<>\n]|(?:^|\s)#")
# The runners a step can start itself, by the name each has in `suite_closes.py`: the ones that are a program, and
# the ones that are told to test, `cargo test`.
_NAMED = {"pytest": "pytest", "py.test": "pytest", "unittest": "unittest", "jest": "jest", "vitest": "vitest",
          "mocha": "mocha", "_mocha": "mocha", "ava": "ava", "jasmine": "jasmine", "cucumber-js": "cucumber",
          "rspec": "rspec", "phpunit": "phpunit", "pest": "pest", "behave": "behave", "robot": "robot",
          "ctest": "ctest", "bats": "exunit", "prove": "prove", "gotestsum": "gotestsum"}
_TOLD = {"cargo": (("test",), "cargo"), "dotnet": (("test",), "dotnet"), "go": (("test",), GO),
         "playwright": (("test",), "playwright"), "cypress": (("run",), "cypress"), "deno": (("test",), "deno"),
         "bun": (("test",), "bun"), "mix": (("test",), "exunit"), "swift": (("test",), "swift"),
         "react-scripts": (("test",), "jest"), "manage.py": (("test",), "unittest")}
# What may stand before a program, and the options there that take the next word.
_THROUGH = tuple(map(str.split, (
    "uv run", "uvx", "poetry run", "pipenv run", "pdm run", "hatch run", "coverage run", "bundle exec", "npm exec --",
    "npm exec", "npx", "pnpm exec", "pnpm", "yarn run", "yarn", "bunx", "cross-env", "dotenv", "env-cmd", "c8", "nyc",
    "xvfb-run", "time")))
_TAKES_A_WORD = ("--with", "--group", "--only-group", "--extra", "--python", "--package", "--project",
                 "--directory", "--env-file", "-p", "--import", "--require", "-r", "--loader", "-e", "-f",
                 "--reporter")
# Steps that run no test: of the shell, checkers and compilers, and what else these programs are told to do.
_QUIET = ("cd", "echo", "export", "mkdir", "rm", "set", "cp", "mv", "touch", "true", "sleep", "tsc", "eslint",
          "prettier", "stylelint", "biome", "ruff", "mypy", "pyright", "flake8", "black", "isort", "pylint", "gofmt",
          "webpack", "rollup", "esbuild", "tsup", "babel", "rimraf", "shx")
_PREPARES = {"npm": ("ci", "install", "i"), "pnpm": ("install", "i"), "yarn": ("install",), "bun": ("install",),
             "uv": ("sync",), "pip": ("install",), "bundle": ("install",), "composer": ("install",),
             "go": ("vet", "build", "generate"), "cargo": ("build", "check", "clippy", "fmt"),
             "dotnet": ("restore", "build", "format"), "vite": ("build",)}
_SETS = ("env", "cross-env", "time")                   # what sets the environment of the step after it
_TIMEOUT, _SECONDS = ("timeout", "gtimeout"), re.compile(r"\d+(?:\.\d+)?[smhd]?")
_UNKNOWN = ["?"]                                       # a step nobody can see into
# What two tries of the same tests may differ in: how the run looks or is spread, a run of only the tests
# that failed, one that stops at a failure. Any other word may pick other tests, or test them otherwise.
_LOOKS = re.compile(r"-[qvs]+|-r[fEsxXpPaAwN]+|-n(?:\d+|auto|logical)|-i|--(?:ff|failed-first|runInBand|verbose|"
                    r"silent|no-cov|cov-append|no-build|no-header|(?:tb|color|durations|workers|retries|reporter)=\w+)")
_HOW_MANY = ("-n", "--maxfail", "--bail"), re.compile(r"\d+|auto|logical")      # in two words: `-n 4`
_ONLY_FAILED = re.compile(r"--lf|--last-failed|--onlyFailures|--only-failures|-f")
_STOPS_EARLY = re.compile(r"-[qvs]*x[qvs]*|-b|--(?:exitfirst|(?:maxfail|max-failures|bail)(?:=\d+)?|stop-on-\w+)|"
                          r"--?fail-?fast")
# What a gate says between two tries of its command. A shell that traces its commands (`set -x`) says it twice.
_NEXT_TRY = "verdict: that try did not end 0 and the command goes on to the next"
_ITS_WORD = re.compile(rf"(?<!echo ){re.escape(_NEXT_TRY)}")


def _cut(command: str, joins) -> list[str]:
    """What stands before, between and after the `joins`."""
    edges = [0, *(edge for m in joins for edge in m.span()), len(command)]
    return [command[a:b].strip() for a, b in zip(edges[::2], edges[1::2])]


def _steps(command: str) -> list[tuple[str, list[str]]]:
    """`a && b || c` as [("", a), ("&&", b), ("||", c)], each in words without its redirections; [] for a
    line with more of the shell in it: a pipe, `&`, a group, a second line."""
    bare = _outside_quotes(command)                    # as long as the command: a place in it is one in both
    for m in _REDIRECTED.finditer(bare):
        bare, command = (s[:m.start()] + " " * len(m.group(0)) + s[m.end():] for s in (bare, command))
    if _MORE_SHELL.search(_JOIN.sub("  ", bare)):
        return []
    joins = list(_JOIN.finditer(bare))
    try:
        return [(join, _split(step)) for join, step in zip(["", *(m.group(0) for m in joins)], _cut(command, joins))]
    except ValueError:                                 # a quote nobody closed
        return []


def _opened(words: list[str], folder: Path, deep: int = 5) -> list[list[str]]:
    """A step as the steps it comes to: a package's script is a chain of its own (`script_line.py`)."""
    before = list(takewhile(lambda word: _ENV_ASSIGN.match(word) or word in _SETS, words))
    handed = shell_line(words[len(before):], folder) if deep else None
    if handed is None:
        return [words]
    steps = _steps(handed[0])
    if not steps or {join for join, _ in steps[1:]} - {"&&"}:
        return [_UNKNOWN]
    return [each for _, step in steps for each in _opened([*before, *step], handed[1], deep - 1)]


def _past_options(words: list[str], wanted) -> list[str]:
    """The words from the first place `wanted` accepts, when only options stand before it, else []."""
    while words and not wanted(words):
        if not words[0].startswith("-"):
            return []
        words = words[2 if words[0] in _TAKES_A_WORD else 1:]
    return words


def _names_runner(words: list[str]) -> str:
    name = tool_name(words[0])
    if name in _TOLD:
        told, runner = _TOLD[name]
        return runner if tuple(words[1:1 + len(told)]) == told else \
            "nextest" if words[:3] == ["cargo", "nextest", "run"] else ""
    if name in ("node", "tsx"):
        rest = _past_options(words[1:], lambda rest: rest[0] == "--test" or not rest[0].startswith("-"))
        parts = Path(rest[0]).parts if rest else ()    # node node_modules/jest/bin/jest.js
        return "node" if rest[:1] == ["--test"] else \
            next((_NAMED[part] for part in parts if part in _NAMED), "") if "node_modules" in parts else ""
    if name.startswith(("python", "pypy")):
        kind, value = _program(words)
        rest = words[words.index(value):] if value in words else []
        return _runner(rest) if rest and (kind == "-m" or tool_name(value) == "manage.py") else ""
    return _NAMED.get(name, "")


def _through(words: list[str]) -> list[str]:
    return next((through for through in _THROUGH if words[:len(through)] == through), [])


def _prepares(words: list[str]) -> bool:
    name = tool_name(words[0])
    return name in _QUIET or words[1:2] != [] and words[1] in _PREPARES.get(name, ())


def _inside(words: list[str]) -> list[str]:
    """The step from its program on, without the environment and the tools it is started through, or []."""
    def known(rest: list[str]) -> bool:
        return bool(_ENV_ASSIGN.match(rest[0]) or _through(rest) or _names_runner(rest) or _prepares(rest))

    while words and not (_names_runner(words) or _prepares(words)):
        if _ENV_ASSIGN.match(words[0]) or words[0] == "env":
            words = words[1:]
        elif tool_name(words[0]) in _TIMEOUT:
            words = _past_options(words[1:], lambda rest: _SECONDS.fullmatch(rest[0]))[1:]
        elif through := _through(words):
            words = words[len(through):]
            if through[0] == "pnpm" and words[:1] and words[0].startswith("-"):
                return []                              # `pnpm -r --no-bail`: many packages, one exit code
            words = _past_options(words, known)
        else:
            return words
    return words


def _runner(words: list[str]) -> str:
    """The runner a step starts itself, so that its exit code is the runner's, or ""."""
    inside = _inside(words)
    return _names_runner(inside) if inside else ""


def _runs_no_test(words: list[str]) -> bool:
    if all(map(_ENV_ASSIGN.match, words)):             # `CI=1; pytest`
        return True
    inside = _inside(words)
    return bool(inside) and (_prepares(inside) or (
        inside[0] in ("source", ".") and Path(inside[-1]).name.startswith("activate")))


def _same_tests(first: list[str], again: list[str]) -> bool:
    """Whether a second try leaves out no test of the first. After a run that stopped at a failure, one
    of what failed does."""
    def kept(words: list[str]) -> list[str]:
        counts = [n for n, pair in enumerate(zip(words, words[1:]))
                  if pair[0] in _HOW_MANY[0] and _HOW_MANY[1].fullmatch(pair[1])]
        return [w for n, w in enumerate(words) if not {n, n - 1} & set(counts)
                and not any(p.fullmatch(w) for p in (_LOOKS, _ONLY_FAILED, _STOPS_EARLY))]
    return kept(first) == kept(again) and not (
        any(map(_STOPS_EARLY.fullmatch, first)) and any(map(_ONLY_FAILED.fullmatch, again)))


def _tries_again(first: list[list[str]], again: list[list[str]]) -> bool:
    """Whether a chain is another one's second try: step for step, its runners on the same tests."""
    return len(first) == len(again) and all(
        _same_tests(a, b) if _runner(a) else a == b for a, b in zip(first, again))


def _runners(steps: list[list[str]]) -> set:
    """The runners a chain starts, or none when one of its steps is something else that may run tests."""
    found = {_runner(words) for words in steps if len(steps) == 1 or not _runs_no_test(words)}
    return set() if "" in found else found


def worth(command: str, folder=None) -> tuple[set, str]:
    """The runners whose own word a 0 from this command is, none when nobody can tell, and what its `||`
    does: "again" when every step starts the same tests, "failed" when one starts only those that had
    failed, "" when it is something else. The scripts it names are read in `folder`, where it runs."""
    steps, at = [], Path(folder) if folder else None
    for join, words in _steps(command):
        if at and words[:1] == ["cd"]:
            at = at / words[1] if len(words) == 2 else None
        steps.append((join, words, _opened(words, at) if at else [words]))
    while len(steps) > 1 and _runs_no_test(steps[0][1]) and steps[1][0] != "||":
        steps = steps[1:]
    joins = {join for join, *_ in steps[1:]}
    if not steps or ";" in joins:
        return set(), ""
    if "||" not in joins:
        return _runners([words for *_, opened in steps for words in opened]), ""
    (_, said, first), *others = steps
    runners = _runners(first)
    if joins != {"||"} or not all(_tries_again(first, opened) if runners else words == said
                                  for _, words, opened in others):
        return set(), ""
    narrow = runners and any(_ONLY_FAILED.fullmatch(word) for *_, opened in others for words in opened
                             if _runner(words) for word in words)
    return runners, "failed" if narrow else "again"


def marked(command: str, again: str) -> str:
    """The command as a gate runs it. Before each try after the first it says so, on both streams."""
    if not again:
        return command
    first, *others = _cut(command, re.finditer(r"\|\|", _outside_quotes(command)))
    start, then, end = ("(", "& ", ")") if os.name == "nt" else ("{ ", "; ", "; }")
    says = [f">&2 echo {_NEXT_TRY}", f"echo {_NEXT_TRY}"]
    return " || ".join([first, *(start + then.join([*says, step]) + end for step in others)])


def tries(again: str, stdout: str, stderr: str) -> list[str]:
    """What each try of a `marked` command printed, or the whole of any other's output."""
    if not again:
        return [stdout + stderr]
    return [out + err for out, err in zip_longest(_ITS_WORD.split(stdout), _ITS_WORD.split(stderr), fillvalue="")]
