"""The box and launchd (`sandbox_base.py`): boxed code reaches neither launchd nor LaunchServices,
so nothing it asks for can start outside the box.

Measured 2026-12-12 on macOS 27.2.1 from inside the box as it stood, `(allow default)`, by
probes that only ask:
  * `launchctl print gui/<uid>` printed the user's launchd domain;
  * `lsappinfo list` listed every running application;
  * a mach-lookup of LaunchServices, Apple Events, `smd`, `cfprefsd` and the pasteboard each
    returned a port, and the sandbox allowed `lsopen`, `appleevent-send` and
    `user-preference-write`;
  * boxed code could signal a process outside the box.
Each is a test here, and each layer has its own: the rules with the bootstrap port kept, and
the port given up under a profile that allows everything. Nothing here submits, loads or
starts a job, or opens anything: the probes only ask.
"""

import json
import os
import subprocess
import sys

import pytest

from test_sandbox import MAC_BOX, _repo
from verdict_mcp import replay, sandbox, sandbox_base

SERVICES = ("com.apple.coreservices.launchservicesd", "com.apple.lsd.mapdb",
            "com.apple.coreservices.appleevents", "com.apple.xpc.smd",
            "com.apple.cfprefsd.agent", "com.apple.pasteboard.1")

# Asks for each service and frees any port it gets; asks the sandbox about three operations
# without doing them; sends signal 0 (a permission check, nothing is delivered) to its parent.
PROBE = r'''
import ctypes, json, os, sys
libc = ctypes.CDLL(None)
u = ctypes.c_uint
look = libc.bootstrap_look_up
look.argtypes = [u, ctypes.c_char_p, ctypes.POINTER(u)]
libc.mach_task_self.restype = u
port = u.in_dll(libc, "bootstrap_port").value
lookups = {}
for name in sys.argv[1:]:
    got = u(0)
    lookups[name] = look(port, name.encode(), ctypes.byref(got))
    if lookups[name] == 0:
        libc.mach_port_deallocate(libc.mach_task_self(), got)
check = libc.sandbox_check
check.argtypes = [ctypes.c_int, ctypes.c_char_p, ctypes.c_int]
allowed = {op: check(os.getpid(), op.encode(), 0) == 0
           for op in ("lsopen", "appleevent-send", "user-preference-write")}
try:
    os.kill(os.getppid(), 0)
    signal_outside = True
except OSError:
    signal_outside = False
print(json.dumps({"bootstrap_port": port != 0, "lookups": lookups, "allowed": allowed,
                  "signal_outside": signal_outside}))
'''


def _probe(argv, cwd, call=None) -> dict:
    run = call or (lambda a: subprocess.run(a, cwd=cwd, capture_output=True, text=True,
                                            timeout=60))
    proc = run([*argv, *SERVICES])
    assert proc.returncode == 0, proc.stderr
    return json.loads(proc.stdout)


def _domain():
    """A launchd domain this user can print outside the box, or None."""
    for domain in (f"gui/{os.getuid()}", f"user/{os.getuid()}"):
        proc = subprocess.run(["/bin/launchctl", "print", domain], capture_output=True,
                              text=True, timeout=60)
        if proc.returncode == 0 and proc.stdout.strip():
            return domain
    return None


def test_every_profile_starts_from_nothing_allowed(tmp_path):
    text = sandbox.profile([tmp_path], home=tmp_path, source={})
    assert text.startswith("(version 1)(deny default)")
    assert "(allow default)" not in text and "(allow network*)" not in text
    # A gate named for the network gets it back, and nothing else.
    opened = sandbox.profile([tmp_path], network=True, home=tmp_path, source={})
    assert opened.startswith("(version 1)(deny default)") and "(allow network*)" in opened


@MAC_BOX
def test_the_rules_alone_give_no_port_to_launchservices_or_apple_events(tmp_path):
    repo = _repo(tmp_path)
    probe = repo / "probe.py"
    probe.write_text(PROBE, encoding="utf-8")
    outside = _probe([sys.executable, str(probe)], repo)
    reachable = [s for s, kr in outside["lookups"].items() if kr == 0]
    if not reachable:
        pytest.skip("no service answers a lookup here even outside the box: nothing to defend")
    # The profile every run gets, started without `sandbox._call`: the bootstrap port is kept,
    # so only the rules stand between the code and the services.
    text = sandbox.profile([repo], home=tmp_path / "home", source={})
    inside = _probe([sandbox.SANDBOX_EXEC, "-p", text, sys.executable, str(probe)], repo)
    assert inside["bootstrap_port"]
    assert all(inside["lookups"][s] != 0 for s in reachable), inside["lookups"]
    assert not any(inside["allowed"].values()), inside["allowed"]
    assert outside["signal_outside"] and not inside["signal_outside"]


