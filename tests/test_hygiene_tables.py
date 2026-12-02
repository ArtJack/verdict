"""Tables the SQL creates and never gives row-level security (hygiene_tables; vibecoder test, 2026-11-29).

A run reviewed an app's database policies and missed five of forty-one tables that had
none: a table that never gets row-level security has no policy to read. The scan files
such a table with no model in the loop, so most of what these guard is restraint: a
plain Postgres app behind a server, a table switched on by a later file, a statement
built at run time, a revoke, a temporary table, a comment.
"""

from verdict_mcp import hygiene, hygiene_tables
from verdict_mcp.hygiene import hygiene_census
from verdict_mcp.hygiene_const import SEVERITY, TITLE
from verdict_mcp.hygiene_evidence import Evidence

from test_hygiene import make_repo
from test_hygiene_state import commit, report, run

INIT = ("create table profiles(id uuid primary key);\n"
        "alter table profiles enable row level security;\n"
        "create table results(id int, child uuid);\n")


def apart(tmp_path, name):
    """A directory of its own, for a second repository in one test."""
    (tmp_path / name).mkdir()
    return tmp_path / name


def filed(out):
    return [(i["path"], i["line"]) for i in out["items"] if i["kind"] == "table_without_rls"]


def leads(out):
    return [(i["path"], i["line"], i["why"]) for i in out["leads"]
            if i["kind"] == "table_without_rls_unconfirmed"]


def states(out):
    return {row["table"]: row.get("rls") for row in out["database_tables"]["tables"]}


# ── filed where the browser's key reaches the database ────────────────────

def test_a_table_no_migration_switches_on_is_filed_where_the_browser_reaches_the_database(tmp_path):
    out = hygiene_census(make_repo(tmp_path, {"supabase/migrations/001_init.sql": INIT}))
    assert filed(out) == [("supabase/migrations/001_init.sql", 3)]
    item = next(i for i in out["items"] if i["kind"] == "table_without_rls")
    assert item["tier"] == 1 and item["excerpt"] == "create table results(id int, child uuid);"
    assert item["why"] == hygiene_tables.WHY_FILED
    assert SEVERITY["table_without_rls"] == "Critical"
    tables = out["database_tables"]
    assert (tables["status"], tables["count"], tables["rls_on"], tables["rls_never"]) == ("measured", 2, 1, 1)
    assert tables["browser_key_reaches_it"] == "a supabase/ folder (supabase/migrations/001_init.sql)"
    assert tables["tables"] == [
        {"table": "profiles", "at": "supabase/migrations/001_init.sql:1", "rls": "on"},
        {"table": "results", "at": "supabase/migrations/001_init.sql:3", "rls": "never"}]


def test_each_sign_that_the_browser_reaches_the_database_is_enough_alone(tmp_path):
    plain = "create table notes(id int);\n"
    signs = {
        "folder": {"supabase/config.toml": "project_id = \"x\"\n", "db/schema.sql": plain},
        "package": {"web/package.json": '{\n  "dependencies": {\n    "@supabase/supabase-js": "^2.45.0"\n  }\n}\n',
                    "scripts/001_tables.sql": plain},
        "role": {"db/001.sql": plain + "grant select on notes to authenticated;\n"},
        "sign-in schema": {"db/001.sql": "create table notes(id int, owner uuid default auth.uid());\n"},
    }
    for n, (why, files) in enumerate(signs.items()):
        out = hygiene_census(make_repo(apart(tmp_path, str(n)), files))
        assert len(filed(out)) == 1, why
        assert out["database_tables"]["browser_key_reaches_it"], why
    nothing = hygiene_census(make_repo(apart(tmp_path, "plain"), {
        "web/package.json": '{"dependencies": {"pg": "^8"}}\n',
        "db/schema.sql": plain + "-- no grant to authenticated users here\n"}))
    assert filed(nothing) == [] and leads(nothing) == [], "a plain Postgres app behind a server"
    assert nothing["database_tables"]["browser_key_reaches_it"] is None
    assert states(nothing) == {"notes": "never"}


def test_without_a_sign_a_table_skipped_among_switched_ones_is_a_lead(tmp_path):
    out = hygiene_census(make_repo(tmp_path, {"db/migrations/001.sql": INIT}))
    assert filed(out) == []
    assert leads(out) == [("db/migrations/001.sql", 3, hygiene_tables.WHY_UNSIGNED)]


