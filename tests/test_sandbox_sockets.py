"""A unix socket in the box: one a program makes in its own temporary folder, and no other.

The box refused them all until 2026-12-25. Python's `multiprocessing.Manager` and `tsx` each make one in the
temporary folder to talk to their own children, so a suite that uses the first was red in the box alone, and a proof
that runs with the second could not start. A socket that stands elsewhere is a line to a program outside the box:
Docker's daemon, the ssh agent.
"""

import json
import shutil
import socket
import subprocess
import sys
import tempfile
import threading
from pathlib import Path

import pytest

from test_sandbox import MAC_BOX, _repo
from verdict_mcp import sandbox

PROBE = r'''
import json, os, socket, sys, tempfile
socket.setdefaulttimeout(3)
other, tmp = sys.argv[1], tempfile.gettempdir()
out = {}
def t(name, fn):
    try:
        out[name] = fn()
    except OSError as exc:
        out[name] = "denied " + type(exc).__name__
def reach(path):
    c = socket.socket(socket.AF_UNIX); c.connect(path); return c.recv(2).decode()
def own():
    s = socket.socket(socket.AF_UNIX); s.bind(os.path.join(tmp, "a")); s.listen(1)
    c = socket.socket(socket.AF_UNIX); c.connect(os.path.join(tmp, "a")); s.accept()[0].sendall(b"ok"); return c.recv(2).decode()
def linked():
    os.symlink(os.path.dirname(other), os.path.join(tmp, "l")); return reach(os.path.join(tmp, "l", os.path.basename(other)))
def hard():
    os.link(other, os.path.join(tmp, "h")); return reach(os.path.join(tmp, "h"))
def in_the_checkout():
    socket.socket(socket.AF_UNIX).bind("s"); return "ok"
for name, fn in (("own", own), ("another's", lambda: reach(other)), ("another's, by a link", linked),
                 ("another's, by a hard link", hard), ("in the checkout", in_the_checkout)):
    t(name, fn)
print(json.dumps(out))
'''
MANAGER = r'''
import multiprocessing
if __name__ == "__main__":
    with multiprocessing.Manager() as m:
        d = m.dict(); d["a"] = 1; print(dict(d))
'''


@pytest.fixture()
def another():
    """A socket that a program outside the box listens on. The name of one may hold 104 characters and no more, so it
    does not stand in pytest's own folder."""
    folder = Path(tempfile.mkdtemp(prefix="vs-"))
    server = socket.socket(socket.AF_UNIX)
    server.bind(str(folder / "s"))
    server.listen(5)

    def serve():
        while True:
            try:
                server.accept()[0].sendall(b"ok")
            except OSError:
                return
    threading.Thread(target=serve, daemon=True).start()
    yield str(folder / "s")
    server.close()
    shutil.rmtree(folder)


@MAC_BOX
def test_boxed_code_talks_over_a_socket_of_its_own_and_reaches_no_other(tmp_path, another):
    repo = _repo(tmp_path)
    (repo / "probe.py").write_text(PROBE, encoding="utf-8")
    argv, short = [sys.executable, "probe.py", another], Path(tempfile.mkdtemp(prefix="vs-"))
    try:
        free = subprocess.run(argv, cwd=short, env={"TMPDIR": str(short)}, capture_output=True, text=True, timeout=60) \
            if shutil.copy(repo / "probe.py", short) else None
        assert set(json.loads(free.stdout).values()) == {"ok"}, "outside the box each of them works"
    finally:
        shutil.rmtree(short)
    boxed = sandbox.run(argv, cwd=repo, writable=[repo], timeout=60)
    assert boxed.sandbox == "sandbox-exec", boxed.stderr
    seen = json.loads(boxed.stdout)
    assert seen.pop("own") == "ok" and all(said.startswith("denied") for said in seen.values()), seen
    alone = json.loads(sandbox.run(argv, cwd=repo, writable=[repo], loopback=False, timeout=60).stdout)
    assert all(said.startswith("denied") for said in alone.values()), "no loopback, no line at all"


@MAC_BOX
def test_a_suite_that_shares_state_between_its_processes_is_not_red_in_the_box(tmp_path):
    repo = _repo(tmp_path)
    (repo / "shares.py").write_text(MANAGER, encoding="utf-8")
    proc = sandbox.run([sys.executable, "shares.py"], cwd=repo, writable=[repo], timeout=60)
    assert (proc.returncode, proc.stdout.strip()) == (0, "{'a': 1}"), proc.stderr


def test_the_profile_opens_sockets_in_the_folders_it_is_given_and_nowhere_else(tmp_path):
    ask = {"home": tmp_path / "home", "source": {}}
    assert "unix-socket" not in sandbox.profile([tmp_path], **ask)
    text = sandbox.profile([tmp_path], sockets=[tmp_path / "own"], **ask)
    at = f"unix-socket (subpath {sandbox._quote(sandbox._real(tmp_path / 'own'))})"
    assert text.count("unix-socket") == text.count(at) == 3 and text.index("(deny network*)") < text.index(at)
