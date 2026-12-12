"""A changed function's new ways out: what it can now return or raise that it could not before.

A caller written against the old contract does not handle the new outcome. The one that cost a
money path on 2026-12-11 was a guarded update that began to return None when nothing changed,
under a caller that kept `x = guarded_update(...) or old_row` (local_related.py). Read without a
model, from the function at the base and at the head of the range:

  - a changed `return` or `raise` line, which a refactor also makes, so it is the weakest sign;
  - an outcome the base version never had;
  - a changed docstring line that says it ("Returns None when nothing changed", "Raises …");
  - a return annotation that gained None.

A None that falls off the end is one only where Python can reach the end: on 2026-12-12 all three
caller findings of a replay rested on one their callee could never return, a `while True:` retry
loop and an `async with` whose body returns.

A way out in the code is said with the condition of the `if` it sits under: a caller is asked
whether it handles the new outcome, and it can only answer that by holding its own arguments
against the condition. Without it, three of seven caller findings on 2026-12-11 were callers
whose argument the new check accepts.
"""
from __future__ import annotations

import ast
import re

# "Returns None when…", "returns the row, or None if…", "Returns an empty list", "Raises KeyError".
_DOC_OUTCOME = re.compile(r"\b[Rr]eturns?\b[^.]{0,80}?\b(?P<what>None|nothing|empty|False)\b"
                          r"|\b[Rr]aises?\s+(?P<exc>[A-Z]\w*(?:Error|Exception))")


def _own_nodes(node):
    """The nodes of a function, without the bodies of the functions nested in it."""
    stack = list(ast.iter_child_nodes(node))
    while stack:
        n = stack.pop()
        yield n
        if not isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.Lambda, ast.ClassDef)):
            stack.extend(ast.iter_child_nodes(n))


def _kind(value) -> str | None:
    if value is None or (isinstance(value, ast.Constant) and value.value is None):
        return "return None"
    if isinstance(value, ast.Constant) and value.value is False:
        return "return False"
    if isinstance(value, (ast.List, ast.Tuple, ast.Set, ast.Dict)) and not (
            getattr(value, "elts", None) or getattr(value, "keys", None)):
        return "return an empty value"
    if isinstance(value, ast.Constant) and value.value in ("", b""):
        return "return an empty value"
    if (isinstance(value, ast.Call) and isinstance(value.func, ast.Name)
            and value.func.id in ("list", "dict", "set", "tuple") and not value.args):
        return "return an empty value"
    return None


def _exc(n: ast.Raise) -> str | None:
    exc = n.exc.func if isinstance(n.exc, ast.Call) else n.exc
    name = exc.id if isinstance(exc, ast.Name) else exc.attr if isinstance(exc, ast.Attribute) \
        else None
    return f"raise {name}" if name else None


def _breaks(stmts) -> bool:
    """Whether a `break` in these statements ends the loop whose body they are."""
    stack = list(stmts)
    while stack:
        n = stack.pop()
        if isinstance(n, ast.Break):
            return True
        if isinstance(n, (ast.For, ast.AsyncFor, ast.While)):
            stack.extend(n.orelse)          # an inner loop's own `break` ends that loop
        elif not isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef, ast.Lambda, ast.ClassDef)):
            stack.extend(ast.iter_child_nodes(n))
    return False


def _suppresses(item) -> bool:
    e = item.context_expr.func if isinstance(item.context_expr, ast.Call) else item.context_expr
    return (e.id if isinstance(e, ast.Name) else getattr(e, "attr", "")) == "suppress"


def _completes(stmts) -> bool:
    """Whether running these statements can reach their end, by Python's reachability kept
    simple. A `return` or a `raise` cannot, nor an `if` neither branch of which can, nor a
    `while True:` with no `break` of its own. A `with` is read by its body: the manager that
    swallows the exception is `suppress`. A `try` is read by its body and `else`, its handlers
    and its `finally`. A `for` or a `while` on a condition always can."""
    if not stmts:
        return True
    last = stmts[-1]
    if isinstance(last, (ast.Return, ast.Raise)):
        return False
    if isinstance(last, ast.If):
        return _completes(last.body) or _completes(last.orelse)
    if isinstance(last, (ast.With, ast.AsyncWith)):
        return any(_suppresses(i) for i in last.items) or _completes(last.body)
    if isinstance(last, ast.While):
        forever = isinstance(last.test, ast.Constant) and bool(last.test.value)
        return not forever or _breaks(last.body)
    if isinstance(last, (ast.Try, getattr(ast, "TryStar", ast.Try))):
        return ((_completes(last.body) and _completes(last.orelse))
                or any(_completes(h.body) for h in last.handlers)) and _completes(last.finalbody)
    return True


