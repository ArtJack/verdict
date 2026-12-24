"""Whether a change is a change of the places a finding names.

`own_file.py` finds the one file whose change alone makes a test or a repro quiet. That is no word on what the
finding says of the code. The review of 2026-12-24 closed three live Criticals through it, each with that file
named as what mended it: a fee that was still charged twice went from 2 to 3, so the wrong total was another
one; the first of two places was mended, and the probe asks about the first; and a night on main, which never
had the defect, closed what a feature branch had.

So a finding that nobody named closes only when HEAD came from the commit it stood open at, when a line it
cites in that file was changed, and when every place its `root_cause.class.sites` lists was changed too. Where
it lists none, so was a line it cites in each other file of the product.

A place was changed when one of its lines is gone from there, or when code was put directly before, in or
after it. A line that only moved is as it was, and comments, blank lines and layout are no code. Nor is a new
function beside a place a change of it, or code outside the function it stands in (`definitions.py`).

Held for nothing, a finding costs one word in the next judgment. Let go for nothing, it opens the gate.
"""
from __future__ import annotations

import ast
import os
import posixpath
import re
import subprocess
import sys
import tempfile
import warnings
from pathlib import Path

try:
    from .anchors import LINES, line_sha, places_in, spans
    from .definitions import begins_one, belongs, indent
    from .gitenv import git_env
    from .hygiene_patterns import _C_TOKENS, _CONFIG_TOKENS, _HASH_TOKENS, _SQL_TOKENS
    from .hygiene_secrets import _hash_commented, _uncomment
    from .languages import comment_of, family_of, language_of
    from .own_file import held_at, of_the_product
    from .tree_state import _git
except ImportError:  # executed as a bare script
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from anchors import LINES, line_sha, places_in, spans
    from definitions import begins_one, belongs, indent
    from gitenv import git_env
    from hygiene_patterns import _C_TOKENS, _CONFIG_TOKENS, _HASH_TOKENS, _SQL_TOKENS
    from hygiene_secrets import _hash_commented, _uncomment
    from languages import comment_of, family_of, language_of
    from own_file import held_at, of_the_product
    from tree_state import _git

_TOKENS = {"#": _HASH_TOKENS, "--": _SQL_TOKENS, "//": _C_TOKENS}
# A string that is a whole statement of Python: a docstring, and prose like a comment.
_DOCSTRING = re.compile(r"(?m)^[ \t]*[rRuU]?(\"\"\"|''')[\s\S]*?\1[ \t]*$")
_HUNK = re.compile(r"@@ -(\d+)(?:,\d+)? \+")
_LINES = re.compile(LINES)
_WHOLE = (0, 0)                              # the lines of a place that is a file, with no line of it named
_SAYS_LITTLE = 8                             # a line this short, `return x`, stands in many files
_SAYS_TOO_MUCH = 1000                        # and one longer than this is data, or a bundle's: git takes no such word


def _code(path: str, data: bytes) -> list[str]:
    """The lines of a file without its comments, one for one, so the line numbers hold."""
    language = language_of(path) or ""
    text = data.decode("utf-8", "replace").replace("\r\n", "\n").replace("\r", "\n")
    if language == "python":
        text = _without_prose(text)
    tokens = _TOKENS.get(comment_of(language)) or (
        _C_TOKENS if family_of(language) == "regions" else _CONFIG_TOKENS if _hash_commented(path) else None)
    lines = text.split("\n")
    return [line.rstrip() for line in (_uncomment(lines, tokens, text=True) if tokens else lines)]


def _without_prose(text: str) -> str:
    """Python without its strings that are whole statements: a docstring, and prose like a comment. What this
    Python cannot read is searched for them, and there the end of one string may be taken for the start of another."""
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            tree = ast.parse(text)
    except (SyntaxError, ValueError, RecursionError, MemoryError):
        return _DOCSTRING.sub(lambda m: "\n" * m[0].count("\n"), text)
    lines = text.split("\n")
    for node in ast.walk(tree):
        if isinstance(node, ast.Expr) and isinstance(node.value, ast.Constant) and isinstance(node.value.value, str):
            first, last = node.lineno - 1, node.end_lineno
            before, after = lines[first].encode()[:node.col_offset], lines[last - 1].encode()[node.end_col_offset:]
            if not before.strip() and not after.strip():
                lines[first:last] = [""] * (last - first)
    return "\n".join(lines)


