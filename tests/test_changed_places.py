"""Whether a change is a change of the places a finding names (`changed_places.py`).

The review of 2026-12-24 closed a live Critical three ways, each with the finding's own file named as what
mended it: the wrong total became another wrong total, the first of two places was mended, and a run on
another branch was taken for the fix.
"""

import os
import time

import pytest

from conftest import git
from test_replay_earned import BUG, FIX, commit, sha
from verdict_mcp import tree_state
from verdict_mcp.anchors import anchors_for, places_in
from verdict_mcp.changed_places import unmended

CART = """def total(items):
    paid = 0
    for item in items:
        paid += item.price
    return paid - 1


def owed(items):
    return total(items) * 2
"""
JS = """export function total(items) {
  let paid = 0
  paid = items.length
  return paid - 1
}
"""
UNTOUCHED = "no line it cites in {} changed, so what made it quiet may be something else there"


def between(repo, was, now, evidence=("shop.py:5",), path="shop.py", sites=None, anchors=(), work=None):
    """What keeps a finding open over the change from `was` to `now`, or ""."""
    before = commit(repo, {"n.md": "1", **was})
    after = commit(repo, {"n.md": "2", **now})
    f = {"id": "W-F-1", "evidence": list(evidence), "anchors": list(anchors)}
    if sites is not None:
        f["root_cause"] = {"why": "x", "class": {"name": "one short", "sites": list(sites)}}
    return unmended(repo, f, path, before, after, work)


PAID = "    return paid - 1\n"
CHANGED = {
    "it says another thing": (PAID, "    return paid\n"),
    "it is gone": (PAID, ""),
    "a guard is put before it": (PAID, f"    if not items:\n        return 0\n{PAID}"),
    "a guard before it and its comment": (PAID, f"    if not items:\n        return 0\n    # one short\n\n{PAID}"),
    "something is put right after it": (PAID, f"{PAID}    raise Exception\n"),
    "it stands in a guard": (PAID, "    if paid:\n        return paid - 1\n    return 0\n"),
    "its indent is another one": (PAID, "        return paid - 1\n"),
    "its indent is another one, over three lines": (PAID, "        return paid\n        -\n        1\n"),
    "two lines change places": ("        paid += item.price\n    return paid - 1\n",
                                "        pass\n    return paid - 1\n    paid += item.price\n"),
}
AS_IT_WAS = {
    "another line is written": ("    paid = 0\n", "    paid = 1\n"),
    "the line above it is written": ("        paid += item.price\n", "        paid += item.cost\n"),
    "a comment is put before it": (PAID, f"    # one short\n{PAID}"),
    "a comment is put after it on its line": (PAID, "    return paid - 1  # one short\n"),
    "a string that is prose is put before it": (PAID, f'    """One short,\n    as it always was."""\n{PAID}'),
    "blank lines are put around it": (PAID, f"\n\n{PAID}\n\n"),
    "it only moved": (PAID + "\n\ndef owed(items):\n    return total(items) * 2\n",
                      "\n\ndef owed(items):\n    return total(items) * 2\n\n\ndef late():\n    paid = 0\n" + PAID),
    "it is laid out over two lines": (PAID, "    return paid\n        - 1\n"),
    "its spaces are other ones": (PAID, "    return paid-1\n"),
    "something is put two lines above it": ("    for item in items:\n", "    paid += 0\n    for item in items:\n"),
}


@pytest.mark.parametrize("how, was, now", [
    *(("changed", *pair) for pair in CHANGED.values()), *(("as it was", *pair) for pair in AS_IT_WAS.values())],
    ids=[*CHANGED, *AS_IT_WAS])
def test_whether_a_cited_line_was_changed(how, was, now, repo):
    assert CART.count(was) == 1
    said = between(repo, {"shop.py": CART}, {"shop.py": CART.replace(was, now)})
    assert said == ("" if how == "changed" else UNTOUCHED.format("shop.py"))


NOTED = CART.replace("    paid = 0\n", "    # why\n\n    paid = 0\n    # and why\n\n")