def test_a_revoke_from_the_browser_roles_makes_the_table_a_lead(tmp_path):
    out = hygiene_census(make_repo(tmp_path, {"supabase/migrations/001.sql": (
        "create table audit(id int);\ncreate table notes(id int);\n"
        "revoke all on table audit from anon, authenticated;\n"
        "revoke execute on function purge() from anon;\n")}))
    assert filed(out) == [("supabase/migrations/001.sql", 2)], "a function's revoke is not the table's"
    assert leads(out) == [("supabase/migrations/001.sql", 1, hygiene_tables.WHY_REVOKED)]
    every = hygiene_census(make_repo(apart(tmp_path, "all"), {"supabase/migrations/001.sql": (
        "create table audit(id int);\nrevoke all on all tables in schema public from anon;\n")}))
    assert filed(every) == [] and len(leads(every)) == 1
    other = hygiene_census(make_repo(apart(tmp_path, "staff"), {"supabase/migrations/001.sql": (
        "create table audit(id int);\nrevoke all on table audit from staff;\n")}))
    assert filed(other) == [("supabase/migrations/001.sql", 1)], "only the browser's roles count"
    private = hygiene_census(make_repo(apart(tmp_path, "private"), {"supabase/migrations/001.sql": (
        "create table audit(id int);\nrevoke all on all tables in schema private from anon;\n")}))
    assert filed(private) == [("supabase/migrations/001.sql", 1)], "another schema's revoke is not public's"


# ── certain, or not filed ─────────────────────────────────────────────────

def test_any_enable_counts_whatever_order_the_files_sort_in(tmp_path):
    out = hygiene_census(make_repo(tmp_path, {
        "supabase/migrations/001_rls.sql": 'ALTER TABLE ONLY "public"."Notes" ENABLE ROW LEVEL SECURITY;\n',
        "supabase/schema.sql": 'CREATE TABLE IF NOT EXISTS "public"."Notes" (id int);\n'}))
    assert filed(out) == [] and states(out) == {"notes": "on"}


def test_a_dropped_table_is_gone_and_one_created_again_starts_without(tmp_path):
    out = hygiene_census(make_repo(tmp_path, {"supabase/migrations/001.sql": (
        "create table gone(id int);\n"
        "drop table if exists stale, gone cascade;\n"
        "create table stale(id int);\n")}))
    assert states(out) == {"stale": "never"}
    assert filed(out) == [("supabase/migrations/001.sql", 3)]


def test_a_renamed_table_keeps_its_switches_under_any_of_its_names(tmp_path):
    out = hygiene_census(make_repo(tmp_path, {
        "supabase/migrations/001.sql": 'create table "Stats"(id int);\ncreate table drafts(id int);\n',
        "supabase/migrations/002.sql": ("alter table drafts rename to posts;\n"
                                        "alter table posts enable row level security;\n"),
        "supabase/migrations/003.sql": "alter table if exists stats rename to scores;\n"}))
    assert states(out) == {"posts": "on", "scores": "never"}
    assert filed(out) == [("supabase/migrations/001.sql", 1)], "scores, created as Stats"
    before = hygiene_census(make_repo(apart(tmp_path, "before"), {"supabase/migrations/001.sql": (
        "create table a(id int);\nalter table a enable row level security;\nalter table a rename to b;\n")}))
    assert states(before) == {"b": "on"} and filed(before) == [], "the switch travels with the table"
    unknown = hygiene_census(make_repo(apart(tmp_path, "unknown"), {"supabase/migrations/001.sql": (
        "alter table never_made rename to ghost;\ncreate table real_one(id int);\n")}))
    assert states(unknown) == {"real_one": "never"}, "renaming a table no file creates makes none"
    assert filed(unknown) == [("supabase/migrations/001.sql", 2)]


def test_a_table_moved_out_of_public_is_never_filed(tmp_path):
    out = hygiene_census(make_repo(tmp_path, {"supabase/migrations/001.sql": (
        "create table secrets(id int);\nalter table public.secrets set schema private;\n"
        "create table notes(id int);\n")}))
    assert states(out) == {"notes": "never", "private.secrets": "never"}
    assert filed(out) == [("supabase/migrations/001.sql", 3)]


def test_words_inside_a_quoted_string_create_nothing_and_sign_nothing(tmp_path):
    out = hygiene_census(make_repo(tmp_path, {"supabase/migrations/001.sql": (
        "create table docs(id int, body text);\nalter table docs enable row level security;\n"
        "insert into docs(body) values ('first create table entries, then drop table docs');\n")}))
    assert states(out) == {"docs": "on"} and filed(out) == []
    plain = hygiene_census(make_repo(apart(tmp_path, "plain"), {"db/001.sql": (
        "create table notes(id int);\ncomment on table notes is 'read by authenticated users only';\n")}))
    assert plain["database_tables"]["browser_key_reaches_it"] is None and filed(plain) == []


def test_statements_on_one_line_count_in_the_order_they_are_written(tmp_path):
    out = hygiene_census(make_repo(tmp_path, {"supabase/migrations/001.sql":
                                              "drop table if exists again; create table again(id int);\n"}))
    assert states(out) == {"again": "never"} and filed(out) == [("supabase/migrations/001.sql", 1)]


def test_temporary_tables_and_other_schemas_are_never_filed(tmp_path):
    out = hygiene_census(make_repo(tmp_path, {"supabase/migrations/001.sql": (
        "create temporary table scratch(x int);\ncreate global temp table g(x int);\n"
        "create table private.keys(x int);\ncreate unlogged table cache(x int);\n")}))
    assert states(out) == {"cache": "never", "private.keys": "never"}
    assert filed(out) == [("supabase/migrations/001.sql", 4)], "unlogged is still a table"