def outcomes(node) -> dict:
    """{outcome: [line]}: each way out of a function other than its ordinary value."""
    out: dict = {}
    valued = False
    for n in _own_nodes(node):
        if isinstance(n, ast.Return):
            kind = _kind(n.value)
            valued = valued or (n.value is not None and kind is None)
            if kind:
                out.setdefault(kind, []).append(n.lineno)
        elif isinstance(n, ast.Raise) and n.exc is not None and _exc(n):
            out.setdefault(_exc(n), []).append(n.lineno)
        elif isinstance(n, (ast.Yield, ast.YieldFrom)):
            return {}
    body = getattr(node, "body", [])
    if valued and body and _completes(body):      # a None that falls off the end
        out.setdefault("return None", []).append(getattr(body[-1], "end_lineno", node.lineno))
    return out


def _doc_lines(node) -> list:
    """[(line, text)] of a function's docstring."""
    body = getattr(node, "body", [])
    if not (body and isinstance(body[0], ast.Expr) and isinstance(body[0].value, ast.Constant)
            and isinstance(body[0].value.value, str)):
        return []
    first = body[0].lineno
    return [(first + i, t) for i, t in enumerate(body[0].value.value.splitlines())]


def _annotated_none(node) -> bool:
    ann = getattr(node, "returns", None)
    return ann is not None and "None" in ast.unparse(ann)


_STRENGTH = {"docstring": 3, "never": 3, "annotation": 3, "changed": 1}
GUARD_MAX = 160                 # the condition, cut to one short line
GUARDED = "it does so when"     # how a why says the condition; the caller question reads it


def _guard(node, line: int, kind: str) -> str:
    """"; it does so when `<condition>`" for the `return` or `raise` of `kind` at `line` under an
    `if` (its `else`: the condition negated), or "". A None that falls off the end is taken when
    the `if` is false, so a line with no explicit way out of that kind has no condition to say."""
    if not any(getattr(n, "lineno", None) == line and (
            (isinstance(n, ast.Return) and _kind(n.value) == kind)
            or (isinstance(n, ast.Raise) and n.exc is not None and _exc(n) == kind))
            for n in _own_nodes(node)):
        return ""
    best = None
    for n in _own_nodes(node):
        for branch, negated in ((getattr(n, "body", None), False), (getattr(n, "orelse", None), True)):
            if isinstance(n, ast.If) and branch and branch[0].lineno <= line \
                    <= (branch[-1].end_lineno or line) and (best is None or n.lineno > best[0]):
                test = ast.unparse(n.test)
                best = (n.lineno, f"not ({test})" if negated else test)
    if best is None:
        return ""
    said = " ".join(best[1].split())
    said = said if len(said) <= GUARD_MAX else said[:GUARD_MAX - 1] + "…"
    return f"; {GUARDED} `{said}`"


def new_ways_out(head, base_node, changed: set) -> tuple:
    """(outcome, strength, [(line, why)]) for `head`, a function the range changed (an Fn), or
    (None, 0, []) when it has no new way out. The outcome is the one the strongest signal names."""
    now, before = outcomes(head.node), outcomes(base_node)
    found = []                                      # (strength, kind, line, why)
    for kind, lines in now.items():
        found += [(_STRENGTH["changed"], kind, n,
                   f"line {n} is changed and can {kind}{_guard(head.node, n, kind)}")
                  for n in lines if n in changed]
        if kind not in before:
            found.append((_STRENGTH["never"], kind, lines[0],
                          f"line {lines[0]} can {kind}, which the base version never could"
                          f"{_guard(head.node, lines[0], kind)}"))
    for line, text in _doc_lines(head.node):
        m = _DOC_OUTCOME.search(text)
        if line in changed and m:
            what = (m.group("what") or "").lower()
            kind = (f"raise {m.group('exc')}" if m.group("exc") else "return None"
                    if what in ("none", "nothing") else "return False" if what == "false"
                    else "return an empty value")
            found.append((_STRENGTH["docstring"], kind, line,
                          f"line {line}, its docstring, now says: {text.strip()[:160]}"))
    if _annotated_none(head.node) and not _annotated_none(base_node):
        found.append((_STRENGTH["annotation"], "return None", head.start,
                      f"line {head.start}: its return annotation gained None"))
    if not found:
        return None, 0, []
    found.sort(key=lambda f: (-f[0], f[2]))
    return found[0][1], found[0][0], [(f[2], f[3]) for f in found[:6]]
