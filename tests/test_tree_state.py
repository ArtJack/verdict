"""The checkout a run measured, when it is not its commit: what was in it, and what changed since."""

import os
import subprocess

import pytest

from conftest import git
from test_replay_earned import commit, sha
from verdict_mcp import tree_state
from verdict_mcp.tree_state import (GONE, dirty, edited, lay, less_written, notes, read, reader, said,
                                    uncommitted)


def write(repo, files):
    for rel, text in files.items():
        path = repo / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")


@pytest.fixture()
def shop(repo):
    commit(repo, {"b.py": "b = 1\n", "gone.py": "g = 1\n", "pkg/c.py": "c = 1\n", ".gitignore": "out/\n"})
    return repo


def names(tree):
    return sorted(tree["changed"]), sorted(tree["new"])


# ── what is not as the commit holds it ───────────────────────────────────────

def test_a_clean_checkout_holds_nothing_its_commit_does_not(shop):
    tree = read(shop, sha(shop))
    assert tree == {"changed": {}, "new": {}} and not dirty(tree) and uncommitted(tree) is None
    assert read(shop, "0" * 40) is None and read(shop.parent, sha(shop)) is None and read(shop, None) is None


def test_which_files_count(shop, tmp_path):
    write(shop, {"a.py": "x = 2\n", "new one.py": "n = 1\n", "staged.py": "s = 1\n", "notes.md": "n\n",
                 "out/built.py": "o = 1\n", "node_modules/x/i.js": "x\n", ".qa/state.json": "{}",
                 "app/migrations/0002_price.py": "p = 1\n", "bin/charge.py": "c = 1\n", "vendor/lib.php": "<?php\n",
                 ".claude/hooks/guard.py": "g = 1\n", "qa/facts.py": "f = 1\n"})
    (shop / "gone.py").unlink()
    git(["add", "staged.py"], shop)
    nested = shop / "wt"
    nested.mkdir()
    git(["init", "-q"], nested)
    write(nested, {"z.py": "z = 1\n"})
    tree = read(shop, sha(shop), shop / "qa")
    work = ["app/migrations/0002_price.py", "bin/charge.py", "new one.py", "staged.py", "vendor/lib.php"]
    assert names(tree) == (["a.py", "gone.py"], sorted([*work, "notes.md"])), "written by hand, wherever it sits"
    assert tree["changed"]["gone.py"] == GONE
    assert uncommitted(tree) == {"changed": ["a.py", "gone.py"], "changed_count": 2, "new_count": len(work)}, \
        "a note is no work under test, and a file nobody committed is named nowhere"


def test_a_note_is_no_work_under_test(shop):
    write(shop, {"notes.txt": "a note\n"})
    tree = read(shop, sha(shop))
    assert names(tree) == ([], ["notes.txt"]) and not dirty(tree) and uncommitted(tree) is None


def test_a_persons_git_settings_change_nothing(shop):
    for key, value in (("diff.noprefix", "true"), ("diff.renames", "copies"), ("status.relativePaths", "false"),
                       ("core.quotePath", "true"), ("color.ui", "always"), ("diff.external", "/usr/bin/false")):
        git(["config", key, value], shop)
    write(shop, {"b.py": "b = 2\n", "ценa.py": "p = 1\n"})
    assert names(read(shop, sha(shop))) == (["b.py"], ["ценa.py"])


def test_a_folder_of_a_bigger_repository_is_read_as_its_own(shop):
    write(shop, {"b.py": "b = 2\n", "pkg/c.py": "c = 2\n", "pkg/d.py": "d = 1\n"})
    assert names(read(shop / "pkg", sha(shop))) == (["c.py"], ["d.py"])


def test_reading_writes_nothing(shop):
    """`git diff` refreshes the index for a file that was touched, `--no-optional-locks` or not."""
    before = os.stat(shop / "a.py")
    os.utime(shop / "a.py", (before.st_atime, before.st_mtime - 100))
    index = (shop / ".git" / "index").read_bytes()
    assert names(read(shop, sha(shop))) == ([], []), "touched, and the same"
    assert (shop / ".git" / "index").read_bytes() == index and not (shop / ".git" / "index.lock").exists()


def test_an_edit_in_the_second_of_the_last_commit_is_seen(shop):
    """Same size, same second: git trusts such a file only by the time of its index."""
    git(["config", "core.trustctime", "false"], shop)
    git(["config", "core.checkStat", "minimal"], shop)
    then = int(os.stat(shop / "b.py").st_mtime) - 100
    os.utime(shop / "b.py", (then, then))
    git(["update-index", "--refresh"], shop)
    os.utime(shop / ".git" / "index", (then, then))
    write(shop, {"b.py": "b = 9\n"})
    os.utime(shop / "b.py", (then, then))
    assert names(read(shop, sha(shop))) == (["b.py"], [])


