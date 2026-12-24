"""Whether code that was put beside a line belongs to it, told by how a definition begins and by the indent.

`changed_places.py` asks whether a place was changed, and code put beside it counts as a change of it. So did a
function of its own: the first of two places was mended, `invoice_lines()` was added under the second, which still
charged one less, and a live Critical closed (sixth review, 2026-12-24).

No grammar is read, so this holds in any language whose definitions begin with a word like `def`, `func` or
`public`, or as `total(items) {`. A definition that is not known as one counts like any other code put there.
"""
from __future__ import annotations

import re

_LONGEST = 1000                              # a line longer than this is data, or a whole bundle
_NO_NAME = (r"(?!(?:if|else|for|foreach|while|do|switch|case|try|catch|with|using|lock|when|unless|until|match"
            r"|return|await|new|throw|yield)\b)")
_BEFORE = (r"(?:(?:export|default|declare|public|private|protected|internal|static|final|abstract|override|virtual"
           r"|async|unsafe|mutating|open|inline|local|pub(?:\([^)]*\))?|@\w+)\s+)")
_DEFINES = re.compile("|".join((
    # def total(…, class Cart, export async function total(…, pub fn total(…, func (c *Cart) Total(…
    rf"\s*{_BEFORE}*(?:defp?|class|function|func|fun|fn|sub|interface|struct|enum|trait|impl|protocol|module"
    r"|namespace)\b(?=\s*[\w$(*<{\[])",
    rf"\s*{_BEFORE}*(?:type|record|object)\s+\w",                                              # type Order struct {
    rf"\s*{_BEFORE}*(?:(?:const|let|var|val)\s+[\w$]+|(?:module\.)?exports\.[\w$]+)\s*(?::[^=]+)?=\s*(?:async\s*)?"
    r"(?:function\b|(?:<[^>]*>\s*)?\([^)]*\)\s*(?::[^=]+)?=>|[\w$]+\s*=>)",                    # const total = (…) =>
    rf"\s*{_BEFORE}*(?:{_NO_NAME}[\w<>\[\],.?&*:]+\s+)*{_NO_NAME}[\w$~]+\s*"
    r"\((?:(?!=>|\bfunction\b)[^;])*\)[^;=(){}]*\{\s*$",                                       # int total(…) {
    rf"\s*{_BEFORE}+{_NO_NAME}[^=;()]*\w\s*\(")))                                              # public int Total(…
_DECORATES = ("@", "#[", "[")
_CLOSES = re.compile(r"\s*(?:[)\]}{]|end\b)")


def indent(line: str) -> int:
    return len(line) - len(line.lstrip())


def defines(line: str) -> bool:
    return len(line) <= _LONGEST and bool(_DEFINES.match(line))


def begins_one(put: list[str], depth: int = 0) -> bool:
    """Whether some lines begin with a definition indented no deeper than `depth`, past its decorators."""
    code = [line for line in put if line]
    head = next((line for line in code if not line.lstrip().startswith(_DECORATES)), "")
    return defines(head) and indent(head) <= depth


def _ends_in(code: list[str], depth: int) -> str:
    """What the last of some lines belongs to, of what begins no deeper than `depth`: a "definition", a
    "decorator" or ""."""
    kind = ""
    for line in code:
        if indent(line) <= depth and not _CLOSES.match(line):
            kind = "decorator" if line.lstrip().startswith(_DECORATES) else "definition" if defines(line) else ""
    return kind


def _around(lines: list[str], number: int) -> int | None:
    """The indent of the definition that a line stands in, or None for one that is in none known here."""
    below = indent(lines[number - 1])
    for line in reversed(lines[:number - 1]):
        if line and indent(line) < below:
            if defines(line):
                return indent(line)
            below = indent(line) + bool(_CLOSES.match(line))       # `) -> int:`, whose head stands above it
    return None


def belongs(lines: list[str], put: list[str], after: int, first: int, last: int) -> bool:
    """Whether code that was `put` after the line `after` of a file, right beside its lines `first` to `last` or
    among them, is a change of those. It is not when it is another definition, or stands outside the one they are
    in, and above the head of a definition only a decorator is. `lines` and `put` hold no comments."""
    first = next((number for number in range(first, last + 1) if lines[number - 1]), first)
    place, code = lines[first - 1], [line for line in put if line]
    depth = indent(place)
    if after < first:
        kind = _ends_in(code, depth)
        if defines(place) or kind == "definition":
            return kind == "decorator"
    elif begins_one(code, depth):
        return False
    elif after < last:
        return True
    elif defines(place):
        return indent(code[0]) > depth
    around = _around(lines, first)
    return around is None or indent(code[0]) > around
