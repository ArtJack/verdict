"""Which one file a finding is about, and when its change can show nothing (`own_file.py`).

Three independent reviews in one day closed a live Critical with nothing mended, each time through another
file that had changed: the test, its data, its settings, the double it was seen with (2026-12-23).
"""

import os

import pytest

from test_replay_earned import BUG, FIX, TEST, commit, sha
from verdict_mcp import own_file as module, tree_state
from verdict_mcp.own_file import cited_first, file_of, first_word, named_tests, of_the_tests

LONG = "QUJD" * 90             # a file name holds 255 characters, and asking for a longer one is an error, not a no


def own_file(*asked):
    """Its answer, whatever the line ends of this machine: git gives a checkout on Windows `\r\n`, and the file
    that is put in another tree has them too."""
    path, held, why = module.own_file(*asked)
    return path, held.replace(b"\r\n", b"\n"), why


@pytest.fixture()
def tree(repo):
    commit(repo, {"shop.py": BUG, "tests/__init__.py": "", "tests/test_shop.py": TEST, "tests/unit/test_a.py": TEST,
                  "app/tests.py": TEST, "app/models.py": "", "checks/total.py": TEST, "docs/a.md": ""})
    return repo


@pytest.mark.parametrize("name, path", [
    ("tests/test_shop.py::T::test_total", "tests/test_shop.py"),
    ("tests.test_shop.T.test_total", "tests/test_shop.py"),
    ("tests\\test_shop.py", "tests/test_shop.py"), ("./tests/", "tests"), ("tests.unit", "tests/unit"),
    ("app.nothing", "app"), ("nothing.tests", ""), ("../Widget/shop.py", ""), (".", ""), ("", ""), ("a b", "")])
def test_the_file_a_tests_name_stands_in(name, path, tree):
    assert file_of(tree, name) == path
    assert file_of(tree, str(tree / "shop.py")) == "shop.py" and file_of(tree, str(tree.parent / "x.py")) == ""


@pytest.mark.parametrize("name", [LONG, f"tests/{LONG}.py", f"{LONG}.T.test_x", f"tests/test_shop.py/{LONG}",
                                  "a\0b"])
def test_a_word_that_can_be_no_files_name_names_none(name, tree):
    assert file_of(tree, name) == ""


@pytest.mark.parametrize("path, of", [
    ("shop/tests.py", True), ("shop/test.py", True), ("tests/want.json", True), ("web/cart.test.ts", True),
    ("shop/contests.py", False), ("shop/latest.py", False), ("shop.py", False), ("settings.ini", False)])
def test_what_is_of_the_tests(path, of):
    assert of_the_tests(path) is of


def test_the_test_files_that_a_command_names(tree):
    words = ["python", "-m", "pytest", "tests/test_shop.py::T", "app.tests", "tests", "tests/unit", "shop.py",
             "checks/total.py", LONG]
    assert named_tests(tree, words) == ["tests/test_shop.py", "app/tests.py"], "files, and of the tests"
    assert named_tests(tree, []) == []


@pytest.mark.parametrize("evidence, path", [
    (["shop/pay.py:3", "shop/testing/fake_gateway.py:6"], "shop/pay.py"),
    (["shop/pay.py:3", "shop/cart.py:6"], "shop/pay.py"),
    (["shop/cart.py:6, called from shop/pay.py:3"], "shop/cart.py"),
    (["src/FakeGateway.java:3", "src/Pay.java:9"], "src/Pay.java"),
    (["src/mockGateway.ts:3 x", "src/pay.ts:1"], "src/pay.ts"),
    (["src/HTTPDummy.go:1", "src/HTTPClient.go:2"], "src/HTTPClient.go"),
    (["ledger/double_entry.py:4", "ledger/post.py:2"], "ledger/double_entry.py"),
    (["src/DoubleEntry.java:4"], "src/DoubleEntry.java"), (["src/snapshots.py:4"], "src/snapshots.py"),
    (["src/GatewayDouble.java:4", "src/Pay.java:9"], "src/Pay.java"), (["doubles/entry.py:1"], ""),
    (["src/double_entryway.py:1"], ""), (["src/GatewayStub.cs:3"], ""), (["golden/want.sql:1"], ""),
    (["src/pay_expected.js:1"], ""), (["src/speedy.py:2"], "src/speedy.py"),
    (["stubborn/pay.py:1"], "stubborn/pay.py"), (["src\\pay.py:3"], "src/pay.py"), (["../shop.py:3"], ""),
    (["tests/test_shop.py:3", "shop/tests.py:2", "conftest.py:1"], ""),
    (["rates.json:1", "ci.yml:3", "README.md:2"], ""), (["`tests/test_a.py:4` calls shop.py:9"], "shop.py"),
    (["shop.py is one short"], ""), ([], ""), (None, "")])
