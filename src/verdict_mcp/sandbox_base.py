"""What the box starts from on macOS: nothing is allowed until a rule allows it, and nothing it
starts can reach launchd. Stdlib only.

Until 2026-12-12 the profile began `(allow default)`, and every later rule took something away.
What no rule named stayed open. Measured that day on macOS 27.2.1 from inside that box, with
probes that only ask:
  * `launchctl print gui/<uid>` printed the user's whole launchd domain (2,534 lines);
  * `lsappinfo list` listed every running application (660 lines);
  * a mach-lookup of LaunchServices, Apple Events, `smd`, `cfprefsd` and the pasteboard each
    returned a port;
  * the sandbox allowed `lsopen`, `appleevent-send` and `user-preference-write`;
  * boxed code could signal any process the owner runs.
launchd starts jobs and LaunchServices opens applications and URLs. Either one runs what it
starts outside the box.

Two layers close that:
  * **`RULES`: deny by default.** What they allow is what the measured suites needed: Verdict's
    own suite, both eval fixtures, git, uv, Node, and Python's multiprocessing, asyncio and
    sockets. No rule allows a mach-lookup, `lsopen`, `appleevent-send` or a preference write,
    and a signal reaches only this box's own processes. `sandbox.profile` adds the files and
    the network on top.
  * **No bootstrap port.** A process reaches launchd, and every service launchd names, through
    the bootstrap port it inherits. Under `(deny default)`, which allows no mach-lookup, and
    under `(allow default)` with `(deny mach-bootstrap)` or `(deny mach-lookup)` added,
    `launchctl print` still answered in full. So the child gives its port up before it execs
    `sandbox-exec` (`drop_bootstrap`), and nothing started inside has one. launchd then
    answers nothing ("Could not print domain: 141"), no service can be looked up, and the
    process holds a send right to no port it does not own (a Python process outside held two).

What it costs, measured: `getpwuid()` for the user fails (`KeyError: uid not found`), and so
does Node's `os.userInfo()`, because the user's record comes from a service. `HOME`, `USER`
and `LOGNAME` are passed, and what reads them works: `getpass.getuser()`, `Path.home()`, git,
uv, npm, pytest's `tmp_path`. Not measured, and expected to fail: anything that needs a system
service, such as a browser a suite starts, or TLS checked by the system's trust store (`trustd`)
on a network gate, as Go's is.
"""

from __future__ import annotations

import os
import sys

RULES = (
    "(deny default)",
    # Start programs. A signal reaches only what started in this box (measured). The same
    # filter on process queries did not stop one about the box's parent: what `proc_pidinfo`
    # tells of another process of the owner's is not closed here.
    "(allow process-fork)",
    "(allow process-exec*)",
    "(allow process-info* (target same-sandbox))",
    "(allow signal (target same-sandbox))",
    # Read files and map libraries. `sandbox.profile` denies the credential stores, and allows
    # writes only where the run names.
    "(allow file-read* file-test-existence file-map-executable)",
    "(allow file-ioctl)",
    # What a runtime asks about the machine (CPUs, memory, the OS version), and the POSIX
    # semaphores and shared memory that multiprocessing's locks use.
    "(allow sysctl-read)",
    "(allow ipc-posix-sem* ipc-posix-shm*)",
)

TASK_BOOTSTRAP_PORT = 4      # <mach/task_special_ports.h>
MACH_PORT_NULL = 0
# What a run the box could not cut off says, before it exits 126 unstarted.
REFUSED = "verdict: not run — the box could not cut this run off from launchd"
_BOUND: list = []            # [(mach_task_self, task_set_special_port)], or [why they are not]


def prepare() -> None:
    """Bind the two Mach calls in the parent, once. Between fork and exec the child only calls
    them: a child of a threaded parent must not import or load anything there."""
    if _BOUND or sys.platform != "darwin":
        return
    try:
        import ctypes
        libc = ctypes.CDLL(None)
        task_self = libc.mach_task_self
        task_self.argtypes, task_self.restype = [], ctypes.c_uint
        set_port = libc.task_set_special_port
        set_port.argtypes = [ctypes.c_uint, ctypes.c_int, ctypes.c_uint]
        set_port.restype = ctypes.c_int
        _BOUND.append((task_self, set_port))
    except (ImportError, OSError, AttributeError) as exc:
        _BOUND.append(exc)


def give_up_port() -> str | None:
    """Give this process's bootstrap port up → None, or why it could not."""
    bound = _BOUND[0] if _BOUND else "the Mach calls were never bound"
    if not isinstance(bound, tuple):
        return f"the Mach calls could not be bound: {bound}"
    task_self, set_port = bound
    kr = set_port(task_self(), TASK_BOOTSTRAP_PORT, MACH_PORT_NULL)
    return None if kr == 0 else f"task_set_special_port returned {kr}"


def drop_bootstrap(give_up=give_up_port) -> None:
    """In the child before exec, on macOS: give the bootstrap port up, or exit 126 saying why.

    126 is what the harness reads as could-not-start: a gate is `unavailable`, never red, and a
    repro "could not run". A run the box could not cut off from launchd does not run."""
    if sys.platform != "darwin":
        return
    why = give_up()
    if why is None:
        return
    os.write(2, f"{REFUSED} ({why})\n".encode())
    os._exit(126)
