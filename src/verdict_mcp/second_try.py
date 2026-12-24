"""Whether `first || again` runs the same tests twice, or in its second try only the ones that failed.

Two tries of one runner may differ in how the run looks and how it is spread, and in the runner's own word for
"only what failed". Any other word may pick other tests, or test them otherwise.
"""
from __future__ import annotations

import re

# What two tries of the same tests may differ in: how the run looks or is spread, a run of only the tests
# that failed, one that stops at a failure. Any other word may pick other tests, or test them otherwise.
_LOOKS = re.compile(r"-[qvs]+|-r[fEsxXpPaAwN]+|-n(?:\d+|auto|logical)|-i|--(?:ff|failed-first|runInBand|verbose|"
                    r"silent|no-cov|cov-append|no-build|no-header|(?:tb|color|durations|workers|retries|reporter)=\w+)")
_HOW_MANY = ("-n", "--maxfail", "--bail"), re.compile(r"\d+|auto|logical")      # in two words: `-n 4`
_ONLY_FAILED = re.compile(r"--lf|--last-failed|--onlyFailures|--only-failures|-f")
_STOPS_EARLY = re.compile(r"-[qvs]*x[qvs]*|-b|--(?:exitfirst|(?:maxfail|max-failures|bail)(?:=\d+)?|stop-on-\w+)|"
                          r"--?fail-?fast")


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