def test_a_switch_built_at_run_time_leaves_every_table_unjudged(tmp_path):
    out = hygiene_census(make_repo(tmp_path, {"supabase/migrations/001.sql": (
        "create table notes(id int);\n"
        "do $$ declare t text; begin\n"
        "  for t in select tablename from pg_tables where schemaname = 'public' loop\n"
        "    execute format('alter table %I enable row level security', t);\n"
        "  end loop; end $$;\n")}))
    assert filed(out) == [] and leads(out) == []
    tables = out["database_tables"]
    assert tables["status"] == "unjudged" and "rls_never" not in tables
    assert "built at run time (supabase/migrations/001.sql:4)" in tables["reason"]
    assert tables["tables"] == [{"table": "notes", "at": "supabase/migrations/001.sql:1"}]


def test_comments_seeds_and_down_migrations_create_no_table(tmp_path):
    out = hygiene_census(make_repo(tmp_path, {
        "supabase/migrations/001.sql": ("-- create table ghost(id int);\n/* create table ghost2(id int); */\n"
                                        "create table real_one(id int);\n"
                                        "alter table real_one enable row level security;\n"),
        "supabase/seed.sql": "create table seeded(id int);\n",
        "db/migrations/002.down.sql": "create table downed(id int);\n",
        "db/goose/003.sql": "-- +goose Up\nselect 1;\n-- +goose Down\ncreate table undone(id int);\n"}))
    assert states(out) == {"real_one": "on"} and filed(out) == []


def test_a_table_switched_off_is_filed_once_by_the_switch_rule(tmp_path):
    out = hygiene_census(make_repo(tmp_path, {"supabase/migrations/001.sql": (
        "create table orders(id int);\nalter table orders disable row level security;\n")}))
    assert [(i["kind"], i["line"]) for i in out["items"] if i["tier"] == 1] == [("open_database_rules", 2)]
    assert states(out) == {"orders": "off"}


def test_a_migration_left_unread_files_no_table(tmp_path, monkeypatch):
    repo = make_repo(tmp_path, {"supabase/migrations/001.sql": "create table notes(id int);\n",
                                "supabase/migrations/002.sql": "alter table notes enable row level security;\n"})
    monkeypatch.setattr(hygiene, "FILE_CAP", 1)
    out = hygiene_census(repo)
    assert filed(out) == [], "the enable was past the cap, unread"
    assert out["database_tables"]["status"] == "unjudged"
    assert "went unread" in out["database_tables"]["reason"]


def test_the_inventory_counts_every_table_and_caps_its_rows(tmp_path):
    many = hygiene_tables.TABLE_CAP + 1
    sql = "".join(f"create table t{n:03}(x int);\n" for n in range(many))
    tables = hygiene_census(make_repo(tmp_path, {"db/001.sql": sql}))["database_tables"]
    assert tables["count"] == many and tables["rls_never"] == many
    assert len(tables["tables"]) == hygiene_tables.TABLE_CAP and tables["truncated"] is True
    assert "truncated" not in hygiene_census(make_repo(apart(tmp_path, "few"), {"db/001.sql": "create table a(x int);\n"}))["database_tables"]
    none = hygiene_census(make_repo(apart(tmp_path, "none"), {"app.py": "print(1)\n"}))["database_tables"]
    assert none["status"] == "none" and none["count"] == 0 and none["reason"]


# ── filed and resolved by finalize ────────────────────────────────────────

def test_finalize_files_it_and_resolves_it_once_a_migration_switches_it_on(tmp_path):
    repo = make_repo(tmp_path, {"supabase/migrations/001_init.sql": INIT})
    qa = tmp_path / "qa"
    first = run(repo, qa)
    hits = [f for f in first["findings"] if (f.get("hygiene") or {}).get("kind") == "table_without_rls"]
    assert len(hits) == 1 and hits[0]["severity"] == "Critical" and hits[0]["delta"] == "NEW"
    assert hits[0]["title"] == f"{TITLE['table_without_rls']} — supabase/migrations/001_init.sql:3"
    assert TITLE["table_without_rls"] in report(qa, first)
    commit(repo, {"supabase/migrations/002_rls.sql": "alter table results enable row level security;\n"})
    second = run(repo, qa)
    again = next(f for f in second["findings"] if f["id"] == hits[0]["id"])
    assert again["status"] == "resolved"


def test_it_never_resolves_on_a_run_that_left_a_migration_unread():
    unread = Evidence(scanned=["db/001.sql"], rls_judged=False)
    assert "went unread" in unread.carries([("table_without_rls", ["db/001.sql"])])[0]
    assert Evidence(scanned=["db/001.sql"], rls_judged=True).carries(
        [("table_without_rls", ["db/001.sql"])]) == [None]
