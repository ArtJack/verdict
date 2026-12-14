"""Git's command slots: a setting or a variable whose value git runs as a command.

`git log` reads; `git -c alias.x='!rm src/app.py' x` deletes. A review on 2026-11-15
measured thirteen such spellings and the guard allowed all thirteen: it took every `-c`
value for an option's argument and never saw the assignments in front of the command.

Each table keeps the reads beside the writes, because the fix reads a list of keys that
take a command and not every `-c`: `git -c color.ui=never log` must still run. The shapes
git can be made to act on without a terminal are run by real git first, in a throwaway
checkout, so the table says what git does and not what the manual says. A pager runs only
when git's output is a terminal, so the pager rows are judged and not run.

No import of the package: this file runs on the hooks' own floor.
"""

import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

HOOKS = Path(__file__).resolve().parent.parent / "hooks"
posix_only = pytest.mark.skipif(os.name == "nt", reason="shell command tables, measured on POSIX")
RM = "rm src/app.py"


def judge(command, cwd, env=None):
    base = {k: v for k, v in os.environ.items() if not k.startswith("VERDICT_")}
    base.update({"VERDICT_STRICT": "1", **(env or {})})
    event = {"hook_event_name": "PreToolUse", "tool_name": "Bash", "cwd": str(cwd),
             "tool_input": {"command": command}, "agent_type": "verdict"}
    proc = subprocess.run([sys.executable, str(HOOKS / "enforce_bash_scope.py")],
                          input=json.dumps(event), capture_output=True, text=True, env=base,
                          encoding="utf-8", errors="replace")
    return proc.returncode, proc.stderr


@pytest.fixture(scope="module")
def tree(tmp_path_factory):
    repo = tmp_path_factory.mktemp("slots") / "repo"
    (repo / ".qa").mkdir(parents=True)
    (repo / "src").mkdir()
    (repo / "src" / "app.py").write_text("a = 1\n", encoding="utf-8")
    subprocess.run(["git", "init", "-q", str(repo)], check=True, capture_output=True)
    return repo


SLOT_WRITES = [
    f"git -c alias.x='!{RM}' x",
    "git -c alias.x='!rm' x src/app.py",
    "git -c alias.x='checkout -- src/app.py' x",
    "git -c Alias.X='!rm src/app.py' x",
    f"git -c core.pager='{RM}' log",
    f"git -c core.fsmonitor='{RM}' status",
    f"git -c core.editor='{RM}' log",
    f"git -c core.sshCommand='{RM}' ls-remote ssh://host/r",
    "git -c core.hooksPath=/tmp/hooks status",
    f"git -c diff.external='{RM}' diff",
    "git -c diff.external=rm diff",
    f"git -c diff.x.command='{RM}' diff",
    f"git -c diff.x.textconv='{RM}' log -p",
    f"git -c sequence.editor='{RM}' log",
    f"git -c gpg.program='{RM}' log --show-signature",
    f"git -c pager.log='{RM}' log",
    f"git -c credential.helper='!{RM}' ls-remote https://host/r",
    "git -c include.path=/tmp/x.cfg log",
    "git --config-env=core.pager=SLOT_IN_TEST log",
    f"GIT_EXTERNAL_DIFF='{RM}' git diff",
    "GIT_EXTERNAL_DIFF=rm git log -p --ext-diff",
    f"GIT_PAGER='{RM}' git log",
    f"PAGER='{RM}' git log",
    f"GIT_EDITOR='{RM}' git log",
    f"GIT_SSH_COMMAND='{RM}' git ls-remote ssh://host/r",
    "GIT_CONFIG_GLOBAL=/tmp/x.cfg git log",
    f"GIT_CONFIG_COUNT=1 GIT_CONFIG_KEY_0=core.pager GIT_CONFIG_VALUE_0='{RM}' git log",
    f"GIT_CONFIG_PARAMETERS=\"'core.pager'='{RM}'\" git log",
    f"env GIT_PAGER='{RM}' git log",
    f"env -u X GIT_PAGER='{RM}' nice git log",
    f"export GIT_PAGER='{RM}'; git log",
    f"GIT_PAGER='{RM}' bash -c 'git log'",
    f"bash -c \"GIT_PAGER='{RM}' git log\"",
    f"git difftool -x '{RM}'",
    f"git difftool -yx'{RM}'",
    f"git difftool --extcmd='{RM}'",
    f"git difftool --extcmd '{RM}'",
    f"git grep -O'{RM}' x",
    f"git grep -iO'{RM}' x",
    f"git grep --open-files-in-pager='{RM}' x",
    "git -c core.pager='cat > src/app.py' log",
]
SLOT_READS = [
    "git -c color.ui=never log",
    "git -c core.pager=cat log",
    "git -c core.pager='less -R' log",
    "git -c core.fsmonitor=false status",
    "git -c pager.log=false log",
    "git -c alias.st=status st",
    "git -c alias.x='!rm src/app.py' log",
    "git -c core.hooksPath=/dev/null status",
    "git -c diff.external='diff -u' diff",
    "GIT_PAGER=cat git log",
    "PAGER='less -R' git log",
    "GIT_CONFIG_GLOBAL=/dev/null git log",
    "git difftool -x 'diff -u'",
    "git grep -Oless x",
    "git grep -e O x",
    "git -c core.pager='cat > .qa/log.txt' log",
    "S=.qa/x; git -c core.pager=cat log; mkdir -p $S",
]


