"""A record is one project's, and a project knows it.

The review of `record_folder.py` on 2026-12-25 found what its first tests had not asked: a profile with
`Repo-Path: .` took in the runs of every project without a record, a team's `.qa/` was written by any
repository named beside it, a clone with an origin of its own was refused with advice that led back to
the refusal, and an empty `.qa/` hid a `fail`.
"""

import json
import re
import subprocess
import sys
from pathlib import Path

import pytest

from conftest import git
from test_record_folder import home as home
from test_record_folder import project, record, run, worktree
from verdict_mcp.harness import facts_main
from verdict_mcp.record_folder import older, own, named, wrong

HOOK = Path(__file__).resolve().parent.parent / "hooks" / "report_open_findings.py"


def clone(source, folder, *how):
    git(["clone", "-q", *how, str(source), str(folder)], folder.parent)
    return folder.resolve()


def commit(repo, name):
    (repo / name).write_text(f"{name}\n", encoding="utf-8")
    git(["add", "-A"], repo)
    git(["commit", "-qm", name], repo)


def saved(folder, **state):
    """A record with a finished run in it that the gate and the banner can read."""
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "state.json").write_text(json.dumps(
        {"project": folder.name, "run_number": 12, "run_type": "delta", "verdict": "fail", "findings": [],
         "last_run": {"timestamp_utc": "2026-12-20T08:00:00Z"}, **state}), encoding="utf-8")
    return folder


def banner(cwd):
    """What a session opened in a folder is told."""
    return subprocess.run([sys.executable, str(HOOK)], input=json.dumps({"cwd": str(cwd), "source": "startup"}),
                          capture_output=True, text=True, encoding="utf-8", timeout=60).stdout


# --- what a profile names ----------------------------------------------------------------------------

@pytest.mark.parametrize("written", [".", "..", "Widget", "~nobody-has-this-name/Widget", "/tmp\0/Widget",
                                     "\n\nWhat matters here"])
def test_a_profile_that_gives_no_whole_path_names_no_project(home, tmp_path, monkeypatch, written):
    repo = project(tmp_path)
    record(home / "notes", repo=written)
    for place in (tmp_path, repo, repo / ".git"):
        monkeypatch.chdir(place)
        assert own(repo) == named(None, str(repo))[2] == home / "widget"
    assert wrong(repo, home / "notes") is None, "a name typed on purpose is taken as it is"


# --- a team's record ---------------------------------------------------------------------------------

def test_a_run_is_not_saved_over_a_teams_record_either(home, tmp_path):
    team, other = project(tmp_path, "Team"), project(tmp_path, "Other")
    record(team / ".qa")
    for typed in (team, team / ".qa"):
        said = wrong(*named(str(typed), str(other))[::2])
        assert f"--repo {team}" in said and "leave the name out" in said
        assert "Repo-Path" not in said, "no profile says whose it is: it is in the checkout"
    for same in (team, worktree(team, tmp_path / "gate"), clone(team, tmp_path / "copy")):
        assert wrong(same, team / ".qa") is None


# --- a clone, a fork, and another project of the same name ---------------------------------------------

@pytest.mark.parametrize("copied", ["its .git", "no origin", "a fork", "a fork, and both went on", "an ssh alias",
                                    "one commit deep"])
def test_a_clone_is_the_same_project_whatever_its_origin_is_called(home, tmp_path, copied):
    shop = project(tmp_path, "Shop", origin="https://github.com/o/r.git")
    commit(shop, "second")
    folder = record(home / "shop", repo=shop, remote="https://github.com/o/r.git")
    (tmp_path / "pr").mkdir()
    how = {"its .git": (shop / ".git",), "one commit deep": (shop.as_uri(), "--depth", "1")}.get(copied, (shop,))
    copy = clone(how[0], tmp_path / "pr" / "Shop", *how[1:])
    if copied != "its .git":
        git(["remote", "remove", "origin"], copy)
    if copied == "an ssh alias":
        git(["remote", "add", "origin", "work:o/r.git"], copy)
    elif copied.startswith("a fork"):
        git(["remote", "add", "origin", "https://github.com/me/r.git"], copy)
    if copied.endswith("went on"):
        commit(shop, "theirs")
        commit(copy, "mine")
    assert own(copy) == folder and wrong(copy, folder) is None
    assert wrong(shop, record(home / "theirs", repo=copy)) is None, "and the other way round"