def test_the_first_file_of_the_products_own_that_a_finding_cites(evidence, path):
    assert cited_first(evidence) == path


def test_an_installed_package_is_not_the_code_under_test(repo):
    """The contract asks for what the library does to be cited, and there it stands first (2026-12-24)."""
    cites = [".venv/lib/stripe/charge.py:33 takes both", "./shop.py:2", "cart.py:1"]
    before, after = commit(repo, {"shop.py": BUG}), commit(repo, {"shop.py": FIX, "cart.py": BUG})
    assert own_file(repo, cites, before, after, None) == ("shop.py", FIX.encode(), "")
    assert own_file(repo, cites[:1], before, after, None)[2] == (
        "the code it cites (.venv/lib/stripe/charge.py) is no plain file of this project at the previous commit")
    assert own_file(repo, ["cart.py:1", "shop.py:2"], before, after, None)[0] == "shop.py", "not there at that commit"


SAME, HOLDS = "is the same at both commits", "holds examples a test can run"
STANDS = "its test may stand in the code it cites"


@pytest.mark.parametrize("path, was, now, tests, why", [
    ("shop.py", BUG, FIX, None, ""), ("shop.py", BUG, FIX, ["tests/test_shop.py"], ""),
    ("shop.py", BUG, BUG, None, f"the code it cites (shop.py) {SAME}"),
    ("shop.py", None, FIX, None, "the code it cites (shop.py) is no plain file of this project at the previous commit"),
    ("shop.py", BUG, None, None, "the code it cites (shop.py) is no plain file of this project at HEAD"),
    # Where the test is that very file, or nobody can say where it is.
    ("shop.py", BUG, FIX, ["tests/test_a.py", "shop.py"], STANDS), ("src/lib.rs", "a", "b", [], STANDS),
    ("cart.go", "a", "b", [], ""), ("src/main/java/Cart.java", "a", "b", [], ""),
    ("cart.go", "a", "b", ["cart.go"], STANDS), ("src/mainframe/cart.py", "a", "b", [], STANDS),
    # Examples in the code, that a test elsewhere runs.
    ("shop.py", f"{BUG}\n#   >>> total([2, 3])\n#   4\n", FIX, None, HOLDS),
    ("shop.py", BUG, f'{FIX}\n"""\n>>> total([2, 3])\n4\n"""\n', ["tests/test_docs.py"], HOLDS),
    ("lib/shop.ex", "  iex> Shop.total([2, 3])\n  4\n", "x", ["test/shop_test.exs"], HOLDS),
    ("lib/shop.ex", "x", "  iex(1)> Shop.total([2, 3])\n  5\n", ["test/shop_test.exs"], HOLDS),
    ("src/shop.jl", "# julia> total([2, 3])\n", "x", None, HOLDS),
    ("cart.js", "a = b >>> 1\n", "a = b >>> 2\n", None, "")])
def test_when_the_change_of_that_file_can_show_nothing(path, was, now, tests, why, repo):
    before = commit(repo, {"n.md": "1", **({} if was is None else {path: was})})
    after = commit(repo, {"n.md": "2", **({} if now is None and was is None else {path: now})})
    said = own_file(repo, [f"{path}:1 x"], before, after, tests)
    assert said[0] == path and why in said[2] and bool(why) is bool(said[2]), said
    assert why or said[1].decode() == now


def test_a_finding_that_cites_no_code_has_no_file_of_its_own(repo):
    path, held, why = own_file(repo, ["README.md:1 x"], sha(repo), sha(repo), None)
    assert (path, held) == ("", b"") and why.startswith("it cites no code that is surely the product's own")


def test_it_is_looked_for_from_the_projects_folder(repo):
    before = commit(repo, {"services/billing/shop.py": BUG, "shop.py": "another\n"})
    after = commit(repo, {"services/billing/shop.py": FIX})
    project = repo / "services" / "billing"
    assert own_file(project, ["shop.py:2"], before, after, None) == ("shop.py", FIX.encode(), "")
    whole = own_file(project, ["services/billing/shop.py:2"], before, after, None)
    assert "is no plain file of this project at the previous commit" in whole[2], "not a path from there"


def test_only_a_plain_file_is_put_in_another_tree(repo, tmp_path):
    """Written through a link, it would land outside the tree."""
    (tmp_path / "outside.py").write_text(BUG, encoding="utf-8")
    try:
        os.symlink(tmp_path / "outside.py", repo / "shop.py")
    except OSError:
        pytest.skip("no links here")
    before = commit(repo, {})
    (repo / "shop.py").unlink()
    after = commit(repo, {"shop.py": FIX, "pkg.py/a.txt": "x"})
    for name, commits in (("shop.py", (before, after)), ("pkg.py", (after, after))):
        said = own_file(repo, [f"{name}:2"], *commits, None)[2]
        assert "is no plain file of this project at the previous commit" in said


