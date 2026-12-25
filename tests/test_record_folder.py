"""One folder for a run's record, whoever works it out.

`verdict-run` read the folder it was given by name, and the tester it started worked one out from the
checkout. On 2026-12-24 `verdict-run webshop --repo …/repo` measured in `home/webshop`, its tester
saved a whole run in `home/repo`, and the runner said the attempt was lost and paid for a second one,
which saved there as well.
"""

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

from conftest import git, judgment
from test_runner import HARNESS, RUNNER, write_stub
from verdict_mcp import record_folder, state
from verdict_mcp.harness import facts_main, finalize_main
from verdict_mcp.record_folder import REPO_ENV, ROOT_ENV, line, named, own, refusal, told, wrong


@pytest.fixture()
def home(tmp_path, monkeypatch):
    folder = tmp_path / "home"
    folder.mkdir()
    monkeypatch.setenv("VERDICT_HOME", str(folder))
    return folder


def project(tmp_path, name="Widget", origin=None):
    folder = tmp_path / name
    folder.mkdir(parents=True)
    git(["init", "-qb", "main"], folder)
    (folder / "a.py").write_text(f"x = 1  # {folder}\n", encoding="utf-8")       # no two are one commit
    git(["add", "-A"], folder)
    git(["commit", "-qm", "first"], folder)
    if origin:
        git(["remote", "add", "origin", origin], folder)
    return folder.resolve()


def worktree(repo, folder):
    git(["worktree", "add", "-q", str(folder)], repo)
    return folder.resolve()


def record(folder, runs=1, repo=None, remote=None):
    """A record with a finished run in it, whose profile names a repository when it is given one."""
    folder.mkdir(parents=True, exist_ok=True)
    head = "".join([f"**Repo-Path:** `{repo}`\n" if repo else "", f"**Repo-Remote:** `{remote}`\n" if remote else ""])
    (folder / "profile.md").write_text(f"# QA Profile\n\n{head}", encoding="utf-8")
    if runs:
        (folder / "state.json").write_text(json.dumps({"run_number": runs}), encoding="utf-8")
    return folder


# --- the rule, when nobody names a folder (docs/project-key.md) ------------------------------------

def test_a_project_without_a_qa_folder_has_its_record_under_the_solo_home(home, tmp_path):
    repo = project(tmp_path)
    assert own(repo) == home / "widget"
    assert own(worktree(repo, tmp_path / "gate")) == home / "widget", "a worktree is the same project"


def test_a_qa_folder_in_the_checkout_is_the_record_before_the_first_run_too(home, tmp_path):
    repo = project(tmp_path)
    (repo / ".qa").mkdir()
    record(home / "widget")
    assert own(repo) == repo / ".qa"
    (repo / "packages" / "one").mkdir(parents=True)
    assert own(repo / "packages" / "one") == repo / ".qa", "a project in a folder of its checkout"


def test_a_record_that_names_the_checkout_is_found_under_another_name(home, tmp_path):
    repo = project(tmp_path)
    record(home / "other", repo=tmp_path / "elsewhere")
    record(home / "shop", runs=0, repo=repo)
    (home / "widget").mkdir()                    # an empty folder is nobody's record
    assert own(repo) == home / "shop"
    assert own(worktree(repo, tmp_path / "gate")) == home / "shop"
    record(home / "widget", runs=0)
    assert own(repo) == home / "widget", "a record under the checkout's own name is used as it is"
    (home / "widget" / "profile.md").rename(home / "widget" / "state.json")
    assert own(repo) == home / "widget", "with or without a profile"


@pytest.mark.parametrize("written", ["https://github.com/o/r", "git@github.com:o/r.git", "https://GitHub.com/o/r.git/"])
def test_a_renamed_project_is_known_by_its_origin(home, tmp_path, written):
    repo = project(tmp_path, "Store", origin="https://token@github.com/o/r.git")
    record(home / "shop", repo=tmp_path / "Shop", remote=written)
    assert own(repo) == home / "shop"


def test_a_second_clone_beside_the_first_keeps_a_record_of_its_own(home, tmp_path):
    first = project(tmp_path, "Shop", origin="https://github.com/o/r.git")
    second = project(tmp_path, "shop-pr", origin="https://github.com/o/r.git")
    record(home / "shop", repo=first, remote="https://github.com/o/r.git")
    assert own(second) == home / "shop-pr", "a gate on a clone would have been saved over the project's own runs"


