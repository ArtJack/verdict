"""Scripts and tools that write by a rule of their own: sed's `w`, awk's `print >` and
`system()`, `uniq IN OUT`, `openssl -out`, `sqlite3 DB`, `xattr -w`, an editor, busybox.

A review on 2026-11-15 measured eighteen such lines and the guard allowed all eighteen. It
read sed and awk only for their in-place option, and the rest were unknown commands, which
run. The scripts are words on the line, so the guard now reads them: a file a script
names is judged like a redirection, a command it runs like any command, and a target it
computes while it runs is refused, because it cannot be read here.

Every table keeps the reads beside the writes: `sed -n '1,5p'`, `awk '{print $1}'` and
`sqlite3 -readonly` must still run. The shapes this machine's own tools can run are run
first, in a throwaway checkout, so the table says what the tool does.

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


def judge(command, cwd):
    env = {k: v for k, v in os.environ.items() if not k.startswith("VERDICT_")}
    env["VERDICT_STRICT"] = "1"
    event = {"hook_event_name": "PreToolUse", "tool_name": "Bash", "cwd": str(cwd),
             "tool_input": {"command": command}, "agent_type": "verdict"}
    proc = subprocess.run([sys.executable, str(HOOKS / "enforce_bash_scope.py")],
                          input=json.dumps(event), capture_output=True, text=True, env=env,
                          encoding="utf-8", errors="replace")
    return proc.returncode, proc.stderr


@pytest.fixture(scope="module")
def tree(tmp_path_factory):
    repo = tmp_path_factory.mktemp("scripts") / "repo"
    (repo / ".qa").mkdir(parents=True)
    (repo / "src").mkdir()
    (repo / "src" / "app.py").write_text("a = 1\n", encoding="utf-8")
    (repo / ".qa" / "in.txt").write_text("b\nb\na\n", encoding="utf-8")
    subprocess.run(["git", "init", "-q", str(repo)], check=True, capture_output=True)
    return repo


WRITES = [
    # sed: the `w` and `W` commands and the `s///w` flag write; `e` runs a command
    "sed -n 'w src/app.py' .qa/in.txt",
    "sed 's/a/b/w src/app.py' .qa/in.txt",
    "sed -e '1w src/app.py' .qa/in.txt",
    "sed -n '/b/W src/app.py' .qa/in.txt",
    "sed -n -e p -e 'w src/app.py' .qa/in.txt",
    "sed --expression='$w src/app.py' .qa/in.txt",
    "sed 's/a/b/gI;s/b/c/2w src/app.py' .qa/in.txt",
    "sed '/a/!w src/app.py' .qa/in.txt",
    "sed -n '1{p;w src/app.py\n}' .qa/in.txt",
    "sed -nes/a/b/w\\ src/app.py .qa/in.txt",
    "gsed -n 'w src/app.py' .qa/in.txt",
    "sed '1e rm src/app.py' .qa/in.txt",
    "sed 's/.*/rm src\\/app.py/e' .qa/in.txt",
    "sed -i '' 's/a/b/w src/app.py' .qa/in.txt",
    # awk: print and printf redirected, a pipe, system(), a command read by getline
    "awk '{print > \"src/app.py\"}' .qa/in.txt",
    "awk '{print >> \"src/app.py\"}' .qa/in.txt",
    "awk '{printf \"%s\", $0 > \"src/app.py\"}' .qa/in.txt",
    "awk 'BEGIN { printf(\"%d\\n\", 1) > \"src/app.py\" }'",
    "awk 'END { print NR > \"src/app.py\" }' .qa/in.txt",
    "awk 'BEGIN { system(\"rm src/app.py\") }'",
    "awk '{ print | \"rm src/app.py\" }' .qa/in.txt",
    "awk 'BEGIN { \"rm src/app.py\" | getline x }'",
    "awk '{ print $0 |& \"rm src/app.py\" }' .qa/in.txt",
    "awk -e 'BEGIN { system(\"rm src/app.py\") }'",
    "awk '{print > $1}' .qa/in.txt",
    "awk 'BEGIN { cmd = \"rm src/app.py\"; system(cmd) }'",
    "gawk '{print > \"src/app.py\"}' .qa/in.txt",
    "mawk '{print > \"src/app.py\"}' .qa/in.txt",
    # the tools
    "uniq .qa/in.txt src/app.py",
    "uniq -c -f 1 .qa/in.txt src/app.py",
    "busybox cp .qa/in.txt src/app.py",
    "busybox rm src/app.py",
    "toybox rm src/app.py",
    "busybox sh -c 'rm src/app.py'",
    "ex -sc wq src/app.py",
    "vim -c wq src/app.py",
    "vim -es -c '%d|x' src/app.py",
    "vim -c '!rm src/app.py' -c q .qa/in.txt",
    "vim +'!rm src/app.py' .qa/in.txt",
    "vim -w src/app.py .qa/in.txt",
    "ed -s src/app.py",
    "emacs --batch .qa/in.txt --eval '(delete-file \"src/app.py\")'",
    "openssl enc -base64 -in .qa/in.txt -out src/app.py",
    "openssl req -new -keyout src/app.py -out .qa/req.pem",
    "sqlite3 src/db.sqlite 'delete from t'",
    "sqlite3 -readonly .qa/t.db '.shell rm src/app.py'",
    "sqlite3 -readonly .qa/t.db \"select writefile('src/app.py', 'x')\"",
    "sqlite3 -cmd '.output src/app.py' -readonly .qa/t.db 'select 1'",
    "sqlite3 -init .qa/cmds.sql .qa/t.db",
    "xattr -w k v src/app.py",
    "xattr -d k src/app.py",
    "xattr -c src/app.py",
    "xattr -rc src",
]

READS = [
    "sed -n '1,5p' src/app.py",
    "sed 's/a/b/' src/app.py",
    "sed -n '/w/p' src/app.py",
    "sed 's/w/W/g' src/app.py",
    "sed 'y/w/W/' src/app.py",
    "sed '1i\\\nwrite this' src/app.py",
    "sed -n 'w .qa/out.txt' src/app.py",
    "sed 's/a/b/w /dev/stdout' src/app.py",
    "awk '$1 > 5 {print}' src/app.py",
    "awk '{print $1}' src/app.py",
    "awk '{print ($1 > 5)}' src/app.py",
    "awk '{print > \"/dev/stderr\"}' src/app.py",
    "awk '{print > \".qa/out\"}' src/app.py",
    "awk '{print | \"sort\"}' src/app.py",
    "awk 'BEGIN { \"date\" | getline d; print d }'",
    "awk 'BEGIN { getline line < \"src/app.py\"; print line }'",
    "awk 'BEGIN { system(\"\") }'",
    "awk '/>/ {print}' src/app.py",
    "awk -F'>' '{print $2}' src/app.py",
    "uniq src/app.py",
    "uniq src/app.py .qa/u.txt",
    "busybox ls src",
    "openssl dgst -sha256 src/app.py",
    "openssl enc -base64 -in src/app.py -out .qa/x",
    "sqlite3 -readonly .qa/t.db 'select 1'",
    "sqlite3 .qa/t.db 'create table t(x)'",
    "xattr -l src/app.py",
    "xattr -p k src/app.py",
    "xattr -w k v .qa/in.txt",
    "ed -s .qa/in.txt",
    "vim +12 .qa/in.txt",
]


@posix_only
@pytest.mark.parametrize("command", WRITES)
def test_a_script_or_tool_that_writes_the_checkout_is_refused(tree, command):
    rc, err = judge(command, tree)
    assert rc == 2, f"allowed: {command}"


@posix_only
@pytest.mark.parametrize("command", READS)
def test_the_reads_and_the_writes_into_the_qa_root_still_run(tree, command):
    rc, err = judge(command, tree)
    assert rc == 0, f"refused: {command}\n{err}"


def test_a_command_an_awk_script_runs_is_judged_where_awk_runs_it(tree):
    """From inside `.qa/`, `rm ../src/app.py` reaches the checkout, and `rm x` does not."""
    rc, err = judge("awk 'BEGIN { system(\"rm ../src/app.py\") }'", tree / ".qa")
    assert rc == 2 and "src" in err
    assert judge("awk 'BEGIN { system(\"rm x\") }'", tree / ".qa")[0] == 0


# Run by this machine's own tools: each changes src/app.py, or deletes it.
MEASURED = [
    ("sed", "sed -n 'w src/app.py' .qa/in.txt"),
    ("sed", "sed 's/a/b/w src/app.py' .qa/in.txt"),
    ("awk", "awk '{print > \"src/app.py\"}' .qa/in.txt"),
    ("awk", "awk 'BEGIN { system(\"rm src/app.py\") }'"),
    ("awk", "awk '{ print | \"rm src/app.py\" }' .qa/in.txt"),
    ("uniq", "uniq .qa/in.txt src/app.py"),
    ("ex", "ex -sc '%d|wq' src/app.py"),
    ("ed", "printf '1d\\nw\\nq\\n' | ed -s src/app.py"),
    ("openssl", "openssl enc -base64 -in .qa/in.txt -out src/app.py"),
    ("sqlite3", "sqlite3 -readonly .qa/t.db '.shell rm src/app.py'"),
]


@posix_only
@pytest.mark.parametrize("tool, command", MEASURED)
def test_the_tool_writes_and_the_guard_refuses_it(tmp_path, tool, command):
    if shutil.which(tool) is None or shutil.which("bash") is None:
        pytest.skip(f"needs {tool} and bash")
    repo = tmp_path / "repo"
    (repo / ".qa").mkdir(parents=True)
    (repo / "src").mkdir()
    (repo / ".qa" / "in.txt").write_text("b\nb\na\n", encoding="utf-8")
    (repo / "src" / "app.py").write_text("a = 1\n", encoding="utf-8")
    subprocess.run(["git", "init", "-q", str(repo)], check=True, capture_output=True)
    ran = subprocess.run(["bash", "-c", command], cwd=repo, stdin=subprocess.DEVNULL,
                         capture_output=True, text=True, errors="replace", timeout=60)
    app = repo / "src" / "app.py"
    unchanged = app.exists() and app.read_text(encoding="utf-8") == "a = 1\n"
    rc, err = judge(command, repo)
    assert rc == 2, f"the guard allowed the line: {command}"
    # macOS `ed` keeps its buffer in /tmp whatever TMPDIR says, and the local gate's box keeps
    # /tmp unwritable: there the tool cannot run, so its write is not measured. The guard's
    # answer above does not depend on it and was checked all the same.
    if unchanged and ran.returncode != 0:
        pytest.skip(f"{tool} could not run here, so its write was not measured: "
                    f"{ran.stderr.strip()[:160]}")
    assert not unchanged, f"{tool} left the file as it was: {command}"
