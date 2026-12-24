"""What a command that ended 0 leaves out: the tests its own runners counted as failed.

`verdict-facts` reads a gate's result off its exit code, and that code is not always the runner's.
`pytest -q | tail -5` ends with tail's, and `… || true` with none, so a red suite was recorded as
`suite: pass` beside `failed: 1` (2026-12-22). What a 0 is worth is in the command:

- A runner the command starts itself, alone or in a chain of `&&`, ended 0 on its own word, and a line
  some test printed ("3 failed, 10 synced in 2.5s") is no word against it.
- `first || again`, one runner on the same tests, is a retry: the tests that failed passed when they ran
  again, and that was recorded as a red suite (VERDICT-F-100).
- Behind a pipe, a `;` or a script nobody can tell, so every summary in the output is read, whichever
  runner printed it, and one red one makes the gate red. A second suite looks there just like a second
  try: a red package of a workspace, with a bigger green one after it, was taken for its own retry, and
  the gate opened (2026-12-23).
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

try:
    from .facts_suite import _ANSI, _DIALECTS, _PARTS
    from .repro_shape import _ENV_ASSIGN, _outside_quotes, _program, _split
except ImportError:  # executed as a bare script
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from facts_suite import _ANSI, _DIALECTS, _PARTS
    from repro_shape import _ENV_ASSIGN, _outside_quotes, _program, _split

_GO = "go test -v"
# How pytest closes a run. Between its `=` a plugin may count in words of its own; a bare line in other
# words than pytest's is something a test printed.
_OUTCOME = r"\d+ (?:passed|failed|errors?|skipped|deselected|xfailed|xpassed|warnings?|rerun|subtests \w+)"
_TIMED = r" in \d+(?:\.\d+)?s\b"
# The line each runner's summary is, as strictly as the runner prints it: a log can say "3 failed", and an
# example named "reads 3 examples" is listed after rspec's own summary.
_SUMMARY = {name: re.compile(rf"(?m)^{line}") for name, line in {
    "node": r"(?:# |ℹ )tests \d+[ \t]*$",
    "unittest": r"Ran \d+ tests? in ",
    # A module's result. The lines before it are one test class each, and close on the class's time.
    "surefire": r"(?:\[\w+\] )?Tests run: \d+, Failures: \d+, Errors: \d+, Skipped: \d+(?:, Flakes: \d+)?[ \t]*$",
    "phpunit": r"(?:Tests: \d+, Assertions: \d+|OK \(\d+ tests?, )",
    "rspec": r"\d+ examples?, \d+ failures?\b",
    "cargo": r"test result: (?:ok|FAILED)\. ",
    "dotnet": r"[ \t]*(?:Passed|Failed|Skipped)![ \t]+- Failed:[ \t]*\d",
    "vitest": r"[ \t]*Tests[ \t]+.*\(\d+\)",
    "jest": r"Tests:[ \t].*\b\d+ total\b",
    "pytest": rf"(?:=* ?{_OUTCOME}(?:, {_OUTCOME})*{_TIMED}|=+ \d+ [a-z ]+(?:, \d+ [a-z ]+)*{_TIMED}.*=)",
    # It prints no totals: a line for each test that failed, and one for each package.
    _GO: r"(?:--- FAIL: \S+ \(\d|FAIL[ \t]+\S+[ \t]+(?:\d|\[\w+ failed\])|ok[ \t]+\S+[ \t]+(?:\d|\(cached\)))",
}.items()}
# The ones whose summary is more than one line.
_OVER_LINES = ("node", "unittest", "vitest")
# gotestsum shows a test that failed as `go test` printed it, and may have run it again since.
_GOTESTSUM = re.compile(r"(?m)^DONE \d+ (?:runs?|tests?)\b")
# What stands beside the failed tests of a red run, by the name it gets here. Where it is a test file with
# failed tests in it, the tests say it already.
_BESIDE = {"jest": {"files not loaded": r"(?m)^Test Suites:.*?(\d+) failed"},
           "vitest": {"files not loaded": r"(?m)^[ \t]*Test Files\s+.*?(\d+) failed",
                      "errors outside the tests": r"(?m)^[ \t]*Errors[ \t]+(\d+) errors?[ \t]*$"},
           "rspec": {"errors outside the tests": r"(\d+) errors? occurred outside of examples"},
           "unittest": {"unexpected successes": r"(?m)^FAILED \(.*?unexpected successes=(\d+)"}}
_TESTS = ("failed", "errors")
_WRONG = (*_TESTS, "files not loaded", "errors outside the tests", "unexpected successes")

# The shell a command may hold and still be read as steps: `&&`, `||`, `;` and a redirection.
_JOIN = re.compile(r"&&|\|\||;")
_REDIRECTED = re.compile(r"\d*>{1,2}\s*(?:&\d|[^\s;&|()<>`]+)")
_MORE_SHELL = re.compile(r"[&|`()<>\n]|(?:^|\s)#")
_QUIET = ("cd", "echo", "export", "mkdir", "rm", "set")                  # steps that run no test
# The runners a step can start itself, by the dialect each prints, what may stand before one, and the
# options there that take the next word.
_NAMED = {"pytest": "pytest", "py.test": "pytest", "jest": "jest", "vitest": "vitest", "rspec": "rspec",
          "phpunit": "phpunit"}
_TOLD = {"cargo": "cargo", "dotnet": "dotnet", "go": _GO}                               # `cargo test`
_THROUGH = (["uv", "run"], ["poetry", "run"], ["pipenv", "run"], ["pnpm", "exec"], ["bundle", "exec"], ["npx"])
_TAKES_A_WORD = ("--with", "--group", "--only-group", "--extra", "--python", "--package", "--project",
                 "--directory", "--env-file", "-p", "--import", "--require", "-r", "--loader")
# What two tries of the same tests may differ in: how the run looks or is spread, a run of only the tests
# that failed, one that stops at a failure. Any other word may pick other tests.
_LOOKS = re.compile(r"-[qvs]+|-r\w+|-n\w+|-i|--(?:ff|failed-first|runInBand|verbose|silent|no-cov|no-build|tb=\w+)")
_ONLY_FAILED = re.compile(r"--lf|--last-failed|--onlyFailures|--only-failures|-f")
_STOPS_EARLY = re.compile(r"-[qvs]*x[qvs]*|-b|--(?:exitfirst|maxfail=\d+|bail(?:=\d+)?|stop-on-\w+)|--?fail-?fast")


def _bad(row: dict, what=_WRONG) -> int:
    return sum(row.get(k, 0) for k in what)


def _ran(row: dict) -> int:
    return row.get("collected", sum(row.get(k, 0) for k in _PARTS)) - row.get("skipped", 0)


def _summaries(output: str) -> list[tuple[str, dict]]:
    """The runner and the counts of each summary in the output, in order. What a command prints after a
    summary of one line ("2 failures to connect") is no part of it."""
    text = _ANSI.sub("", output or "") + "\n"
    found = {m.start(): name for name, line in _SUMMARY.items() for m in line.finditer(text)
             if name != _GO or not _GOTESTSUM.search(text)}
    starts, rows = sorted(found), []
    for start, following in zip(starts, [*starts[1:], len(text)]):
        name = found[start]
        said = text[start:following if name in _OVER_LINES else text.index("\n", start)]
        if name == _GO:
            count = "passed" if said.startswith("ok") else "failed"
            if rows and rows[-1][0] == _GO and count in rows[-1][1]:
                rows[-1][1][count] += 1
            else:
                rows.append((name, {count: 1}))
            continue
        fields = next((f for sign, of, f in _DIALECTS if of == name and sign.search(said)), {})
        row = {field: int(m.group(1)) for field, pattern in fields.items() if (m := pattern.search(said))}
        above = text[text.rfind("\n", 0, max(start - 1, 0)) + 1:start]
        if not _bad(row):
            row.update({what: int(m.group(1)) for what, pattern in _BESIDE.get(name, {}).items()
                        if (m := re.search(pattern, above + said))})
        rows.append((name, row))
    return rows


def _steps(command: str) -> list[tuple[str, list[str]]]:
    """`a && b || c` as [("", a), ("&&", b), ("||", c)], each in words without its redirections; [] for a
    line with more of the shell in it: a pipe, `&`, a group, a second line."""
    bare = _outside_quotes(command)                    # as long as the command: a place in it is one in both
    for m in _REDIRECTED.finditer(bare):
        bare, command = (s[:m.start()] + " " * len(m.group(0)) + s[m.end():] for s in (bare, command))
    if _MORE_SHELL.search(_JOIN.sub("  ", bare)):
        return []
    joins = list(_JOIN.finditer(bare))
    edges = [0, *(edge for m in joins for edge in m.span()), len(command)]
    try:
        return [(join, _split(command[a:b]))
                for join, a, b in zip(["", *(m.group(0) for m in joins)], edges[::2], edges[1::2])]
    except ValueError:                                 # a quote nobody closed
        return []


def _past_options(words: list[str], wanted) -> list[str]:
    """The words from the first place `wanted` accepts, when only options stand before it, else []."""
    while words and not wanted(words):
        if not words[0].startswith("-"):
            return []
        words = words[2 if words[0] in _TAKES_A_WORD else 1:]
    return words


def _names_runner(words: list[str]) -> str:
    name = Path(words[0]).name.lower().split(".exe")[0]
    if name in _TOLD:
        return _TOLD[name] if words[1:2] == ["test"] else ""
    if name in ("node", "tsx"):
        return "node" if _past_options(words[1:], lambda rest: rest[0] == "--test") else ""
    kind, module = _program(words) if name.startswith(("python", "pypy")) else ("", "")
    return module if kind == "-m" and module in ("pytest", "unittest") else _NAMED.get(name, "")


def _runner(words: list[str]) -> str:
    """The dialect of the runner a step starts itself, so that its exit code is the runner's, or ""."""
    while words and (_ENV_ASSIGN.match(words[0]) or words[0] == "env"):
        words = words[1:]
    for through in _THROUGH:
        if words[:len(through)] == through:
            words = _past_options(words[len(through):], _names_runner)
    return _names_runner(words) if words else ""