def test_an_uncommitted_change_is_read_as_it_was_measured(repo):
    """The tester works for an hour in the checkout, and the work may be committed and edited again meanwhile."""
    before = commit(repo, {"shop.py": BUG, "pay.py": BUG, "gone.py": BUG, "same.py": BUG})
    for name in ("shop.py", "pay.py"):
        (repo / name).write_text(FIX, encoding="utf-8")
    (repo / "gone.py").unlink()
    work = tree_state.read(repo, before)
    assert own_file(repo, ["shop.py:2"], before, before, None, work) == ("shop.py", FIX.encode(), "")
    assert own_file(repo, ["shop.py:2"], before, before, None)[2] == f"the code it cites (shop.py) {SAME}"
    assert "no plain file of this project at HEAD" in own_file(repo, ["gone.py:2"], before, before, None, work)[2]
    assert own_file(repo, ["same.py:2"], before, before, None, work)[2] == f"the code it cites (same.py) {SAME}"
    (repo / "pay.py").write_text("# edited since, and never committed as it was\n", encoding="utf-8")
    assert "no plain file of this project at HEAD" in own_file(repo, ["pay.py:2"], before, before, None, work)[2]
    commit(repo, {})
    (repo / "shop.py").write_text("# committed as it was measured, and edited again\n", encoding="utf-8")
    assert own_file(repo, ["shop.py:2"], before, before, None, work) == ("shop.py", FIX.encode(), "")


P, H = "a" * 40, "b" * 40


@pytest.mark.parametrize("was, now, said", [
    ({}, {"previous_sha": P, "at_previous": "fail"}, {"showed_at": P}),
    ({}, {"previous_sha": P, "at_previous": "pass"}, {"quiet_at": P}),
    ({}, {"previous_sha": P, "at_previous": "error"}, {}),
    ({}, {"previous_sha": None, "at_previous": "unavailable"}, {}),
    # What the last run saw at its HEAD comes first, for that is where the finding was left open.
    ({"head_sha": P, "at_head": "pass"}, {"previous_sha": P, "at_previous": "fail"}, {"quiet_at": P}),
    ({"head_sha": P, "at_head": "fail"}, {"previous_sha": P, "at_previous": "pass"}, {"showed_at": P}),
    ({"head_sha": P, "at_head": "error"}, {"previous_sha": P, "at_previous": "pass"}, {"quiet_at": P}),
    ({"at_head": "pass"}, {"previous_sha": P, "at_previous": "fail"}, {"showed_at": P}),
    ({"head_sha": P, "at_head": "pass", "uncommitted": True}, {"previous_sha": P, "at_previous": "fail"},
     {"showed_at": P}),
    ({"head_sha": P, "at_head": "pass", "isolated": False}, {"previous_sha": P, "at_previous": "fail"},
     {"showed_at": P}),
    ({}, {"previous_sha": P, "at_previous": "pass", "isolated": False}, {}),
    # And the first word stays the first word.
    ({"showed_at": P, "head_sha": H, "at_head": "pass"}, {"previous_sha": H, "at_previous": "pass"}, {"showed_at": P}),
    ({"quiet_at": P, "head_sha": H, "at_head": "fail"}, {"previous_sha": H, "at_previous": "fail"}, {"quiet_at": P})])
def test_the_first_word_on_an_open_finding_is_kept(was, now, said):
    assert first_word(was, now, "fail", "pass") == said


@pytest.mark.parametrize("was, at_previous, said", [
    ({}, "pass", {}), ({}, "fail", {"showed_at": P}), ({"head_sha": P, "at_head": "pass"}, "pass", {"quiet_at": P}),
    ({"head_sha": P, "at_head": "fail", "uncommitted": True}, "pass", {}), ({"quiet_at": H}, "pass", {"quiet_at": H}),
    ({"showed_at": H}, "pass", {"showed_at": H})])
def test_a_commit_that_never_held_the_defect_is_no_word_on_it(was, at_previous, said):
    """The finding stood open over work that was not committed yet, and this is the commit under that work."""
    now = {"previous_sha": P, "at_previous": at_previous}
    assert first_word(was, now, "fail", "pass", over_work=True) == said


@pytest.mark.parametrize("last, stood", [
    (None, False), ({}, False), ({"last_run": None}, False), ({"last_run": {"git_sha": P}}, False),
    ({"last_run": {"uncommitted": {"files": 1}}}, True)])
def test_whether_the_last_run_stood_on_work(last, stood):
    assert tree_state.stood_on_work(last) is stood
