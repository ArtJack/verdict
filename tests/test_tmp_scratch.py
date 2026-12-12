"""The `/tmp/verdict-*` scratch a tester made goes when its run is over (LEG-I4).

Eleven entries, 154 MB, of pricer-eval scratch from 2026-12-09 were still under
`/private/tmp` two days later: the tester makes its copies there and nothing removed them.
A run's own entries are the ones that are new since its session started and that its
transcripts name. Everything else under `/tmp` stays.
"""

import argparse
import json
import os
import shutil
import subprocess
import sys
import uuid
from pathlib import Path

import pytest

from test_runner import HARNESS, RUNNER, write_stub
from verdict_mcp import tmp_scratch

REPO = Path(__file__).resolve().parent.parent


def _tmp_writable() -> bool:
    """Whether this process can make an entry directly under `/tmp`, where the tester makes its
    scratch. The local gate's box keeps `/tmp` unwritable, and there the end-to-end tests that
    make the scratch for real cannot run: they are skipped and say why."""
    if os.name == "nt" or not Path("/tmp").is_dir():
        return False
    probe = Path("/tmp") / f"vrd-probe-{uuid.uuid4().hex[:12]}"
    try:
        probe.mkdir()
    except OSError:
        return False
    probe.rmdir()
    return True


POSIX_TMP = pytest.mark.skipif(not _tmp_writable(),
                               reason="the tester's scratch is a /tmp path, and this process "
                                      "cannot make one there")


def _said(tmp_path, text, name="t.jsonl"):
    path = tmp_path / name
    path.write_text(json.dumps({"type": "assistant", "message": {"content": text}}) + "\n",
                    encoding="utf-8")
    return path


def _entry(root, name, file="probe.py"):
    (root / name).mkdir(parents=True)
    (root / name / file).write_text("x = 1\n", encoding="utf-8")
    return root / name


# ── which entries are the run's own ──

def test_only_a_new_entry_the_transcript_names_is_the_runs_own(tmp_path):
    root = tmp_path / "tmp"
    _entry(root, "verdict-old")
    before = tmp_scratch.snapshot(root)
    for name in ("verdict-new", "verdict-quiet", "other-new"):
        _entry(root, name)
    said = _said(tmp_path, "cp -r . /tmp/verdict-new && cd /tmp/verdict-old; /tmp/other-new")
    assert tmp_scratch.own(before, [said], root) == ["verdict-new"]


def test_a_name_is_read_in_every_spelling_a_transcript_gives_it(tmp_path):
    root = tmp_path / "tmp"
    names = ["verdict-a", "verdict-b", "verdict-c", "verdict-d"]
    for name in names:
        _entry(root, name)
    said = _said(tmp_path, 'ran it in /tmp/verdict-a. Then /private/tmp/verdict-b/src/x.py, '
                           '"/tmp/verdict-c" and /tmp/verdict-d\\nnext')
    assert tmp_scratch.own(set(), [said], root) == names


def test_a_transcript_that_cannot_be_read_names_nothing(tmp_path):
    root = tmp_path / "tmp"
    _entry(root, "verdict-a")
    assert tmp_scratch.own(set(), [tmp_path / "gone.jsonl"], root) == []


def test_a_root_that_cannot_be_listed_holds_nothing():
    assert tmp_scratch.snapshot(Path("/nonexistent-root-for-a-test")) == set()


# ── what happens to them ──

def test_removing_takes_the_entry_and_moving_keeps_it_elsewhere(tmp_path):
    root = tmp_path / "tmp"
    _entry(root, "verdict-a")
    _entry(root, "verdict-b")
    (root / "verdict-f").write_text("a file\n", encoding="utf-8")
    assert tmp_scratch.tidy(["verdict-a", "verdict-f"], root=root) == \
        {"done": ["verdict-a", "verdict-f"], "failed": {}}
    into = tmp_path / "workdir" / "tmp-scratch"
    assert tmp_scratch.tidy(["verdict-b"], into=into, root=root) == \
        {"done": ["verdict-b"], "failed": {}}
    assert sorted(p.name for p in root.iterdir()) == []
    assert (into / "verdict-b" / "probe.py").is_file()


@pytest.mark.skipif(os.name == "nt", reason="symlinks need privileges on Windows")
def test_a_link_is_removed_as_a_link_and_what_it_points_at_stays(tmp_path):
    root = tmp_path / "tmp"
    root.mkdir()
    target = _entry(tmp_path, "checkout")
    (root / "verdict-link").symlink_to(target, target_is_directory=True)
    assert tmp_scratch.tidy(["verdict-link"], root=root)["done"] == ["verdict-link"]
    assert not (root / "verdict-link").is_symlink()
    assert (target / "probe.py").is_file()


