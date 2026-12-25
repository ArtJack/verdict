"""The run marker, `<qa-root>/run-in-progress.json`: which run holds this QA root.

`verdict-facts` stakes it before the gates start and `verdict-finalize` takes it away, so a run
that died leaves one behind, and the next run reads what it was.

Every worktree of a repository shares one solo root, so two live runs can meet there too. There
is no lock, on purpose: a run that died would hold it all night. So the second one is let in, and
the first is told when it comes back (`another_run`). Until 2026-12-22 nobody was told: the second
`verdict-facts` moved the first run's finding files away and replaced `facts.json`, and the first
`verdict-finalize` then signed its verdict on the second one's commit, with no findings.
"""
from __future__ import annotations

import json
import os
import sys
import uuid
from datetime import datetime, timezone
from pathlib import Path

try:
    from . import clock
    from .filed import set_aside
    from .harness_common import _git, _read_json, _session_identity
except ImportError:  # executed as a bare script
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import clock
    from filed import set_aside
    from harness_common import _git, _read_json, _session_identity

MARKER = "run-in-progress.json"
#: `verdict-run` names its own run in every session it starts, a second attempt included.
LAUNCH_ENV = "VERDICT_LAUNCH"
# A run marker at the same commit, this recent, is a retry rather than a night
# that was lost. Generous: a mistyped gate command and a re-run can straddle a
# long investigation.
RETRY_WINDOW_HOURS = 6
# Nobody is still at work on what was measured longer ago than this.
AT_WORK_HOURS = 24


def parse_time(value):
    try:
        return datetime.strptime(str(value), "%Y-%m-%dT%H:%M:%SZ").replace(tzinfo=timezone.utc)
    except (ValueError, TypeError):
        return None


def age_hours(marker: dict | None, now=None) -> float | None:
    """How long ago a marker was staked, or None when it does not say."""
    started = parse_time((marker or {}).get("started_utc"))
    return ((now or clock.now()) - started).total_seconds() / 3600 if started else None


def _identity(record: dict) -> str | None:
    """Which run a marker belongs to, as far as it says: one `verdict-run` is one run however many
    sessions it starts, and outside one a Claude Code session is."""
    return record.get("launch") or record.get("session_id")


_WHOSE = ("session_id", "entrypoint", "launch", "engine", "over")   # what a marker says of its run alone


def _me() -> dict:
    launch = os.environ.get(LAUNCH_ENV)
    return {**_session_identity(), **({"launch": launch} if launch else {})}


def mine(marker) -> bool:
    """Whether `marker` names the run this process belongs to, or neither says which run it is."""
    return _identity(marker or {}) == _identity(_me())


def staked_by_me(marker) -> bool:
    """Whether the run this process belongs to staked `marker`. Not when nothing says which run that is."""
    return bool(_identity(_me())) and mine(marker)


def own_retry(marker: dict | None, sha, now=None, engine: str | None = None) -> bool:
    """Whether the marker a run found is its own earlier attempt at this commit: the same
    `verdict-run` or session (or, on both sides, none that says so), or the same engine. Two
    sessions on one commit are two runs, and the second used to take the first one's finding files
    for its own. An engine is known by its name: its marker carries no session."""
    age = age_hours(marker, now)
    return bool(marker) and marker.get("git_sha") == sha and sha is not None \
        and age is not None and age <= RETRY_WINDOW_HOURS \
        and marker.get("engine") == engine \
        and (engine is not None or mine(marker))


def _worktree(folder=None) -> str | None:
    """The checkout a folder is in, this process's own by default: None outside one, or when the
    folder is gone."""
    try:
        return _git(["rev-parse", "--show-toplevel"], folder or Path.cwd())
    except OSError:
        return None


def _entry(marker: dict) -> dict:
    """A run as the ones after it remember it: who, the checkout the command was typed in, the one
    it measured, and when."""
    return {"who": _identity(marker), "in": marker.get("started_in"),
            "checkout": marker.get("checkout") or marker.get("repo"), "started_utc": marker.get("started_utc")}


