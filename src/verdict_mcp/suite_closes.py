"""How each runner sets the lines it closes its tests with.

A gate whose exit code a pipe or a script lost is read off its output, and there "2 failed" is also the title of
a test, a line the code under test logs and what a checker counts. So a line is a runner's own only when all of
it is set as that runner sets it, from the first character to the last: the two spaces before Mocha's `1 failing`,
the names under Playwright's `1 failed`, the two decimals of pytest's time. The forms were read from the runners'
source and documents, and from their output where they run here (2026-12-23). Of a line in any other words
nobody can tell (`suite_doubt.py`).

What did not load or build is no failed test: it is counted under `errors` or a name of its own, because a
cited test that could not be built before a fix has not shown the defect.
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

try:
    from .tally import PYTEST_CLOSES
except ImportError:  # executed as a bare script
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from tally import PYTEST_CLOSES

GO, TAP, ONE_CLASS, BUILD = "go test -v", "TAP", "surefire, one class", "gradle, the build"
NOT_LOADED, OUTSIDE, UNEXPECTED = "files not loaded", "errors outside the tests", "unexpected successes"
BUILD_TOOL = "a build tool"                # starts the runners itself, and its 0 is a word on them all
RED_RUN = "runs that ended red"            # of a runner that says so and gives no number
UNDECIDED = "undecided"                    # what its runner fails on or not, as it is told
# A tool's own last word on the runs before it: it ended well over them, or red.
ENDED_WELL, ENDED_RED = "ended well", "ended red"


def _in(*, passed=r"(\d+) passed", failed=r"(\d+) failed", **others) -> dict:
    """What a close counts, by name. A pattern may match more than once: the numbers are added up."""
    return {"passed": passed, "failed": failed, **others}


_LOGGED = _in(passed=r"(?i)\b(?:passed|succeeded): *(\d+)", failed=r"(?i)\bfailed: *(\d+)",
              skipped=r"(?i)\bskipped: *(\d+)", errors=r"\bErrors: *(\d+)",
              collected=r"(?i)\btotal(?: tests)?: *(\d+)")
_XUNIT = _in(passed=r"OK \((\d+)", failed=r"Failures: *(\d+)", errors=r"Errors: (\d+)", skipped=r"Skip(?:ped|s): (\d+)",
             collected=r"(?:Tests|[Rr]un): (\d+)")
# One of the lines Playwright counts in, with the names it puts under a red or a flaky one.
_PLAYWRIGHT = (r"(?:  \d+ (?:failed|interrupted|flaky)(?:(?:\n {4}\S.* [›>] .*)+|(?=\n  \d+ (?:interrupted|flaky|"
               r"skipped|did not run|passed \()))|  \d+ (?:skipped|did not run)|  \d+ passed \([\d.]+\w+\)"
               r"|  \d+ errors? w(?:as|ere) not a part of any test, see above for details)")

# The runner, the whole of what it closes with, and what is counted there. Of two that begin at one place the
# first is taken.
_TABLE = (
    # Node's own runner, tape and QUnit. `| tail -5` leaves the last of its lines.
    ("node", r"(?:# |ℹ )(?:tests|suites|pass|fail) +\d+(?:\n(?:# |ℹ )[a-z_]+ .*)*",
     _in(passed=r" pass +(\d+)", failed=r" fail +(\d+)", errors=r" cancelled +(\d+)", skipped=r" skip(?:ped)? +(\d+)",
         collected=r" tests +(\d+)")),
    ("unittest", r"Ran \d+ tests?(?: in [\d.]+s|\.)(?:(?:\n.*){0,3}?\n(?:OK|FAILED|NO TESTS RAN)(?: \(.*\))?)?",
     {"collected": r"Ran (\d+)", "failed": r"(?<!expected )failures=(\d+)", "errors": r"errors=(\d+)",
      "skipped": r"skipped=(\d+)", UNEXPECTED: r"unexpected successes=(\d+)"}),
    # A module's result. The lines before it are one test class each, and close on the class's time: a test that
    # failed there may have passed when it ran again.
    ("surefire", r"(?:\[\w+\] )?Tests run: \d+, Failures: \d+, Errors: \d+, Skipped: \d+(?:, Flakes: \d+)?", _XUNIT),
    (ONE_CLASS, r"(?:\[\w+\] )?Tests run: \d+, Failures: \d+, Errors: \d+, Skipped: \d+, Time elapsed: .+",
     {UNDECIDED: r"(?:Failures|Errors): *(\d+)"}),
    ("surefire", r"(?:\[\w+\] )?There are test failures\.", {RED_RUN: r"^."}),
    ("junit", r"Tests run: \d+,  Failures: \d+|OK \(\d+ tests?\)", _XUNIT),
    ("junit", r"\[ +\d+ (?:tests (?:successful|failed)|containers failed) +\]",
     _in(passed=r"(\d+) tests successful", failed=r"(\d+) tests failed", **{NOT_LOADED: r"(\d+) containers"})),
    ("testng", r"Total tests run: \d+(?:, Passes: \d+)?, Failures: \d+, Skips: \d+"
               r"(?:\nConfiguration Failures: \d+, Skips: \d+)?", {**_XUNIT, "skipped": r"^.*Skips: (\d+)"}),
    ("phpunit", r"Tests: \d+, Assertions: \d+(?:, [A-Z][\w ]*: \d+)*\.|OK \(\d+ tests?, \d+ assertions?\)", _XUNIT),
    ("pest", r"  Tests: {2,}\d+ [a-z]+(?:, \d+ [a-z]+)*(?: \(\d+ assertions?\))?", _in(skipped=r"(\d+) skipped")),
    ("rspec", r"\d+ examples?, \d+ failures?(?:, \d+ errors)?(?:, \d+ pending)?"
              r"(?:, \d+ errors? occurred outside of examples)?",
     {"collected": r"(\d+) example", "failed": r"(\d+) failure", "skipped": r"(\d+) pending",
      "errors": r"(\d+) errors(?! occ)", OUTSIDE: r"(\d+) errors? occurred"}),
    ("minitest", r"\d+ (?:runs|tests), \d+ assertions, \d+ failures, \d+ errors, \d+ (?:skips|pendings, \d+ omissions, "
                 r"\d+ notifications)",
     {"collected": r"(\d+) (?:runs|tests)", "failed": r"(\d+) failures", "errors": r"(\d+) errors",
      "skipped": r"(\d+) (?:skips|pendings|omissions)"}),
    ("cargo", r"test result: (?:ok|FAILED)\. \d+ passed; \d+ failed; \d+ ignored(?:; .*)?",
     _in(skipped=r"(\d+) ignored")),
    ("nextest", r" *Summary \[ *[\d.]+s\] \d+(?:/\d+)? tests? run: .+",
     _in(failed=r"(\d+) (?:failed|timed out)", errors=r"(\d+) exec failed", skipped=r"(\d+) skipped")),
    ("dotnet", r"[ \t]*(?:Passed|Failed|Skipped)! +- Failed: *\d+, Passed: *\d+, Skipped: *\d+, Total: *\d+"
               r"(?:, Duration: .*)?|Total tests: \d+(?:\n +(?:Passed|Failed|Skipped): \d+)+"
               r"|Test run summary: .+(?:\n +[a-z]+: .+)+"
               r"|Test summary: total: \d+, failed: \d+, succeeded: \d+, skipped: \d+, duration: .+",
     {**_LOGGED, RED_RUN: r"^Test run summary: (?!Passed!)."}),
    ("dotnet", r"Tests suite completed successfully in \d+ attempts", {ENDED_WELL: r"^."}),
    ("xunit", r" +\S.*? Total: +\d+, Errors: +\d+, Failed: +\d+, Skipped: +\d+(?:, Not Run: +\d+)?, Time: +[\d.,]+s",
     _LOGGED),
    ("nunit", r" *Test Count: \d+, Passed: \d+, Failed: \d+, .+", _LOGGED),
    ("pester", r"Tests Passed: \d+, Failed: \d+, Skipped: \d+.*", _LOGGED),
    ("vitest", r"(?:[ \t]*Test Files +.*\n)?[ \t]*Tests +(?:no tests|\d+ [a-z ]+(?:\| \d+ [a-z ]+)*\(\d+\))"
               r"(?:\n *Type Errors .*)?(?:\n *Errors +\d+ errors?)?",
     _in(passed=r"(?m)^ *Tests .*?(\d+) passed", failed=r"(?m)^ *Tests .*?(\d+) failed",
         skipped=r"(?m)^ *Tests .*?(\d+) skipped", collected=r"(?m)^ *Tests .*\((\d+)\)",
         **{NOT_LOADED: r"(?m)^ *Test Files .*?(\d+) failed", OUTSIDE: r"(?m)^ *Errors +(\d+)"})),
    ("jest", r"(?:Test Suites: .* total\n)?Tests: +(?:\d+ [a-z]+, )*\d+ total",
     _in(passed=r"Tests:.*?(\d+) passed", failed=r"Tests:.*?(\d+) failed", skipped=r"Tests:.*?(\d+) skipped",
         collected=r"Tests:.*?(\d+) total", **{NOT_LOADED: r"Test Suites:.*?(\d+) failed"})),
    ("mocha", r"  \d+ passing \([\d.]+\w+\)(?:\n  \d+ pending)?(?:\n  \d+ failing)?|  \d+ failing",       # Cypress too
     _in(passed=r"(\d+) passing", failed=r"(\d+) failing")),
    ("node-tap", r"Asserts: +\d+ pass +\d+ fail +(?:\d+ [a-z]+ +)*\d+ of \d+ complete",
     _in(passed=r"(\d+) pass", failed=r"(\d+) fail", skipped=r"(\d+) skip")),
    ("ava", r"  ─+\n(?:[ \t]*\n)?  \d+ (?:tests?|hooks?|known|uncaught|unhandled) .+(?:\n  \d+ .+)*",
     _in(passed=r"(\d+) tests? passed", failed=r"(\d+) tests? failed",
         errors=r"(\d+) (?:hooks? failed|uncaught|unhandled)")),
    ("jasmine", r"\d+ specs?, \d+ failures?(?:, \d+ pending specs?)?",
     {"collected": r"(\d+) specs?,", "failed": r"(\d+) failure", "skipped": r"(\d+) pending"}),
    ("karma", r".+: Executed \d+ of \d+(?: \(\d+ FAILED\))?(?: \(skipped \d+\))?(?: [A-Z]+)? \(.+\)"
              r"|TOTAL: (?:\d+ FAILED, )?\d+ SUCCESS",
     {"collected": r"Executed (\d+)", "passed": r"(\d+) SUCCESS", "failed": r"(\d+) FAILED",
      RED_RUN: r" (?:ERROR|DISCONNECTED) \("}),
    ("playwright", rf"{_PLAYWRIGHT}(?:\n{_PLAYWRIGHT})*",
     _in(passed=r"(?m)^  (\d+) (?:passed|flaky)", failed=r"(?m)^  (\d+) failed$", skipped=r"(?m)^  (\d+) skipped$",
         errors=r"(?m)^  (\d+) (?:interrupted$|errors? w)")),
    ("cypress", r" *(?:[✖×xX] +\d+ of \d+ failed \(\d+%\)|[✔√] +All specs passed!)(?: .*)?",
     _in(failed=r"(\d+) of \d+ failed")),
    ("webdriverio", r"Spec Files:[ \t]+(?:\d+ [a-z]+, )+\d+ total \(\d+% completed\) in .+", _in()),
    ("testcafe", r" \d+/\d+ failed \((?:\d+[hm] )*\d+m?s\)| \d+ passed \((?:\d+[hm] )*\d+m?s\)",
     _in(failed=r" (\d+)/\d+ failed")),
    ("cucumber", r"\d+ [sS]cenarios? \(\d+ [a-z]+(?:, \d+ [a-z]+)*\)",
     _in(failed=r"(\d+) (?:failed|ambiguous)", **{UNDECIDED: r"(\d+) (?:undefined|pending)"})),
    ("behave", r"\d+ scenarios? passed(?:, \d+ [a-z_]+)+",
     _in(passed=r"(\d+) scenario", errors=r"(\d+) (?:[a-z]+_)?error")),
    ("robot", r"\d+ (?:critical )?(?:tests?|tasks?)(?: total)?, \d+ passed, \d+ failed(?:, \d+ skipped)?", _in()),
    ("deno", r"(?:ok|FAILED) \| \d+ passed(?: \(\d+ steps?\))? \| \d+ failed(?: \(\d+ steps?\))?"
             r"(?: \| \d+ [a-z ]+(?:\(\d+ steps?\))?)* ?\([^()\n]+\)", _in()),
    ("bun", r"(?: \d+ .+\n){1,9}Ran \d+ tests? across \d+ files?\..*",
     _in(passed=r"(?m)^ (\d+) pass$", failed=r"(?m)^ (\d+) fail$", errors=r"(?m)^ (\d+) errors?$")),
    ("gradle", r"\d+ tests? completed, \d+ failed(?:, \d+ skipped)?",
     {"collected": r"(\d+) tests?", "failed": r"(\d+) failed", "skipped": r"(\d+) skipped"}),
    ("gradle", r"(?:> )?There were failing tests\. See the \w+ at: .+", {RED_RUN: r"^."}),
    (BUILD, r"BUILD (?:SUCCESSFUL|FAILED) in .+", {ENDED_WELL: r"SUCCESSFUL", ENDED_RED: r"FAILED"}),
    ("exunit", r"(?:\d+ [a-z]+, )*\d+ tests?, \d+ failures?(?:, \d+ [a-z ]+)*(?: in \d+ seconds?)?",       # and bats
     {"collected": r"(\d+) tests?", "failed": r"(\d+) (?:failure|timed out)", "errors": r"(\d+) invalid",
      "skipped": r"(\d+) skipped"}),
    ("exunit", r"Result: \d+(?:/\d+)? passed.*(?:\n[ \t]*)?(?:\nFailed: .+)?",
     _in(passed=r"Result: (\d+)", failed=r"Failed: (\d+)", errors=r"(\d+) invalid")),
    ("dart", r"\d+:\d\d \+\d+(?: ~\d+)?(?: -\d+)?: (?:Some tests failed\.|All tests passed!).*",
     _in(passed=r" \+(\d+)", failed=r" -(\d+): Some")),
    ("swift", r"[ \t]*Executed \d+ tests?, with (?:\d+ tests? skipped and )?\d+ failures? \(\d+ unexpected\) in .+",
     {"collected": r"Executed (\d+)", "failed": r"(\d+) failure", "skipped": r"(\d+) tests? skip"}),
    ("swift", r"(?:\S{1,3} +)?Test run with \d+ tests?(?: in \d+ suites?)? (?:passed|failed) after .+",
     _in(passed=r"run with (\d+) .*passed after", failed=r"failed after .* with (\d+) issue")),
    ("xcodebuild", r"\*\* TEST (?:EXECUTE )?(?:FAILED|SUCCEEDED) \*\*",
     {RED_RUN: r"FAILED", ENDED_RED: r"FAILED", ENDED_WELL: r"SUCCEEDED"}),
    ("gtest", r"\[  FAILED  \] \d+ (?:tests?|test\(s\)), listed below:|\[  PASSED  \] \d+ (?:tests?|test\(s\))\.",
     _in(passed=r"PASSED  \] (\d+)", failed=r"FAILED  \] (\d+)")),
    ("ginkgo", r"(?:FAIL|SUCCESS)!(?: - .+)? -- \d+ Passed \| \d+ Failed \| .+|FAIL! -- A \w+ node failed .+",
     _in(passed=r"(\d+) Passed", failed=r"(\d+) Failed", **{RED_RUN: r"^FAIL"})),
    # The assertions after its test cases are those of tests that should fail too.
    ("catch2", r"(?:\[doctest\] )?test cases: +\d+(?: +\| +\d+ [a-z]+(?: as expected)?)+(?: *\|)?"
               r"(?:\n(?:\[doctest\] )?assertions: .+)?|All tests passed \(\d+ assertions? in \d+ test cases?\)",
     _in(passed=r"^.*?(\d+) (?:passed|test case)", failed=r"^.*?(\d+) failed(?! as)")),
    # The newest one does not say how many failed when none did.
    ("ctest", r"\d+% tests passed(?:, \d+ tests? failed)? out of \d+",
     {"collected": r"out of (\d+)", "failed": r"(\d+) tests? failed"}),
    ("automake", r"# TOTAL: +\d+(?:\n# [A-Z]+: +\d+)+",
     _in(passed=r" PASS: +(\d+)", failed=r" (?:FAIL|XPASS): +(\d+)", errors=r"ERROR: +(\d+)", skipped=r"SKIP: +(\d+)",
         collected=r"TOTAL: +(\d+)")),
    ("meson", r"Ok: +\d+ *(?:\n(?:Expected Fail|Fail|Unexpected Pass|Skipped|Ignored|Timeout): +\d+ *)+",
     _in(passed=r"Ok: +(\d+)", failed=r"(?m)^(?:Fail|Unexpected Pass|Timeout): +(\d+)", skipped=r"Skipped: +(\d+)")),
    ("boost", r"\*\*\* (?:\d+ failures? (?:is|are) detected|No errors detected|Errors whe?re detected in ).*",
     {"failed": r"(?<!\d)(\d+) failures? \w+ detected(?! \(\1 )", RED_RUN: r"Errors whe?re"}),
    ("unity", r"\d+ Tests \d+ Failures \d+ Ignored *",
     {"collected": r"(\d+) Tests", "failed": r"(\d+) Failures", "skipped": r"(\d+) Ignored"}),
    # A step that failed in Zig's build may be one that did not compile.
    ("zig", r"Build Summary: \d+/\d+ steps succeeded.*|\d+ passed; \d+ skipped; \d+ failed\.|All \d+ tests passed\.",
     _in(passed=r"(\d+)(?:/\d+)?(?: tests)? passed", failed=r"(?:tests passed|skipped); .*?(\d+) failed",
         **{RED_RUN: r"steps succeeded; \d+ failed"})),
    ("prove", r"Files=\d+, Tests=\d+, .*\nResult: [A-Z]+.*", {"collected": r"Tests=(\d+)", RED_RUN: r"Result: FAIL"}),
    # Which ends well over an environment that it was told to ignore the outcome of.
    ("tox", r"  (?:evaluation failed :\(|congratulations :\)) \([\d.]+ seconds\)",
     {RED_RUN: r"failed", ENDED_RED: r"failed", ENDED_WELL: r"congratulations"}),
    # With `2 runs` in it, a test that failed may have passed when it ran again.
    ("gotestsum", r"DONE (?:\d+ runs, )?\d+ tests?(?:, \d+ [a-z]+)* in [\d.]+m?s",
     {"collected": r"(\d+) tests?", "skipped": r"(\d+) skipped", "failed": r"DONE \d+ tests?.*?(\d+) failure",
      "errors": r"DONE \d+ tests?.*?(\d+) error", UNDECIDED: r"DONE \d+ runs.*?(\d+) (?:failure|error)",
      ENDED_WELL: r"DONE \d+ runs"}),
    ("newman", r"│ +(?:iterations|requests|test-scripts|prerequest-scripts|assertions) │ +\d+ │ +\d+ │",
     {"failed": r"│ +(\d+) │$"}),
    ("sbt", r"\[(?:info|error)\] (?i:passed|failed|error): (?i:total) \d+, (?i:failed) \d+, (?i:errors) \d+, .+",
     _in(passed=r"(?i)passed (\d+)", failed=r"(?i)failed (\d+)", errors=r"(?i)errors (\d+)")),
    ("scalatest", r"(?:(?:\[info\] )?Suites: completed \d+, aborted \d+\n)?"
                  r"(?:\[info\] )?Tests: succeeded \d+, failed \d+, canceled \d+, ignored \d+, pending \d+",
     _in(passed=r"succeeded (\d+)", failed=r"failed (\d+)", **{NOT_LOADED: r"aborted (\d+)"})),
    ("clojure", r"Ran \d+ tests containing \d+ assertions\.\n\d+ failures, \d+ errors\.",
     {"collected": r"Ran (\d+)", "failed": r"(\d+) failures", "errors": r"(\d+) errors"}),
    ("tasty", r"\d+ out of \d+ tests failed \([\d.]+s\)|All \d+ tests passed \([\d.]+s\)",
     _in(passed=r"All (\d+)", failed=r"(\d+) out of")),
    ("busted", r"\d+ success(?:es)? / \d+ failures? / \d+ errors? / \d+ pending : [\d.]+ seconds",
     _in(passed=r"(\d+) success", failed=r"(\d+) failure", errors=r"(\d+) error")),
    ("testthat", r"\[ FAIL \d+ \| WARN \d+ \| SKIP \d+ \| PASS \d+ \]",
     _in(passed=r"PASS (\d+)", failed=r"FAIL (\d+)")),
    ("julia", r"(?:ERROR: )?(?:LoadError: )?Some tests did not pass: \d+ passed, \d+ failed, \d+ errored, "
              r"\d+ broken\..*", _in(errors=r"(\d+) errored")),
    ("forge", r"Suite result: (?:ok|FAILED)\. \d+ passed; \d+ failed; \d+ skipped; .+"
              r"|Ran \d+ test suites? in .+: \d+ tests passed, \d+ failed, \d+ skipped \(\d+ total tests\)",
     _in(passed=r"(\d+) (?:tests )?passed")),
    ("bazel", r"Executed \d+ out of \d+ tests?: .+",
     _in(passed=r"(\d+) tests? pass", failed=r"(\d+) fails? (?!to build)", errors=r"(\d+) fails? to build")),
    ("elm", r"TEST RUN (?:FAILED|PASSED)\n(?:[ \t]*\n)?Duration: .+\nPassed: +\d+\nFailed: +\d+", _LOGGED),
    ("qt", r"Totals: \d+ passed, \d+ failed, \d+ skipped, \d+ blacklisted, \d+ms", _in()),
    ("stestr", r"Ran: \d+ tests? in .+(?:\n - [A-Z][\w ]*: \d+)+",
     _in(passed=r"- Passed: (\d+)", failed=r"- Failed: (\d+)", skipped=r"- Skipped: (\d+)")),
    ("pytest", PYTEST_CLOSES, _in(failed=r"(\d+) (?:subtests )?failed", errors=r"(\d+) errors?",
                                  skipped=r"(\d+) skipped", xfailed=r"(\d+) xfailed",
                                  subtests=r"(\d+) subtests passed")),
    # One that broke before it had a test to run: a conftest.py that does not load, an option nobody knows.
    ("pytest", r"ImportError while loading conftest '.+'\.|(?:python -m )?(?:pytest|py\.test): error: .+"
               r"|ERROR: usage: .+ \[file_or_dir\] \[\.\.\.\]\n.+: error: .+|INTERNALERROR> Traceback \(most .+"
               r"|ERROR: (?:Missing required plugins: |Error importing plugin \").+", {RED_RUN: r"^."}),
    # `go test` prints no totals: a line for each test that failed, and one for each package after its own.
    (GO, r"--- FAIL: \S+ \([\d.]+s\)", {"failed": r"FAIL"}),
    (GO, r"(?:FAIL|ok)[ \t]+\S+[ \t]+(?:[\d.]+s|\(cached\)|\[\w+ failed\]).*", {"passed": r"^ok", "errors": r"^FAIL"}),
    # And TAP says its plan, `1..3`, and each result.
    (TAP, r"1\.\.[1-9]\d*", {"collected": r"\.\.(\d+)"}),
    (TAP, r"(?:not )?ok \d+\b.*", {"passed": r"^ok", "failed": r"^not ok(?!.*# (?i:todo|skip))"}),
)
_CLOSE = re.compile("(?m)^(?:" + "|".join(f"(?P<_{n}>{line})" for n, (_, line, _) in enumerate(_TABLE)) + r")[ \t]*$")
_COUNTS = tuple({what: re.compile(pattern) for what, pattern in fields.items()} for _, _, fields in _TABLE)


def closes(text: str) -> list[tuple[int, str, str, dict]]:
    """Each line or block of `text` that a runner closes with: where it begins, whose it is, its words and what
    it counts, a sign without a number as 1."""
    found = []
    for m in _CLOSE.finditer(text):
        n, said = int(m.lastgroup[1:]), m.group(0)
        found.append((m.start(), _TABLE[n][0], said, {
            what: sum(int(each) if each.isdigit() else 1 for each in numbers)
            for what, pattern in _COUNTS[n].items() if (numbers := pattern.findall(said))}))
    return found
