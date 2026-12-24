"""The one file a finding is about, for the experiment that closes a finding nobody named.

On the previous commit, where the finding stood open, its test or its repro shows the defect. On the same
commit with one file as HEAD has it, the first of the product's own that the finding cites, it does not.
Nothing else differs between the two, so it is that change which mends it, and `mended_by` names the file.

Two commits say less than that. A golden file rewritten to the defect's own value, a test double that
learned to look away, settings for the tests and a function renamed with its test each turned a live
Critical into a verified fix with nothing mended, and every rule about which of the changed files matter
was led round in the next review (2026-12-23). What one file cannot show is left to a tester, with the
reason (`waits`): a fix in another file or in several, and a test that came with the fix.
"""
from __future__ import annotations

import os
import posixpath
import re
import sys
from pathlib import Path

try:
    from .anchors import refs_in
    from .languages import is_test_path, language_of
    from .tree_state import _git, content
except ImportError:  # executed as a bare script
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from anchors import refs_in
    from languages import is_test_path, language_of
    from tree_state import _git, content

_DJANGOS = re.compile(r"(?:^|/)tests?\.py$")                       # `shop/tests.py`, as startapp writes it
_DOTTED = re.compile(r"[A-Za-z_]\w*(?:\.[A-Za-z_]\w*)*")
_WORDS = re.compile(r"[A-Z]?[a-z]+|[A-Z]+(?![a-z])")
# What stands in for the product under a test, by a word of its path: `FakeGateway.java`, `golden/want.sql`. Not
# `snapshot.py`, which is as often the product's, nor the double entry of a ledger.
_STAND_INS = re.compile(r"\b(?:fake|mock|stub|spy|double(?! entry\b)|dummy|golden|expected|fixture)s?\b")
# Examples in the code's own comments, which a test elsewhere can run: `doctest.testmod(shop)`.
_EXAMPLES = re.compile(r"(?m)^[\s#*/;-]*(?:>>>|iex(?:\(\d+\))?>|julia>)")
# Code that holds no test whatever it says: Go runs those of `_test.go` alone, Maven and Gradle of `src/test/`.
_NO_TESTS_HERE = re.compile(r"\.go$|(?:^|/)src/main/")


def of_the_tests(path) -> bool:
    """Whether a file is a test, or a helper or data in a folder of tests."""
    return is_test_path(path) or bool(_DJANGOS.search(str(path)))


def file_of(repo: Path, name: str) -> str:
    """The file a test's name stands in: `tests/test_a.py::T::test_x` and `tests.test_a.T.test_x` both
    say `tests/test_a.py`. A folder of tests is its own answer; "" when nothing here has that name."""
    # `os.path`, because a word can be a token or a JSON body, and `Path.exists` raises over a name that is
    # too long to be a file's: the run died there, and every run after it.
    path = Path(name.split("::", 1)[0].replace("\\", "/"))
    if ".." not in path.parts and repo in (repo / path).parents and os.path.exists(repo / path):
        return (repo / path).relative_to(repo).as_posix()
    parts = name.split(".") if _DOTTED.fullmatch(name) else []
    for n in range(len(parts), 0, -1):
        stem = "/".join(parts[:n])
        if os.path.isfile(repo / f"{stem}.py"):
            return f"{stem}.py"
        if os.path.isdir(repo / stem):
            return stem
    return ""


def named_tests(repo: Path, words) -> list[str]:
    """The files of the tests that the words of a command name."""
    return [path for word in words if (path := file_of(repo, str(word))) and os.path.isfile(repo / path)
            and of_the_tests(path)]


def of_the_product(path: str) -> bool:
    """Whether a file is program source of the product's own: no test, and nothing that stands in for it."""
    return bool(language_of(path)) and not of_the_tests(path) and ".." not in path.split("/") \
        and not _STAND_INS.search(" ".join(_WORDS.findall(path)).lower())


def cited_first(evidence, there=None) -> str:
    """The first file of the product's own that a finding cites by a line of it, or "". A tester points at the
    defect first, and at the double or the settings it was seen with after that. `there` says whether the
    project has a file: an installed package is cited too, and is not the code under test."""
    cited = [path for path in dict.fromkeys(posixpath.normpath(path) for path, _ in refs_in(evidence or []))
             if of_the_product(path)]
    return next((path for path in cited if there and there(path)), cited[0] if cited else "")


def held_at(repo: Path, sha: str, path: str, work: dict | None = None) -> bytes | None:
    """What a checkout of `sha` holds at `path`, or None unless that is a plain file. `work` is what is not
    committed yet and was measured with it (`tree_state.read`)."""
    if path in ((work or {}).get("changed") or {}):
        return content(repo, work, path)
    row = _git(repo, "ls-tree", sha, "--", path) or b""
    return _git(repo, "cat-file", "--filters", f"{sha}:./{path}") if row.startswith(b"100") else None


def own_file(repo: Path, evidence, before: str, after: str, tests: list | None,
             work: dict | None = None) -> tuple[str, bytes, str]:
    """The file a finding is about, what it holds at commit `after`, and why its change shows nothing, or "".
    `tests` are the files of the tests that will be asked: none when nobody can say, None when no test is.
    `work` is what is not committed yet and was measured with `after` (`tree_state.read`)."""
    path = cited_first(evidence, lambda name: _git(repo, "cat-file", "-e", f"{before}:./{name}") is not None)
    if not path:
        return "", b"", "it cites no code that is surely the product's own, so nothing says which change mends it"
    was, now = held_at(repo, before, path), held_at(repo, after, path, work)
    if was is None or now is None:
        return path, b"", (f"the code it cites ({path}) is no plain file of this project at "
                           f"{'the previous commit' if was is None else 'HEAD'}")
    if was == now:
        return path, now, f"the code it cites ({path}) is the same at both commits"
    if any(_EXAMPLES.search(held.decode("utf-8", "replace")) for held in (was, now)):
        return path, now, f"the code it cites ({path}) holds examples a test can run, and they may be what changed"
    if tests is not None and (path in tests or not (tests or _NO_TESTS_HERE.search(path))):
        return path, now, f"its test may stand in the code it cites ({path}), and be what changed"
    return path, now, ""


def first_word(was: dict, now: dict, shown: str, quiet: str, over_work: bool = False) -> dict:
    """The commit where a test or a repro first had a word on its finding, which stood open there: it
    `showed_at` it, or was `quiet_at` it. Kept from record to record (`was` is the last, `now` this run's).
    One that was quiet before it had ever shown the defect may look at something else: that broke later, was
    mended, and closed the finding. But where it stood open `over_work` that was not committed yet, the commit
    under that work never held the defect, and being quiet there is no word on it: a review before the commit
    filed findings that no later fix could close (2026-12-24)."""
    for mark in ("showed_at", "quiet_at"):
        if was.get(mark):
            return {mark: was[mark]}
    for rec, sha, side in ((was, "head_sha", "at_head"), (now, "previous_sha", "at_previous")):
        if rec.get(sha) and rec.get(side) in (shown, quiet) and rec.get("isolated") is not False \
                and not (rec is was and rec.get("uncommitted")) \
                and not (rec is now and over_work and rec[side] == quiet):
            return {"showed_at" if rec[side] == shown else "quiet_at": str(rec[sha])}
    return {}