def test_a_linked_worktree_is_read_by_its_own_index(shop, tmp_path):
    wt = tmp_path / "wt"
    git(["worktree", "add", "-q", "--detach", str(wt)], shop)
    write(wt, {"b.py": "b = 9\n"})
    write(shop, {"staged.py": "s = 1\n"})
    git(["add", "-A"], shop)
    assert names(read(wt, sha(wt))) == (["b.py"], []) and names(read(shop, sha(shop))) == ([], ["staged.py"])


# ── what changed since ───────────────────────────────────────────────────────

def test_committing_the_work_is_no_change_and_editing_it_is(shop):
    head = sha(shop)
    write(shop, {"b.py": "b = 2\n", "new.py": "n = 1\n", "notes.md": "n\n"})
    was = read(shop, head)
    commit(shop, {})                                       # exactly what was measured
    assert sha(shop) != head and edited(was, read(shop, head)) == []
    write(shop, {"new.py": "n = 2\n", "notes.md": "more\n", "other.py": "o = 1\n", "a.py": "x = 5\n"})
    (shop / "gone.py").unlink()
    assert edited(was, read(shop, head)) == ["a.py", "gone.py", "new.py", "other.py"], "a note is none"
    git(["checkout", "-q", head, "--", "."], shop)
    assert "b.py" in edited(was, read(shop, head)), "work that was thrown away is a change, too"
    assert edited(None, was) == edited(was, None) == []


def test_a_checkout_full_of_copies_is_cut_and_the_cut_is_no_edit(shop):
    write(shop, {f"copy/{n}.py": f"n = {n}\n" for n in range(5)})
    was = read(shop, sha(shop), most=(9, 3))
    assert len(was["new"]) == 3 and was["left_out"] == {"new": 2}
    assert said(uncommitted(was)) == "3 or more new source files"
    write(shop, {"0.py": "first = 1\n", "copy/1.py": "n = 9\n"})  # one more moves the cut along
    assert edited(was, read(shop, sha(shop), most=(9, 3))) == ["copy/1.py"]


def test_the_cut_falls_on_a_strangers_folder_first(shop):
    write(shop, {"Copies/a.py": "a = 1\n", "Copies/b.py": "b = 1\n", "pkg/mine.py": "m = 1\n", "z.py": "z = 1\n"})
    assert sorted(read(shop, sha(shop), most=(9, 2))["new"]) == ["pkg/mine.py", "z.py"]


# ── what the project's own suite writes ──────────────────────────────────────

def test_what_a_suite_writes_is_nobodys_work(shop):
    commit(shop, {"app.db": "rows: 1", "snap.json": "{}", "conf.json": "{}"})
    write(shop, {"conf.json": "{\"mine\": 1}"})
    head, before = sha(shop), read(shop, sha(shop))
    write(shop, {"app.db": "rows: 2", "dist/app.js": "built\n", "report.xml": "<x/>", "b.py": "b = 7\n", "n.py": "n = 1\n"})
    tree = less_written(before, read(shop, head))
    assert tree["written"] == ["app.db", "dist/app.js", "report.xml"]
    assert names(tree) == (["b.py", "conf.json"], ["n.py"]), "source that changed meanwhile is somebody at work"
    write(shop, {"app.db": "rows: 3", "snap.json": "{1}"})      # and once more, by the coverage run
    last = less_written(tree, read(shop, head))
    assert last["written"] == ["app.db", "dist/app.js", "report.xml", "snap.json"] and names(last) == names(tree)
    write(shop, {"app.db": "rows: 4", "b.py": "b = 8\n"})
    assert edited(last, read(shop, head)) == ["b.py"], "a later run of the suite is no edit"
    assert less_written(None, tree) is tree and less_written(before, None) is None


def test_where_a_cited_file_is_read(shop):
    facts = {"last_run": {"git_sha": "abc"}, "tree": {"changed": {"b.py": "1"}, "new": {}},
             "edited": ["a.py", "b.py"]}
    at = reader(facts)
    assert at("a.py") == at("./a.py") == "abc", "edited since, and committed when it was measured"
    assert at("b.py") is None, "its measured version was never committed: the disk is the nearest"
    assert at("pkg/c.py") is None and reader({"last_run": {}})("a.py") is None


# ── the same work over a fresh checkout ──────────────────────────────────────

@pytest.fixture()
def fresh(shop, tmp_path):
    def checkout(ref):
        dest = tmp_path / f"fresh-{len(list(tmp_path.iterdir()))}"
        subprocess.run(["git", "-C", str(shop), "worktree", "add", "--detach", "-q", str(dest), ref], check=True)
        return dest
    return checkout