def _stretches(was: list[str], now: list[str]) -> list[tuple[int, list[str], list[str]]]:
    """What differs, as git sees it → (the line of `was` it begins at, the lines gone, the lines put there).
    Where none is gone, it is the line that the new ones come after."""
    with tempfile.TemporaryDirectory(prefix="verdict-diff-") as folder:
        for name, lines in (("was", was), ("now", now)):
            (Path(folder) / name).write_bytes("\n".join([*lines, ""]).encode("utf-8", "replace"))
        said = subprocess.run(["git", "-c", "diff.interHunkContext=0", "diff", "--no-index", "--no-color",
                               "--no-ext-diff", "--no-textconv", "--text", "-U0", "--", "was", "now"],
                              cwd=folder, capture_output=True, env=git_env()).stdout
    out: list = []
    for line in said.decode("utf-8", "replace").split("\n"):
        if at := _HUNK.match(line):
            out.append((int(at[1]), [], []))
        elif out and line[:1] in ("-", "+"):
            out[-1][1 if line[0] == "-" else 2].append(line[1:])
    return out


def _same_code(gone: list[str], put: list[str], by_indent: bool) -> bool:
    """Whether a stretch says what it said in another layout. Where the indent is code, it is no layout."""
    if "".join("".join(gone).split()) != "".join("".join(put).split()):
        return False
    was, now = ([indent(line) for line in side if line] for side in (gone, put))
    return not by_indent or (was == now if len(was) == len(now) else was[0] == now[0])


class _File:
    """One file at two commits, and what became of its lines between them."""

    def __init__(self, path: str, was: bytes, now: bytes):
        self.shas = [line_sha(line) for line in was.splitlines()]
        self.lines = _code(path, was)
        by_indent = language_of(path) == "python"
        self.stretches = [s for s in _stretches(self.lines, _code(path, now)) if not _same_code(*s[1:], by_indent)]
        self.put = {line.strip() for _at, _gone, put in self.stretches for line in put}

    def where(self, first: int, last: int, cited: dict) -> tuple[int, int] | None:
        """Where a place stood at the earlier commit. A line is found again by what it held when it was `cited`
        (its number → its fingerprint), and one that was not read stands as far from the nearest that was as it
        did. None when the place held something else by then."""
        by = first if first in cited else min(cited, key=lambda line: abs(line - first), default=0)
        hits = [line for line, sha in enumerate(self.shas, 1) if sha == cited[by]] if by else [0]
        if not hits:
            return None
        shift = min(hits, key=lambda line: abs(line - by)) - by
        return first + shift, last + shift

    def changed(self, first: int, last: int) -> tuple[bool, list[str]]:
        """Whether the lines `first` to `last` were changed, and those of them that this file holds no more:
        another may hold them now."""
        own = first, last
        while first > 1 and not self.lines[first - 2]:             # past a comment and a blank line, both ways
            first -= 1
        while last < len(self.lines) and not self.lines[last]:
            last += 1
        changed, away = False, []
        for at, gone, put in self.stretches:
            if not any(gone):
                after = at - bool(gone)
                changed |= after <= last and after + len(gone) + 1 >= first and belongs(self.lines, put, after, *own)
                continue
            here = {line.strip() for line in put}
            for line in (line.strip() for number, line in enumerate(gone, at) if first <= number <= last and line):
                if line in here or line not in self.put:           # in a guard now, or gone; else it only moved
                    changed = True
                    away += [] if line in here else [line]
        return changed, away


