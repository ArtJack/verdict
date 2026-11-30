"""Tables the committed SQL creates and never gives row-level security. Stdlib only.

On 2026-11-29 a Verdict run on an app built with an AI tool reviewed its database
policies and missed five of its forty-one tables, all holding children's data. Those five
never get row-level security at all. The run read the policies that exist, and a table
with no policy gives a reader nothing to read. A plain review found them. The SQL alone
decides a table's state, with no model needed: every `create table`, and every
`alter table … enable row level security` that names the table.

**Filed when the browser reaches the database.** On Supabase, as on any PostgREST
setup, the key an app ships to every browser can read and write every public-schema
table that has no row-level security. A table is filed (tier 1, `table_without_rls`)
only when the repository shows the app is built that way:
- a `supabase/` folder;
- a `package.json` that depends on `@supabase/…`;
- SQL that names the browser's roles or its sign-in schema (`to authenticated`,
  `auth.uid()`).

Without one of these, a table with no row-level security is ordinary Postgres behind a
server, and nothing is filed. The exception is a project that turns row-level security
on for other tables: there, a table left without it is a lead.

**Certain, or not filed.**
- **Every migration read.** As with the switches (hygiene_rules), nothing is judged
  unless every migration was read.
- **Order doesn't matter.** A table counts as covered if any migration enables it,
  whatever order the files sort in: a schema file and a migrations folder don't sort
  by when they ran.
- **Unknown cases.** Row-level security switched on by a statement built at run time
  (`execute format('alter table %I enable row level security', t)`) leaves every
  table's state unknown. Nothing is filed, and the inventory says why.
- **Revoked tables.** A table whose privileges the SQL revokes from the browser's roles
  is a lead, never a finding.
- **Skipped.** Schemas other than public aren't reachable through the API by default,
  and a temporary table isn't a table anyone reaches.
- **Switched off explicitly.** That table is the switches' finding, never a second one.

`database_tables` in the hygiene block lists every table the SQL creates and its state.
It gives the tester the schema's full table list, so the policies of the tables that
have them are the part left for it to read.
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

try:
    from .hygiene_patterns import _RLS_SWITCH
    from .hygiene_scrub import _item
except ImportError:  # executed as a bare script
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from hygiene_patterns import _RLS_SWITCH
    from hygiene_scrub import _item

TABLE_CAP = 100          # inventory rows in facts.json; the counts stay exact past it

_NAME = r'(?:"[^"]+"|[\w$]+)(?:\s*\.\s*(?:"[^"]+"|[\w$]+))?'
_NAMES = rf"{_NAME}(?:\s*,\s*{_NAME})*"
_CREATE_TABLE = re.compile(
    r"\bcreate\s+(?:(?:global\s+|local\s+)?(?P<temp>temp|temporary)\s+|unlogged\s+)?table\s+"
    rf"(?:if\s+not\s+exists\s+)?(?P<name>{_NAME})", re.IGNORECASE)
_DROP_TABLE = re.compile(rf"\bdrop\s+table\s+(?:if\s+exists\s+)?(?P<names>{_NAMES})", re.IGNORECASE)
_ENABLE_WORDS = re.compile(r"\benable\s+row\s+level\s+security\b", re.IGNORECASE)
# What only an app whose browser talks to the database names: its sign-in schema and the
# two roles a browser's key runs as.
_BROWSER_SQL = re.compile(r"\bauth\s*\.\s*(?:uid|jwt|role|email)\s*\(|\bauth\s*\.\s*users\b"
                          r"|\b(?:to|from)\s+(?:anon|authenticated)\b", re.IGNORECASE)
_REVOKE = re.compile(
    r"\brevoke\b[^;]*?\bon\s+(?:all\s+tables\s+in\s+schema\s+(?P<schemas>[^;]*?)"
    rf"|(?:table\s+)?(?P<names>{_NAMES}))\s+from\s+(?P<roles>[^;]*)", re.IGNORECASE)
_BROWSER_ROLES = re.compile(r"\b(?:anon|authenticated)\b", re.IGNORECASE)
_SUPABASE_DEPENDENCY = re.compile(r'"@supabase/[\w.-]+"\s*:')

WHY_FILED = ("row-level security is never switched on for this table, and the app's browser key "
             "reaches the database: anyone can read and change its rows")
WHY_REVOKED = ("row-level security is never switched on for this table; the SQL revokes the "
               "browser roles' access to it — check nothing reaches it with a user's key")
WHY_UNSIGNED = ("row-level security is never switched on for this table, though the project "
                "switches it on for others — check whether anything reaches it with a user's key")


def _split(names: str, name_of) -> list:
    return [name_of(n) for n in names.split(",") if n.strip()]


def table_events(rel: str, text: str, line_at, lines, name_of) -> dict:
    """What one migration's text says about its tables: each `create table` and
    `drop table` (temporary tables left out), each `enable row level security` no
    static switch spells out, the first sign that a browser's key reaches the
    database, and each revoke from the browser's roles. `text` has its comments
    out and is cut at its down marker; `line_at(pos)` is the 1-based line of an
    offset in it. `name_of` is the switches' own name rule (hygiene_rules._table),
    so a table created and a table switched on are the same name or no match at all."""
    made = []
    for m in _CREATE_TABLE.finditer(text):
        if not m.group("temp"):
            i = line_at(m.start())
            made.append((rel, i, name_of(m.group("name")), "create", lines[i - 1]))
    for m in _DROP_TABLE.finditer(text):
        i = line_at(m.start())
        made += [(rel, i, name, "drop", lines[i - 1]) for name in _split(m.group("names"), name_of)]
    spelled = [(s.start(), s.end()) for s in _RLS_SWITCH.finditer(text)]
    dynamic = [(rel, line_at(m.start())) for m in _ENABLE_WORDS.finditer(text)
               if not any(a <= m.start() < b for a, b in spelled)]
    sign = _BROWSER_SQL.search(text)
    browser = [(rel, line_at(sign.start()), f"`{' '.join(sign.group(0).split())}` in the SQL")] if sign else []
    revokes = []
    for m in _REVOKE.finditer(text):
        if not _BROWSER_ROLES.search(m.group("roles")):
            continue
        if m.group("schemas") is not None:
            if "public" in _split(m.group("schemas"), name_of):
                revokes.append("*")
        else:
            revokes += _split(m.group("names"), name_of)
    return {"tables": made, "dynamic": dynamic, "browser": browser, "revokes": revokes}


def browser_package(rel: str, lines) -> list:
    """A `package.json` that depends on a Supabase client: the browser holds its key."""
    for i, line in enumerate(lines, 1):
        if _SUPABASE_DEPENDENCY.search(line):
            return [(rel, i, "a dependency on a Supabase client")]
    return []


def _browser_sign(found: dict, paths) -> str | None:
    """What says the app's browser key reaches its database, or None."""
    for rel in sorted(paths):
        if "supabase" in rel.lower().split("/")[:-1]:
            return f"a supabase/ folder ({rel})"
    if found["browser"]:
        rel, line, what = sorted(found["browser"])[0]
        return f"{what} ({rel}:{line})"
    return None