@pytest.mark.skipif(sys.platform == "win32", reason="the stand-in for a server is a shell script")
def test_a_partial_clone_is_not_sent_to_fetch_what_it_lacks(home, tmp_path):
    shop, other = project(tmp_path, "Shop"), project(tmp_path, "Other")
    git(["config", "uploadpack.allowFilter", "true"], shop)
    copy = clone(shop.as_uri(), tmp_path / "copy", "--filter=blob:none")
    server = tmp_path / "server"
    server.write_text(f'#!/bin/sh\ntouch "{tmp_path}/asked"\nexec git-upload-pack "$@"\n', encoding="utf-8")
    server.chmod(0o755)
    git(["config", "remote.origin.uploadpack", str(server)], copy)
    assert "another project" in wrong(other, record(home / "copy", repo=copy))
    assert not (tmp_path / "asked").exists()


def test_a_clone_of_the_same_name_does_not_take_up_a_record_left_behind(home, tmp_path):
    """Two folders ago the project had a record by another name. The clone is not the project that moved."""
    where = "https://github.com/o/r.git"
    record(home / "shop-of-old", repo=tmp_path / "gone", remote=where)
    record(home / "shop", repo=project(tmp_path / "a", "Shop", origin=where), remote=where)
    assert own(project(tmp_path / "b", "Shop", origin=where)) == home / "shop"


def test_the_origin_of_a_clone_of_a_git_folder_is_the_project(home, tmp_path):
    """Nothing in common but the address: the clone was made anew since."""
    shop, copy = project(tmp_path, "Shop"), project(tmp_path, "copy")
    git(["remote", "add", "origin", f"{shop}/.git/"], copy)
    assert wrong(copy, record(home / "shop", repo=shop)) is None


def test_two_projects_with_one_folder_name_have_two_records(home, tmp_path):
    a, b = (project(tmp_path / place, "Shop") for place in "ab")
    record(home / "shop", repo=a)
    said = wrong(*named(None, str(b))[::2])
    assert str(a) in said and "leave the name out" not in said, "it was left out"
    fresh = Path(re.search(r"make the folder (\S+),", said).group(1))
    assert fresh.parent == home and not fresh.exists() and f"{fresh.name} --repo {b}" in said
    assert wrong(b, home / "brand-new") is None, "the other project's record is not its own"

    fresh.mkdir()                                # what it said, as it said it
    repo, _, folder = named(fresh.name, str(b))
    assert (repo, folder) == (b, fresh) and wrong(repo, folder, tester=True) is None
    record(fresh, repo=b)
    assert own(b) == own(worktree(b, tmp_path / "gate")) == fresh and own(a) == home / "shop"
    assert wrong(b, own(b)) is None and "leave the name out" in wrong(b, home / "shop")


def test_the_folder_it_names_is_nobodys_yet(home, tmp_path):
    a, b = (project(tmp_path / place, "Shop") for place in "ab")
    record(home / "shop", repo=a)
    record(home / "third", repo=project(tmp_path, "Third"))
    for taken in ("b-shop", "b-shop-2"):
        (home / taken).mkdir()
    for typed in ("shop", "third"):
        said = wrong(b, home / typed)
        assert str(home / "b-shop-3") in said and "leave the name out" not in said, "that is a's record"


def test_measuring_a_second_project_does_not_write_in_the_first_ones_record(home, tmp_path, capsys):
    """Its tester works the folder out by the project's name, and types it."""
    a, b = (project(tmp_path / place, "Shop") for place in "ab")
    record(home / "shop", repo=a)
    before = sorted(home.rglob("*"))
    for typed in ((), ("--qa-root", str(home / "shop"))):
        assert facts_main(["--repo", str(b), *typed]) == 2
        said = capsys.readouterr().err
        assert str(a) in said and "Nothing was written" in said and sorted(home.rglob("*")) == before
    assert facts_main(["--repo", str(b), *said.rsplit("again with ", 1)[1].split()]) == 0
    assert (home / "b-shop" / "facts.json").is_file()
    assert facts_main(["--repo", str(a)]) == 0 and (home / "shop" / "facts.json").is_file()