def test_two_records_that_name_one_origin_name_neither(home, tmp_path):
    repo = project(tmp_path, "Store", origin="https://github.com/o/r.git")
    for name in ("a", "b"):
        record(home / name, repo=tmp_path / "gone", remote="https://github.com/o/r.git")
    assert own(repo) == home / "store"


@pytest.mark.parametrize("remote", ["none", "none yet (a local repository)"])
def test_a_project_with_no_remote_is_not_every_other_one_without(home, tmp_path, remote):
    record(home / "shop", repo=tmp_path / "gone", remote=remote)
    assert own(project(tmp_path)) == home / "widget"


def test_outside_git_a_project_is_its_folder(home, tmp_path):
    folder = tmp_path / "Plain Files"
    folder.mkdir()
    assert own(folder) == home / "plain-files"


@pytest.mark.parametrize("value", ["", "~/runs"])
def test_the_solo_home_is_read_as_the_shell_and_the_guards_read_it(monkeypatch, value):
    monkeypatch.setenv("VERDICT_HOME", value)
    assert state.home() == Path.home() / ("runs" if value else ".claude/verdict")


# --- what a command line names ---------------------------------------------------------------------

def test_a_name_is_a_folder_under_the_solo_home(home, tmp_path, monkeypatch):
    repo = project(tmp_path)
    monkeypatch.chdir(repo)
    assert named("shop") == (repo, "shop", home / "shop")
    assert named("shop", str(repo / "..")) == (tmp_path.resolve(), "shop", home / "shop")
    assert named("Shop")[2] == home / "shop", "the folder it will be looked for in"


def test_a_path_is_the_checkout_and_its_record(home, tmp_path, monkeypatch):
    """`verdict-run ~/Projects/shop` typed anywhere else ran the code of the folder it was typed in."""
    monkeypatch.chdir(project(tmp_path, "elsewhere"))
    repo, team = project(tmp_path), project(tmp_path, "Team")
    record(team / ".qa")
    assert named(str(repo)) == (repo, "widget", home / "widget")
    assert named(str(team)) == (team, str(team), team / ".qa")
    assert named(None, str(team)) == (team, str(team), team / ".qa")
    assert named(str(team), str(repo)) == (repo, str(team), team / ".qa")


def test_a_path_to_a_records_folder_is_that_record(home, tmp_path, monkeypatch):
    here, team = project(tmp_path), project(tmp_path, "Team")
    monkeypatch.chdir(here)
    shop, far = record(home / "shop", runs=0), record(tmp_path / "far" / "shop")
    assert named(str(shop)) == (here, str(shop), shop.resolve())
    assert named(str(far)) == (here, str(far), far.resolve())
    (team / ".qa").mkdir()
    assert named(str(team / ".qa")) == (team, str(team / ".qa"), team / ".qa")


def test_a_record_kept_in_git_is_still_a_record(home, tmp_path, monkeypatch):
    here, shop = project(tmp_path), record(home / "shop")
    git(["init", "-qb", "main"], shop)
    monkeypatch.chdir(here)
    assert named(str(shop)) == (here, str(shop), shop.resolve())
    clone = project(shop / "scratch", "base")
    assert named(str(clone)) == (clone, "base", home / "base"), "a checkout the tester made is no record"


def test_a_project_with_a_state_json_of_its_own_is_no_record(home, tmp_path, monkeypatch):
    repo = project(tmp_path)
    (repo / "state.json").write_text('{"cart": []}', encoding="utf-8")
    monkeypatch.chdir(repo)
    assert named() == named(".") == named(str(repo)) == (repo, "widget", home / "widget")


# --- a record that is not this run's to write ------------------------------------------------------

def test_a_run_is_not_saved_over_another_projects_record(home, tmp_path):
    shop, other = project(tmp_path, "Shop"), project(tmp_path, "Other")
    folder = record(home / "shop", repo=shop)
    said = wrong(other, folder)
    assert str(shop) in said and "--repo" in said and str(folder / "profile.md") in said
    assert wrong(shop, folder) is None
    assert wrong(worktree(shop, tmp_path / "gate"), folder) is None


