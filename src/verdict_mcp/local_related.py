"""What a changed function shares with code the range did not put beside it: the siblings of a
changed rule and the callers of a changed contract. This engine reads one function at a time, so
it cannot see a defect that spans two, and on 2026-12-11 both money-path Majors a judging run
found in ranges it passed did: a new path applied an exclusion list to one field where the
existing path checks two, and a caller kept `x = guarded_update(...) or old_row` after the update
began to return None. Both are found here without a model, and asked in local_related_ask.py:

  - A changed line inside a check (an `if`, a `while`, an `assert`, a comprehension's filter, a
    boolean `return`) that names a rule-shaped identifier (a constant, or a name that says
    exclude, allow, block, limit and the like) makes every other function that checks it a
    sibling, unless more than MAX_SHARERS do. A pair where one side applies the rule to
    everything the other does and more is asked first: one field where the other checks two is
    the gap itself.
  - A function that existed at the base and has a new way out (None, an empty value, False, an
    exception: local_contract.py) makes every function that calls it a caller.
"""
from __future__ import annotations

import ast
import builtins
import re
import subprocess
from dataclasses import dataclass, field
from pathlib import Path

try:
    from .gitenv import git_env
    from .harness import is_test_file
    from .local_candidates import changed_lines_in
    from .local_seeded import is_seeded
    from .local_contract import new_ways_out
except ImportError:  # executed as a bare script
    from gitenv import git_env
    from harness import is_test_file
    from local_candidates import changed_lines_in
    from local_seeded import is_seeded
    from local_contract import new_ways_out

MAX_SHARERS = 5             # more functions than this check it: a common word, not a rule
PER_TRIGGER = 3             # questions one changed function may raise
MAX_CALLERS = 8             # more callers than this, by name alone: only the ones that import it

_STEMS = ("exclud", "includ", "allow", "deny", "denied", "block", "skip", "ignor", "forbid",
          "limit", "threshold", "requir", "permit", "restrict", "whitelist", "blacklist",
          "allowlist", "denylist", "disabl", "enabl", "protect", "reserv", "eligib", "suppress",
          "quota", "floor", "ceil", "banned", "blocked")
_WORDS = {"min", "max", "cap", "caps", "only", "ban", "minimum", "maximum"}
_STOP = {"self", "cls", "None", "True", "False", "len", "isinstance", "str", "int", "float", "bool",
         "list", "dict", "set", "tuple", "any", "all", "get", "items", "keys", "values", "os",
         "sys", "re", "json", "type", "id", "MIN", "MAX"}
_BUILTINS = frozenset(dir(builtins))    # `max(...)` names no rule of the project's
_SAME_VALUE = {"lower", "upper", "strip", "lstrip", "rstrip", "casefold"}
_COMMON_NAMES = {"get", "set", "update", "save", "load", "run", "main", "close", "open", "read",
                 "write", "process", "handle", "call", "execute", "setup", "start", "stop",
                 "apply", "build", "create", "delete", "add", "remove", "send", "fetch", "parse",
                 "render", "validate", "check", "reset", "clear", "flush", "commit", "sync"}


@dataclass
class Fn:
    """One function or method of the checkout, and what it checks and calls."""
    path: str
    qual: str
    name: str
    start: int
    end: int
    checks: dict = field(default_factory=dict)      # identifier → [line]
    calls: dict = field(default_factory=dict)       # called name → [line]
    trusting: dict = field(default_factory=dict)    # called name → [(line, how, held)]
    applied: dict = field(default_factory=dict)     # rule identifier → {what a check applies it to}
    node: ast.AST | None = field(default=None, repr=False)

    def key(self) -> tuple:
        return (self.path, self.qual)


@dataclass
class Related:
    """One question this module plans: `kind` "sibling" (is `focus` as strict as `other`?) or
    "caller" (does `focus`, which calls `other`, handle what `other` can now return?)."""
    kind: str
    focus: Fn
    other: Fn
    shared: list = field(default_factory=list)      # sibling: the identifiers both check
    outcome: str = ""                               # caller: what the callee can now do
    why: list = field(default_factory=list)         # caller: (line, text) that says so
    line: int = 0                   # where in `focus` to look: the call, or its check of the rule
    other_line: int = 0             # sibling: where in `other` the changed check is
    uses: str = ""                  # caller: how `line` uses the result ("or", "attribute", …)
    line_changed: bool = False      # caller: the range changed `line` too
    held: str = ""                  # caller: an `or`'s fallback the code held before the call
    applied: tuple = ()             # sibling: (rule, `other`'s values, `focus`'s), one side less
    score: int = 0


