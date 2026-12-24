"""A gate over a range git cannot read, or over code that is not checked out, measures nothing.

Until 2026-12-22 `verdict-local` said `pass` for a commit that does not exist, `verdict-facts`
dropped a base missing from a shallow clone without a word, and `--range main..feature` with main
checked out recorded main's green suite as a gate over the feature.
"""

import json
import subprocess
import sys

import pytest

from conftest import git
from test_local_delta import GATE, ScriptedModel
from verdict_mcp import runner, small
from verdict_mcp.harness import facts_main
from verdict_mcp.harness_common import empty_range, range_problem


def sha(repo, ref="HEAD"):
    return subprocess.run(["git", "-C", str(repo), "rev-parse", ref], capture_output=True, text=True,
                          check=True).stdout.strip()


def commit(repo, name, text="y = 1\n"):
    (repo / name).write_text(text, encoding="utf-8")
    git(["add", "-A"], repo)
    git(["commit", "-qm", name], repo)
    return sha(repo)


NOWHERE = "deadbeef" * 5


@pytest.fixture()
def branches(repo):
    """main and a feature branch, each with a commit of its own; main is checked out."""
    git(["checkout", "-qb", "feature"], repo)
    commit(repo, "feature.py")
    git(["checkout", "-q", "main"], repo)
    commit(repo, "main.py")
    return repo


def test_what_a_readable_range_is(branches):
    for fine in ("HEAD~1..HEAD", "HEAD~1..", "main~1..main", "main~1...main", f"{sha(branches, 'HEAD~1')}..HEAD",
                 "HEAD..HEAD", "HEAD~1..HEAD~1"):        # the last ends at an ancestor of HEAD
        assert range_problem(fine, branches) is None, fine
    git(["merge", "-q", "--no-edit", "feature"], branches)
    assert range_problem("main~1..feature", branches) is None, "a merge commit holds the branch's end"


@pytest.mark.parametrize("asked, why", [
    (f"HEAD..{NOWHERE}", f"no commit {NOWHERE} here"),
    (f"{NOWHERE}..HEAD", f"no commit {NOWHERE} here"),
    ("origin/main..HEAD", "no commit origin/main here"),
    ("HEAD", "is not BASE..HEAD"),
    ("main..feature", "which is not in the code checked out here"),
    ("HEAD..HEAD~1", "names no commit: HEAD already holds HEAD~1"),
    ("main...main~1", "the other way round it is main~1..main"),
])
@pytest.mark.parametrize("asker", ["facts", "local", "run"])
def test_every_entry_refuses_before_it_measures(asker, asked, why, branches, tmp_path, monkeypatch, capsys):
    root = tmp_path / "home" / "widget"
    root.mkdir(parents=True)
    monkeypatch.setenv("VERDICT_HOME", str(tmp_path / "home"))
    if asker == "facts":
        code = facts_main(["--repo", str(branches), "--qa-root", str(root), "--gate", "suite=true",
                           "--range", asked])
    elif asker == "local":
        monkeypatch.setenv("ANTHROPIC_BASE_URL", "http://127.0.0.1:9")
        monkeypatch.setenv("ANTHROPIC_AUTH_TOKEN", "t")
        code = small.main(["--repo", str(branches), "--qa-root", str(root), "--range", asked])
    else:
        code = runner.main(["widget", "--repo", str(branches), "--range", asked,
                            "--claude-cmd", sys.executable])
    err = capsys.readouterr().err
    assert code == 2 and why in err, err
    assert "Nothing was measured" in err or "Nothing ran" in err
    assert list(root.iterdir()) == [], "nothing was written, not even a marker"


@pytest.mark.parametrize("asker", ["facts", "local"])
def test_a_branch_its_base_has_taken_in_still_gets_its_gates(asker, branches, tmp_path, monkeypatch, capsys):
    """main merged the branch and moved on. `main..HEAD` was refused as typed the wrong way round, every
    night until the branch's next commit (VERDICT-F-102)."""
    git(["merge", "-q", "--no-edit", "feature"], branches)
    git(["checkout", "-q", "feature"], branches)
    assert "holds no commit" in empty_range("main..HEAD", branches) and range_problem("main..feature", branches) is None
    assert empty_range("HEAD~1..HEAD", branches) == empty_range("HEAD~1..", branches) == ""
    root = tmp_path / "qa"
    root.mkdir()
    if asker == "facts":
        assert facts_main(["--repo", str(branches), "--qa-root", str(root), "--range", "main..HEAD",
                           "--gate", f'suite="{sys.executable}" -c "print(1)"']) == 0
    else:
        monkeypatch.setenv("ANTHROPIC_BASE_URL", "http://127.0.0.1:9")
        monkeypatch.setenv("ANTHROPIC_AUTH_TOKEN", "t")
        small.main(["--repo", str(branches), "--qa-root", str(root), "--range", "main..HEAD"])
    err = capsys.readouterr().err
    assert f"verdict-{asker}: the range main..HEAD holds no commit, because main already has everything" in err
    assert "names no commit" not in err, "and the range is no reason to stop"


