"""What a proof on Node says: how many tests passed, what could not be loaded, and which lines are not its own words.

`node --test` counts each file as a test of its own. One in which no test has the name that was asked for has
"passed", exit 0: a renamed test read as a fixed defect. One that cannot load has "failed", exit 1, as the defect
does. So a file is told from a test, and a run in which no test passed or failed proves nothing either way.

Node repeats the line of source it stopped on, and a runner shows the lines around it. The words a proof waits for
often stand in that very line, whatever stopped it, so those lines are not what the program said.

And Node ends with 0 when nothing is left to wait for. A script that calls its `main()` and waits there for an event
that never comes ends as one does that found nothing wrong: a renamed event closed a live Critical as a verified fix.
So a script of the proof's own has to say its answer; its exit code 0 is none.

Measured on Node 25.7 and Vitest 4.1 (2026-12-24).
"""
from __future__ import annotations

import os
import re
import sys
from collections import Counter
from itertools import zip_longest
from pathlib import Path

try:
    from .facts_suite import _ANSI
    from .node_shape import _IN_QUOTES, ON_NODE, RUNNERS, named, past_the_starter, program, uses_packages
    from .suite_closes import NOT_LOADED, OUTSIDE, closes
except ImportError:  # executed as a bare script
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from facts_suite import _ANSI
    from node_shape import _IN_QUOTES, ON_NODE, RUNNERS, named, past_the_starter, program, uses_packages
    from suite_closes import NOT_LOADED, OUTSIDE, closes

NODE_TEST = "node --test"
NAMES = (NODE_TEST, *RUNNERS)
_SET = re.compile(r"(?:[A-Za-z_]\w*=\S*|(?:\S*/)?env)$")
# The place, the line of source and the mark under it, before an error that nobody caught.
_ECHOED = re.compile(r"(?m)^(?:file://|/|[A-Za-z]:[\\/]|node:|\[(?:stdin|(?:worker )?eval\d*)\])[^\n]*:\d+\n"
                     r"(?:[^\n]*\n){1,8}?"
                     r"[ \t]*\^[\^~]*[ \t]*(?:\n|\Z)")
# The numbered lines a runner shows around the place: `  4|   expect(…)`, `  > 4 |   expect(…)`, and the mark.
_AROUND = re.compile(r"(?m)(?:^[ \t]*(?:>[ \t]*)?\d+[ \t]*\|[^\n]*\n){1,12}[ \t]*\|[ \t]*\^[^\n]*(?:\n|\Z)"
                     r"(?:^[ \t]*\d+[ \t]*\|[^\n]*(?:\n|\Z)){0,12}")
_STOPPED = re.compile(r"(?m)^Node\.js v\d+\.\d+\.\d+\S*\s*\Z")
# An `await` at the top that nobody settled: the place, and the line it stands in.
_UNSETTLED = re.compile(r"(?m)^Warning: Detected unsettled top-level await at [^\n]*:\d+\n([^\n]*)")
# A line of the stack that stands under an error, whoever printed it.
_FRAME = re.compile(r"(?m)^[ \t]+at (?:\S[^\n]*)?(?:\(<anonymous>\)|:\d+:\d+\)?)[ \t{]*$")
_WARNING = re.compile(r"(?m)^\(node:\d+\) [^\n]*(?:\n|\Z)|^\(Use `\S+ --trace-[^\n]*(?:\n|\Z)")
_NOT_LOADED = re.compile(
    r"(?m)^[^\w\n]{0,40}(?:\w*Error(?: \[\w+\])?: )?(?:Cannot find (?:module|package) ['\"]"
    r"|Failed to resolve (?:import|entry for package) |Failed to load url "
    r"|The requested module ['\"][^\n]* does not provide an export named "
    r"|(?:Package subpath|No \"exports\" main defined)|Unknown file extension |Could not find ')[^\n]*")
# A result at the left edge: `✔ adds (0.5ms)`, and `ok 1 - adds` with what is said of it below.
_SPEC = re.compile(r"(?m)^([✔✖]) (.+) \([\d.]+ms\)[ \t]*$")
_TAP = re.compile(r"(?m)^(not )?ok \d+ - (.*)\n((?:  [^\n]*\n)*)")
_GROUP = re.compile(r"(?m)^▶ (.+?)(?: \([\d.]+ms\))?[ \t]*$")
_A_SCRIPT = re.compile(r"\.[cm]?[jt]sx?\s*$")                 # what `node --test` runs, and `package.json` is not
# A test that did not run, by its name: `﹣ adds (0.1ms) # SKIP`, `ok 1 - adds # SKIP`, `↓ a.test.ts > adds`.
_NOT_RUN = re.compile(r"(?m)^([ \t]*(?:[﹣↓]|○ skipped|ok \d+ -(?=[^\n]* # SKIP))) [^\n]*")
_CLOCK = re.compile(r"\S*(?<!\d)\d{1,2}:\d\d(?!\d)\S*")      # `2026-12-25T03:10:07Z`, `3:10`
_PENDING = re.compile(r"(?m)^[ \t]+- [^\n]*")                # Mocha's: `    - charges once`
# What a runner prints below its totals.
_BELOW = re.compile(r"\s*(?:(?:Start at|Duration|Snapshots:|Time:|Ran all test suites)[^\n]*\s*)*"
                    r"(?:✖ failing tests:[\s\S]*|1\) [\s\S]*)?\Z")