@pytest.mark.parametrize("text, line, was, now, changed", [
    (CART, 2, "    paid = 0\n", "    paid = 0\n    paid += 1\n", True),
    (CART, 2, "    paid = 0\n", "    paid += 1\n    paid = 0\n", True),
    (CART, 2, "    for item in items:\n", "    for item in items:\n        paid += 1\n", False),
    (CART, 3, "    paid = 0\n", "    paid += 1\n    paid = 0\n", False),
    # Past the comments and the blank lines that stand between them.
    (NOTED, 4, "    # why\n", "    if not items:\n        return 0\n    # why\n", True),
    (NOTED, 4, "    # and why\n\n", "    # and why\n\n    raise Exception\n", True),
    (NOTED, 4, "    for item in items:\n", "    for item in items:\n        paid += 1\n", False)])
def test_code_put_right_beside_a_place_is_a_change_of_it(text, line, was, now, changed, repo):
    assert text.count(was) == 1
    said = between(repo, {"shop.py": text}, {"shop.py": text.replace(was, now)}, [f"shop.py:{line}"])
    assert said == ("" if changed else UNTOUCHED.format("shop.py"))


@pytest.mark.parametrize("name, was, now, changed", [
    ("cart.js", "  return paid - 1\n", "      return paid - 1\n", False),            # an indent is layout there
    ("cart.js", "  return paid - 1\n", "  if (paid) {\n    return paid - 1\n  }\n", True),
    ("cart.js", "  return paid - 1\n", "  // one short\n  return paid - 1 // still\n", False),
    ("cart.js", "  return paid - 1\n", "  /* one\n   short */\n  return paid - 1\n", False),
    ("cart.js", "  return paid - 1\n", "  return paid // 1\n", True),
    ("cart.vue", "  return paid - 1\n", "  // one short\n  return paid - 1\n", False),
    ("cart.lua", "  return paid - 1\n", "  -- one short\n  return paid - 1\n", False),
    ("cart.rb", "  return paid - 1\n", "  # one short\n  return paid - 1\n", False),
    ("cart.ml", "  return paid - 1\n", "  return paid\n", True)])                  # no comments known: read as it is
def test_what_a_comment_and_an_indent_are_depends_on_the_language(name, was, now, changed, repo):
    said = between(repo, {name: JS}, {name: JS.replace(was, now)}, [f"{name}:4"], name)
    assert said == ("" if changed else UNTOUCHED.format(name))


QUERY = "export const owed = (db) => db.all(`\n  SELECT 'https://x'\n  /* all */ FROM paid\n`, 1) // all\n"


@pytest.mark.parametrize("line, was, now, changed", [
    (3, "FROM paid", "FROM owed", True), (3, "/* all */", "/* some */", True), (2, "https://x", "https://y", True),
    (4, "`, 1)", "`, 2)", True), (4, "// all", "// some", False), (1, "// all", "// some", False)])
def test_the_text_of_a_template_is_code(line, was, now, changed, repo):
    """Read as a comment, an honest fix of a query in JavaScript was no change of the line it cites."""
    said = between(repo, {"owed.js": QUERY}, {"owed.js": QUERY.replace(was, now)}, [f"owed.js:{line}"], "owed.js")
    assert said == ("" if changed else UNTOUCHED.format("owed.js"))


QUERIES = f'''OPEN = """
SELECT one
"""


{BUG}

def shut(cur):
    r"""Those that
    are shut."""
    cur.execute("""
        SELECT id
    """); """ß"""; cur.done()
'''


@pytest.mark.parametrize("line, was, now, changed", [
    (7, "sum(items) - 1", "sum(items)", True), (2, "SELECT one", "SELECT two", True),
    (12, "are shut", "were shut", False), (14, "SELECT id", "SELECT no", True), (15, "cur.done()", "cur.go()", True)])
def test_a_string_is_prose_when_it_is_a_statement(line, was, now, changed, repo):
    """The end of one string was taken for the start of another, and the code between them for prose."""
    assert QUERIES.count(was) == 1
    said = between(repo, {"shop.py": QUERIES}, {"shop.py": QUERIES.replace(was, now)}, [f"shop.py:{line}"])
    assert said == ("" if changed else UNTOUCHED.format("shop.py"))


@pytest.mark.parametrize("line, was, now, changed", [(3, "are shut", "were shut", False), (4, "'one'", "'two'", True)])
def test_what_this_python_cannot_read_is_searched_for_prose(line, was, now, changed, repo):
    old = 'def shut(cur):\n    """Those that\n    are shut."""\n    print \'one\'\n'
    said = between(repo, {"shop.py": old}, {"shop.py": old.replace(was, now)}, [f"shop.py:{line}"])
    assert said == ("" if changed else UNTOUCHED.format("shop.py"))