def test_a_clone_and_a_project_that_moved_are_the_same_project(home, tmp_path):
    shop = project(tmp_path, "Shop", origin="https://github.com/o/r.git")
    folder = record(home / "shop", repo=shop)
    assert wrong(project(tmp_path, "pr", origin="git@github.com:o/r.git"), folder) is None
    git(["clone", "-q", str(shop), str(tmp_path / "copy")], tmp_path)
    assert wrong(tmp_path / "copy", folder) is None, "its origin is the folder itself"
    record(home / "shop", repo=shop, remote="https://github.com/old/r")
    assert wrong(project(tmp_path, "old", origin="https://github.com/old/r"), folder) is None, "or the one recorded"
    assert wrong(project(tmp_path, "moved"), record(home / "gone", repo=tmp_path / "gone")) is None


def test_a_new_name_is_no_second_record_for_a_project_that_has_one(home, tmp_path):
    repo = project(tmp_path)
    record(home / "widget")
    said = wrong(repo, home / "widgit")
    assert str(home / "widget") in said and str(home / "widgit") in said
    (home / "widgit").mkdir()
    assert wrong(repo, home / "widgit") is None, "a folder somebody made first is meant"
    assert wrong(project(tmp_path, "New"), home / "brand-new") is None, "a first run makes its folder"


def test_a_folder_the_tester_may_not_write_in_is_refused_before_it_is_paid_for(home, tmp_path):
    repo, far = project(tmp_path), record(tmp_path / "far" / "shop")
    assert wrong(repo, far) is None, "the harness may"
    assert f"VERDICT_HOME={far.parent} verdict-run shop" in wrong(repo, far, tester=True)
    (repo / ".qa").mkdir()
    for folder in (repo / ".qa", home / "widget"):
        assert wrong(repo, folder, tester=True) is None


def test_a_checkout_that_is_not_there_is_said(home, tmp_path):
    assert str(tmp_path / "nowhere") in wrong(tmp_path / "nowhere", home / "nowhere")


# --- a session `verdict-run` started ---------------------------------------------------------------

@pytest.fixture()
def launched(home, tmp_path, monkeypatch):
    """The run of 2026-12-24: the checkout is `repo`, and the record was named `webshop`."""
    repo, env = project(tmp_path, "repo"), {}
    record(home / "webshop", runs=0)
    record_folder.tell(env, repo, home / "webshop")
    for name, value in env.items():
        monkeypatch.setenv(name, value)
    return repo