_OWN_TOTALS = {"node": NODE_TEST, **{name: name for name in RUNNERS}}


def of_node(argv) -> bool:
    """Whether a command starts Node: the argv the harness runs by itself, or a person's command for a shell."""
    return uses_packages(argv) if isinstance(argv, str) else named(str(argv[0])) in (*ON_NODE, *RUNNERS)


def runner(argv) -> str:
    """The test runner on Node that a command starts, or ""."""
    if isinstance(argv, str):
        steps = (step.split() for step in re.split(r"[;&|()\n]+", _IN_QUOTES.sub("''", argv)))
        return next(filter(None, map(_runner_of, steps)), "")
    return _runner_of([str(word) for word in argv])


def _started_by(words: list) -> tuple[str, str]:
    """(the program a command starts, the installed package whose script it gives to Node)."""
    while words and _SET.match(words[0]):
        words = words[1:]
    words = past_the_starter(words)
    name = named(words[0]) if words else ""
    kind, value = program(words) if name in ON_NODE else (None, "")
    parts = re.split(r"[\\/]", value) if kind == "script" else []
    package = parts[len(parts) - parts[::-1].index("node_modules")] if "node_modules" in parts[:-1] else ""
    return NODE_TEST if kind == "--test" else name, package


def _runner_of(words: list) -> str:
    return next((name for name in _started_by(words) if name in NAMES), "")


def own_script(command) -> bool:
    """Whether a command ends with a script of the proof's own on Node, whose exit code 0 says nothing, and not with
    a tool the project installs: a compiler that ends with 0 has done its work."""
    words = [str(word) for word in command] if not isinstance(command, str) else (
        re.split(r"[;&|()\n]+", _IN_QUOTES.sub("''", command).strip(" \t\n;"))[-1].split())
    name, package = _started_by(words)
    return name in ON_NODE and package in ("", *ON_NODE)


def _files_counted(said: str, cwd) -> tuple[int, int]:
    """How many files `node --test` counted as a test that passed, and as one that failed."""
    groups = set(_GROUP.findall(said))
    found = [(mark == "✔", name) for mark, name in _SPEC.findall(said.split("\n✖ failing tests:")[0])
             if name not in groups]
    found += [(not bad, re.sub(r"\\([\\#])", r"\1", name)) for bad, name, more in _TAP.findall(said)
              if "type: 'suite'" not in more]
    files = [passed for passed, name in found
             if _A_SCRIPT.search(name) and os.path.isfile(os.path.join(str(cwd or "."), name.strip()))]
    return files.count(True), files.count(False)


def counts(name: str, returncode: int, out: str, err: str, cwd=None) -> dict:
    """How many tests of a run passed, failed and were skipped, in the words of the runner `name`, and under `errors`
    what is none: a file that did not load, an error outside the tests, a run that ended red with no word on why."""
    said = _ANSI.sub("", f"{out}\n{err}")
    row = next((row for _, whose, _, row in reversed(closes(said)) if _OWN_TOTALS.get(whose) == name), {})
    passed, failed, errors = (row.get(key, 0) for key in ("passed", "failed", "errors"))
    if name == NODE_TEST:
        good, bad = _files_counted(said, cwd)
        passed, failed, errors = passed - good, failed - bad, errors + bad
    else:
        errors += row.get(OUTSIDE, 0) + (0 if failed else row.get(NOT_LOADED, 0))
    if returncode and failed <= 0 and errors <= 0:
        errors = 1
    found = {"passed": passed, "failed": failed, "errors": errors, "skipped": row.get("skipped", 0)}
    return {key: n for key, n in found.items() if n > 0}


def closing_runner(out: str, err: str) -> str:
    """The runner whose totals are the last words of an output, or "": a program that says something of its own after
    them speaks for itself."""
    for said in (_ANSI.sub("", out), _ANSI.sub("", err)):
        for at, whose, words, _ in closes(said)[-1:]:
            if whose in _OWN_TOTALS and _BELOW.match(said, at + len(words)):
                return _OWN_TOTALS[whose]
    return ""


def summary(found: dict) -> str:
    """The counts of a run in a line."""
    words = {"passed": "passed", "failed": "failed", "errors": "with an error", "skipped": "skipped"}
    ran = any(found.get(key) for key in ("passed", "failed", "errors"))
    return ", ".join([*([] if ran else ["no test ran"]), *(f"{found[key]} {word}" for key, word in words.items()
                                                           if found.get(key))])