def _earlier(held, facts: dict | None, marker: dict) -> dict:
    """`{"over": [...]}` for `marker`: the runs that measured another checkout in this QA root in the
    day before it. `held` is the marker it replaces; with none there the last run has finished, and
    the measurement still says whose it was and who was at work when it started.

    Testers that one session started share its id, so where each one was is all that tells them
    apart. The marker remembered a single folder first and then a list of folders, and a tester
    signed another one's commit whenever the list was lost: the other looked at its facts again,
    finished before a third one started, or was typed in the same folder (2026-12-22)."""
    last = held if isinstance(held, dict) and held else (facts or {}).get("staked") or {}
    own, kept = _entry(marker), {}
    for run in [*(last.get("over") or []), {**_entry(last), **({} if held else {"finished": True})}]:
        if not isinstance(run, dict) or not run.get("who") or (age_hours(run) or 0) > AT_WORK_HOURS \
                or (run["who"], run.get("checkout")) == (own["who"], own["checkout"]):
            continue                         # nobody's any more, or one's own, tried again
        kept[run["who"], run.get("in"), run.get("checkout")] = run
    return {"over": list(kept.values())} if kept else {}


def stake(qa_root: Path, repo: Path, sha, archived: dict | None = None,
          engine: str | None = None) -> dict:
    """Write this run's marker → the marker, which `sign` copies into the measurement."""
    held, facts = (_read_json(Path(qa_root) / name) for name in (MARKER, "facts.json"))
    marker = {
        "run_id": uuid.uuid4().hex[:12], "started_utc": clock.stamp(), "repo": str(repo),
        # The commit is what separates "my own retry" from "last night died".
        "git_sha": sha,
        # Which session staked this claim, when the CLI says. It is what lets the
        # stop hook tell "the run this agent started and never finalized" from a
        # marker somebody else's night left behind, and what lets finalize find this
        # run's own transcript. Absent outside Claude Code, where the checkout the
        # command was typed in is the next best thing.
        **({"engine": engine} if engine else _me()),
        "started_in": _worktree(), "checkout": _worktree(repo) or str(repo),
        **({"moved_aside": archived["to"]} if archived and archived.get("to") else {})}
    marker.update(_earlier(held, facts, marker))
    write(qa_root, marker)
    return marker


def sign(facts: dict, marker: dict) -> None:
    """Say in the measurement whose it is. The marker alone could not: a night that measured, had
    no judge and took its marker away left its facts.json behind, and the tester it had
    interrupted signed them (2026-12-22)."""
    facts["run_id"], facts["staked"] = marker["run_id"], marker


def write(qa_root: Path, marker: dict) -> None:
    (Path(qa_root) / MARKER).write_text(json.dumps(marker, indent=2) + "\n", encoding="utf-8")


def restake(qa_root: Path, facts: dict, claim: bool) -> None:
    """Take over the measurement in this QA root for this run: `verdict-run`'s own, or one that is
    fresh enough. The stop hook and finalize's bill read the session from the marker, which is
    written when one is there, or when `claim` says a run is starting."""
    held, me = _read_json(Path(qa_root) / MARKER) or {}, _me()
    if held.get("run_id") and facts.get("run_id") and held["run_id"] != facts["run_id"] \
            and (held.get("engine") or _identity(held) != _identity(me)):
        return                               # another run is measuring here now: its marker stays
    was = {**(facts.get("staked") or {}), **held}
    marker = {**{k: v for k, v in was.items() if k not in _WHOSE}, **me, "started_in": _worktree(),
              "run_id": facts.get("run_id") or held.get("run_id")}
    marker.update(_earlier(held or facts.get("staked"), facts, marker))
    if engine := was.get("engine"):
        # The local tier measured this and will not finish it. A tester's own finalize was refused
        # for the engine's name, and the way out it was given moved the tester's findings away. What
        # the engine had filed is no tester's word: it goes where a dead run's findings go.
        if moved := set_aside(qa_root, engine, was):
            facts["findings_archived"], marker["moved_aside"] = moved, moved["to"]
        last = facts.get("last_run") if isinstance(facts.get("last_run"), dict) else {}
        for key in ("engine", "local", "model"):
            last.pop(key, None)
        if os.environ.get("VERDICT_MODEL"):
            last["model"] = os.environ["VERDICT_MODEL"]
    if claim or held:
        write(qa_root, marker)
    facts["staked"] = marker
    (Path(qa_root) / "facts.json").write_text(json.dumps(facts, indent=2) + "\n", encoding="utf-8")