def parts_of(ident: str) -> list:
    spaced = re.sub(r"([a-z0-9])([A-Z])", r"\1_\2", ident)
    return [p for p in spaced.lower().split("_") if p]


def rule_shaped(ident: str) -> bool:
    """A constant, or a name whose words say what is let through or kept out."""
    if len(ident) < 3 or ident in _STOP or ident in _BUILTINS or ident.startswith("__"):
        return False
    if ident.isupper() and any(c.isalpha() for c in ident):
        return True
    return any(p in _WORDS or p.startswith(_STEMS) for p in parts_of(ident))


def _idents(expr):
    for n in ast.walk(expr):
        if isinstance(n, ast.Name):
            yield n.id, n.lineno
        elif isinstance(n, ast.Attribute):
            yield n.attr, n.lineno
        elif (isinstance(n, ast.Subscript) and isinstance(n.slice, ast.Constant)
              and isinstance(n.slice.value, str)):
            yield n.slice.value, n.lineno
        elif (isinstance(n, ast.Call) and isinstance(n.func, ast.Attribute)
              and n.func.attr == "get" and n.args and isinstance(n.args[0], ast.Constant)
              and isinstance(n.args[0].value, str)):
            yield n.args[0].value, n.lineno


def _check_exprs(node):
    for n in ast.walk(node):
        if isinstance(n, (ast.If, ast.While, ast.IfExp, ast.Assert)):
            yield n.test
        elif isinstance(n, ast.comprehension):
            yield from n.ifs
        elif isinstance(n, ast.Return) and isinstance(n.value, (ast.Compare, ast.BoolOp,
                                                                 ast.UnaryOp)):
            yield n.value


def _called(n: ast.Call) -> str | None:
    if isinstance(n.func, ast.Name):
        return n.func.id
    if isinstance(n.func, ast.Attribute):
        return n.func.attr
    return None


def _held(e) -> str:
    """An `or`'s fallback that is a value the code held before the call (`old`, `self.row`,
    `rows[i]`), not a default made up on the line (`{}`, `EMPTY`, `load(rows)[i]`)."""
    plain = isinstance(e, (ast.Name, ast.Attribute, ast.Subscript)) and not any(
        isinstance(x, ast.Call) for x in ast.walk(e))
    name = getattr(e, "id", getattr(e, "attr", ""))
    return ast.unparse(e) if plain and not name.isupper() else ""


def _trusting(node) -> list:
    """(name, line, how, held) of each call whose result is used as if always a value: `f() or
    other` (`held` is the other, when the code held it before), `f().attr` and `f()[key]`."""
    out = []
    for n in ast.walk(node):
        if isinstance(n, ast.BoolOp) and isinstance(n.op, ast.Or):
            out += [(_called(v), v.lineno, "or", _held(n.values[-1])) for v in n.values[:-1]
                    if isinstance(v, ast.Call) and _called(v)]
        elif isinstance(n, (ast.Attribute, ast.Subscript)) and isinstance(n.value, ast.Call) \
                and _called(n.value):
            how = "attribute" if isinstance(n, ast.Attribute) else "subscript"
            out.append((_called(n.value), n.value.lineno, how, ""))
    return out


def _subject(e) -> str | None:
    """The name a check applies a rule to: `item.brand`, `item["brand"]`, `item.get("brand")` and
    `brand.lower()` are all `brand`."""
    while isinstance(e, ast.Call) and isinstance(e.func, ast.Attribute) \
            and e.func.attr in _SAME_VALUE:
        e = e.func.value
    if isinstance(e, ast.Call) and isinstance(e.func, ast.Attribute) and e.func.attr == "get" \
            and e.args:
        e = ast.Subscript(value=e.func.value, slice=e.args[0])
    if isinstance(e, ast.Subscript) and isinstance(e.slice, ast.Constant) \
            and isinstance(e.slice.value, str):
        return e.slice.value
    return e.id if isinstance(e, ast.Name) else e.attr if isinstance(e, ast.Attribute) else None


def _applied(node) -> dict:
    """{rule: {subject}}: what each rule a check names is applied to, as the first argument of a
    predicate (`is_blocked(item.name)`) or the left side of a membership test (`x in BLOCKED`)."""
    out: dict = {}

    def add(ident, e):
        subject = _subject(e)
        if ident and subject and rule_shaped(ident) and not rule_shaped(subject):
            out.setdefault(ident, set()).add(subject)
    for expr in _check_exprs(node):
        for n in ast.walk(expr):
            if isinstance(n, ast.Call) and n.args:
                add(_called(n), n.args[0])
            elif isinstance(n, ast.Compare):
                for op, right in zip(n.ops, n.comparators):
                    if isinstance(op, (ast.In, ast.NotIn)):
                        for ident, _ in _idents(right):
                            add(ident, n.left)
    return out