def test_a_file_of_many_strings_is_read_at_once(repo):
    rows = "".join(f'    """row {n}""",\n' for n in range(5000))
    began = time.monotonic()
    assert between(repo, {"shop.py": f"{BUG}ROWS = [\n{rows}]\n"}, {"shop.py": f"{FIX}ROWS = [\n{rows}]\n"},
                   ["shop.py:2"]) == ""
    assert time.monotonic() - began < 5


@pytest.mark.parametrize("ending", ["\r\n", "\r"])
def test_the_ends_of_the_lines_are_no_code(ending, repo):
    was = CART.replace("\n", ending).encode()
    before, after = {}, {}
    for held, text in ((before, was), (after, CART.encode())):
        (repo / "shop.py").write_bytes(text)
        held["sha"] = commit(repo, {"n.md": str(len(text))})
    f = {"evidence": ["shop.py:5"]}
    assert unmended(repo, f, "shop.py", before["sha"], after["sha"]) == UNTOUCHED.format("shop.py")


@pytest.mark.parametrize("cites, places", [
    ("shop.py:2", [("shop.py", 2, 2)]), ("shop.py:2-5", [("shop.py", 2, 5)]), ("shop.py:2–5", [("shop.py", 2, 5)]),
    ("shop.py:2,5", [("shop.py", 2, 2), ("shop.py", 5, 5)]),
    ("shop.py:2/5", [("shop.py", 2, 2), ("shop.py", 5, 5)]),
    ("shop.py:2, :5 - x", [("shop.py", 2, 2), ("shop.py", 5, 5)]),
    ("shop.py:2 and :5-6", [("shop.py", 2, 2), ("shop.py", 5, 6)]),
    ("shop.py:2, 5, 9-10 — x", [("shop.py", 2, 2), ("shop.py", 5, 5), ("shop.py", 9, 10)]),
    ("shop.py:2, 5", [("shop.py", 2, 2), ("shop.py", 5, 5)]),
    ("(shop.py:2, 5)", [("shop.py", 2, 2), ("shop.py", 5, 5)]),
    ("shop.py:2, 3 of them", [("shop.py", 2, 2)]), ("shop.py:12, 2026-12-23 it was", [("shop.py", 12, 12)]),
    ("shop.py:5-2", [("shop.py", 5, 5)]), ("shop.py:2:7", [("shop.py", 2, 2)]),
    ("shop.py:2; src\\cart.py:3", [("shop.py", 2, 2), ("src/cart.py", 3, 3)]),
    ("http://host:80/x", []), ("shop.py", [])])
def test_every_line_that_a_finding_names(cites, places):
    assert places_in([cites]) == places and places_in(None) == []


@pytest.mark.parametrize("cites, changed", [
    ("shop.py:2-5", True), ("shop.py:2, 5", True), ("shop.py:2 and :5", True), ("shop.py:1-4", False),
    ("shop.py:4-99", True), ("shop.py:7-99", False), ("shop.py:99", False)])
def test_any_line_of_a_range_or_a_list_will_do(cites, changed, repo):
    said = between(repo, {"shop.py": CART}, {"shop.py": CART.replace(PAID, "    return paid\n")}, [cites])
    assert said == ("" if changed else UNTOUCHED.format("shop.py"))


# ── where a place stands ─────────────────────────────────────────────────────

ABOVE = "RATE = 2\nSHOP = 'ours'\n"


@pytest.mark.parametrize("cites, line, changed", [
    ("shop.py:5", PAID, True), ("shop.py:5", "    paid = 0\n", False), ("shop.py:4-5", PAID, True),
    # Not read when it was cited: as far from the nearest that was as it did.
    ("shop.py:1, 5", PAID, True), ("shop.py:1, 5", "    paid = 0\n", False)])
def test_a_line_is_found_where_it_stands_now(cites, line, changed, repo):
    """Two lines came in above it since the finding was filed, and nobody has read it again."""
    commit(repo, {"shop.py": CART})
    anchors = anchors_for(repo, [cites])
    said = between(repo, {"shop.py": ABOVE + CART}, {"shop.py": ABOVE + CART.replace(line, "    x = 1\n")}, [cites],
                   anchors=anchors)
    assert said == ("" if changed else UNTOUCHED.format("shop.py"))


