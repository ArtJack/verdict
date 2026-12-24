"""What both harness commands share: running a command and git, reading and writing the
QA root's JSON files, which QA root a run writes, and who is running it.

Split out of harness.py by the structure pass (2026-11-15) as a pure move: every block below
is byte-identical to what it was there, and harness.py imports back what its callers use.
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

try:
    from .project_key import derive_key
    from .state import home as state_home
    from .usage import ENTRYPOINT_ENV, SESSION_ENV
    from .gitenv import git_env
except ImportError:  # executed as a bare script
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from project_key import derive_key
    from state import home as state_home
    from usage import ENTRYPOINT_ENV, SESSION_ENV
    from gitenv import git_env


def _run(cmd, cwd=None, shell=False, env=None):
    return subprocess.run(cmd, cwd=cwd, shell=shell, capture_output=True, text=True, env=env)


def _git(args, repo):
    proc = _run(["git", "-C", str(repo), *args], env=git_env())
    return proc.stdout.strip() if proc.returncode == 0 else None


def range_problem(sha_range, repo) -> str | None:
    """Why a gate over `BASE..HEAD` would judge something other than what was asked, or None.

    Asked before anything is measured, because a range nobody can read looks exactly like a
    range with nothing in it: `verdict-local` answered `pass` for a commit that does not exist,
    `verdict-facts` dropped a base missing from a shallow clone and ran a first baseline, and
    `--range main..feature` with main checked out ran main's green suite under the feature's
    name (2026-12-22)."""
    text = str(sha_range)
    base, dots, end = text.partition("..")
    if not dots:
        return f"the range {text!r} is not BASE..HEAD"
    ends = [name or "HEAD" for name in (base, end.lstrip("."))]
    found = [_git(["rev-parse", "--verify", "--quiet", f"{name}^{{commit}}"], repo) for name in ends]
    missing = [name for name, sha in zip(ends, found) if not sha]
    if missing:
        return (f"the range {text} cannot be read: no commit {', '.join(missing)} here. A shallow "
                "clone holds only the last ones; fetch the rest (`git fetch --unshallow`)")
    head = _git(["rev-parse", "HEAD"], repo) or ""
    if found[1] != head and _git(["merge-base", "--is-ancestor", found[1], head], repo) is None:
        return (f"the range {text} ends at {found[1][:7]}, which is not in the code checked out here "
                f"(HEAD is {head[:7]}), so the suite would run on other code. Check that commit out, "
                "or run from its worktree")
    if found[1] not in (found[0], head) and _git(["merge-base", "--is-ancestor", found[1], found[0]], repo) is not None:
        return (f"the range {text} names no commit: {ends[0]} already holds {ends[1]}. The commit the "
                f"change started from comes first, so the other way round it is {ends[1]}..{ends[0]}")
    return None


#: What a range that holds no commit is measured as. git's diff of one is the base's later work the
#: other way round: files the branch never touched, read as its change.
NO_CHANGE = "HEAD..HEAD"


def empty_range(sha_range, repo) -> str:
    """What to say of a readable range that holds no commit, or "". `main..HEAD` is one on a branch that
    main has taken in and moved past: refused as typed the wrong way round, a nightly over that branch
    stopped until its next commit (VERDICT-F-102). Who asks measures it as `NO_CHANGE`."""
    base, _, end = str(sha_range).partition("..")
    base, end = base or "HEAD", end.lstrip(".") or "HEAD"
    if _git(["merge-base", "--is-ancestor", end, base], repo) is None:
        return ""
    return (f"the range {sha_range} holds no commit, because {base} already has everything {end} does: "
            "the gates run, and no change is judged")


def folder_of(repo: Path) -> str:
    """The folder of its repository a project is, "" for one that is all of it."""
    try:
        return _git(["rev-parse", "--show-prefix"], repo) or ""
    except OSError:                      # no such folder, or no git
        return ""


def in_checkout(repo: Path, checkout: Path) -> Path:
    """Where the project stands in another checkout of its repository, which may hold more than it:
    asked at the checkout's top, no test of a project in a folder was ever found."""
    return Path(checkout) / folder_of(repo)


def _chosen(rec) -> bool:
    """Was the test somebody's choice, or a mention?

    `explicit` is the tester's own citation and `added_this_run` is the
    collector seeing the test for the first time — what a fix's regression
    test looks like. A `first_cited` pick is a pytest id that happened to be
    quoted in the finding's prose, which can be another finding's test
    entirely: run 12 verified F-26 against an id quoted from F-50's evidence.
    `verify_findings` no longer runs such a pick at all (VERDICT-F-26), so its
    own records never carry one; this guard remains for a record that arrives
    another way — a facts.json edited by hand is still read as facts — and a
    confirmed row is a permanent grade (VERDICT-F-72).
    """
    return isinstance(rec, dict) and rec.get("selected_by") in ("explicit", "added_this_run")


def _atomic_write(path: Path, text: str) -> None:
    """Write via a temp file and `os.replace`, which is atomic on POSIX and
    Windows alike. Nothing here is large enough for the extra copy to matter,
    and a torn state.json costs a run at best. A write that fails takes its temp
    file with it, so nothing half-written is left in the QA root."""
    tmp = path.with_name(path.name + ".tmp")
    try:
        tmp.write_text(text, encoding="utf-8")
        os.replace(tmp, path)
    except OSError:
        try:
            tmp.unlink()
        except OSError:
            pass
        raise


def _read_json(path: Path):
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None


def _resolve_root(repo: Path, explicit: str | None) -> Path:
    if explicit:
        return Path(explicit).expanduser().resolve()
    team = repo / ".qa"
    if team.is_dir():
        return team
    home = state_home()  # one spelling of the default, in state.py
    return home / derive_key(repo)[0]


# The tier-2 rows of this run's hygiene scan, beside facts.json rather than in it.
HYGIENE_ITEMS_FILE = "hygiene-items.json"


# The junk ledger's rows, beside state.json rather than in it (write_state).
HYGIENE_LEDGER_FILE = "hygiene-ledger.json"


def _session_identity() -> dict:
    """`{session_id, entrypoint}` as far as the environment says, never a guess."""
    out = {}
    for key, name in (("session_id", SESSION_ENV), ("entrypoint", ENTRYPOINT_ENV)):
        value = os.environ.get(name)
        if value:
            out[key] = value
    return out
