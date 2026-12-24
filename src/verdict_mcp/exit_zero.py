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

import sys
from pathlib import Path

try:
    from .gate_command import _worth
    from .suite_summary import _TESTS, _WRONG, _bad, _ran, _said
except ImportError:  # executed as a bare script
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from gate_command import _worth
    from suite_summary import _TESTS, _WRONG, _bad, _ran, _said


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