def test_a_line_that_was_another_one_already_is_no_place(repo):
    """Edited once and left open, and edited again: nobody has looked at what it says since the first time."""
    commit(repo, {"shop.py": CART})
    anchors = anchors_for(repo, ["shop.py:5"])
    was, now = CART.replace("- 1", "- 2"), CART.replace("- 1", "- 3")
    assert between(repo, {"shop.py": was}, {"shop.py": now}, anchors=anchors) == UNTOUCHED.format("shop.py")
    assert between(repo, {"shop.py": was, "cart.py": FIX}, {"shop.py": now, "cart.py": BUG}, ["cart.py:2"], "cart.py",
                   sites=["shop.py:5"], anchors=anchors) \
        == "shop.py:5, which it lists as a place of this defect, held something else already at the previous commit"


def test_the_nearest_of_two_that_say_the_same(repo):
    twice = f"def one(items):\n{PAID}\n\ndef two(items):\n{PAID}"
    commit(repo, {"shop.py": twice})
    anchors = anchors_for(repo, ["shop.py:6"])
    one, two = (twice[:at] + twice[at:].replace("- 1", "- 0", 1) for at in (0, twice.index("two")))
    assert between(repo, {"shop.py": "\n" + twice}, {"shop.py": "\n" + one}, ["shop.py:6"], anchors=anchors) \
        == UNTOUCHED.format("shop.py")
    assert between(repo, {"shop.py": "\n" + twice}, {"shop.py": "\n" + two}, ["shop.py:6"], anchors=anchors) == ""


# ── every place of the defect ────────────────────────────────────────────────

BOTH = {"shop.py": BUG, "billing/invoice.py": BUG}
IS_ONE = "{}, which it lists as a place of this defect, {}"


@pytest.mark.parametrize("sites, now, left", [
    (["shop.py:2", "billing/invoice.py:2 — the same sum"], {"shop.py": FIX}, "billing/invoice.py:2"),
    (["shop.py:2", "billing/invoice.py:2"], {"shop.py": FIX, "billing/invoice.py": FIX}, ""),
    (["shop.py:2", "billing/invoice.py:2"], {"shop.py": FIX, "billing/invoice.py": f"# one short\n{BUG}"},
     "billing/invoice.py:2"),
    (["shop.py:2, billing/invoice.py:2"], {"shop.py": FIX}, "billing/invoice.py:2"),
    (["shop.py:2", "invoice.py:2"], {"shop.py": FIX}, "billing/invoice.py:2"),       # the one file that ends so
    (["shop.py:2", "./billing/invoice.py:2"], {"shop.py": FIX}, "billing/invoice.py:2"),
    # A file by its name alone, which has to have changed.
    (["shop.py:2", "billing/invoice.py has it too"], {"shop.py": FIX}, "billing/invoice.py"),
    (["shop.py:2", "and `invoice.py`."], {"shop.py": FIX}, "billing/invoice.py"),
    (["shop.py:2", "and invoice.py"], {"shop.py": FIX, "billing/invoice.py": FIX}, ""),
    (["shop.py:2", "and invoice.py"], {"shop.py": FIX, "billing/invoice.py": f"# one short\n{BUG}"},
     "billing/invoice.py"),
    (["shop.py:2", "and invoice.py"], {"shop.py": FIX, "billing/invoice.py": BUG.replace("s):", "s, paid=1):")}, ""),
    (["shop.py:2", "billing/invoice.py:0"], {"shop.py": FIX}, "billing/invoice.py"),       # there is no such line
    # Prose that names no file of the project.
    (["shop.py:2", "searched the rest: no other"], {"shop.py": FIX}, ""),
    (["shop.py:2", "old_invoice.py, invoice.python and x/invoice.py are none"], {"shop.py": FIX}, ""),
    (["shop.py:2"], {"shop.py": FIX}, ""), ([], {"shop.py": FIX}, "")])
def test_every_place_it_lists_has_to_be_changed(sites, now, left, repo):
    said = between(repo, BOTH, now, ["shop.py:2"], sites=sites)
    assert said == (IS_ONE.format(left, "did not change") if left else "")