def _read_into(node, checked: dict) -> list:
    """(identifier, line) of what is assigned to a local a check reads: `words =
    settings.get("blocked_words")` before `if w in words` checks the setting, not only `words`."""
    out = []
    for n in ast.walk(node):
        if isinstance(n, (ast.Assign, ast.AnnAssign)) and n.value is not None:
            targets = n.targets if isinstance(n, ast.Assign) else [n.target]
            if any(isinstance(t, ast.Name) and t.id in checked for t in targets):
                out += list(_idents(n.value))
    return out


def _fn(path: str, qual: str, node) -> Fn:
    fn = Fn(path, qual, node.name, node.lineno, getattr(node, "end_lineno", node.lineno),
            node=node)
    for expr in _check_exprs(node):
        for ident, line in _idents(expr):
            fn.checks.setdefault(ident, []).append(line)
    for ident, line in _read_into(node, fn.checks):
        fn.checks.setdefault(ident, []).append(line)
    for n in ast.walk(node):
        if isinstance(n, ast.Call) and _called(n):
            fn.calls.setdefault(_called(n), []).append(n.lineno)
    for name, line, how, held in _trusting(node):
        fn.trusting.setdefault(name, []).append((line, how, held))
    fn.applied = _applied(node)
    return fn


def functions_in(path: str, text: str) -> list:
    """Every function and method of one module (a nested function is part of its parent)."""
    try:
        tree = ast.parse(text)
    except (SyntaxError, ValueError):
        return []
    out = []

    def visit(node, prefix):
        for child in ast.iter_child_nodes(node):
            if isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef)):
                out.append(_fn(path, prefix + child.name, child))
            elif isinstance(child, ast.ClassDef):
                visit(child, f"{prefix}{child.name}.")
            elif isinstance(child, ast.stmt):
                visit(child, prefix)
    visit(tree, "")
    return out


def _tracked_python(repo: Path) -> list:
    proc = subprocess.run(["git", "-C", str(repo), "ls-files", "-z", "--", "*.py"],
                          capture_output=True, env=git_env())
    if proc.returncode != 0:
        return []
    return sorted(n for n in proc.stdout.decode("utf-8", "replace").split("\0") if n)


def index_of(repo: Path, seeded=()) -> dict:
    """{path: ([Fn], imported names)} of the checkout's own Python, less tests and seeded files."""
    out = {}
    for rel in _tracked_python(repo):
        if is_test_file(rel) or is_seeded(rel, seeded):
            continue
        try:
            text = (repo / rel).read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        imported = set(re.findall(r"^\s*(?:from\s+[\w.]+\s+)?import\s+([\w., ()]+)", text, re.M))
        names = {w for chunk in imported for w in re.findall(r"\w+", chunk)}
        # `from shop.store import Store` imports `store` too: a method's call is found by it.
        names |= {part for mod in re.findall(r"^\s*from\s+([\w.]+)\s+import", text, re.M)
                  for part in mod.split(".") if part}
        out[rel] = (functions_in(rel, text), names)
    return out


def _git_show(repo: Path, ref: str, rel: str) -> str | None:
    proc = subprocess.run(["git", "-C", str(repo), "show", f"{ref}:{rel}"], capture_output=True,
                          text=True, errors="replace", env=git_env())
    return proc.stdout if proc.returncode == 0 else None


class Index:
    """The checkout's own functions, and who checks each identifier and calls each name."""

    def __init__(self, files: dict):
        self.files = files                          # path → ([Fn], imported names)
        self.checking: dict = {}
        self.calling: dict = {}
        for fns, _ in files.values():
            for fn in fns:
                for ident in fn.checks:
                    self.checking.setdefault(ident, []).append(fn)
                for name in fn.calls:
                    self.calling.setdefault(name, []).append(fn)

    def functions(self, rel: str) -> list:
        return (self.files.get(rel) or ([], set()))[0]

    def imports(self, rel: str) -> set:
        return (self.files.get(rel) or ([], set()))[1]