@MAC_BOX
def test_without_its_bootstrap_port_boxed_code_reaches_no_launchd(tmp_path):
    """Under a profile that allows everything, so only the dropped port is tested."""
    domain = _domain()
    if domain is None:
        pytest.skip("launchd prints no domain for this user even outside the box")
    loose = [sandbox.SANDBOX_EXEC, "-p", "(version 1)(allow default)"]

    def call(argv):
        return sandbox._call(argv, cwd=str(tmp_path), env=dict(os.environ), shell=False,
                             timeout=60)
    printed = call([*loose, "/bin/launchctl", "print", domain])
    assert printed.returncode != 0 and printed.stdout == "", printed.stderr
    (tmp_path / "probe.py").write_text(PROBE, encoding="utf-8")
    seen = _probe([*loose, sys.executable, str(tmp_path / "probe.py")], tmp_path, call)
    assert not seen["bootstrap_port"] and all(kr != 0 for kr in seen["lookups"].values())
    # Only a run of sandbox-exec gives its port up: what the box does not wrap keeps it.
    assert call(["/bin/launchctl", "print", domain]).returncode == 0


@MAC_BOX
def test_launchctl_and_lsappinfo_in_the_box_see_nothing(tmp_path):
    """The test the 2026-12-10 audit asked for. `lsappinfo` that cannot reach LaunchServices
    exits 0 and lists nothing (measured), so its output is what is read."""
    repo = _repo(tmp_path)
    domain = _domain()
    if domain is None:
        pytest.skip("launchd prints no domain for this user even outside the box")
    printed = sandbox.run(["/bin/launchctl", "print", domain], cwd=repo, writable=[repo],
                          timeout=60)
    assert printed.sandbox == "sandbox-exec"
    assert printed.returncode != 0 and printed.stdout == "", printed.stderr
    apps = ["/usr/bin/lsappinfo", "list"]
    if subprocess.run(apps, capture_output=True, text=True, timeout=60).stdout.strip():
        listed = sandbox.run(apps, cwd=repo, writable=[repo], timeout=60)
        assert listed.sandbox == "sandbox-exec" and listed.stdout.strip() == ""


@pytest.mark.skipif(sys.platform != "darwin", reason="the bootstrap port is macOS's")
def test_a_run_the_box_cannot_cut_off_from_launchd_does_not_run():
    code = ("from verdict_mcp import sandbox_base\n"
            "sandbox_base.drop_bootstrap(lambda: 'no port today')\n"
            "print('ran')\n")
    proc = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True,
                          timeout=60)
    assert proc.returncode == 126 and "ran" not in proc.stdout
    assert proc.stderr == f"{sandbox_base.REFUSED} (no port today)\n"


# Without a line to launchd the box cannot look the user up: `getpwuid()` fails inside. What
# `getpass.getuser()` reads first, `LOGNAME` and `USER`, is passed, and nothing else of the
# caller's. A name of our own, so a lookup that slipped through could not pass for it.
WHO = "import getpass; print('user=' + getpass.getuser())"


@MAC_BOX
def test_a_gate_in_the_box_knows_its_user_by_the_two_names_passed(tmp_path, monkeypatch):
    repo = _repo(tmp_path)
    monkeypatch.setenv("USER", "verdict-probe")
    monkeypatch.setenv("LOGNAME", "verdict-probe")
    ran = sandbox.run([sys.executable, "-c", WHO], cwd=repo, writable=[repo], timeout=60)
    assert ran.sandbox == "sandbox-exec" and ran.stdout.strip() == "user=verdict-probe", (
        ran.stderr[-400:])


@MAC_BOX
def test_a_model_written_repro_in_the_box_knows_its_user_too(tmp_path, monkeypatch):
    """A model-written repro runs with less than a gate (`replay.replay_one`): until
    2026-12-12 neither name was on its list, so a repro that asked for the user crashed."""
    repo = _repo(tmp_path)
    monkeypatch.setenv("USER", "verdict-probe")
    monkeypatch.setenv("LOGNAME", "verdict-probe")
    finding = {"id": "W-F-1", "repro": {"command": f'{sys.executable} -c "{WHO}"', "cwd": "repo",
                                        "expect": {"exit": 0, "stdout_contains": "user=verdict-probe"},
                                        "origin": "backfill 2026-12-12 (probe)"}}
    scratch, _, _ = replay._fresh_checkout(repo)
    try:
        row = replay.replay_one(finding, repo, scratch, tmp_path, 60, sandbox=replay.sandbox_prefix)
    finally:
        replay._remove_checkout(repo, scratch)
    assert row["result"] == "reproduced", row