def test_the_measured_work_is_laid_over_its_commit(shop, fresh):
    head = sha(shop)
    write(shop, {"a.py": "x = 2\n", "new/deep.py": "n = 1\n", "data.json": "[1]"})
    (shop / "gone.py").unlink()
    (shop / "pkg" / "c.py").unlink()
    (shop / "pkg").rmdir()
    (shop / "pkg").write_text("a file now\n", encoding="utf-8")
    (shop / "b.py").unlink()
    write(shop, {"b.py/inside.py": "i = 1\n"})
    (shop / "link.py").symlink_to("a.py")
    tree, dest = read(shop, head), fresh(head)
    assert lay(shop, tree, dest) == ""
    assert (dest / "a.py").read_text() == "x = 2\n" and (dest / "new/deep.py").is_file()
    assert (dest / "data.json").read_text() == "[1]", "not source, and the code may read it"
    assert not (dest / "gone.py").exists() and (dest / "pkg").is_file() and (dest / "b.py/inside.py").is_file()
    assert os.readlink(dest / "link.py") == "a.py"
    assert edited(tree, read(dest, head)) == []


def test_the_work_of_a_project_in_a_folder_goes_to_its_folder(shop, fresh):
    commit(shop, {"pkg/b.py": "b = 'the folder\'s'\n"})
    write(shop, {"pkg/b.py": "b = 2\n", "pkg/n.py": "n = 1\n"})
    dest = fresh("HEAD")
    assert lay(shop / "pkg", read(shop / "pkg", sha(shop)), dest) == ""
    assert (dest / "pkg/b.py").read_text() == "b = 2\n" and (dest / "pkg/n.py").is_file()
    assert (dest / "b.py").read_text() == "b = 1\n" and not (dest / "n.py").exists()


def test_a_tree_that_was_cut_is_not_passed_off_as_the_measured_one(shop, fresh):
    write(shop, {"a.py": "x = 2\n", "b.py": "b = 2\n"})
    tree = read(shop, sha(shop), most=(1, 9))
    assert tree["left_out"] == {"changed": 1}
    assert "1 more files are changed than a run keeps" in lay(shop, tree, fresh("HEAD"))


def test_work_that_changed_since_is_taken_from_the_commit_that_got_it(shop, fresh):
    head = sha(shop)
    write(shop, {"b.py": "b = 2\n"})
    tree = read(shop, head)
    commit(shop, {})
    write(shop, {"b.py": "b = 3\n"})
    dest = fresh(head)
    assert lay(shop, tree, dest) == "" and (dest / "b.py").read_text() == "b = 2\n"
    commit(shop, {})                                       # and now that version is nowhere
    assert "b.py was not committed when it was measured, and has changed since" in lay(shop, tree, fresh(head))


def test_a_checkout_with_line_ends_of_its_own_is_no_other_version(shop, fresh):
    """On Windows git writes `\\r\\n` into the checkout and `\\n` into the commit."""
    git(["config", "core.autocrlf", "true"], shop)
    head = sha(shop)
    (shop / "b.py").write_bytes(b"b = 2\r\nc = 3\r\n")
    tree = read(shop, head)
    git(["commit", "-qam", "the work"], shop)
    (shop / "b.py").write_bytes(b"b = 9\r\n")
    dest = fresh(head)
    assert lay(shop, tree, dest) == "" and (dest / "b.py").read_bytes() == b"b = 2\r\nc = 3\r\n"


def test_nothing_is_written_outside_the_fresh_checkout(shop, fresh, tmp_path):
    outside = tmp_path / "outside"
    outside.mkdir()
    (shop / "way_out").symlink_to(outside)
    commit(shop, {})
    dest = fresh("HEAD")
    write(shop, {"way_out/x.py": "x = 1\n"})               # through the link, where git does not look
    print_of = tree_state._fingerprint(shop / "way_out" / "x.py")
    for name in ("way_out/y.py", "../y.py"):
        (shop / name).write_text("x = 1\n", encoding="utf-8")
        said_why = lay(shop, {"changed": {}, "new": {name: print_of}}, dest)
        assert said_why == f"{name} would land outside the fresh checkout"
    assert not (dest.parent / "y.py").exists() or dest.parent == shop.parent


# ── the words ────────────────────────────────────────────────────────────────

def test_what_a_reader_is_told():
    assert said({"changed": ["a.py"], "changed_count": 1, "new_count": 0}) == "a.py"
    assert said({"changed": list("abcdef"), "changed_count": 9, "new_count": 2}) == \
        "a, b, c, d, e and 4 more and 2 new source files"
    assert said({"changed": [], "changed_count": 0, "new_count": 1}) == "1 new source file" and said(None) == ""
    one = {"changed": ["a.py"], "changed_count": 1, "new_count": 0}
    assert notes({"git_sha": "abcdef0123", "uncommitted": one}) == [
        "measured with work that commit abcdef0 does not hold: a.py"]
    assert "the code changed while this run was in progress: a.py." in notes({"changed_during_run": one})[0]
    assert notes({}) == []