def related_plan(repo: Path, sha_range: str | None, changed, seeded=()) -> list:
    """Every sibling and caller question the range raises, best first. [] without a range."""
    code = [p for p in changed or [] if p.endswith(".py") and not is_test_file(p)
            and not is_seeded(p, seeded)]
    if not sha_range or not code:
        return []
    lines = changed_lines_in(repo, sha_range, code)
    index = Index(index_of(repo, seeded))
    base = sha_range.split("..", 1)[0]
    plan: list = []
    for rel in code:
        touched_fns = [(fn, {n for n in lines.get(rel, ()) if fn.start <= n <= fn.end})
                       for fn in index.functions(rel)]
        touched_fns = [(fn, t) for fn, t in touched_fns if t]
        if not touched_fns:
            continue
        before = {g.qual: g for g in functions_in(rel, _git_show(repo, base, rel) or "")}
        for fn, touched in touched_fns:
            plan += _siblings(fn, touched, index)
            plan += _callers(rel, fn, before.get(fn.qual), touched, index, lines)
    return _ranked(plan)


def _siblings(fn: Fn, touched: set, index: Index) -> list:
    keys = {i for i, ls in fn.checks.items() if rule_shaped(i) and touched & set(ls)}
    out: dict = {}
    for ident in sorted(keys):
        sharers = [g for g in index.checking.get(ident, []) if g.key() != fn.key()]
        if not sharers or len(sharers) > MAX_SHARERS:
            continue
        for g in sharers:
            shared = sorted(i for i in set(fn.checks) & set(g.checks) if rule_shaped(i))
            wider = _wider(fn, g, shared)
            # Two identifiers in common, or one nobody else checks, is one rule in two places;
            # one side applying it to everything the other does and more is the gap itself.
            score = len(shared) + (1 if len(sharers) == 1 else 0) + (2 if wider else 0)
            if g.key() not in out or out[g.key()].score < score:
                # A question shows 120 lines of a function: these are the ones it is shown around.
                at = min(n for i in shared for n in g.checks[i])
                changed_at = min(n for i in keys for n in fn.checks[i] if n in touched)
                out[g.key()] = Related("sibling", g, fn, shared, line=at, other_line=changed_at,
                                       applied=wider, score=score)
    return list(out.values())


def _wider(a: Fn, b: Fn, shared) -> tuple:
    """(rule, what `a` applies it to, what `b` does) for the first shared rule one of the two
    applies to strictly more than the other; () when none."""
    for ident in shared:
        x, y = a.applied.get(ident, set()), b.applied.get(ident, set())
        if x and y and (x < y or y < x):
            return ident, sorted(x), sorted(y)
    return ()


def _callers(rel: str, fn: Fn, before: Fn | None, touched: set, index: Index,
             lines: dict) -> list:
    if before is None or fn.name in _COMMON_NAMES or fn.name.startswith("__") \
            or len(fn.name) < 4:
        return []                       # new in the range, nobody relied on it; or too common
    outcome, strength, why = new_ways_out(fn, before.node, touched)
    if outcome is None:
        return []
    callers = [g for g in index.calling.get(fn.name, []) if g.key() != fn.key()]
    if len(callers) > MAX_CALLERS:
        stem = Path(rel).stem
        callers = [g for g in callers if g.path == rel or {fn.name, stem} & index.imports(g.path)]
    out = []
    for g in callers:
        trusted = g.trusting.get(fn.name, [])
        unchanged = not any(g.start <= n <= g.end for n in lines.get(g.path, ()))
        # A caller the range left alone still assumes the old contract; one that uses the
        # result as if it were always a value (`f() or old`, `f().x`) assumes it in so many words.
        score = strength + (1 if unchanged else 0) + (2 if trusted else 0)
        line, uses, held = trusted[0] if trusted else (g.calls[fn.name][0], "", "")
        out.append(Related("caller", g, fn, outcome=outcome, why=why, line=line, uses=uses,
                           line_changed=line in lines.get(g.path, ()), held=held, score=score))
    return out


def _ranked(plan: list) -> list:
    """Best first, a few per changed function, one question per caller and callee, and one per
    pair of siblings: the sibling question compares both ways."""
    seen, per, out = set(), {}, []
    for r in sorted(plan, key=lambda r: (-r.score, r.kind != "caller", r.focus.path,
                                         r.focus.start, r.other.path, r.other.start)):
        key = ((r.kind, r.focus.key(), r.other.name) if r.kind == "caller"
               else (r.kind, frozenset((r.focus.key(), r.other.key()))))
        if key in seen or per.get(r.other.key(), 0) >= PER_TRIGGER:
            continue
        seen.add(key)
        per[r.other.key()] = per.get(r.other.key(), 0) + 1
        out.append(r)
    return out
