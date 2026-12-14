"""The project's lessons, carried into the questions this engine asks.

The agent reads `<qa-root>/lessons.md` before it judges (agents/verdict.md §6): each entry is a
judgment a later run overturned, and it ends on the rule that came out of it ("Rule: …", or
"**Rule for future runs:** …"). This engine never read the file, so a correction written after a
miss never reached the nightly or a gate that runs on it.

So the rules are read here, newest first (the file is appended to), and handed to the questions
that judge code: the code's question, the claim's, the probe's, and the sibling and caller
comparisons. The test's question, the failure's and the oracle's are left as they are: the oracle
is blind to everything but the rule it is shown, on purpose (`local_oracle.py`).

A question is handed only the rules that name something in its code: an identifier or a function
in backticks, a word shaped like code (`snake_case`, `camelCase`, `name()`), or a file. Every rule
went to every question at first, and a caller question that found a stale-row defect 14 times in
20 without them found it 0 times in 6 and 2 in 6 with them: rules about running the suite and
grading severity, written for the agent, crowded out the question. A command line in backticks
(`pytest -rs`), a module prefix (`pkg.__file__`) and a plain word name nothing. The budget is
spent on the rules that fit, newest first.

A file that is there and cannot be read is not "no lessons". `read_lessons` says which of the
four it was — no file, read, no rule in it, unreadable — and the run prints that and lists it in
`not_tested`.
"""
from __future__ import annotations

import builtins
import keyword
import re
import sys
from dataclasses import dataclass, field
from pathlib import Path

LESSONS_FILE = "lessons.md"
# What every question that carries lessons may spend on them: about 300 tokens. The newest rules
# come first, so the budget cuts the oldest.
LESSONS_BUDGET = 1200
# One rule's share, so a long rule cannot take the whole budget.
RULE_MAX = 320

HEADING = "Lessons from earlier runs on this project (newest first):"

# "Rule:", "**Rule:**", "**Rule for future runs:**", "**Rule: …**". Capital R only: a lesson's
# prose says "the money rule" and "contract_rule:" without meaning one.
_RULE = re.compile(r"(?:\*\*)?(?<![\w`])Rule(?: for future runs)?\s*:\s*(?:\*\*)?")
# Where a rule's text stops: a blank line, a new list item, a heading or a rule line.
_STOP = re.compile(r"^\s*$|^\s*(?:[-*+]\s|\d+[.)]\s|#|---|\*\*\*)")
# What a rule names. In backticks: one identifier, dotted or called (`a.b`, `f()`, `f(x)`), or a
# file; a span with a space in it is a command or a phrase. Outside them: a file, or a word shaped
# like code.
_TICKED = re.compile(r"`([^`\n]+)`")
_NAME = re.compile(r"^([A-Za-z_][\w.]*)(?:\(.*\))?$")
_FILE = re.compile(r"[\w./-]+\.(?:py|pyi|js|jsx|ts|tsx|rb|go|rs|java|kt|cs|php|sql|sh)\b")
_BARE = re.compile(r"[A-Za-z_][\w.]*(?:\(\))?")
_SHAPED = re.compile(r"[A-Za-z0-9]_[A-Za-z0-9]|[a-z][A-Z]|\(\)$")
_IDENT = re.compile(r"[A-Za-z_]\w*")
_GENERIC = frozenset(keyword.kwlist).union(dir(builtins), ("self", "cls", "args", "kwargs"))


def _named(rule: str) -> tuple:
    """(identifiers, file names) a rule names."""
    names, files, spans = set(), set(), _TICKED.findall(rule)
    for token in spans + _BARE.findall(_TICKED.sub(" ", rule)):
        token = token.strip().rstrip(".")
        if _FILE.fullmatch(token):
            files.add(token.rsplit("/", 1)[-1])
            continue
        m = _NAME.match(token)
        if not m or (token not in spans and not _SHAPED.search(token)):
            continue
        last = m.group(1).strip(".").rsplit(".", 1)[-1]      # `pkg.mod.name` names `name`
        if len(last) >= 3 and last not in _GENERIC and not last.startswith("__"):
            names.add(last)
    return names, files


