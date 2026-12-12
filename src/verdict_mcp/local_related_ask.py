"""The questions a changed rule's siblings and a changed contract's callers are asked.

local_related.py plans them without a model. Here each is one bounded question that shows both
functions, or the caller beside what changed in the function it calls. A claim goes the way every
claim of this engine goes: the claim's own question (is it real, how bad), the build's refutation,
then a finding, a lead, or the finding the record already holds (`local_findings.settle`).
Nothing here executes code, so a claim is a hypothesis held at Minor like any other reading.

They are asked after the changed code itself and before anything else, inside the run's function
cap: up to half of it is held back for them while the changed code is read (`held_for`).
"""
from __future__ import annotations

import sys
from pathlib import Path

try:
    from .local_chunks import MAX_SOURCE_LINES, Chunk
    from .local_findings import settle
    from .local_questions import claimed, finding_of
    from .local_lessons import fitting
    from .local_contract import GUARDED
except ImportError:  # executed as a bare script
    from local_chunks import MAX_SOURCE_LINES, Chunk
    from local_findings import settle
    from local_questions import claimed, finding_of
    from local_lessons import fitting
    from local_contract import GUARDED

SIBLING_Q = """You are a software tester comparing two functions that enforce the same rule. Both \
check it through: {shared}.

The first, `{a_name}` in {a_path}, was changed in the range under review:
```python
{a_source}
```

The second, `{b_name}` in {b_path}:
```python
{b_source}
```{applied}

For this rule, does each function check everything the other checks: every field, value and \
case? Name a gap only if the code shows it.

Answer with JSON only: {{"verdict": "same" | "first_misses" | "second_misses" | \
"different_rules", "line": <in the function that misses it, the line where the missing check \
belongs>, "mechanism": "<what one checks that the other does not>"}}"""

CALLER_Q = """You are a software tester. The range under review changed `{callee}` in \
{callee_path} so that it can now {outcome}. What says so:
{why}

`{caller}` in {caller_path} calls it on line {line}:
```python
{source}
```
{uses}
When `{callee}` does {outcome}, does this caller still do the right thing, or does it go on as \
if it had a value: an older value through `or`, an attribute of None, an exception nobody \
catches? Name a problem only if the code shows it.

Answer with JSON only: {{"verdict": "handles" | "mishandles", "line": <the line in this caller \
where it goes wrong>, "mechanism": "<what goes wrong when it happens>"}}"""

# What the harness measured about how the caller's line uses the result, said in the question.
# Only where it bears on the new outcome: `or` does not catch an exception.
USES = {
    "or": ("Line {line} uses the result through `or`: when `{callee}` returns None or another "
           "false value, the line goes on with {fallback}. {when}\n"),
    "attribute": ("Line {line} reads an attribute of the result straight away, which fails when "
                  "the result is None.\n"),
    "subscript": ("Line {line} indexes the result straight away, which fails when the result is "
                  "None.\n"),
}


# A new way out the code takes under a condition: whether a caller can reach it is a question of
# the values its own call passes. Asked of three callers whose argument the condition never
# meets, the claim fell from 29 of 60 trials to 0 of 60; a caller whose argument can meet it was
# still claimed 20 times in 20 (2026-12-12).
CONDITION = ("It does so only when that condition holds: first read whether the values this call "
             "passes can meet it. A call that can never meet it is not affected by the change.\n")


def uses_text(r) -> str:
    """What the harness measured about the caller's line, and the condition its callee's new way
    out is taken under, said in the question and beside the claim."""
    said = _used(r)
    return said + CONDITION if any(GUARDED in text for _line, text in r.why) else said