def own_words(argv, out: str, err: str, cwd=None) -> tuple[str, str]:
    """What a proof said on stdout and stderr, without the lines of source that Node or a runner repeats, and with no
    file among the totals of `node --test`. Both as they are when the command does not start Node."""
    if not of_node(argv):
        return out, err
    name = runner(argv)
    if name == NODE_TEST:
        good, bad = _files_counted(_ANSI.sub("", out), cwd)
        out = _ECHOED.sub("", out)
        for word, files in (("tests", good + bad), ("pass", good), ("fail", bad)):
            out = re.sub(rf"(?m)^(# |ℹ ){word} (\d+)", lambda m: f"{m[1]}{word} {int(m[2]) - files}", out)
    if name or closing_runner(out, err):
        out, err = (_NOT_RUN.sub(lambda m: m[1] + (" # SKIP" if " # SKIP" in m[0] else ""), text)
                    for text in (out, err))
    if name == "mocha":
        out = _PENDING.sub("", out)
    if name:
        out, err = _AROUND.sub("", out), _AROUND.sub("", err)
    return out, _ECHOED.sub("", err)


def stopped_on(err: str) -> str:
    """The error on which a program of Node's stopped because nobody caught it, or ""."""
    end = _STOPPED.search(err)
    if not end:
        return ""
    above = [m.end() for m in _ECHOED.finditer(err)]
    lines = _WARNING.sub("", err[above[-1] if above else 0:end.start()]).splitlines()
    return next((line.strip() for line in lines if line.strip()), "an error")


def not_loaded(said: str) -> str:
    """The line that names a file or a package which could not be loaded, or ""."""
    m = _NOT_LOADED.search(_ANSI.sub("", said))
    return m[0].strip()[:1000] if m else ""


def unloaded(argv, found: dict, out: str, err: str) -> str:
    """What a run of Node could not load and ended on, or "". `found`: the counts, when it is a test runner."""
    if not of_node(argv):
        return ""
    if runner(argv):
        return not_loaded(f"{out}\n{err}") if found.get("errors") and not found.get("failed") else ""
    return not_loaded(stopped_on(err))


def crashed(returncode: int, out: str, err: str) -> str:
    """The error a program ended on, or "". `main().catch(e => { console.error(e); process.exit(1) })` ends on a crash
    too, and Node has no word of its own on that: the error is the line above the first stack. An exit code that
    nothing but the program itself can give is an answer, whatever it printed before."""
    if error := stopped_on(err):
        return error
    said = f"{out}\n{err}"
    frame = _FRAME.search(said) if returncode in (1, 2) else None
    return said[:frame.start()].rstrip().rpartition("\n")[2].strip() if frame else ""


def exit_alone(argv, returncode: int, out: str, err: str) -> str:
    """Why the exit code of a program on Node shows no defect by itself, or ""."""
    if error := crashed(returncode, out, err):
        return f"stopped on an error ({error[:140]})"
    return "Node also ends with 0 when what a script waits for never comes" if not returncode and own_script(argv) else ""


def silent(out: str, err: str) -> bool:
    """Whether a program said nothing at all."""
    return not (out.strip() or _WARNING.sub("", err).strip())


def steady(runs: list) -> list[str]:
    """What a script says on each of its runs, line by line, with a mark for each word that is another one each time:
    a temporary folder, a port. The hour is one also where three runs fit into one second."""
    lines = [[line.split() for line in _CLOCK.sub("…", _WARNING.sub("", text)).splitlines() if line.strip()]
             for text in runs]
    if len({len(run) for run in lines}) > 1:                       # no telling which line stands for which
        return [" ".join(line) for line in lines[0] if all(line in run for run in lines)]
    return [" ".join(words[0] if len(set(words)) == 1 else "…" for words in zip_longest(*same)) for same in zip(*lines)]


def nothing_new(was: list, now: list, whole: bool) -> bool:
    """Whether a script that ended with 0 had said the same where the defect is, on its way to it: it may have stopped
    before its answer. `was` and `now`: what each run said. As many lines as before, with one of them said more often,
    are an answer: `ok`, `WRONG` became `ok`, `ok`. `whole`: the runs of `was` are there from their first word; the
    end alone is compared otherwise."""
    had, said = steady(was), steady(now)
    if not whole:
        return set(said[-1:]) <= set(had)
    return set(said) <= set(had) and not (len(said) == len(had) and Counter(said) - Counter(had))


def last_word(err: str) -> str:
    """The error a program stopped on, or the last line on stderr that is no warning of Node's."""
    if waits := _UNSETTLED.search(err):
        return f"nothing settles `{waits[1].strip()}`"
    said = [line.strip() for line in _WARNING.sub("", err).splitlines() if line.strip()]
    return stopped_on(err) or (said[-1] if said else "")


def own_exit(returncode: int, err: str) -> bool:
    """Whether a program gave itself this exit code. Node ends on 1 for an error nobody caught, on 9 and 12 for an
    option it does not know, each with a word on stderr, and on 13 for a promise that nobody settled."""
    if returncode == 13 or not 0 < returncode < 126:
        return False
    return returncode not in (1, 2, 9, 12) or not last_word(err)
