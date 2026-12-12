"""Shared path predicate for Verdict's scope guards.

A path is inside QA scope when it is the repository's own `.qa/` root (team
mode) or lives under the solo state root — `$VERDICT_HOME`, defaulting to
`~/.claude/verdict` — matching the agent's §0 and the MCP server's project
resolution. Inside the checkout under test only its `.qa/` counts, wherever the
solo root is.
"""

import os
import sys


def utf8_stderr() -> None:
    """Make this process's stderr UTF-8, so its reason survives the trip.

    Every guard explains itself in prose containing an em-dash, and on Windows
    stderr defaults to the console codepage: the byte written is cp1252's 0x97,
    the caller decodes UTF-8, and the explanation is replaced by a decode error
    in a reader thread. A guard whose reason cannot be read is a guard that
    blocks without saying why. Wrapped, because a hook that cannot configure a
    stream must still run — fail-open is the rule everywhere else here too.
    """
    try:
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    except (AttributeError, ValueError, OSError):
        pass


# The names the tester runs under. `verdict` is the agent file's own name — a
# per-repo copy in `.claude/agents/` — and the plugin's is `<plugin>:verdict`.
# `verdict-rc` is what eval/run_eval.py provisions the candidate as, the third
# name eval/usage_census.py counts, and the one tests/test_stop_hook.py fires.
VERDICT_AGENTS = ("verdict", "verdict-rc")
# Where an event may name its agent. Claude Code sends `agent_type` (with
# `agent_id`) in every hook input fired inside a subagent; the other spellings
# are the ones the write guard has read since before that was documented.
AGENT_FIELDS = ("agent_type", "agent_name", "subagent_type", "agent")


def caller_is_verdict(event) -> bool:
    """True when a hook event positively names the Verdict agent as its caller.

    One rule for every hook, because there were two and they disagreed
    (K-D-13): the write guard asked for `verdict` or `<plugin>:verdict`, while
    the Stop hook asked whether the name merely CONTAINED "verdict". So
    `verdict-rc` was the tester to one and a stranger to the other — measured,
    its Write outside the QA root was allowed in a non-strict session — and any
    agent with the word in its name (`verdict-opus-check`, a read-only reviewer
    that never runs the harness) was a tester to the Stop hook. A name is
    matched whole, with or without a plugin prefix, and matched by case.

    An event that names no agent is the user's own session, and is nobody's
    tester: every doubt is a False, because all three hooks fire on every
    session the plugin is enabled in.
    """
    if not isinstance(event, dict):
        return False
    for key in AGENT_FIELDS:
        name = event.get(key)
        if isinstance(name, str) and name.rsplit(":", 1)[-1] in VERDICT_AGENTS:
            return True
    return False


def solo_root() -> str:
    root = os.environ.get("VERDICT_HOME") or "~/.claude/verdict"
    return os.path.realpath(os.path.expanduser(root))


# The checkouts the session tests, noted by each guard from its event before it judges a
# path. A guard runs as one process per event, so this holds one event's answer.
UNDER_TEST = []


def _toplevel(start):
    """The directory at or above `start` that holds `.git`, or None."""
    p = os.path.realpath(os.path.expanduser(start))
    while not os.path.exists(os.path.join(p, ".git")):
        parent = os.path.dirname(p)
        if parent == p:
            return None
        p = parent
    return p


def note_checkout_under_test(event) -> None:
    """Note the checkouts this event's session tests: `$CLAUDE_PROJECT_DIR`, which Claude
    Code sets for every hook, and the event's `cwd`, each walked up to its `.git`.

    Inside them only their own `.qa/` is scope, wherever the solo home is said to be, as
    the harness's `state.misplaced_root` rules for a QA root. `VERDICT_HOME=..` or
    `VERDICT_HOME=.` put the whole checkout under the solo home, and both guards allowed
    a write to any file in it (V-7, the 2026-11-15 probes)."""
    UNDER_TEST.clear()
    cwd = event.get("cwd") if isinstance(event, dict) else None
    for start in (os.environ.get("CLAUDE_PROJECT_DIR"), cwd):
        top = _toplevel(start) if isinstance(start, str) and start else None
        if top and top not in UNDER_TEST:
            UNDER_TEST.append(top)


def is_allowed_path(path: str) -> bool:
    """True when `path` is inside a QA root. Empty paths are allowed — there
    is nothing to judge, and the permission system still applies.

    Resolved with realpath, not abspath: a symlink planted inside a `.qa/`
    directory must not launder a write to wherever it points (VERDICT-F-1,
    found by Verdict reviewing its own repository)."""
    if not path:
        return True
    p = os.path.realpath(os.path.expanduser(path))
    if any(p == top or p.startswith(top + os.sep) for top in UNDER_TEST):
        return _in_team_qa_root(p)      # in the checkout under test: its .qa/ and nothing else
    root = solo_root()
    if p == root or p.startswith(root + os.sep):
        return True
    return _in_team_qa_root(p)


def _in_team_qa_root(p: str) -> bool:
    """True only for `<repo>/.qa/...`, where `<repo>` is a git working tree.

    Any component named `.qa` used to be enough, which let a write to
    `<repo>/src/.qa/x` — a directory sitting inside the code under test —
    pass as QA scope. Team mode means the repository's own committed QA root,
    so the `.qa` must sit directly beside a `.git`. Only the first `.qa`
    component is considered: a nested one deeper in the tree is code, not
    scope.
    """
    parts = p.split(os.sep)
    for i, part in enumerate(parts):
        if part != ".qa":
            continue
        repo = os.sep.join(parts[:i]) or os.sep
        # `.git` is a directory in a normal clone and a file in a linked
        # worktree or submodule; both are real checkouts.
        return os.path.exists(os.path.join(repo, ".git"))
    return False


# Files inside a QA root that only the maintainer may write. The accepted-risk
# ledger is the maintainer's decision about the tester's findings; a tester
# that could write it could accept its own findings' risks and empty its own
# open list. The answers ledger is the maintainer's decision on the tester's
# questions; a tester that could write it could answer its own questions.
# `verdict-accept` and `verdict-answer` write them from outside any session.
MAINTAINER_FILES = ("accepted.json", "answers.json")
# Which pen writes which file, for the guards' messages.
MAINTAINER_PENS = {"accepted.json": "verdict-accept", "answers.json": "verdict-answer"}


def maintainer_pen(path: str) -> str:
    return MAINTAINER_PENS.get(os.path.basename(os.path.realpath(os.path.expanduser(path))),
                               "the maintainer's command")


def is_maintainer_file(path: str) -> bool:
    """True for the maintainer's ledger inside a QA root — the one path in
    scope that the tester is still refused."""
    if not path:
        return False
    p = os.path.realpath(os.path.expanduser(path))
    return os.path.basename(p) in MAINTAINER_FILES and is_allowed_path(p)