def _runs_no_test(words: list[str]) -> bool:
    return bool(words) and (words[0] in _QUIET or (
        words[0] in ("source", ".") and Path(words[-1]).name.startswith("activate")))


def _same_tests(first: list[str], again: list[str]) -> bool:
    """Whether a second try leaves out no test of the first. After a run that stopped at a failure, one
    of what failed does."""
    def kept(words: list[str]) -> list[str]:
        rest = iter(words)
        return [w for w in rest if not any(p.fullmatch(w) for p in (_LOOKS, _ONLY_FAILED, _STOPS_EARLY))
                and not (w == "-n" and next(rest, ""))]                      # `-n 4`
    return first == again or (kept(first) == kept(again) and not (
        any(map(_STOPS_EARLY.fullmatch, first)) and any(map(_ONLY_FAILED.fullmatch, again))))


def _worth(command: str) -> tuple[str, set]:
    """What a 0 from this command says, and of which runners: ("own", …) when each ended 0 itself,
    ("again", …) when one ran the same tests until they passed, ("", set()) when nobody can tell."""
    steps = _steps(command)
    while len(steps) > 1 and _runs_no_test(steps[0][1]) and steps[1][0] != "||":
        steps = steps[1:]
    joins = {join for join, _ in steps[1:]}
    if ";" in joins:
        return "", set()
    if "||" not in joins:
        steps = [step for step in steps if not _runs_no_test(step[1])]
    runners = {_runner(words) for _, words in steps}
    if not steps or "" in runners:
        return "", set()
    if "||" not in joins:
        return "own", runners
    again = all(_same_tests(steps[0][1], words) for _, words in steps[1:])
    return ("again", runners) if again else ("", set())