def test_an_entry_that_cannot_be_cleared_is_said_by_name(tmp_path):
    root = tmp_path / "tmp"
    _entry(root, "verdict-a")
    blocked = tmp_path / "a-file"
    blocked.write_text("not a directory\n", encoding="utf-8")
    out = tmp_scratch.tidy(["verdict-a"], into=blocked, root=root)
    assert out["done"] == [] and list(out["failed"]) == ["verdict-a"]
    assert (root / "verdict-a" / "probe.py").is_file()


def _session(config, sid, text):
    base = config / "projects" / "-the-repo"
    base.mkdir(parents=True, exist_ok=True)
    _said(base, text, name=f"{sid}.jsonl")


def test_a_finished_run_removes_its_scratch_and_a_lost_one_keeps_it(tmp_path):
    root, config = tmp_path / "tmp", tmp_path / "config"
    before = tmp_scratch.snapshot(root)
    _entry(root, "verdict-a")
    _session(config, "s1", "cp -r . /tmp/verdict-a")
    line = tmp_scratch.after_run(before, ["s1"], config, finished=False, root=root)
    assert line == f"the tester's scratch is kept, because the run wrote no state: " \
                   f"{root / 'verdict-a'}"
    assert (root / "verdict-a").is_dir()
    line = tmp_scratch.after_run(before, ["s1"], config, finished=True, root=root)
    assert line == f"removed the tester's scratch: {root / 'verdict-a'}"
    assert not (root / "verdict-a").exists()
    assert tmp_scratch.after_run(before, ["s1"], config, root=root) is None


@pytest.mark.skipif(os.name == "nt", reason="a mode does not close a directory on Windows")
@pytest.mark.skipif(hasattr(os, "geteuid") and os.geteuid() == 0,
                    reason="root reads a directory whose mode closes it")
def test_transcripts_it_cannot_read_leave_the_scratch_and_say_so(tmp_path):
    """Inside a box that keeps the Claude directory unreadable, the transcript read raised out
    of `verdict-run` after the run had written its state. Without the transcripts no entry can
    be told for the run's own: each stays, and the line says why."""
    root, config = tmp_path / "tmp", tmp_path / "config"
    before = tmp_scratch.snapshot(root)
    _entry(root, "verdict-a")
    _session(config, "s1", "cp -r . /tmp/verdict-a")
    config.chmod(0)
    try:
        line = tmp_scratch.after_run(before, ["s1"], config, finished=True, root=root)
    finally:
        config.chmod(0o700)
    assert line.startswith(f"the tester's scratch under {root} is left as it is: the "
                           "transcripts that name it could not be read ("), line
    assert (root / "verdict-a").is_dir()


# ── end to end: verdict-run and the eval ──

SCRATCH_RUN = f'''
import json, os, subprocess, sys
from pathlib import Path
session = sys.argv[sys.argv.index("--session-id") + 1]
name = "__NAME__"      # the runner passes the tester only the names it allows
work = Path("/tmp") / name
work.mkdir(exist_ok=True)
(work / "probe.py").write_text("x = 1\\n", encoding="utf-8")
quiet = Path("/tmp") / (name + "-quiet")
quiet.mkdir(exist_ok=True)
base = Path(os.environ["CLAUDE_CONFIG_DIR"]) / "projects" / "-the-repo"
base.mkdir(parents=True, exist_ok=True)
said = f"cp -r . /tmp/{{name}} && python /tmp/{{name}}/probe.py; ls /tmp/{{name}}-old"
(base / (session + ".jsonl")).write_text(json.dumps(
    {{"type": "assistant", "message": {{"content": said}}}}) + "\\n", encoding="utf-8")
if __FINALIZE__:
    qa_root = Path(os.environ["VERDICT_HOME"]) / "widget"
    qa_root.mkdir(parents=True, exist_ok=True)
    subprocess.run([sys.executable, r"{HARNESS}", "facts", "--repo", ".", "--qa-root",
                    str(qa_root)], check=True, capture_output=True)
    judgment = {{"verdict": "pass with risks", "release_blockers": [], "not_tested": ["x"],
                "isolation_check": {{"result": "pass"}}, "topic": "scratch", "findings": []}}
    (qa_root / "judgment.json").write_text(json.dumps(judgment), encoding="utf-8")
    subprocess.run([sys.executable, r"{HARNESS}", "finalize", "--qa-root", str(qa_root),
                    "--judgment", str(qa_root / "judgment.json")], check=True,
                   capture_output=True)
print("handoff: pass with risks")
'''


