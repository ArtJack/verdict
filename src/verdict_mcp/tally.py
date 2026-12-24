"""Whether a line of output is a runner's tally of its tests, or only holds a number beside the same words.

A test's title ("locks the account after 3 failed logins") and a line the code under test logs ("import
finished: 8 loaded, 2 failed") carry what a summary carries. Read as one, a green suite behind `npm test`
was a red gate, and a cited test that passed had failed (2026-12-23). A tally counts tests and nothing else:

- each number with a word after it counts tests, or how they ended: `8 loaded` counts something else, and
  so does `3 failed logins`;
- it counts two things, or says that they are tests: `1 failed` alone is Playwright's only as Playwright
  sets it, and `3 errors, 1 warning` is a checker's;
- beside a runner's words it holds at most a label in front: `api-1 | 1 failed, 5 passed`;
- it is not the line of a test that passed: `✓ prints 1 failed, 2 passed`.
"""
from __future__ import annotations

import re

# How pytest closes a run: its time has two decimals, and past a minute the hours beside them. Between its `=` a
# plugin may count in words of its own; a bare line in other words than pytest's is something a test printed.
_OUTCOME = r"\d+ (?:passed|failed|errors?|skipped|deselected|xfailed|xpassed|warnings?|rerun|subtests \w+)"
_TIMED = r" in \d+\.\d\d(?:s(?: \([\d:, a-z]+\))?| seconds)"
PYTEST_CLOSES = rf"(?:{_OUTCOME}(?:, {_OUTCOME})*{_TIMED}|=+ \d+ [a-z ]+(?:, \d+ [a-z ]+)*{_TIMED} =+)"
_CLOSES = re.compile(rf"\s*(?:{PYTEST_CLOSES}|(?=\d.* passed\b){_OUTCOME}(?:, \d+ [a-z ]+)*{_TIMED})\s*$"
                     r"|  \d+ passed \([\d.]+\w+\)\s*$")                                      # Playwright

_TESTS = {"test", "tests", "spec", "specs", "suite", "suites", "scenario", "scenarios", "example", "examples",
          "subtests", "assertion", "assertions"}
_ENDED = {"passed", "failed", "skipped", "xfailed", "xpassed", "flaky", "interrupted"}
_COUNTED = _TESTS | _ENDED | {
    "failure", "failures", "error", "errors", "pending", "todo", "ignored", "deselected", "cancelled", "canceled",
    "retried", "rerun", "succeeded", "total", "warning", "warnings", "of"}
# What else a runner says in the line it counts in.
_SAID = _COUNTED | {"in", "out", "and", "run", "ran", "completed", "executed", "finished", "file", "files",
                    "result", "results", "summary", "did", "not", "with"}
_COUNT = re.compile(r"(?<![\w.\[\"'`])\d+[ \t]+([a-z]+)(?:[ \t]+([a-z]+))?")
_TIME = re.compile(r"(?<!\d)\d+(?:\.\d+)?[ \t]?(?:ms|s|m|secs?|seconds?|mins?|minutes?)\b")
_WORD = re.compile(r"[A-Za-z]{2,}")
_OF_A_PASS = re.compile(r"\s*(?:[✓✔√]|ok \d|PASS\b)")


def closes_a_run(line: str) -> bool:
    """Whether pytest, or Playwright, ends a run on a line like this, to the letter."""
    return bool(_CLOSES.match(line))


def is_tally(line: str) -> bool:
    if closes_a_run(line):
        return True
    line = _TIME.sub(" ", line)
    counts = list(_COUNT.finditer(line))
    if _OF_A_PASS.match(line) or any(m[1] not in _COUNTED or (m[2] and m[2] not in _SAID) for m in counts):
        return False
    counted, words = {m[1] for m in counts}, {word.lower() for word in _WORD.findall(line)}
    if not (words & _TESTS and counts or len(counts) > 1 and counted & _ENDED):
        return False
    if words <= _SAID:
        return True
    label = line[:counts[0].start()].rstrip()
    labelled = not label[-1:].isalnum() or bool(set(_WORD.findall(label.lower())[-1:]) & _SAID)
    return labelled and len(counts) > 1 and ("passed" in counted or bool(words & _TESTS))