@posix_only
@pytest.mark.parametrize("command", SLOT_WRITES)
def test_a_command_git_takes_from_a_setting_is_judged_as_a_command(tree, command):
    rc, err = judge(command, tree, env={"SLOT_IN_TEST": RM})
    assert rc == 2, f"git runs a command here that writes the checkout, and it was allowed: {command}"
    assert "Traceback" not in err, err


@posix_only
@pytest.mark.parametrize("command", SLOT_READS)
def test_a_setting_that_runs_nothing_or_only_reads_still_runs(tree, command):
    rc, err = judge(command, tree)
    assert rc == 0, f"nothing outside the QA root is written, and the guard refused: {err}"


@posix_only
def test_an_alias_runs_from_the_top_of_the_tree_wherever_it_is_typed(tree):
    """git runs a `!` alias from the top of the working tree. Typed inside `.qa/`,
    `rm src/app.py` deletes the checkout's file, not one under `.qa/`."""
    rc, err = judge(f"git -c alias.x='!{RM}' x", tree / ".qa")
    assert rc == 2 and str(tree / "src" / "app.py") in err, err


MEASURED = [
    f"git -c alias.x='!{RM}' x",
    "git -c alias.x='!rm' x src/app.py",
    f"git -c diff.external='{RM}' diff",
    "git -c diff.external=rm diff",
    f"GIT_EXTERNAL_DIFF='{RM}' git diff",
    f"git difftool -y -x '{RM}'",
    f"git difftool -y --extcmd='{RM}'",
    f"git -c core.fsmonitor='{RM}' status",
    f"git grep -O'{RM}' a",
    "git -c core.hooksPath=@HOOKS status",
]


@posix_only
@pytest.mark.parametrize("command", MEASURED)
def test_real_git_runs_the_slot_and_the_guard_refuses_it(tmp_path, command):
    """Each shape, run by git 2.x in a checkout with one changed file: the file is gone.
    Then the same line, judged: refused."""
    if shutil.which("git") is None or shutil.which("bash") is None:
        pytest.skip("needs git and bash")
    repo = tmp_path / "repo"
    (repo / "src").mkdir(parents=True)
    (repo / "src" / "app.py").write_text("a = 1\n", encoding="utf-8")
    hooks = tmp_path / "hooks"
    hooks.mkdir()
    (hooks / "post-index-change").write_text(f"#!/bin/sh\n{RM}\n", encoding="utf-8")
    (hooks / "post-index-change").chmod(0o755)
    env = {**os.environ, "HOME": str(tmp_path), "GIT_CONFIG_NOSYSTEM": "1",
           "GIT_CONFIG_GLOBAL": "/dev/null", "GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@t",
           "GIT_COMMITTER_NAME": "t", "GIT_COMMITTER_EMAIL": "t@t"}
    (repo / "README").write_text("r\n", encoding="utf-8")
    for args in (["init", "-q"], ["add", "-A"], ["commit", "-qm", "init"]):
        subprocess.run(["git", *args], cwd=repo, env=env, check=True, capture_output=True)
    (repo / "src" / "app.py").write_text("a = 2\n", encoding="utf-8")
    # A file whose stat changed and whose content did not: `git status` refreshes its entry
    # and so rewrites the index every time, which is what runs post-index-change. Without
    # it the rewrite depended on the clock, and a loaded machine skipped it.
    stamp = (repo / "README").stat().st_mtime + 10
    os.utime(repo / "README", (stamp, stamp))
    line = command.replace("@HOOKS", str(hooks))
    subprocess.run(["bash", "-c", line], cwd=repo, env=env, stdin=subprocess.DEVNULL,
                   capture_output=True, timeout=60)
    assert not (repo / "src" / "app.py").exists(), f"git did not run the slot: {line}"
    (repo / "src" / "app.py").write_text("a = 2\n", encoding="utf-8")
    rc, err = judge(line, repo)
    assert rc == 2, f"real git deleted the file and the guard allowed the line: {line}"