@pytest.mark.parametrize("site, put, changed", [
    ("billing/invoice.py:2", "\n\ndef lines(items):\n    return len(items)\n", False),
    ("billing/invoice.py:1-2", "\n\ndef lines(items):\n    return len(items)\n", False),
    ("billing/invoice.py has it", "\n\n@cached\ndef lines(items):\n    return len(items)\n", False),
    ("billing/invoice.py:2", "\n\ntotal(ALL)\n", False), ("billing/invoice.py has it", "\n\ntotal(ALL)\n", True),
    ("billing/invoice.py:2", "    raise Exception\n", True)])
def test_a_function_beside_a_place_is_no_change_of_it(site, put, changed, repo):
    """The first of two places was mended, and a new function under the second closed a live Critical."""
    said = between(repo, BOTH, {"shop.py": FIX, "billing/invoice.py": BUG + put}, ["shop.py:2"],
                   sites=["shop.py:2", site])
    assert said == ("" if changed else IS_ONE.format(site.removesuffix(" has it").removesuffix("-2"), "did not change"))


@pytest.mark.parametrize("sites, unread", [
    (["shop.py:2", "invoice_total"], "invoice_total"), ("invoice_total", "invoice_total"),
    (["billing.invoice.total()", "shop.py:2"], "billing.invoice.total()"),
    (["shop.py:2", " /api/invoices "], "/api/invoices"),
    (["shop.py:2", ""], ""), (["shop.py:2", "x" * 99], "x" * 80)])
def test_a_place_of_one_word_that_names_no_file_is_asked_about(sites, unread, repo):
    """It was passed over in silence, and the finding closed once the first place was mended."""
    before, after = commit(repo, BOTH), commit(repo, {"shop.py": FIX})
    f = {"evidence": ["shop.py:2"], "root_cause": {"class": {"sites": sites}}}
    assert unmended(repo, f, "shop.py", before, after) \
        == (IS_ONE.format(unread, "names no file of this project") if unread else "")


def test_two_places_in_one_file(repo):
    twice = f"def one(items):\n{PAID}\n\ndef two(items):\n{PAID}"
    sites = ["shop.py:2, 6"]
    assert between(repo, {"shop.py": twice}, {"shop.py": twice.replace("- 1", "- 0", 1)}, ["shop.py:2"], sites=sites) \
        == IS_ONE.format("shop.py:6", "did not change")
    assert between(repo, {"shop.py": twice}, {"shop.py": twice.replace("- 1", "- 0")}, ["shop.py:2"], sites=sites) == ""


def test_a_place_of_its_own_file_may_be_what_changed(repo):
    """Its evidence quotes the head of the function, and its sites say which line is wrong."""
    quotes = ["shop.py:1 `def total`"]
    assert between(repo, {"shop.py": BUG}, {"shop.py": FIX}, quotes) == UNTOUCHED.format("shop.py")
    assert between(repo, {"shop.py": BUG}, {"shop.py": FIX}, quotes, sites=["shop.py:2"]) == ""


@pytest.mark.parametrize("held, found", [("x" * 1_100_000, False), ("\0 and on", False), ("x" * 993, False),
                                         ("x" * 992, True)], ids=["a bundle", "UTF-16", "1,001 long", "1,000 long"])
def test_a_line_that_git_cannot_be_asked_for_is_gone(held, found, repo):
    """A bundle holds a line of a megabyte, and a text in UTF-16 a zero in each. Every run of a finding that cites
    one ended in a traceback, before it had written a word."""
    line = f"let a='{held}'\n"
    assert between(repo, {"cart.js": line}, {"cart.js": "let b=1\n", "list.js": line}, ["cart.js:1"], "cart.js") \
        == ("what it cites in cart.js stands in list.js now" if found else "")


def test_a_line_that_stands_in_another_file_now_was_not_changed(repo):
    now, gone = {"shop.py": "from sums import total\n", "sums.py": BUG}, {"shop.py": BUG, "sums.py": None}
    assert between(repo, {"shop.py": BUG}, now, ["shop.py:2"]) == "what it cites in shop.py stands in sums.py now"
    assert between(repo, gone, now, ["shop.py:99", "shop.py:2"], sites=["shop.py:2"]) \
        == "what it cites in shop.py stands in sums.py now"
    assert between(repo, gone, {**now, "sums.py": FIX}, ["shop.py:2"]) == ""


