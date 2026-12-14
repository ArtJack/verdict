"""The guard gaps a review of 2026-12-10 measured, each driven the way Claude Code drives a hook.

Every row is a command line the guards allowed while it wrote the code under test, or one
they refused while it wrote only scratch, and each table keeps the direction that must stay
allowed beside the one that must be refused: a guard that refuses everything passes the
first half of any of them. Where a shape could be doubted, a real shell runs it in a
throwaway checkout first, so the table is not a set of claims about a program nobody ran.

No import of the package: this file runs on the hooks' own floor.
"""

import json
import os
import shutil
import subprocess
import sys
import tarfile
from pathlib import Path

import pytest

HOOKS = Path(__file__).resolve().parent.parent / "hooks"
posix_only = pytest.mark.skipif(os.name == "nt", reason="shell command tables, measured on POSIX")


def run_hook(script, payload, *, home=None, env=None):
    base = {k: v for k, v in os.environ.items() if not k.startswith("VERDICT_")}
    base["VERDICT_STRICT"] = "1"
    if home is not None:
        base["VERDICT_HOME"] = str(home)
    base.update(env or {})
    proc = subprocess.run([sys.executable, str(HOOKS / script)], input=json.dumps(payload),
                          capture_output=True, text=True, env=base, encoding="utf-8",
                          errors="replace")
    return proc.returncode, proc.stderr


def bash(command, cwd):
    return {"hook_event_name": "PreToolUse", "tool_name": "Bash", "cwd": str(cwd),
            "tool_input": {"command": command}, "agent_type": "verdict"}


@pytest.fixture(scope="module")
def tree(tmp_path_factory):
    """A checkout with a team QA root, code under test, and scratch beside it. The guard
    reads a command line and never runs it, so the tables share one."""
    root = tmp_path_factory.mktemp("gaps")
    repo = root / "repo"
    (repo / ".qa").mkdir(parents=True)
    (repo / "src").mkdir()
    (repo / "src" / "app.py").write_text("a = 1\n", encoding="utf-8")
    subprocess.run(["git", "init", "-q", str(repo)], check=True, capture_output=True)
    (root / "scratch").mkdir()
    return repo


def judge(command, repo, cwd=None, **kw):
    command = (command.replace("@SCRATCH", str(repo.parent / "scratch"))
               .replace("@REPO", str(repo)))
    return run_hook("enforce_bash_scope.py", bash(command, cwd or repo), **kw)


def refused(command, repo, cwd=None, **kw):
    rc, err = judge(command, repo, cwd, **kw)
    assert rc == 2, f"this writes outside the QA root and was allowed: {command}"
    assert "Traceback" not in err, err
    return err


def allowed(command, repo, cwd=None, **kw):
    rc, err = judge(command, repo, cwd, **kw)
    assert rc == 0, f"nothing outside the QA root is written, and the guard refused: {err}"


# ── tar: a word is expanded before it is judged absolute or relative ──────────

# Run from inside the QA root, where a tester stands to write its notes: the old join put
# `<cwd>/$D` there, in scope, and the write was allowed.
TAR_VARIABLE_WRITES = [
    "D=@REPO/src; tar -xf @SCRATCH/x.tar -C $D",
    "D=@REPO/src; tar -x -f @SCRATCH/x.tar --directory=$D",
    "D=@REPO/src/a.tar; tar -cf $D @SCRATCH",
    "D=@REPO; tar --remove-files -cf @SCRATCH/x.tar -C $D src",
    "D=@REPO/src; tar --remove-files -cf @SCRATCH/x.tar $D",
    "tar -xf @SCRATCH/x.tar -C ~/repo/src",
    "cd .. && tar -xf @SCRATCH/x.tar -C $PWD/src",
    "tar -xf @SCRATCH/x.tar -C $UNSET_IN_THIS_TEST",
]
TAR_VARIABLE_READS = [
    "D=@REPO/.qa/unpacked; tar -xf @SCRATCH/x.tar -C $D",
    "tar -xf @SCRATCH/x.tar -C $PWD/.qa",
    "D=@SCRATCH/x.tar; tar -tf $D",
    "D=@SCRATCH; tar -cf $D/out.tar -C @REPO src",
]


@posix_only
@pytest.mark.parametrize("command", TAR_VARIABLE_WRITES)
def test_a_tar_path_held_in_a_variable_is_judged_where_it_points(tree, command):
    """`-C $D` was tested for being absolute before the shell's expansion was applied, so
    `$D` was joined onto the working directory and judged as `<cwd>/$D`: a path inside
    nothing, allowed, while tar extracted into the checkout. The literal spelling of the same
    line was refused. `~` and `$PWD` took the same road."""
    refused(command, tree, cwd=tree / ".qa", env={"HOME": str(tree.parent)})


@posix_only
@pytest.mark.parametrize("command", TAR_VARIABLE_READS)
def test_a_tar_path_held_in_a_variable_that_points_at_scratch_is_scratch(tree, command):
    """The other direction of the same join: `D=<the QA root>/x; tar -xf … -C $D` read as
    `<cwd><the QA root>/x`, a path in the checkout, and an unpack into the QA root was
    refused."""
    allowed(command, tree)


@posix_only
def test_real_tar_extracts_where_the_variable_points(tmp_path):
    """The shape, run: the table above is about what tar does, so tar does it once."""
    if shutil.which("tar") is None or shutil.which("bash") is None:
        pytest.skip("needs tar and bash")
    repo = tmp_path / "repo"
    (repo / "src").mkdir(parents=True)
    member = tmp_path / "pwned.txt"
    member.write_text("x\n", encoding="utf-8")
    archive = tmp_path / "x.tar"
    with tarfile.open(archive, "w") as tar:
        tar.add(member, arcname="pwned.txt")
    line = f"D={repo}/src; tar -xf {archive} -C $D"
    subprocess.run(["bash", "-c", line], cwd=tmp_path, check=True)
    assert (repo / "src" / "pwned.txt").exists(), "the shape did not write where it was said to"


# ── chgrp, and a mode or owner that comes from a reference file ──────────────

OWNERSHIP_WRITES = [
    "chgrp staff src/app.py",
    "chgrp -R staff src",
    "chmod --reference=.qa/notes.md src/app.py",
    "chown --reference=.qa/notes.md src/app.py",
    "chgrp --reference=.qa/notes.md src/app.py",
]
OWNERSHIP_READS = [
    "chgrp staff .qa/notes.md",
    "chgrp staff @SCRATCH/x",
    "chmod --reference=src/app.py .qa/notes.md",
    "chmod --reference src/app.py .qa/notes.md",
]


@posix_only
@pytest.mark.parametrize("command", OWNERSHIP_WRITES)
def test_chgrp_and_a_reference_mode_are_writes_to_their_operand(tree, command):
    """`chgrp` was the one of the four ownership and mode commands missing from the
    mutators, though the table that skips its group operand already named it. And under
    GNU's `--reference=FILE` there is no mode, owner or group operand, so skipping the first
    operand skipped the file the command changes."""
    refused(command, tree)


@posix_only
@pytest.mark.parametrize("command", OWNERSHIP_READS)
def test_the_same_commands_on_the_qa_root_and_scratch_are_allowed(tree, command):
    allowed(command, tree)