def test_the_session_is_told_whole_paths(home, tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    env = {"VERDICT_HOME": "home"}
    record_folder.tell(env, project(tmp_path), Path("home") / "widget")
    assert env == {REPO_ENV: str((tmp_path / "Widget").resolve()), ROOT_ENV: str((home / "widget").resolve()),
                   "VERDICT_HOME": str(tmp_path / "home")}, "the session starts in another folder"
    bare = {}
    record_folder.tell(bare, tmp_path / "Widget", home / "widget")
    assert "VERDICT_HOME" not in bare


def test_only_the_launched_repository_is_told(home, tmp_path, launched, monkeypatch):
    assert told(launched) == home.resolve() / "webshop"
    assert told(worktree(launched, tmp_path / "gate")) == home.resolve() / "webshop"
    assert told(project(tmp_path, "fixture")) is None
    monkeypatch.delenv(REPO_ENV)
    assert told(launched) is None, "a folder with no repository beside it is nobody's word"


def test_measuring_without_a_folder_uses_the_runs_own(home, launched):
    assert facts_main(["--repo", str(launched)]) == 0
    measured = json.loads((home / "webshop" / "facts.json").read_text(encoding="utf-8"))
    assert (measured["project"], measured["project_key_source"]) == ("webshop", "folder")
    assert not (home / "repo").exists()


def test_another_folder_is_refused_and_nothing_is_written_in_it(home, launched, capsys):
    assert facts_main(["--repo", str(launched), "--qa-root", str(home / "repo")]) == 2
    said = capsys.readouterr().err
    assert said.rstrip().endswith(f"--qa-root {home.resolve() / 'webshop'}") and not (home / "repo").exists()
    assert facts_main(["--repo", str(launched), "--qa-root", str(home / "webshop")]) == 0


def test_a_run_measured_elsewhere_is_not_finalized_there(home, launched, capsys, monkeypatch):
    root = home / "repo"
    root.mkdir()
    (root / "judgment.json").write_text(json.dumps(judgment(findings=[])), encoding="utf-8")
    order = ["--qa-root", str(root), "--judgment", str(root / "judgment.json")]
    monkeypatch.chdir(launched)
    assert finalize_main(order) == 1
    assert "webshop" in capsys.readouterr().err, "with no facts there, it is the folder it is typed in"
    with monkeypatch.context() as outside:
        outside.delenv(ROOT_ENV)
        assert facts_main(["--repo", str(launched), "--qa-root", str(root)]) == 0
    monkeypatch.chdir(root)
    assert finalize_main(order) == 1
    assert "webshop" in capsys.readouterr().err and not (root / "state.json").exists()


def test_another_repository_is_measured_wherever_the_tester_likes(home, tmp_path, launched):
    """Verdict's own tester runs the harness on fixtures of its own making."""
    fixture = project(tmp_path, "fixture")
    assert facts_main(["--repo", str(fixture), "--qa-root", str(tmp_path / "scratch")]) == 0
    assert facts_main(["--repo", str(fixture)]) == 0
    assert (home / "fixture" / "facts.json").is_file()


def test_another_worktree_may_have_a_scratch_folder_and_not_the_one_worked_out(home, tmp_path, launched):
    base = worktree(launched, tmp_path / "base")
    assert refusal("verdict-facts", tmp_path / "scratch", base) is None, "the base, measured for a comparison"
    assert str(home.resolve() / "webshop") in refusal("verdict-facts", home / "repo", base)
    assert refusal("verdict-facts", tmp_path / "scratch", launched), "its own code belongs in its own record"


def test_the_launch_text_names_the_folder_only_where_it_would_not_be_found(home, tmp_path, launched):
    assert str(home / "webshop") in line(launched, home / "webshop") and "\n" not in line(launched, home / "webshop")
    assert line(launched, home / "repo") == ""


def test_outside_such_a_session_nothing_is_said(home, tmp_path):
    repo = project(tmp_path)
    assert told(repo) is None and refusal("verdict-facts", tmp_path / "scratch", repo) is None


# --- end to end: one session, one run ---------------------------------------------------------------

#: What that tester did: it worked the folder out, and used the one it is told when it is refused.
TESTER = '''
import json, os, subprocess, sys
from pathlib import Path
with open(r"@LOG@", "a", encoding="utf-8") as log:
    log.write(json.dumps(sys.argv[1:]) + "\\n")
def facts(root):
    return subprocess.run([sys.executable, r"@HARNESS@", "facts", "--repo", ".", "--qa-root", str(root)],
                          capture_output=True, text=True)
root = Path.cwd() / ".qa"
if not root.is_dir():
    root = Path(os.environ["VERDICT_HOME"]) / Path.cwd().name.lower()
first = facts(root)
if first.returncode:
    root = Path(first.stderr.rsplit("--qa-root ", 1)[1].strip())
    facts(root)
judged = {"verdict": "pass with risks", "release_blockers": [], "not_tested": ["x"], "topic": "nightly",
          "isolation_check": {"result": "pass"}, "findings": []}
(root / "judgment.json").write_text(json.dumps(judged), encoding="utf-8")
done = subprocess.run([sys.executable, r"@HARNESS@", "finalize", "--qa-root", str(root),
                       "--judgment", str(root / "judgment.json")], capture_output=True, text=True)
print("saved in", root, done.returncode)
'''


def run(tmp_path, cwd, *args, home="home", stub=TESTER):
    """`verdict-run` with a stand-in for the CLI → its result, and the argv of each session it started."""
    log = tmp_path / "sessions.log"
    log.unlink(missing_ok=True)
    cli = write_stub(tmp_path, stub.replace("@LOG@", str(log)).replace("@HARNESS@", str(HARNESS)))
    env = {k: v for k, v in os.environ.items() if not k.startswith("VERDICT_")}
    proc = subprocess.run([sys.executable, str(RUNNER), *args, "--claude-cmd", str(cli), "--model", "opus"],
                          cwd=cwd, capture_output=True, text=True, encoding="utf-8",
                          env={**env, "VERDICT_HOME": str(home)})
    started = [json.loads(row) for row in log.read_text(encoding="utf-8").splitlines()] if log.is_file() else []
    return proc, started


def test_a_run_given_a_name_of_its_own_is_one_session(home, tmp_path):
    repo = project(tmp_path, "repo")
    record(home / "webshop", runs=0)
    proc, started = run(tmp_path, tmp_path, "webshop", "--repo", str(repo), home=home)
    assert proc.returncode == 0, proc.stderr + proc.stdout
    assert len(started) == 1 and "retrying" not in proc.stderr
    saved = json.loads((home / "webshop" / "state.json").read_text(encoding="utf-8"))
    assert saved["run_number"] == 1 and saved["project"] == "webshop" and not (home / "repo").exists()
    text = started[0][started[0].index("-p") + 1]
    assert str(home / "webshop") in text and str(home / "webshop") in proc.stderr


def test_an_ordinary_run_is_launched_with_the_words_it_always_was(home, tmp_path):
    from verdict_mcp.runner import AGENT_PROMPT
    proc, started = run(tmp_path, project(tmp_path), home=home)
    assert proc.returncode == 0, proc.stderr + proc.stdout
    assert [argv[argv.index("-p") + 1] for argv in started] == [AGENT_PROMPT]


def test_a_first_run_in_a_qa_folder_is_one_session(home, tmp_path):
    repo = project(tmp_path)
    (repo / ".qa").mkdir()
    proc, started = run(tmp_path, tmp_path, str(repo), home=home)
    assert proc.returncode == 0, proc.stderr + proc.stdout
    assert len(started) == 1 and (repo / ".qa" / "state.json").is_file() and not (home / "widget").exists()


def test_a_relative_solo_home_is_one_folder_for_both(home, tmp_path):
    proc, started = run(tmp_path, tmp_path, "--repo", str(project(tmp_path)), home="home")
    assert proc.returncode == 0, proc.stderr + proc.stdout
    assert len(started) == 1 and (home / "widget" / "state.json").is_file()


@pytest.mark.parametrize("args", [("shop",), ("widgit",)])
def test_a_wrong_name_starts_no_session(home, tmp_path, args):
    here = project(tmp_path)
    record(home / "widget")
    record(home / "shop", repo=project(tmp_path, "Shop"))
    before = sorted(home.rglob("*"))
    proc, started = run(tmp_path, here, *args, home=home)
    assert proc.returncode == 2 and not started and "Nothing ran" in proc.stderr, proc.stderr
    assert sorted(home.rglob("*")) == before


def test_the_local_tier_reads_a_command_line_the_same_way(home, tmp_path, monkeypatch, capsys):
    from verdict_mcp import small
    monkeypatch.setenv("ANTHROPIC_BASE_URL", "http://127.0.0.1:9")
    monkeypatch.setenv("ANTHROPIC_AUTH_TOKEN", "none")
    here, asked = project(tmp_path), []
    monkeypatch.setattr(small, "gateway_alive", lambda *a: (True, "up"))
    monkeypatch.setattr(small, "run", lambda repo, root, *a, **k: asked.append((repo, root)) or 0)
    monkeypatch.chdir(here)
    assert small.main(["."]) == 0 and asked == [(here, home / "widget")]
    record(home / "shop", repo=project(tmp_path, "Shop"))
    assert small.main(["shop"]) == 2 and len(asked) == 1
    assert "Nothing was measured" in capsys.readouterr().err


def test_a_gate_reads_a_path_as_the_run_does(home, tmp_path, monkeypatch):
    from verdict_mcp.gate import _resolve_project
    team, solo = project(tmp_path, "Team"), project(tmp_path)
    (team / ".qa").mkdir()
    (team / "lib").mkdir()
    (solo / "state.json").write_text('{"cart": []}', encoding="utf-8")
    monkeypatch.chdir(team)
    for typed in (None, ".", str(team)):
        assert _resolve_project(typed)[0] == (typed or "."), "its answer is posted in a pull request"
    monkeypatch.chdir(team / "lib")
    assert _resolve_project(None)[0] == str(team)
    monkeypatch.chdir(solo)
    assert _resolve_project(None)[0] == _resolve_project(".")[0] == "widget"
    record(home / "shop", repo=project(tmp_path, "Store"))
    key, how = _resolve_project(str(tmp_path / "Store"))
    assert key == "shop" and "profile" in how


def test_a_gate_typed_in_the_session_reads_the_runs_record(home, launched, monkeypatch):
    from verdict_mcp.gate import _resolve_project
    monkeypatch.chdir(launched)
    assert _resolve_project(None)[0] == str(home.resolve() / "webshop")
    assert _resolve_project("shop")[0] == "shop"