@pytest.mark.parametrize("site, left", [
    ("app/(store)/cart.ts:2-3 too", "app/(store)/cart.ts:2"), ("tools/pay-script:2", "tools/pay-script:2"),
    ("tools/pay-script", "tools/pay-script"), ("in index.ts", "index.ts")])
def test_a_file_whose_name_no_reference_can_hold(site, left, repo):
    """Next.js names folders so, and a script has no suffix. One of two files of a name is none that can be read."""
    odd = {"app/(store)/cart.ts": JS, "tools/pay-script": BUG, "a/index.ts": JS, "b/index.ts": JS}
    said = between(repo, {"shop.py": BUG, **odd}, {"shop.py": FIX}, ["shop.py:2"], sites=["shop.py:2", site])
    assert said == IS_ONE.format(left, "is no plain file of this project at both commits" if left == "index.ts"
                                 else "did not change")


OWED = "def owed(items):\n    return sum(items) * 2 - 1\n"


@pytest.mark.parametrize("site, now, said", [
    ("billing/invoice.py:9", {}, "is past the end of its file at the previous commit"),
    ("billing/late.py:2", {"billing/late.py": OWED}, "is no plain file of this project at both commits"),
    ("billing/invoice.py:2", {"billing/invoice.py": None}, "is no plain file of this project at both commits"),
    ("billing/invoice.py:2", {"billing/invoice.py": None, "billing/bill.py": OWED},
     "is no plain file of this project at both commits"),
    ("billing/invoice.py:2", {"billing/invoice.py": "from billing.sums import owed\n", "billing/sums.py": OWED},
     "stands in billing/sums.py now")])
def test_a_place_that_cannot_be_read_is_not_changed(site, now, said, repo):
    """A file that was renamed or taken apart may hold the defect under another name."""
    was = {"shop.py": BUG, "billing/invoice.py": OWED}
    assert between(repo, was, {"shop.py": FIX, **now}, ["shop.py:2"], sites=["shop.py:2", site]) \
        == IS_ONE.format(site, said)


@pytest.mark.parametrize("quoted", [{"notes.md": BUG}, {"tests/test_old.py": BUG}, {".qa/state.json": '"' + BUG + '"'},
                                    {"billing/other.py": "def f():\n    return x\n"}])
def test_a_line_that_is_only_quoted_somewhere_did_not_move(quoted, repo):
    was = {"shop.py": BUG, "billing/invoice.py": "def f():\n    return x\n"}
    now = {"shop.py": FIX, "billing/invoice.py": "def f():\n    return y\n", **quoted}
    assert between(repo, was, now, ["shop.py:2"], sites=["shop.py:2", "billing/invoice.py:2"]) == ""


@pytest.mark.parametrize("cites, left", [
    ("billing/invoice.py:2 does the same", "billing/invoice.py:2"),
    ("billing/invoice.py:1, 2 - the same", "billing/invoice.py:1"),
    ("tests/test_shop.py:2 shows it", ""), ("lib/fake_gateway.py:2 lets it", ""), ("rates.json:1", ""),
    (".venv/lib/stripe.py:33 takes both", ""), ("shop.py:1 starts here", "")])
def test_with_no_list_each_other_file_it_cites_has_to_be_changed(cites, left, repo):
    was = {**BOTH, "tests/test_shop.py": BUG, "lib/fake_gateway.py": BUG, "rates.json": "1\n"}
    said = between(repo, was, {"shop.py": FIX}, ["shop.py:2", cites])
    assert said == (f"{left}, which it cites as well, did not change" if left else "")
    assert between(repo, was, {"shop.py": FIX, "billing/invoice.py": FIX}, ["shop.py:2", cites]) == ""


@pytest.mark.parametrize("cause", [None, "one short", {"why": "x"}, {"class": "x"}, {"class": {"sites": "shop.py:2"}},
                                   {"class": {"sites": 7}}, {"class": {"sites": {"path": "billing/invoice.py"}}},
                                   {"class": {"sites": [None, 7, {"path": "billing/invoice.py"}]}}])