@pytest.mark.parametrize("asker", ["facts", "local"])
def test_mains_later_work_is_no_change_of_a_branch_it_took_in(asker, branches, tmp_path, monkeypatch):
    """git's diff of `main..HEAD` there is main's later work the other way round. Its files were read as the
    branch's change, and enough of them turned a night into a new baseline (review of 0.97.0, 2026-12-23)."""
    git(["merge", "-q", "--no-edit", "feature"], branches)
    (branches / "later").mkdir()
    for n in range(60):
        (branches / "later" / f"m{n}.py").write_text("def m(x):\n    return x\n", encoding="utf-8")
    commit(branches, "main.py", "def cost(kg):\n    return kg * 3 if kg > 10 else kg * 2\n")
    git(["checkout", "-q", "feature"], branches)
    root = tmp_path / "qa"
    root.mkdir()
    asked = ["--repo", str(branches), "--qa-root", str(root), "--range", "main..HEAD",
             "--gate", f'suite="{sys.executable}" -c "print(1)"']
    if asker == "facts":
        assert facts_main(asked) == 0
        facts = json.loads((root / "facts.json").read_text(encoding="utf-8"))
        assert facts["run_type_reason"] == "no previous state; a gate over HEAD..HEAD"
        assert "holds no commit" in facts["run_label"] and "no change was judged" in facts["run_label"]
        assert "the change is the scope" not in facts["run_label"]
        assert not facts["last_run"].get("files_changed") and not facts["last_run"].get("diff_stat")
    else:
        model = ScriptedModel()
        monkeypatch.setattr(small, "gateway_alive", lambda *a, **k: (True, "200"))
        monkeypatch.setattr(small, "Model", lambda *a, **k: model)
        monkeypatch.setenv("ANTHROPIC_BASE_URL", "http://gateway.test:4000")
        monkeypatch.setenv("ANTHROPIC_AUTH_TOKEN", "t")
        assert small.main(asked) == 0
        facts = json.loads((root / "state.json").read_text(encoding="utf-8"))
        assert not [q for q in model.prompts if "later/" in q or "main.py" in q]
    assert facts["last_run"]["sha_range"] == "HEAD..HEAD"


def test_on_a_branch_the_wrong_way_round_is_still_refused(branches):
    git(["checkout", "-qb", "later"], branches)
    commit(branches, "later.py")
    assert "the other way round it is main..HEAD" in range_problem("HEAD..main", branches)
    assert "the other way round it is main..later" in range_problem("later..main", branches)


def test_a_base_missing_from_a_shallow_clone_is_said(branches, tmp_path):
    """CI's default checkout: one commit deep."""
    clone = tmp_path / "ci"
    git(["clone", "-q", "--depth", "1", branches.as_uri(), str(clone)], tmp_path)
    said = range_problem(f"{sha(branches, 'HEAD~1')}..HEAD", clone)
    assert "A shallow clone holds only the last ones" in said and "--unshallow" in said


def test_a_paid_run_over_a_damaged_record_never_starts(repo, tmp_path, monkeypatch, capsys):
    """The first measurement was refused, and the tester was started all the same."""
    root = tmp_path / "home" / "widget"
    root.mkdir(parents=True)
    monkeypatch.setenv("VERDICT_HOME", str(tmp_path / "home"))
    (root / "state.json").write_text("<<<<<<< HEAD\n{}\n", encoding="utf-8")
    assert runner.main(["widget", "--repo", str(repo), "--claude-cmd", sys.executable]) == 2
    err = capsys.readouterr().err
    assert "state.json cannot be read" in err and "Nothing ran." in err


def test_a_change_the_local_model_was_asked_nothing_about_is_never_a_clean_pass(repo, tmp_path):
    (repo / "test_a.py").write_text("def test_a():\n    assert True\n", encoding="utf-8")
    commit(repo, "a.py", "x = 2\n")                              # one line outside any function
    commit(repo, "a.py", "x = 3\n")
    root = tmp_path / "qa"
    model = ScriptedModel()
    assert small.run(repo, root, model, 4, GATE, 0, sha_range="HEAD~1..HEAD", budget=small.Budget(functions=0)) == 0
    state = json.loads((root / "state.json").read_text(encoding="utf-8"))
    assert state["last_run"]["local"]["functions_read"] == 0
    assert state["verdict"] == "pass with risks"