class _Change:
    """What became of the places one finding names between two commits. `work` is what is not committed yet and
    was measured with the later one."""

    def __init__(self, repo: Path, finding: dict, before: str, after: str, work: dict | None):
        self.repo, self.finding, self.before, self.after, self.work = repo, finding, before, after, work
        self.names = [os.fsdecode(name) for name in
                      (_git(repo, "ls-tree", "-r", "--name-only", "-z", before) or b"").split(b"\0") if name]
        self.files: dict = {}

    def full(self, said: str) -> str:
        """The path of the project that a finding means: as it says it, or the one that ends so."""
        path = posixpath.normpath(said)
        ends = [] if path in self.names else [name for name in self.names if name.endswith(f"/{path}")]
        return ends[0] if len(ends) == 1 else path

    def places(self, text: str) -> list[tuple[str, int, int]]:
        """The places one entry names: `path:line`, or else the files of the project it says by name, whole
        where no line follows: `src/(shop)/cart.ts:85-88`, `invoice.py has it too`. Prose names none."""
        if placed := places_in([text]):
            return [(self.full(path), first, last) for path, first, last in placed]
        known: dict = {}
        for name in self.names:
            base = posixpath.basename(name)
            if "." in base[1:]:
                known[base] = base if base in known else name          # one of several is none that can be read
        known.update((name, name) for name in self.names)
        out = []
        for said in (said for said in known if said in text):
            for hit in re.finditer(rf"(?<![\w./\\-]){re.escape(said)}(?![\w/\\]|\.\w)", text):
                lines = _LINES.match(text, hit.end())
                out += [(known[said], *span) for span in (spans(lines[1]) if lines else [_WHOLE])]
        return out

    def left(self, place: tuple[str, int, int]) -> str:
        """What a place is instead of changed, or ""."""
        path, first, last = place
        if path not in self.files:
            was, now = held_at(self.repo, self.before, path), held_at(self.repo, self.after, path, self.work)
            self.files[path] = None if was is None or now is None else _File(path, was, now)
        if (file := self.files[path]) is None:
            return "is no plain file of this project at both commits"
        if place[1:] == _WHOLE:
            mended = any(any(gone) or not begins_one(put) for _at, gone, put in file.stretches)
            return "" if mended else "did not change"
        cited = {a["line"]: a["line_sha"] for a in self.finding.get("anchors") or [] if isinstance(a, dict)
                 and a.get("line_sha") and self.full(str(a.get("path"))) == path}
        if (at := file.where(first, last, cited)) is None:
            return "held something else already at the previous commit"
        if not 1 <= at[0] <= len(file.shas):
            return "is past the end of its file at the previous commit"
        changed, away = file.changed(at[0], min(at[1], len(file.shas)))
        return next((f"stands in {found} now" for line in away if (found := self.now_in(line))), "") \
            if changed else "did not change"

    def now_in(self, line: str) -> str:
        """A file of the product that holds a line at the later commit and did not at the earlier, or ""."""
        if not _SAYS_LITTLE < len(line) <= _SAYS_TOO_MUCH or "\0" in line:
            return ""
        now, was = ({os.fsdecode(name).split(":", 1)[1] for name in
                     (_git(self.repo, "grep", "--no-color", "-lzIF", "-e", line, sha) or b"").split(b"\0") if name}
                    for sha in (self.after, self.before))
        return min(filter(of_the_product, now - was), default="")


def _sites(finding: dict) -> list[str]:
    cause = finding.get("root_cause")
    shared = cause.get("class") if isinstance(cause, dict) else None
    sites = shared.get("sites") if isinstance(shared, dict) else None
    return [str(site) for site in (sites if isinstance(sites, list) else [sites]) if isinstance(site, (str, dict))]


def files_named(finding: dict) -> set[str]:
    """The files a finding names a line of, in its evidence or among the places of its defect."""
    return {posixpath.normpath(path) for path, _first, _last in
            places_in([*(finding.get("evidence") or []), *_sites(finding)])}


def unmended(repo: Path, finding: dict, path: str, before: str, after: str, work: dict | None = None) -> str:
    """Why the change of `path`, a finding's own file, between two commits is not surely the mending of what
    the finding says, or ""."""
    if _git(repo, "merge-base", "--is-ancestor", before, after) is None:
        return ("HEAD's history here does not hold the previous commit (another branch, or a history written "
                "anew), so HEAD may never have had the defect")
    change = _Change(repo, finding, before, after, work)
    cited = [(change.full(name), first, last) for name, first, last in places_in(finding.get("evidence"))]
    listed = {site: change.places(site) for site in _sites(finding)}
    sites = [place for places in listed.values() for place in places]
    own = [change.left(place) for place in [*cited, *sites] if place[0] == path]
    if all(own):
        moved = next((why for why in own if why.startswith("stands in")), "")
        return f"what it cites in {path} {moved}" if moved else \
            f"no line it cites in {path} changed, so what made it quiet may be something else there"

    def said(place, how: str) -> str:
        name, first, _last = place
        return f"{name}{f':{first}' if first else ''}, which {how}, {change.left(place)}"
    if unread := next((site for site, places in listed.items() if not places and len(site.split()) == 1), ""):
        return f"{unread.strip()[:80]}, which it lists as a place of this defect, names no file of this project"
    if sites:
        return next((said(place, "it lists as a place of this defect") for place in sites if change.left(place)), "")
    by_file: dict = {}
    for place in cited:
        if place[0] != path and place[0] in change.names and of_the_product(place[0]):
            by_file.setdefault(place[0], []).append(place)
    return next((said(places[0], "it cites as well") for places in by_file.values()
                 if all(change.left(place) for place in places)), "")