def test_a_cause_of_any_shape_can_be_read(cause, repo):
    before = commit(repo, BOTH)
    after = commit(repo, {"shop.py": FIX})
    said = unmended(repo, {"evidence": ["shop.py:2"], "root_cause": cause, "anchors": None}, "shop.py", before, after)
    assert said == (IS_ONE.format("billing/invoice.py", "did not change") if "invoice" in str(cause) else "")


# ── whose history it is ──────────────────────────────────────────────────────

def test_another_branch_mends_nothing(repo):
    """A feature branch brought the defect, and a night on main found no trace of it."""
    first = commit(repo, {"shop.py": FIX})
    git(["checkout", "-q", "-b", "feature"], repo)
    feature = commit(repo, {"shop.py": BUG})
    git(["checkout", "-q", "-"], repo)
    for main in (first, commit(repo, {"n.md": "x"}), commit(repo, {"shop.py": FIX.replace("sum", "0 + sum")})):
        said = unmended(repo, {"evidence": ["shop.py:2"]}, "shop.py", feature, main)
        assert said.startswith("HEAD's history here does not hold the previous commit (another branch,")
    git(["merge", "-q", "-X", "theirs", "-m", "merge", "feature"], repo)
    merged = commit(repo, {"shop.py": FIX})
    assert unmended(repo, {"evidence": ["shop.py:2"]}, "shop.py", feature, merged) == ""


def test_uncommitted_work_is_read_as_it_was_measured(repo):
    before = commit(repo, BOTH)
    f = {"evidence": ["shop.py:2"], "root_cause": {"class": {"sites": ["shop.py:2", "billing/invoice.py:2"]}}}
    for name in BOTH:
        (repo / name).write_text(FIX, encoding="utf-8")
        work = tree_state.read(repo, before)
        said = unmended(repo, f, "shop.py", before, before, work)
        assert said == ("" if name != "shop.py" else IS_ONE.format("billing/invoice.py:2", "did not change"))
    assert unmended(repo, f, "shop.py", before, before) == UNTOUCHED.format("shop.py")


def test_a_project_in_a_folder_of_its_repository(repo):
    before = commit(repo, {f"services/pay/{name}": text for name, text in BOTH.items()} | BOTH)
    after = commit(repo, {"services/pay/shop.py": FIX, "billing/invoice.py": FIX})
    f = {"evidence": ["shop.py:2"], "root_cause": {"class": {"sites": ["shop.py:2", "billing/invoice.py:2"]}}}
    project = repo / "services" / "pay"
    assert unmended(project, f, "shop.py", before, after) == IS_ONE.format("billing/invoice.py:2", "did not change")
    done = commit(repo, {"services/pay/billing/invoice.py": FIX})
    assert unmended(project, f, "shop.py", before, done) == "" and sha(repo) == done


def test_it_is_asked_whatever_git_is_told_to_print(repo, monkeypatch, tmp_path):
    """A person's own settings for `git diff` and `git grep` change no reading."""
    settings = tmp_path / "gitconfig"
    settings.write_text("[color]\n\tui = always\n[diff]\n\tnoprefix = true\n\texternal = false\n\tcontext = 9\n"
                        "\tinterHunkContext = 9\n[grep]\n\tfullName = true\n\tlineNumber = true\n"
                        "\tpatternType = perl\n[core]\n\tquotePath = true\n", encoding="utf-8")
    monkeypatch.setenv("GIT_CONFIG_GLOBAL", str(settings))
    for was, now, said in ((PAID, "    return paid\n", ""), ("    paid = 0\n", "    paid = 1\n",
                                                             UNTOUCHED.format("shop.py"))):
        assert between(repo, {"shop.py": CART}, {"shop.py": CART.replace(was, now)}) == said
    moved = {"shop.py": "from sums import total\n", "sums.py": BUG}
    assert between(repo, {"shop.py": BUG}, moved, ["shop.py:2"]) == "what it cites in shop.py stands in sums.py now"


@pytest.mark.skipif(os.name == "nt", reason="no such file names on Windows")
def test_a_file_may_have_any_name(repo):
    odd = {"shop.py": BUG, "app/[id]/käse*.py": BUG, "app/a:b.py": BUG}
    for name in list(odd)[1:]:
        said = between(repo, odd, {"shop.py": FIX}, ["shop.py:2"], sites=["shop.py:2", f"{name} has it"])
        assert said == IS_ONE.format(name, "did not change")