def _used(r) -> str:
    if r.uses == "or" and r.outcome.startswith("return "):
        # A fact only of a line the range left alone: a fallback added beside the new outcome
        # was written knowing it.
        when = ("The range changed that line too." if r.line_changed else
                f"The line was written when `{r.other.qual}` could not {r.outcome}.")
        # A value from before the call standing in for its result, named: the stale row case.
        fallback = (f"`{r.held}`, a value the code held before the call" if r.held
                    else "the value on the right of `or`")
        return USES["or"].format(line=r.line, callee=r.other.qual, fallback=fallback, when=when)
    if r.uses in ("attribute", "subscript") and r.outcome == "return None":
        return USES[r.uses].format(line=r.line)
    return ""


def _names(subjects) -> str:
    named = [f"`{s}`" for s in subjects]
    return named[0] if len(named) == 1 else ", ".join(named[:-1]) + " and " + named[-1]


def applied_text(r) -> str:
    """What the harness read about which values each side applies the rule to, when one applies
    it to strictly less: the comparison the question asks for, measured."""
    if not r.applied:
        return ""
    rule, changed, sibling = r.applied
    return (f"\n\nIn the code above, `{r.other.qual}` applies `{rule}` to {_names(changed)}; "
            f"`{r.focus.qual}` applies it to {_names(sibling)}.")


# What a caller's claim is judged beside: the change it was asked about, as the first question
# saw it. Shown the caller alone, the claim's question cannot see the callee's new outcome.
CHANGED_CALLEE = """

For context, the range under review changed `{callee}` in {callee_path} so that it can now \
{outcome}. What says so:
{why}
{uses}"""

BESIDE = """

For comparison, the function that enforces the same rule:
```python
{source}
```"""


