"""The project's lessons, carried into the questions this engine asks.

The agent reads `<qa-root>/lessons.md` before it judges (agents/verdict.md §6): each entry is a
judgment a later run overturned, and it ends on the rule that came out of it ("Rule: …", or
"**Rule for future runs:** …"). This engine never read the file, so a correction written after a
miss never reached the nightly or a gate that runs on it.

So the rules are read here, newest first (the file is appended to), cut to a small fixed budget of
characters, and handed to the questions that judge code: the code's question, the claim's, the
probe's, and the sibling and caller comparisons. The test's question, the failure's and the
oracle's are left as they are: the oracle is blind to everything but the rule it is shown, on
purpose (`local_oracle.py`).

A file that is there and cannot be read is not "no lessons". `read_lessons` says which of the
four it was — no file, read, no rule in it, unreadable — and the run prints that and lists it in
`not_tested`.
"""
from __future__ import annotations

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


@dataclass
class Lessons:
    """What was read: the rules passed on, how many the file held, and which case this was."""
    status: str                     # "none" | "read" | "no rule" | "unreadable"
    rules: list = field(default_factory=list)
    found: int = 0
    detail: str = ""

    def block(self) -> str:
        """The section a question ends with, or "" when there is nothing to pass on."""
        if not self.rules:
            return ""
        return "\n\n" + HEADING + "\n" + "\n".join(f"- {r}" for r in self.rules)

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
            return (f"{len(self.rules)} of the {self.found} rule(s) in {LESSONS_FILE}, newest "
                    f"first, went into the questions about code ({LESSONS_BUDGET} characters "
                    "at most)")
        return None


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
    """The rules of `<qa_root>/lessons.md`, newest first, inside `budget` characters."""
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
    kept, spent = [], 0
    for rule in reversed(found):
        # The newest rule always goes, cut to the budget if it must be; an older one goes whole
        # or not at all.
        rule = _cut(rule, RULE_MAX if kept else min(RULE_MAX, budget))
        if spent + len(rule) > budget:
            break
        kept.append(rule)
        spent += len(rule)
    return Lessons("read", kept, len(found))
