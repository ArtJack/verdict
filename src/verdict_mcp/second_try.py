"""Whether `first || again` runs the same tests twice, or in its second try only the ones that failed.

Two tries of one runner may differ in how the run looks, where its report goes and how it is spread, and in the
runner's own word for "only what failed". Any other word may pick other tests, or test them otherwise.
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

try:
    from .suite_closes import GO
except ImportError:  # executed as a bare script
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from suite_closes import GO

# How a run looks, where it writes what it found, and how it is spread.
_LOOKS = re.compile(
    r"-[qvs]+|-r[fEsxXpPaAwN]+|-[nj]=?(?:\d+|auto|logical)|-i|-count=1|--(?:ff|failed-first|runInBand|verbose|silent|"
    r"no-cov|cov-append|no-build|no-restore|no-header|cov|coverage|parallel|output-on-failure|state=save|"
    r"(?:tb|color|durations|workers|retries|dist|lfnf|jobs|parallel|maxWorkers|test-threads)=\w+|"
    r"(?:reporter|test-reporter|cov|cov-report|junit-?xml|html|outputFile|output-junit|log-junit|junitfile)=\S+)")
_ONLY_FAILED = re.compile(r"--(?:lf|last-failed|onlyFailures|only-failures|failed|rerun-failed|rerunfailed=\S+|"
                          r"filter-status=failed|state=(?:\w+,)*failed(?:,\w+)*)|@\S*(?:rerun|fail)\S*|testQuick")
_STOPS_EARLY = re.compile(r"-[qvs]*x[qvs]*|--(?:exitfirst|(?:maxfail|max-failures|bail)(?:=\d+)?|stop-on-\w+)|"
                          r"--?fail-?fast")
# Options that take the word after them, `--dist loadfile`, and those that take it when it is a number, `-n 4`.
_TAKES_A_WORD = re.compile(r"--(?:dist|tb|lfnf|reporter|test-reporter|cov|cov-report|junit-?xml|html|outputFile|"
                           r"output-junit|log-junit|junitfile|rerunfailed|filter-status)")
_TAKES_A_NUMBER = re.compile(r"-[nj]|--(?:maxfail|max-failures|bail|durations|workers|retries|jobs|parallel"
                             r"|test-threads)")
_NUMBER = re.compile(r"\d+|auto|logical")
# What a runner's own options are in the words above. `-f` is Jest's "only failures", and a format elsewhere.
_WRITES = {"behave": "-f --format -o --outfile", "cucumber": "-f --format -o --out", "rspec": "-f --format -o --out",
           "robot": "-o --output -l --log -r --report -d --outputdir -x --xunit"}
_IN_LONG = {**{runner: dict.fromkeys(options.split(), "--reporter") for runner, options in _WRITES.items()},
            "jest": {"-f": "--onlyFailures", "-b": "--bail"}, "mocha": {"-b": "--bail", "-R": "--reporter"},
            "unittest": {"-b": "--verbose", "-f": "--failfast"}, "ctest": {"-V": "--verbose", "-VV": "--verbose"},
            GO: {"-p": "--parallel", "-parallel": "--parallel"}}
_IN_LONG["robot"]["-R"], _IN_LONG["rspec"]["-b"] = "--rerunfailed", "--verbose"
# The runners that know a test that failed by its name, whatever paths they are given. pytest looks for it in the
# project's own paths, and where it finds none it runs all that is there.
_BY_NAME = {"behave", "ctest", "cucumber", "exunit", "jest", "playwright", "prove", "rspec"}


def _in_long(words: list[str], runner: str) -> list[str]:
    """The words of a step, each option in one with the word it takes: `-n 4` is `-n=4`."""
    long, rest, out = _IN_LONG.get(runner, {}), list(words), []
    while rest:
        option, given, value = rest.pop(0).partition("=")
        option = long.get(option, option)
        if not given and rest and (_TAKES_A_WORD.fullmatch(option) and not rest[0].startswith("-") or
                                   _TAKES_A_NUMBER.fullmatch(option) and _NUMBER.fullmatch(rest[0])):
            given, value = "=", rest.pop(0)
        out.append(f"{option}{given}{value}")
    return out


def _which_tests(words: list[str]) -> list[str]:
    """What is left of a step without what two tries of the same tests may differ in."""
    kept = ["test" if word == "testQuick" else word for word in words if word == "testQuick" or not any(
        may.fullmatch(word) for may in (_LOOKS, _ONLY_FAILED, _STOPS_EARLY))]                   # sbt's `testQuick`
    return kept[:-1] if kept[-1:] == ["--"] else kept                                           # `tox -- --lf`


def second_try(first: list[str], again: list[str], runner: str, own: int) -> str:
    """What a step is to the one before it that starts the same runner: "again" when it runs the same tests, "failed"
    when it runs only those that had failed, "" when nobody can tell. The runner's `own` arguments begin after so
    many words, or nobody knows where."""
    tests = [_which_tests(_in_long(words, runner)) for words in (first, again)]
    if not any(map(_ONLY_FAILED.fullmatch, _in_long(again, runner))):
        return "again" if tests[0] == tests[1] else ""
    if any(map(_STOPS_EARLY.fullmatch, _in_long(first, runner))):
        return ""                                      # what never ran is not among what failed
    if tests[0] == tests[1]:
        return "failed"
    asked, asks = (_which_tests(_in_long(words[own:], runner)) for words in (first, again))
    no_path = [word for before, word in zip(["", *asked], asked) if before.startswith("-") or word.startswith("-")]
    return "failed" if own and runner in _BY_NAME and first[:own] == again[:own] and asks == no_path else ""