def behind_zero(returncode, counts: dict, dialect: str | None, output: str, command: str) -> dict:
    """What a gate that ended 0 has to say of its own tests, as keys of its record: `exit_hidden`
    when tests failed and the exit code was lost (the gate is red); `failed_first` when they failed and
    the command ran them again until they passed (it is green, and no unqualified `pass` stands over it)."""
    if returncode != 0:
        return {}
    worth, runners = _worth(command)
    found = [(name, row) for name, row in _summaries(output) if not worth or name in runners]
    # The counts the gate was read by are its report file's, or the last words that look like a runner's.
    # Those count where nobody can tell, when no summary was found or another tool may have closed the
    # command: "2 failed, 30 passed" reads as pytest's.
    report = str(dialect).startswith("report/")
    loose = not worth and dialect in _SUMMARY and dialect != _GO \
        and (dialect == "pytest" or dialect not in dict(found))
    counted = counts if report or loose else {}
    said = [row for _, row in found]
    if worth == "own":           # each runner's last word on its tests, unless the report file has it
        said = [] if report else [{k: v for k, v in row.items() if k in _TESTS} for row in dict(found).values()]
    red = [i for i, row in enumerate(said) if _bad(row)]
    if not red and not _bad(counted):
        return {}
    first = said[red[0]] if red else counted
    bad = ", ".join(f"{first[k]} {k}" for k in _WRONG if first.get(k))
    if worth == "again" and not _bad(counted) and not _bad(said[-1]) and all(
            _bad(said[i]) <= sum(map(_ran, said[i + 1:])) for i in red):
        return {"failed_first": f"the runner counted {bad}, and none when the command ran it again: a flaky test"}
    why = ("an option or a plugin of the runner's own keeps it out of the exit code" if worth == "own" else
           "a pipe, `|| true`, a later command or a script hid the runner's exit code. A gate whose tests are "
           "tried again says so in the profile's command: `first || again`, the runner by its name, the same "
           "words, and at most `--lf` or its like added")
    return {"exit_hidden": f"the command ended 0 and its runner counted {bad}: {why}"}