def _run(tmp_path, name, finalize):
    repo = tmp_path / "Widget"
    repo.mkdir()
    for args in (["init", "-qb", "main"], ["config", "user.email", "t@t"],
                 ["config", "user.name", "t"]):
        subprocess.run(["git", *args], cwd=repo, check=True, capture_output=True)
    (repo / "a.py").write_text("x = 1\n", encoding="utf-8")
    subprocess.run(["git", "add", "-A"], cwd=repo, check=True, capture_output=True)
    subprocess.run(["git", "commit", "-qm", "first"], cwd=repo, check=True, capture_output=True)
    body = SCRATCH_RUN.replace("__NAME__", name).replace("__FINALIZE__", str(finalize))
    stub = write_stub(tmp_path, body, name="scratch")
    env = {k: v for k, v in os.environ.items()
           if not k.startswith("VERDICT_") and k not in ("CLAUDE_CODE_SESSION_ID",
                                                         "CLAUDE_CONFIG_DIR")}
    env.update(VERDICT_HOME=str(tmp_path / "home"), CLAUDE_CONFIG_DIR=str(tmp_path / "config"))
    return subprocess.run([sys.executable, str(RUNNER), "--repo", str(repo), "--claude-cmd",
                           str(stub), "--model", "opus"],
                          capture_output=True, text=True, encoding="utf-8", env=env)


@POSIX_TMP
@pytest.mark.parametrize("finalize", [True, False], ids=["finished", "lost"])
def test_verdict_run_clears_the_testers_own_scratch_once_the_run_is_over(tmp_path, finalize):
    name = f"verdict-scratch-test-{uuid.uuid4().hex[:12]}"
    tmp = Path("/tmp")
    _entry(tmp, name + "-old")                  # there before the run, and named by it
    try:
        proc = _run(tmp_path, name, finalize)
        out = proc.stdout + proc.stderr
        assert (tmp / (name + "-old") / "probe.py").is_file(), out
        assert (tmp / (name + "-quiet")).is_dir(), out       # new, but never named
        if finalize:
            assert proc.returncode == 0, out
            assert not (tmp / name).exists(), out
            assert f"verdict-run: removed the tester's scratch: {tmp / name}" in proc.stdout
        else:
            assert (tmp / name / "probe.py").is_file(), out
            assert ("verdict-run: the tester's scratch is kept, because the run wrote no "
                    f"state: {tmp / name}") in proc.stdout, out
    finally:
        for suffix in ("", "-old", "-quiet"):
            shutil.rmtree(tmp / (name + suffix), ignore_errors=True)


FAKE_CLAUDE = '''
import json, os, re, uuid
from pathlib import Path
name = os.environ["SCRATCH_NAME"]
(Path("/tmp") / name).mkdir()
(Path("/tmp") / name / "probe.py").write_text("x = 1\\n", encoding="utf-8")
key = re.sub(r"[^A-Za-z0-9-]", "-", str(Path.cwd().resolve()))
base = Path(os.environ["CLAUDE_CONFIG_DIR"]) / "projects" / key
base.mkdir(parents=True, exist_ok=True)
(base / f"{uuid.uuid4()}.jsonl").write_text(json.dumps(
    {"type": "assistant", "message": {"content": f"cp -r . /tmp/{name}"}}) + "\\n",
    encoding="utf-8")
'''


@POSIX_TMP
def test_an_eval_run_takes_its_testers_scratch_into_its_workdir(tmp_path):
    sys.path.insert(0, str(REPO / "eval"))
    import run_eval  # noqa: PLC0415  (eval/ is not a package)
    name = f"verdict-scratch-test-{uuid.uuid4().hex[:12]}"
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    write_stub(bin_dir, FAKE_CLAUDE, name="claude")
    base_env = {k: v for k, v in os.environ.items()
                if not k.startswith(("VERDICT_", "ANTHROPIC_")) and k != "CLAUDE_CONFIG_DIR"}
    base_env.update(PATH=f"{bin_dir}{os.pathsep}{os.environ['PATH']}",
                    CLAUDE_CONFIG_DIR=str(tmp_path / "config"), SCRATCH_NAME=name)
    args = argparse.Namespace(fixture="pricer", engine="agent", local_model="none",
                              model="opus", timeout_s=120, require_harness=True, keep=False,
                              task_note=None)
    workdir = None
    try:
        _, results, _, workdir = run_eval.run_once(args, run_eval.FIXTURES["pricer"],
                                                   "baseline", base_env)
        assert results.get("tmp_scratch") == {"done": [name], "failed": {}}, results
        assert not (Path("/tmp") / name).exists()
        assert (workdir / "tmp-scratch" / name / "probe.py").is_file()
    finally:
        shutil.rmtree(Path("/tmp") / name, ignore_errors=True)
        if workdir is not None:
            shutil.rmtree(workdir, ignore_errors=True)