def _held(code) -> tuple:
    """(identifiers, file names) the code a question shows holds: a chunk's source, its
    function's name and its file's name, or the words of a text."""
    words, files = set(), set()
    for c in code:
        if c is None:
            continue
        text = getattr(c, "source", None)
        if text is None:
            text = str(c)
        else:
            files.add(str(c.path).rsplit("/", 1)[-1])
            words.add(str(c.name))
        words |= set(_IDENT.findall(text))
    return words, files


@dataclass
class Lessons:
    """What was read: every rule, newest first, how many the file held, which case this was, and
    the characters a question may spend on them."""
    status: str                     # "none" | "read" | "no rule" | "unreadable"
    rules: list = field(default_factory=list)
    found: int = 0
    detail: str = ""
    budget: int = LESSONS_BUDGET

    def block(self, *code) -> str:
        """The section a question about `code` ends with: the rules that name something in it,
        newest first, inside the budget. "" when none does."""
        words, files = _held(code)
        kept, spent = [], 0
        for rule in self.rules:
            names, named_files = _named(rule)
            if not (names & words or named_files & files
                    or {f.rsplit(".", 1)[0] for f in named_files} & words):
                continue
            # The newest rule that fits always goes, cut to the budget if it must be; an older
            # one goes whole or not at all.
            rule = _cut(rule, min(RULE_MAX, self.budget)) if not kept else rule
            if spent + len(rule) > self.budget:
                break
            kept.append(rule)
            spent += len(rule)
        return "\n\n" + HEADING + "\n" + "\n".join(f"- {r}" for r in kept) if kept else ""

    def announce(self) -> None:
        """Say in the run's output what reached the model, when there is a file to speak of."""
        if self.said():
            print(f"verdict-local: {self.said()}", file=sys.stderr)

    def not_tested(self) -> list:
        """The `not_tested` line for a file that is there and could not be read."""
        return [self.said()] if self.status == "unreadable" else []

    def said(self) -> str | None:
        """The run's sentence about its lessons, or None when there is no file at all."""
        if self.status == "unreadable":
            return (f"{LESSONS_FILE} is in the QA root and could not be read ({self.detail}), so "
                    "no lesson reached the model this run")
        if self.status == "no rule":
            return (f"{LESSONS_FILE} holds no `Rule:` line, so no lesson reached the model this "
                    "run")
        if self.status == "read":
            return (f"{self.found} rule(s) in {LESSONS_FILE}: a question about code is handed "
                    "the ones that name something in its code, newest first "
                    f"({self.budget} characters at most)")
        return None


def fitting(lessons, *code) -> str:
    """The section a question about `code` ends with. `lessons` is what read_lessons read, or a
    section a caller already chose for this question (a str, passed on as it is)."""
    if isinstance(lessons, Lessons):
        return lessons.block(*code)
    return lessons or ""


def rules_in(text: str) -> list:
    """Every rule in a lessons file, in file order: the text after each `Rule:` to the end of
    its paragraph or list item, on one line, without its bold."""
    lines = text.splitlines()
    out = []
    for i, line in enumerate(lines):
        for m in _RULE.finditer(line):
            parts = [line[m.end():]]
            for nxt in lines[i + 1:]:
                if _STOP.match(nxt) or _RULE.search(nxt):
                    break
                parts.append(nxt)
            rule = " ".join(" ".join(parts).replace("**", "").split()).strip()
            # A second rule on the same line starts where this one should stop.
            nested = _RULE.search(rule)
            rule = rule[:nested.start()].strip() if nested else rule
            if rule:
                out.append(rule)
    return out


def _cut(rule: str, limit: int) -> str:
    if len(rule) <= limit:
        return rule
    head = rule[:limit - 1]
    return (head.rsplit(" ", 1)[0] if " " in head else head) + "…"


def read_lessons(qa_root, budget: int = LESSONS_BUDGET) -> Lessons:
    """The rules of `<qa_root>/lessons.md`, newest first, each cut to RULE_MAX; a question spends
    at most `budget` characters on the ones that fit it."""
    path = Path(qa_root) / LESSONS_FILE
    if not path.exists() and not path.is_symlink():
        return Lessons("none")
    try:
        text = path.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as exc:
        return Lessons("unreadable", detail=f"{type(exc).__name__}: {exc}"[:200])
    found = rules_in(text)
    if not found:
        return Lessons("no rule")
    return Lessons("read", [_cut(rule, RULE_MAX) for rule in reversed(found)], len(found),
                   budget=budget)
