"""A solo home around the checkout under test does not make the checkout the tester's.

`$VERDICT_HOME` names the solo root, and both guards allowed every write under it. Set to
the checkout's parent, or to the checkout itself, it covered every file the tester is there
to read, and a review on 2026-11-15 measured both guards allowing `src/app.py` (V-7). The
harness has refused such a root since `state.misplaced_root`: inside the repository under
test only its own `.qa/` is a QA root, wherever the solo home is said to be. The guards now
rule the same. They know the checkout under test from `$CLAUDE_PROJECT_DIR`, which Claude
Code sets for every hook, and from the event's `cwd`, each walked up to its `.git`.

No import of the package: this file runs on the hooks' own floor.
"""

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

HOOKS = Path(__file__).resolve().parent.parent / "hooks"
posix_only = pytest.mark.skipif(os.name == "nt", reason="shell command lines, measured on POSIX")


def run(script, event, env):
    base = {k: v for k, v in os.environ.items()
            if not k.startswith("VERDICT_") and k != "CLAUDE_PROJECT_DIR"}
    base.update({"VERDICT_STRICT": "1", **env})
    proc = subprocess.run([sys.executable, str(HOOKS / script)], input=json.dumps(event),
                          capture_output=True, text=True, env=base, encoding="utf-8",
                          errors="replace")
    return proc.returncode


def bash(command, cwd, **env):
    event = {"hook_event_name": "PreToolUse", "tool_name": "Bash", "cwd": str(cwd),
             "tool_input": {"command": command}, "agent_type": "verdict"}
    return run("enforce_bash_scope.py", event, env)


def write(path, cwd, **env):
    event = {"hook_event_name": "PreToolUse", "tool_name": "Write", "cwd": str(cwd),
             "tool_input": {"file_path": str(path), "content": "x"}, "agent_type": "verdict"}
    return run("enforce_write_scope.py", event, env)


@pytest.fixture(scope="module")
def parent(tmp_path_factory):
    """`<parent>/repo` is a checkout with a `.qa/`; `<parent>/other` is not in it."""
    top = tmp_path_factory.mktemp("home")
    repo = top / "repo"
    (repo / ".qa").mkdir(parents=True)
    (repo / "src").mkdir()
    (repo / "src" / "app.py").write_text("a = 1\n", encoding="utf-8")
    (top / "other").mkdir()
    subprocess.run(["git", "init", "-q", str(repo)], check=True, capture_output=True)
    return top


# (the solo home, relative to <parent>) — each one at, above or inside the checkout
HOMES = [".", "repo", "repo/src"]


@posix_only
@pytest.mark.parametrize("home", HOMES)
def test_a_home_around_the_checkout_does_not_open_its_code_to_the_shell(parent, home):
    repo = parent / "repo"
    vh = str(parent / home)
    assert bash("echo x > src/app.py", repo, VERDICT_HOME=vh) == 2
    assert bash("rm src/app.py", repo, VERDICT_HOME=vh) == 2
    assert bash("echo x > .qa/notes.md", repo, VERDICT_HOME=vh) == 0


@pytest.mark.parametrize("home", HOMES)
def test_a_home_around_the_checkout_does_not_open_its_code_to_write(parent, home):
    repo = parent / "repo"
    vh = str(parent / home)
    assert write(repo / "src" / "app.py", repo, VERDICT_HOME=vh) == 2
    assert write(repo / ".qa" / "notes.md", repo, VERDICT_HOME=vh) == 0


@posix_only
def test_the_home_still_counts_outside_the_checkout(parent):
    repo = parent / "repo"
    assert bash(f"echo x > {parent / 'other' / 'n.md'}", repo, VERDICT_HOME=str(parent)) == 0
    assert write(parent / "other" / "n.md", repo, VERDICT_HOME=str(parent)) == 0


@posix_only
def test_the_checkout_is_found_from_a_directory_inside_it(parent):
    src = parent / "repo" / "src"
    assert bash("echo x > app.py", src, VERDICT_HOME=str(parent)) == 2
    assert write(src / "app.py", src, VERDICT_HOME=str(parent)) == 2


@posix_only
def test_the_project_directory_names_the_checkout_when_the_cwd_does_not(parent):
    """An event whose `cwd` is outside any checkout still tests the project Claude Code
    was started in."""
    repo = parent / "repo"
    env = {"VERDICT_HOME": str(parent), "CLAUDE_PROJECT_DIR": str(repo)}
    assert bash("echo x > repo/src/app.py", parent, **env) == 2
    assert write(repo / "src" / "app.py", parent, **env) == 2


@posix_only
def test_a_separate_home_is_unchanged(parent, tmp_path):
    repo = parent / "repo"
    vh = tmp_path / "vh"
    vh.mkdir()
    assert bash("echo x > src/app.py", repo, VERDICT_HOME=str(vh)) == 2
    assert bash(f"echo x > {vh / 'n.md'}", repo, VERDICT_HOME=str(vh)) == 0
    assert write(vh / "n.md", repo, VERDICT_HOME=str(vh)) == 0
