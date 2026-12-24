"""What a test stands on besides the code it tests: its helpers, its data, a settings file.

A test, or a repro that runs one, shows a fix when it says one thing of the previous commit and another
of HEAD, and that is right when the code is what changed between the two. A golden file rewritten to the
defect's own value did the same, and so did a new data file, a `settings.ini` that came into git that
day, and a test somebody skipped: each closed a live Critical as a verified fix with nothing mended
(2026-12-23). So the previous commit is asked twice: as it was, and with everything but its code as
this checkout has it, today's tests against yesterday's code. Both have to show the defect. For a day a
cited test was asked only the second way, and a feature that changed code and data together closed a
live Critical over a test that had never been red.
"""
from __future__ import annotations

import ast
import os
import re
import sys
from pathlib import Path

try:
    from . import tree_state
    from .languages import is_test_path, language_of
except ImportError:  # executed as a bare script
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import tree_state
    from languages import is_test_path, language_of

_DJANGOS = re.compile(r"(?:^|/)tests?\.py$")                       # `shop/tests.py`, as startapp writes it
_DOTTED = re.compile(r"[A-Za-z_]\w*(?:\.[A-Za-z_]\w*)*")
_NAME = re.compile(r"[\w./\\:-]+")
# Folders that hold tests and nothing else. `specs/` or `testing/` may be a package of the product's own.
_ONLY_TESTS = re.compile(r"(?:^|/)(?:(?:[^/]*\.)?tests?|__tests__|__mocks__|spec|e2e|cypress|playwright|testdata)/"
                         r"|^fixtures?/", re.I)
_HOLDS_A_TEST = re.compile(r"(?m)^\s*(?:(?:async\s+)?def test|class (?:Test|\w+\([^)\n]*TestCase)|"
                           r"(?:import|from)\s+(?:pytest|unittest)\b)")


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


def files_named_in(repo: Path, source: str, folders: bool = False) -> list[str]:
    """The test files of a checkout that a piece of Python starts or imports, by what its strings and its
    imports name; a comment or a docstring only speaks of them. With `folders` a string that is the name
    of a folder of tests counts too, `discover("tests")`: only the caller knows that tests ran, and
    `mode="test"` starts none."""
    try:
        nodes = list(ast.walk(ast.parse(source)))
    except (SyntaxError, ValueError):
        return []
    loose = {id(node.value) for node in nodes if isinstance(node, ast.Expr)}
    said = [node.value for node in nodes
            if isinstance(node, ast.Constant) and isinstance(node.value, str) and id(node) not in loose]
    for node in nodes:
        if isinstance(node, (ast.Import, ast.ImportFrom)):
            within = f"{node.module}." if getattr(node, "module", None) else ""
            said += [within + alias.name for alias in node.names]
    found = set()
    for text in said:
        for name in _NAME.findall(text):
            path = file_of(repo, name)
            if path and (folders and name == text and of_the_tests(f"{path}/x") if os.path.isdir(repo / path)
                         else of_the_tests(path)):
                found.add(path)
    return sorted(found)


def _cites(evidence: str, path: str) -> bool:
    return bool(re.search(rf"(?<![\w./-])(?:\./)?{re.escape(path)}(?![\w/-]|\.\w)", evidence))


def evidence_of(findings) -> str:
    return "\n".join(str(line) for f in findings for line in f.get("evidence") or [])


def the_products(repo: Path, path: str, evidence: str) -> bool:
    """Whether a file whose name or folder reads as a test's is the product's all the same,
    `shop/price_spec.py`, `app/testing/sandbox.py`: a finding cites it, it is program source, no test stands
    in the folder that reads so, and it holds none itself."""
    if language_of(path) is None or _ONLY_TESTS.search(path) or not _cites(evidence, path):
        return False
    folders = [folder for folder in Path(path).parents if of_the_tests(f"{folder.as_posix()}/x")]
    if folders and any(of_the_tests(name) for *_, names in os.walk(Path(repo) / folders[-1]) for name in names):
        return False
    if not path.endswith(".py"):                       # there the name is the rule: `pay_test.go`, `pay.test.ts`
        return not of_the_tests(Path(path).name)
    try:
        return not _HOLDS_A_TEST.search((Path(repo) / path).read_text(encoding="utf-8", errors="replace"))
    except OSError:
        return False


def not_the_code(repo: Path, since: str, findings, data: bool = True, work: dict | None = None) -> tuple[dict, str]:
    """The files this checkout has otherwise than commit `since` and that are no code under test, as
    `tree_state.lay` takes them, and why nobody can say, or "". They are every one of the tests, and with
    `data` every one that is no program source. A file one of `findings` cites is the product's own, a wrong
    rate in its settings, and a change there may be the fix. Of what git does not hold, only what the run
    carries as uncommitted `work`: somebody's folder of ten thousand photographs is not laid anywhere."""
    most = tree_state.MAX_CHANGED
    tree = tree_state.read(repo, since, most=(most, most), untracked=False)
    if tree is None or tree.get("left_out"):
        return {}, "git could not say what changed" if tree is None else f"more than {most} files changed"
    evidence = evidence_of(findings)
    tree["new"].update((p, was) for p, was in (work or {}).get("new", {}).items() if p not in tree["changed"])

    def beside(path) -> bool:
        if of_the_tests(path):
            return not the_products(repo, path, evidence)
        return data and language_of(path) is None and not _cites(evidence, path)
    return {kind: {p: was for p, was in tree[kind].items() if beside(p)} for kind in ("changed", "new")}, ""


def told(repo: Path, files: dict, since: str, until: str = "HEAD", but=()) -> tuple[list, str]:
    """Those of `files` (`not_the_code`) that the record may name, the tests' own first, and three of them in
    words. A file that neither commit has can be called anything, and a team may publish the record: such
    files are counted."""
    out = tree_state._git(repo, "diff", "--name-only", "--no-renames", "--relative", "-z", since, until)
    known = {*files.get("changed", ()), *tree_state._names(out or b"")}
    every = [p for p in {**files.get("changed", {}), **files.get("new", {})} if p not in but]
    names = sorted((p for p in every if p in known), key=lambda p: (not of_the_tests(p), p))
    more = len(every) - len(names[:3])
    return names, (", ".join(names[:3]) + (f" and {more} more" if more else "")) if names else "its tests"