def test_nobody_reads_the_other_projects_verdict_as_this_ones(home, tmp_path, monkeypatch, capsys):
    from verdict_mcp import gate
    a, b = (project(tmp_path / place, "Shop") for place in "ab")
    record(saved(home / "shop", verdict="pass"), runs=0, repo=a)
    monkeypatch.chdir(b)
    for typed in ([], ["."], [str(b)]):
        assert gate.main([*typed, "--format", "json"]) == 4
        said = json.loads(capsys.readouterr().out)
        assert said["verdict"] is None and "another one" in said["reason"]
        assert str(a) not in said["reason"], "the answer is posted in a pull request"
    assert banner(b) == "" and "run 12" in banner(a)
    for typed in ("shop", str(home / "shop"), str(a)):
        assert gate.main([typed]) == 0, "a name is taken at its word"


def test_a_checkout_the_tester_made_under_the_solo_home_is_no_record(home, tmp_path):
    repo = project(tmp_path)
    base = worktree(repo, home / "base")
    assert named(str(base)) == (base, "widget", home / "widget")
    record(base, runs=0)
    assert named(str(base), str(repo)) == (repo, str(base), base), "a record kept in git is one"


# --- the record there was before a `.qa/` ----------------------------------------------------------------

def test_a_qa_folder_with_no_run_in_it_says_which_record_it_replaces(home, tmp_path):
    repo = project(tmp_path)
    saved(home / "widget")
    assert older(own(repo)) is None, "it is the record"
    (repo / ".qa").mkdir()
    said = older(own(repo))
    assert "run 12" in said and "`fail`" in said and "verdict-gate widget" in said
    assert str(home) not in said, "a gate's answer is posted in a pull request"
    saved(repo / ".qa")
    assert older(own(repo)) is None


def test_no_other_projects_record_is_called_its_older_one(home, tmp_path):
    a, b = (project(tmp_path / place, "Shop") for place in "ab")
    record(home / "shop", repo=a)
    (b / ".qa").mkdir()
    assert older(own(b)) is None


def test_the_gate_and_the_run_say_it(home, tmp_path, monkeypatch, capsys):
    from verdict_mcp import gate
    repo = project(tmp_path)
    saved(home / "widget")
    (repo / ".qa").mkdir()
    monkeypatch.chdir(repo)
    for typed in ([], ["."], [str(repo)]):
        assert gate.main(typed) == 4, "the run a gate waits for will be saved in .qa/"
        assert "verdict-gate widget" in capsys.readouterr().out
    assert gate.main(["widget"]) == 1
    proc, started = run(tmp_path, repo, home=home)
    assert proc.returncode == 0 and len(started) == 1, proc.stderr
    assert "run 12 (`fail`)" in proc.stderr and (repo / ".qa" / "state.json").is_file()


def test_the_local_tier_says_it_too(home, tmp_path, monkeypatch, capsys):
    from verdict_mcp import small
    repo = project(tmp_path)
    saved(home / "widget")
    monkeypatch.setenv("ANTHROPIC_BASE_URL", "http://127.0.0.1:9")
    monkeypatch.setenv("ANTHROPIC_AUTH_TOKEN", "none")
    monkeypatch.setattr(small, "gateway_alive", lambda *a: (True, "up"))
    monkeypatch.setattr(small, "run", lambda *a, **k: 0)
    monkeypatch.chdir(repo)
    for qa, says in ((None, False), (repo / ".qa", True)):
        if qa:
            qa.mkdir()
        assert small.main(["."]) == 0 and ("verdict-gate widget" in capsys.readouterr().err) is says
    assert small.main(["--qa-root", str(repo / ".qa")]) == 0
    assert "verdict-gate widget" not in capsys.readouterr().err, "a folder typed for a throwaway run is meant"


def test_a_session_opens_with_the_older_record_and_says_so(home, tmp_path):
    repo = project(tmp_path)
    saved(home / "widget", release_blockers=["WIDGET-F-1: it wipes the table"])
    (repo / ".qa").mkdir()
    said = banner(repo)
    assert "it wipes the table" in said and "Verdict remembers widget: run 12" in said
    assert ".qa/" in said and "verdict-gate widget" in said
    saved(repo / ".qa", project="team", run_number=1, verdict="pass")
    assert "it wipes the table" not in banner(repo)