def _elsewhere(there) -> str | None:
    """The other worktree of the same repository this process stands in, or None."""
    here = _worktree()
    if not here or not there or os.path.realpath(here) == os.path.realpath(there):
        return None
    shared = [_git(["rev-parse", "--path-format=absolute", "--git-common-dir"], d) for d in (here, there)]
    return here if shared[0] and shared[0] == shared[1] else None


def _same(a, b) -> bool:
    return bool(a and b) and os.path.realpath(a) == os.path.realpath(b)


def _why_not_mine(marker: dict) -> str | None:
    """Why this process's run did not take the measurement `marker` signs, or None."""
    me, theirs = _identity(_me()), _identity(marker)
    if me and me != theirs:
        who = ("another verdict-run" if marker.get("launch") else "another Claude Code session"
               if theirs else "a run outside this Claude Code session")
        return f"{who} measured this QA root after this one did"
    if not me and (elsewhere := _elsewhere(marker.get("started_in"))):
        return f"this QA root was last measured from {marker['started_in']}, and this is {elsewhere}"
    return None


def _not_shown(marker: dict) -> str | None:
    """Why it does not show that this is the run `marker` signs for, when other testers of the same
    session have measured in this QA root, or None. It shows in the checkout that was measured, and
    in the folder it was measured from while nobody else still at work was typed there. One who has
    finished, and finalizes again, is known by its own place only."""
    me, here = _identity(_me()), _worktree()
    others = [run for run in marker.get("over") or [] if isinstance(run, dict) and me and run.get("who") == me]
    working = [run for run in others if not run.get("finished")]
    if _same(here, _entry(marker)["checkout"]) or (
            _same(here, marker.get("started_in")) and not any(_same(run.get("in"), here) for run in working)):
        return None
    if working or any(_same(place, here) for run in others for place in (run.get("in"), run.get("checkout"))):
        return "another tester of this session has measured in this QA root, and nothing says which of you this is"
    return None


def overtaken(qa_root: Path, facts: dict, engine: str) -> str | None:
    """Whether another run has taken this QA root since `engine` measured `facts` in it, and why.
    An engine asks before it writes: its finding files and its judgment.json would land in the
    other run's, and a tester who had written `fail` signed the night's `pass with risks`
    (2026-12-22)."""
    root, mine = Path(qa_root), facts.get("run_id")
    held = _read_json(root / MARKER) or {}
    if held.get("run_id") == mine and held.get("engine") == engine:
        return None              # a tester may take the measurement over, and it keeps its run id
    return another_run(root, _read_json(root / "facts.json") or {}, engine=engine, run_id=mine)


def another_run(qa_root: Path, facts: dict, engine: str | None = None,
                run_id: str | None = None) -> str | None:
    """Why the measurement in this QA root is not this run's, or None when nothing says so.

    `engine` is who asks: `verdict-local` finalizes in the process that measured, so it also
    knows its own `run_id`."""
    marker = _read_json(Path(qa_root) / MARKER)
    if not isinstance(marker, dict) or not marker:
        marker = facts.get("staked")        # taken away since: the measurement says whose it was
    if not isinstance(marker, dict) or not marker:
        return None
    way = "`verdict-facts --reuse-if-fresh` takes it over"
    if (marker.get("run_id") and facts.get("run_id") and marker["run_id"] != facts["run_id"]) \
            or (run_id and facts.get("run_id") != run_id):
        why = "facts.json is not the measurement of the run that holds this QA root"
    elif marker.get("engine") != engine:
        why = f"{marker.get('engine') or 'a tester'} measured this QA root after this run did"
    elif engine:
        return None
    elif not (why := _why_not_mine(marker)):
        if not (why := _not_shown(marker)):
            return None
        way = f"type this command in {_entry(marker)['checkout']}"
    moved = marker.get("moved_aside")
    return (f"{why}. It holds commit {str(marker.get('git_sha') or '?')[:7]} of {marker.get('repo')}, "
            f"started {marker.get('started_utc')}. If that measurement is this run's own, taken from "
            f"somewhere else, {way}. If it is not, two runs "
            "share this record, and only one can write it at a time: when that run has finished, "
            "run verdict-facts again where your code is, "
            + (f"copy your finding files back from {Path(qa_root) / moved} under the ids it gives, "
               if moved else "")
            + "and finalize then")
