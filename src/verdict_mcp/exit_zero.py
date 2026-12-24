"""What a command that ended 0 leaves out: the tests its own runners counted as failed.

`verdict-facts` reads a gate's result off its exit code, and that code is not always the runner's.
`pytest -q | tail -5` ends with tail's, and `… || true` with none, so a red suite was recorded as
`suite: pass` beside `failed: 1` (2026-12-22). What a 0 is worth is in the command (`gate_command.py`):

- A runner the command starts itself, alone or in a chain of `&&`, ended 0 on its own word, and a line
  some test printed ("3 failed, 10 synced in 2.50s") is no word against it.
- `first || again` on the same tests is a retry: the tests that failed passed when they ran again, and that
  was recorded as a red suite (VERDICT-F-100). It is one runner on the same tests, or one command twice in
  the same words, `npm test || npm test`. The gate says a line of its own between the two (`marked`), so
  that nobody guesses from the output whether there was a second try, and which of them said what. A second try
  that ran no test makes up for none. One that ran fewer than had failed may have run them all: pytest counts a
  test that fails in its body and again when it is taken down twice, and each of its subtests.
- A build tool, `mvn test`, starts runners nobody named and ends red when one of them does. What a runner closes
  with there counts, and a line of another kind is no word against it.
- Behind a pipe, a `;` or a script nobody can tell, so the output is read. A line set as a runner sets its own
  (`suite_closes.py`), with failed tests in it, makes the gate red: a second suite looks there just like a
  second try, and a red package of a workspace, with a bigger green one after it, was taken for its own retry
  (2026-12-23). A line that counts them in words nobody here knows (`suite_doubt.py`) leaves the gate green
  and takes the unqualified `pass`.
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

try:
    from .facts_suite import _ANSI, _TOTAL_ONLY, CHECKER, _counts, _with_passes
    from .gate_failures import _clean
    from .suite_closes import BUILD_TOOL
    from .suite_summary import _TESTS, _WRONG, _bad, _ran, said_of_tests
except ImportError:  # executed as a bare script
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from facts_suite import _ANSI, _TOTAL_ONLY, CHECKER, _counts, _with_passes
    from gate_failures import _clean
    from suite_closes import BUILD_TOOL
    from suite_summary import _TESTS, _WRONG, _bad, _ran, said_of_tests

# A run that stopped at a failure as its project's settings say, or could not load every test: what it left out is
# not among the tests that failed. Jest says how many files it ran of how many.
_STOPPED = re.compile(r"(?m)^(?:!+ .*(?:stopping after \d+ failures?|Interrupted: \d+ errors? during collection).* !+"
                      r"|[ \t]*Testing stopped early after \d+ .*|  \d+ did not run)$")
_OF_ALL = re.compile(r"(?m)^Test Suites: (?:\d+ failed, )?(?:(\d+) skipped, )?(?:\d+ passed, )?(\d+) of (\d+) total$")
_HIDDEN = "a pipe, `|| true`, a later command or a script hid the runner's exit code"


def _stopped_early(output: str) -> bool:
    text = _ANSI.sub("", output)
    return bool(_STOPPED.search(text)) or any(
        int(skipped or 0) + int(ran) < int(every) for skipped, ran, every in _OF_ALL.findall(text))


def behind_zero(returncode, counts: dict, dialect: str | None, printed: list[str], worth: tuple[set, str],
                repo=None) -> dict:
    """What a gate that ended 0 has to say of its own tests, as keys of its record. `exit_hidden`: tests failed
    and the exit code was lost, so the gate is red. `failed_first`: they failed and the command ran them again
    until they passed. `exit_unsure`: a line may count failed tests, and nobody can tell. The gate is green over
    the last two, and no unqualified `pass` stands over it. `printed` holds the output of each of its `tries`, and
    `worth` is what `gate_command.worth` says of its command."""
    if returncode != 0:
        return {}
    runners, again = worth
    read = [said_of_tests(output, runners) for output in printed]
    rows, doubt = [found for found, _ in read], read[-1][1]
    last, named = rows[-1], bool(runners) and BUILD_TOOL not in runners
    if named:                                          # each runner's last word on its tests
        last = [(name, {k: v for k, v in row.items() if k in _TESTS}) for name, row in dict(last).items()]
    if str(dialect).startswith("report/"):             # and its report file has it before the output
        last, doubt = [*([] if named else last), (str(dialect), counts)], ""
    red, first = (next((row for name, row in some if _bad(row)), {})
                  for some in (last, [row for each in rows[:-1] for row in each]))
    stopped = again == "failed" and any(map(_stopped_early, printed[:-1]))
    failed_ran = [(sum(_bad(row) for _, row in one), sum(_ran(row) for _, row in another))
                  for one, another in zip(rows, rows[1:])] if again == "failed" else []
    none = any(failed and not ran for failed, ran in failed_ran)
    fewer = next((ran for failed, ran in failed_ran if failed > ran), 0)
    bad = ", ".join(f"{n} {k}" for k in _WRONG if (n := (red or first).get(k)))
    if red or stopped or none:
        why = ("a try stopped before every test had run, and the next one ran only what had failed" if not red
               and stopped else "no test was counted in its second try of what had failed" if not red else
               "an option or a plugin of the runner's own keeps it out of the exit code" if runners else
               f"{_HIDDEN}. A gate whose tests are tried again says so in the profile's command: `first || again`, "
               "the same words twice, or the runner by its name and at most `--lf` or its like added")
        return {"exit_hidden": f"the command ended 0 and its runner counted {bad or 'failed tests'}: {why}"}
    said = {}
    if len(printed) > 1:
        them = f", which ran {fewer} test{'s' if fewer > 1 else ''}: a flaky test, or one that was not run again" \
            if fewer else ": a flaky test"
        said["failed_first"] = (f"the runner counted {bad}, and none when the command ran it again{them}" if bad else
                                "a try of its command did not end 0, and the next one did")
    if doubt:
        said["exit_unsure"] = (
            f"`{_clean(doubt.strip(), str(repo) if repo else None, 120)}` may count tests that failed, and {_HIDDEN}, "
            "or the tool ran them again itself, or was told to go on over them: "
            "let the profile's command start the runner itself, or write a report file (`{report}`)")
    return said


def green_counts(printed: list[str], again: str, counts: dict, dialect: str | None,
                 first: tuple[dict, str] | None = None, doubted: bool = False) -> tuple[dict, str | None]:
    """The counts of a gate that ended 0 and stays green, which hold no failed test. A command that tried its tests
    again has the last try's, or, where that one ran only what had failed, the first one's, from its report file
    (`first`) if it wrote one: those passed since, as many as ran. So did the ones a runner like `gotestsum
    --rerun-fails` ran again itself, and where it prints no passes, they are what its total leaves. Where a line
    may count tests that failed (`doubted`), nobody knows that they did, and they are not among the passed."""
    if dialect == CHECKER:
        return counts, dialect
    written = str(dialect).startswith("report/")
    if len(printed) > 1 and not written:
        counts, dialect = _counts(printed[-1], 0)
    begun, name = (first or _counts(printed[0], None)) if len(printed) > 1 and again == "failed" else ({}, None)
    if any(begun.values()):                            # or the first try broke before it had a test to count
        failed = sum(begun.get(what, 0) for what in _TESTS)
        twice = max(0, failed - _ran(counts)) if counts else 0
        counts, dialect = {what: n for what, n in begun.items() if what not in _TESTS}, name
        counts["passed"] = counts.get("passed", 0) + failed - twice
        if "collected" in counts:
            counts["collected"] -= twice
    elif written:
        return counts, dialect
    green = {what: n for what, n in counts.items() if not n or what not in _TESTS}
    if dialect in _TOTAL_ONLY and "collected" in green and not doubted:
        green.pop("passed", None)
    return _with_passes(green, str(dialect)), dialect