def chunk_of(repo: Path, fn, around: int | None = None) -> Chunk | None:
    """A function as a question shows it: at most MAX_SOURCE_LINES lines, around `around` when
    the function is longer than that."""
    try:
        lines = (repo / fn.path).read_text(encoding="utf-8", errors="replace").splitlines()
    except OSError:
        return None
    start, end = fn.start, min(fn.end, len(lines))
    if end - start + 1 > MAX_SOURCE_LINES:
        if around is not None:
            start = max(fn.start, min(around - MAX_SOURCE_LINES // 2, end - MAX_SOURCE_LINES + 1))
        end = start + MAX_SOURCE_LINES - 1
    return Chunk(fn.path, fn.name, start, end, "\n".join(lines[start - 1:end]))


def ask_sibling(model, repo: Path, r, lessons="") -> tuple:
    """(claim or None, the chunk it is about, what was compared, the question's own answer)."""
    changed = chunk_of(repo, r.other, around=r.other_line or None)
    sibling = chunk_of(repo, r.focus, around=r.line or None)
    if changed is None or sibling is None:
        return None, None, "", "unreadable"
    shared = ", ".join(f"`{s}`" for s in r.shared) or "the same names"
    answer = model.ask_json(SIBLING_Q.format(
        shared=shared, a_name=r.other.qual, a_path=r.other.path, a_source=changed.numbered(),
        b_name=r.focus.qual, b_path=r.focus.path, b_source=sibling.numbered(),
        applied=applied_text(r)) + fitting(lessons, changed, sibling))
    verdict = str((answer or {}).get("verdict"))
    if verdict not in ("first_misses", "second_misses"):
        return None, sibling, "", verdict
    misses, beside, fn = ((changed, sibling, r.other) if verdict == "first_misses"
                          else (sibling, changed, r.focus))
    other = r.focus if fn is r.other else r.other
    how = (f"read beside `{other.qual}` ({other.path}:{other.start}), which checks the same rule "
           f"through {shared}; a comparison of two functions, not executed")
    claim = claimed(model, misses, answer.get("mechanism"), answer.get("line"),
                    BESIDE.format(source=beside.numbered()) + fitting(lessons, changed, sibling))
    return claim, misses, how, verdict


def ask_caller(model, repo: Path, r, lessons="") -> tuple:
    """(claim or None, the caller's chunk, what was read, the question's own answer)."""
    caller = chunk_of(repo, r.focus, around=r.line)
    if caller is None:
        return None, None, "", "unreadable"
    why = "\n".join(f"- {text}" for _line, text in r.why)
    lessons = fitting(lessons, caller, r.other.qual, why)
    answer = model.ask_json(CALLER_Q.format(
        callee=r.other.qual, callee_path=r.other.path, outcome=r.outcome, why=why,
        caller=r.focus.qual, caller_path=r.focus.path, line=r.line,
        source=caller.numbered(), uses=uses_text(r)) + lessons)
    verdict = str((answer or {}).get("verdict"))
    if verdict != "mishandles":
        return None, caller, "", verdict
    how = (f"read as a caller of `{r.other.qual}` ({r.other.path}:{r.other.start}), which this "
           f"range changed so that it can {r.outcome}; not executed")
    context = CHANGED_CALLEE.format(callee=r.other.qual, callee_path=r.other.path,
                                    outcome=r.outcome, why=why, uses=uses_text(r))
    claim = claimed(model, caller, answer.get("mechanism"), answer.get("line"), context + lessons)
    return claim, caller, how, verdict


def held_for(budget, plan: list) -> int:
    """How much of the function cap to hold back for `plan` while the changed code is read: a
    function for each question, and never more than half of what is left."""
    return min(len(plan), max(0, budget.functions - budget.used_functions) // 2)


def related_findings(model, repo: Path, plan: list, mint, findings_dir: Path, filed: list,
                     budget, prior_index=None, already_open: list | None = None,
                     leads: list | None = None, refute=None, set_aside: list | None = None,
                     lessons="", asked: set | None = None,
                     ledger: list | None = None) -> int:
    """Ask the planned questions, best first, while the budget lasts. Returns how many were
    asked; `ledger` collects one row per question for facts.json."""
    count = 0
    for r in plan:
        if not budget.take_function():
            continue
        count += 1
        claim, chunk, how, answer = (ask_sibling if r.kind == "sibling" else ask_caller)(
            model, repo, r, lessons)
        if ledger is not None:
            # `answer` is the question's own verdict ("None" when the model gave none), so a
            # claim the claim's question then rejected is told apart from one never made.
            ledger.append({"kind": r.kind, "path": r.focus.path, "function": r.focus.qual,
                           "beside": f"{r.other.path}:{r.other.qual}",
                           "why": ", ".join(r.shared) if r.kind == "sibling" else r.outcome,
                           "answer": answer, "claim": bool(claim)})
        if chunk is not None and asked is not None:
            asked.add((chunk.path, chunk.name))
        if not claim:
            continue
        aside = refute(claim, chunk) if refute else None
        if aside is not None:
            if set_aside is not None:
                set_aside.append(aside)
            print(f"verdict-local: set aside {chunk.path}:{claim['line']} — {aside['why']}",
                  file=sys.stderr)
            continue
        entry = finding_of(claim, "@", chunk.source, None)
        entry["evidence"][0] = f"{claim['path']}:{claim['line']} — {how}"
        entry["narrative"] = entry["narrative"].replace("of this function alone",
                                                        "of this function beside one other")
        settle(entry, claim, chunk, repo, mint, findings_dir, filed, prior_index=prior_index,
               leads=leads, already_open=already_open, why=how)
    if plan:
        print(f"verdict-local: {count} of {len(plan)} sibling and caller question(s) asked, "
              "after the changed code", file=sys.stderr)
    return count


def related_not_tested(plan: list, asked: int) -> list:
    out = [f"related reads unavailable: {r}" for r in getattr(plan, "unavailable", [])]
    if len(plan) > asked:
        out.append(f"{len(plan) - asked} of {len(plan)} question(s) about a changed rule's "
                   "siblings or a changed contract's callers were left at the cap")
    return out


def related_scope(asked: int) -> str:
    return (f", then {asked} function(s) beside a changed rule they share or a changed function "
            "they call" if asked else "")


def related_risk(asked: int) -> str:
    return ("This mode sees a defect that spans two functions only where it put them side by "
            "side: a changed rule beside its siblings, a changed contract beside its callers."
            if asked else "This mode cannot see a defect that spans two functions.")
