"""What a command that ended 0 leaves out: the tests its own runners counted as failed.

`verdict-facts` reads a gate's result off its exit code, and that code is not always the runner's.
`pytest -q | tail -5` ends with tail's, and `… || true` with none, so a red suite was recorded as
`suite: pass` beside `failed: 1` (2026-12-22). What a 0 is worth is in the command:

- A runner the command starts itself, alone or in a chain of `&&`, ended 0 on its own word, and a line
  some test printed ("3 failed, 10 synced in 2.5s") is no word against it.
- `first || again` on the same tests is a retry: the tests that failed passed when they ran again, and that
  was recorded as a red suite (VERDICT-F-100). It is one runner on the same tests, or one command twice in
  the same words, `npm test || npm test`. The gate says a line of its own between the two (`marked`), so
  that nobody guesses from the output whether there was a second try, and which of them said what.
- Behind a pipe, a `;` or a script nobody can tell, so every summary in the output that is read here
  (`_SUMMARY`, and any line that tallies tests, `tally.py`) counts, and one red one makes the gate red. A
  second suite looks there just like a second try: a red package of a workspace, with a bigger green one
  after it, was taken for its own retry, and the gate opened (2026-12-23).
"""
from __future__ import annotations

import os
import re
import sys
from itertools import zip_longest
from pathlib import Path

try:
    from .facts_suite import _ANSI, _DIALECTS, _PARTS, _counts
    from .repro_shape import _ENV_ASSIGN, _outside_quotes, _program, _split
    from .tally import PYTEST_CLOSES, is_tally
except ImportError:  # executed as a bare script
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from facts_suite import _ANSI, _DIALECTS, _PARTS, _counts
    from repro_shape import _ENV_ASSIGN, _outside_quotes, _program, _split
    from tally import PYTEST_CLOSES, is_tally

_GO = "go test -v"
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
    "pytest": PYTEST_CLOSES,
    # It prints no totals: a line for each test that failed, and one for each package after its own.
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
_THROUGH = tuple(map(str.split, (
    "uv run", "poetry run", "pipenv run", "pdm run", "hatch run", "coverage run -m", "bundle exec", "npm exec --",
    "npm exec", "npx", "pnpm exec", "pnpm", "yarn run", "yarn", "bunx")))
_TAKES_A_WORD = ("--with", "--group", "--only-group", "--extra", "--python", "--package", "--project",
                 "--directory", "--env-file", "-p", "--import", "--require", "-r", "--loader")
# What two tries of the same tests may differ in: how the run looks or is spread, a run of only the tests
# that failed, one that stops at a failure. Any other word may pick other tests.
_LOOKS = re.compile(r"-[qvs]+|-r\w+|-n\w+|-i|--(?:ff|failed-first|runInBand|verbose|silent|no-cov|cov-append|"
                    r"no-build|no-header|(?:tb|color|durations)=\w+)")
_ONLY_FAILED = re.compile(r"--lf|--last-failed|--onlyFailures|--only-failures|-f")
_STOPS_EARLY = re.compile(r"-[qvs]*x[qvs]*|-b|--(?:exitfirst|maxfail=\d+|bail(?:=\d+)?|stop-on-\w+)|--?fail-?fast")
# What a gate says between two tries of its command.
_NEXT_TRY = "verdict: that try did not end 0 and the command goes on to the next"


def _bad(row: dict) -> int:
    return sum(row.get(k, 0) for k in _WRONG)


def _ran(row: dict) -> int:
    return row.get("collected", sum(row.get(k, 0) for k in _PARTS)) - row.get("skipped", 0)


def _read(name: str, said: str) -> dict:
    """The counts in one summary of the runner `name`."""
    fields = next((f for sign, of, f in _DIALECTS if of == name and sign.search(said)), {})
    return {field: int(m.group(1)) for field, pattern in fields.items() if (m := pattern.search(said))}


def _summaries(output: str) -> list[tuple[str, dict]]:
    """The runner and the counts of each summary in the output, in order: one for each package of Go's.
    What a command prints after a summary of one line ("2 failures to connect") is no part of it."""
    text = _ANSI.sub("", output or "") + "\n"
    ran_again = bool(_GOTESTSUM.search(text))
    found = {m.start(): name for name, line in _SUMMARY.items() if name != _GO or not ran_again
             for m in line.finditer(text)}
    starts, rows, failed = sorted(found), [], 0
    for start, following in zip(starts, [*starts[1:], len(text)]):
        name = found[start]
        said = text[start:following if name in _OVER_LINES else text.index("\n", start)]
        if said.startswith("--- FAIL"):                # its package's own line comes after it
            failed += 1
            continue
        if name == _GO:
            rows.append((name, {"passed": 1} if said.startswith("ok") else {"failed": failed or 1}))
            failed = 0
            continue
        row = _read(name, said)
        above = text[text.rfind("\n", 0, max(start - 1, 0)) + 1:start]
        if not _bad(row):
            row.update({what: int(m.group(1)) for what, pattern in _BESIDE.get(name, {}).items()
                        if (m := re.search(pattern, above + said))})
        rows.append((name, row))
    return [*rows, (_GO, {"failed": failed})] if failed else rows