def _live(made) -> dict:
    """The tables that exist once every migration has run, each with where it was
    last created: a drop removes one, a later create brings it back."""
    live: dict = {}
    for rel, line, table, action, text in sorted(made, key=lambda e: (e[0], e[1])):
        if action == "create":
            live[table] = (rel, line, text)
        else:
            live.pop(table, None)
    return live


def _states(live: dict, switches) -> dict:
    """Each live table's row-level security: `on` or `off` by its last switch, `never`
    when no migration names it in one."""
    last: dict = {}
    for event in sorted(switches, key=lambda e: (e[0], e[1])):
        last[event[2]] = event[3]
    return {t: ("never" if t not in last else "on" if last[t] == "enable" else "off") for t in live}


def _inventory(live: dict, states: dict | None, sign) -> dict:
    rows = [{"table": t, "at": f"{rel}:{line}", **({"rls": states[t]} if states is not None else {})}
            for t, (rel, line, _text) in sorted(live.items())]
    out = {"status": "measured" if states is not None else "unjudged", "count": len(rows),
           "browser_key_reaches_it": sign}
    if states is not None:
        for state in ("on", "off", "never"):
            out[f"rls_{state}"] = sum(1 for s in states.values() if s == state)
    out["tables"] = rows[:TABLE_CAP]
    if len(rows) > TABLE_CAP:
        out["truncated"] = True
    return out


def tables_without_rls(found: dict, paths, rls_known: bool) -> tuple:
    """(items, leads, inventory): a tier-1 `table_without_rls` item for each public
    table that never gets row-level security in an app whose browser key reaches the
    database, a lead where that is not certain, and the inventory for facts.json."""
    live = _live(found["tables"])
    if not live:
        return [], [], {"status": "none", "count": 0,
                        "reason": "the committed SQL creates no table, or none outside a seed or a down migration"}
    sign = _browser_sign(found, paths)
    if not rls_known:
        inventory = _inventory(live, None, sign)
        inventory["reason"] = ("a migration went unread this run (named in scope), so no table's "
                               "row-level security is known")
        return [], [], inventory
    if found["dynamic"]:
        rel, line = sorted(found["dynamic"])[0]
        inventory = _inventory(live, None, sign)
        inventory["reason"] = (f"row-level security is switched on by a statement built at run time "
                               f"({rel}:{line}), so the SQL alone cannot say which tables have it")
        return [], [], inventory
    states = _states(live, found["events"])
    revoked = set(found["revokes"])
    relied_on = "on" in states.values()
    items, leads = [], []
    for table, (rel, line, text) in sorted(live.items(), key=lambda kv: (kv[1][0], kv[1][1])):
        if states[table] != "never" or "." in table:
            continue
        if sign and not ({table, "*"} & revoked):
            items.append(_item("table_without_rls", 1, rel, line, text, WHY_FILED))
        elif sign or relied_on:
            leads.append(_item("table_without_rls_unconfirmed", 3, rel, line, text,
                               WHY_REVOKED if sign else WHY_UNSIGNED))
    return items, leads, _inventory(live, states, sign)
