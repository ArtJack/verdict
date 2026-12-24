"""What a test stands on besides the code it tests: its helpers, its data, a settings file.

A test, or a repro that runs one, shows a fix when it says one thing of the previous commit and another
of HEAD, and that is right when the code is what changed between the two. A golden file rewritten to the
defect's own value did the same, and so did a new data file, a `settings.ini` that came into git that
day, and a test somebody skipped: each closed a live Critical as a verified fix with nothing mended
(2026-12-23). So the previous commit is asked with everything but its code as this checkout has it:
today's tests against yesterday's code.
"""
from __future__ import annotations

import ast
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


def of_the_tests(path) -> bool:
    """Whether a file is a test, or a helper or data in a folder of tests."""
    return is_test_path(path) or bool(_DJANGOS.search(str(path)))


def file_of(repo: Path, name: str) -> str:
    """The file a test's name stands in: `tests/test_a.py::T::test_x` and `tests.test_a.T.test_x` both
    say `tests/test_a.py`. A folder of tests is its own answer; "" when nothing here has that name."""
    path = Path(name.split("::", 1)[0].replace("\\", "/"))
    if ".." not in path.parts and repo in (repo / path).parents and (repo / path).exists():
        return (repo / path).relative_to(repo).as_posix()
    parts = name.split(".") if _DOTTED.fullmatch(name) else []
    for n in range(len(parts), 0, -1):
        stem = "/".join(parts[:n])
        if (repo / f"{stem}.py").is_file():
            return f"{stem}.py"
        if (repo / stem).is_dir():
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
            if path and (folders and name == text and of_the_tests(f"{path}/x") if (repo / path).is_dir()
                         else of_the_tests(path)):
                found.add(path)
    return sorted(found)


def _cites(evidence: str, path: str) -> bool:
    return bool(re.search(rf"(?<![\w./-])(?:\./)?{re.escape(path)}(?![\w/-]|\.\w)", evidence))


def not_the_code(repo: Path, since: str, findings, data: bool = True) -> dict | None:
    """The files this checkout has otherwise than commit `since` and that are no code under test, as
    `tree_state.lay` takes them: every one of the tests, and with `data` every one that is no program
    source. A file one of `findings` cites is the product's own, a wrong rate in its settings, and a
    change there may be the fix. None when git could not say, or more changed than a run carries."""
    most = tree_state.MAX_CHANGED
    tree = tree_state.read(repo, since, most=(most, most))
    if tree is None or tree.get("left_out"):
        return None
    evidence = "\n".join(str(line) for f in findings for line in f.get("evidence") or [])

    def beside(path) -> bool:
        return of_the_tests(path) or (data and language_of(path) is None and not _cites(evidence, path))
    return {kind: {p: was for p, was in tree[kind].items() if beside(p)} for kind in ("changed", "new")}