def _said(output: str, runners: set) -> list[tuple[str, dict]]:
    """What the output says of its tests: each summary of the `runners` the command names. Where it names
    none, every summary, and each line that tallies tests in the words of no runner or behind a label,
    `@shop/api:test: Tests: 1 failed, 2 passed, 3 total`."""
    rows = [(name, row) for name, row in _summaries(output) if not runners or name in runners]
    if runners:
        return rows
    rows += [("", _read("pytest", line)) for line in _ANSI.sub("", output).splitlines() if is_tally(line)]
    counts, dialect = _counts(output, 0)               # JUnit 4's console says `Tests run: 3,  Failures: 1`
    if dialect in _SUMMARY and dialect not in (_GO, "pytest", *dict(rows)) and "passed" in counts:
        rows.append((dialect, counts))
    return rows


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
            words = words[len(through):]
            if through[0] == "pnpm" and words[:1] and words[0].startswith("-"):
                return ""                              # `pnpm -r --no-bail`: many packages, one exit code
            words = _past_options(words, _names_runner)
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


def _worth(command: str) -> tuple[set, str]:
    """The runners whose own word a 0 from this command is, none when nobody can tell, and what its `||`
    does: "again" when every step starts the same tests, "failed" when one starts only those that had
    failed, "" when it is something else."""
    steps = _steps(command)
    while len(steps) > 1 and _runs_no_test(steps[0][1]) and steps[1][0] != "||":
        steps = steps[1:]
    joins = {join for join, _ in steps[1:]}
    if not steps or ";" in joins:
        return set(), ""
    if "||" not in joins:
        runners = {_runner(words) for _, words in steps if len(steps) == 1 or not _runs_no_test(words)}
        return (set() if "" in runners else runners), ""
    (_, first), *others = steps
    runner = _runner(first)
    if joins != {"||"} or not all(_same_tests(first, words) if runner else words == first for _, words in others):
        return set(), ""
    narrow = runner and any(_ONLY_FAILED.fullmatch(word) for _, words in others for word in words)
    return {runner} - {""}, "failed" if narrow else "again"


def marked(command: str) -> str:
    """The command as a gate runs it. Before each try after the first it says so, on both streams."""
    if not _worth(command)[1]:
        return command
    first, *others = _cut(command, re.finditer(r"\|\|", _outside_quotes(command)))
    start, then, end = ("(", "& ", ")") if os.name == "nt" else ("{ ", "; ", "; }")
    says = [f">&2 echo {_NEXT_TRY}", f"echo {_NEXT_TRY}"]
    return " || ".join([first, *(start + then.join([*says, step]) + end for step in others)])


def tries(command: str, stdout: str, stderr: str) -> list[str]:
    """What each try of a `marked` command printed, or the whole of any other's output."""
    if not _worth(command)[1]:
        return [stdout + stderr]
    return [out + err for out, err in zip_longest(stdout.split(_NEXT_TRY), stderr.split(_NEXT_TRY), fillvalue="")]


def behind_zero(returncode, counts: dict, dialect: str | None, printed: list[str], command: str) -> dict:
    """What a gate that ended 0 has to say of its own tests, as keys of its record: `exit_hidden`
    when tests failed and the exit code was lost (the gate is red); `failed_first` when they failed and
    the command ran them again until they passed (it is green, and no unqualified `pass` stands over it).
    `printed` holds the output of each of its `tries`."""
    if returncode != 0:
        return {}
    runners, again = _worth(command)
    rows = [_said(output, runners) for output in printed]
    last = rows[-1]
    if runners:                                        # each runner's last word on its tests
        last = [(name, {k: v for k, v in row.items() if k in _TESTS}) for name, row in dict(last).items()]
    if str(dialect).startswith("report/"):             # and its report file has it before the output
        last = [*([] if runners else last), (str(dialect), counts)]
    red, first = (next((row for name, row in some if _bad(row)), {})
                  for some in (last, [row for each in rows[:-1] for row in each]))
    fewer = again == "failed" and any(sum(_bad(row) for _, row in one) > sum(_ran(row) for _, row in another)
                                      for one, another in zip(rows, rows[1:]))
    bad = ", ".join(f"{n} {k}" for k in _WRONG if (n := (red or first).get(k)))
    if not red and not fewer:
        return {} if len(printed) == 1 else {"failed_first": (
            f"the runner counted {bad}, and none when the command ran it again: a flaky test" if bad else
            "a try of its command did not end 0 and the next one did: a flaky test, or what the tests need")}
    why = ("a second try ran fewer tests than had failed" if not red else
           "an option or a plugin of the runner's own keeps it out of the exit code" if runners else
           "a pipe, `|| true`, a later command or a script hid the runner's exit code. A gate whose tests are "
           "tried again says so in the profile's command: `first || again`, the same words twice, or the "
           "runner by its name and at most `--lf` or its like added")
    return {"exit_hidden": f"the command ended 0 and its runner counted {bad}: {why}"}
