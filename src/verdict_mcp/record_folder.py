"""Which folder a project's record is in, and the one `verdict-run` gave the sessions it started.

`verdict-run` read the folder it was given by name, and the tester it started worked one out from the
checkout (§0 of the agent). `verdict-run webshop --repo …/repo` measured in `$VERDICT_HOME/webshop`
and its tester saved a whole run in `$VERDICT_HOME/repo`; the runner saw no state, said the attempt was
lost, and paid for a second session that saved there as well (2026-12-24). A `.qa/` with no state in it
yet, a path typed from another folder and a relative `$VERDICT_HOME` did the same.

So the folder is worked out here, by the rule in docs/project-key.md, and named to every session a run
starts. A command that would write that run's record anywhere else refuses, and says where it goes. So
does one that would write over the record of another project, which one folder name for two of them did.
"""
from __future__ import annotations

import json
import os
import re
import sys
from itertools import count
from pathlib import Path

try:
    from .project_key import git_says, main_worktree, sanitize
    from .state import _REPO_PATH, home, is_path_like
except ImportError:  # executed as a bare script, or imported by a hook
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from project_key import git_says, main_worktree, sanitize
    from state import _REPO_PATH, home, is_path_like

#: What a run tells its sessions: the checkout it is about, and the folder its record is in.
REPO_ENV, ROOT_ENV = "VERDICT_REPO", "VERDICT_QA_ROOT"
_REPO_REMOTE = re.compile(r"^\*{0,2}Repo-Remote:\*{0,2}\s*`?([^`\s]+)", re.M)
#: The files that make a folder a record: a finished run, or the profile written before the first.
_HOLDS = ("state.json", "profile.md")


# ── whose folder is whose ────────────────────────────────────────────────

def _same(a, b) -> bool:
    """Whether two paths are one folder, there or not."""
    try:
        return os.path.samefile(a, b)
    except OSError:
        return os.path.normcase(os.path.realpath(a)) == os.path.normcase(os.path.realpath(b))


def _is_checkout(folder) -> bool:
    return os.path.exists(os.path.join(folder, ".git"))     # a directory in a clone, a file in a worktree


def _holds_record(folder) -> bool:
    return any((Path(folder) / name).is_file() for name in _HOLDS)


def checkout(folder) -> Path:
    """The top of the checkout a folder is in, which may hold more than the project; outside git, the
    folder itself. Read from the disk: the session hooks ask at the end of every turn."""
    here = Path(folder).expanduser().resolve()
    return next((place for place in (here, *here.parents) if _is_checkout(place)), here)


def _same_repository(a, b) -> bool:
    if _same(checkout(a), checkout(b)):
        return True                                # the usual case, and no question to git
    mains = [main_worktree(folder) or checkout(folder) for folder in (a, b)]
    return _same(*mains)


def _address(url) -> str:
    """A remote's address without the way there: `git@github.com:o/r.git` is `https://github.com/o/r`."""
    text = re.sub(r"^[\w+.-]+://", "", (url or "").strip().replace("\\", "/"))
    text = re.sub(r"^([^/:]+):", r"\1/", re.sub(r"^[^/@]*@", "", text)).rstrip("/").lower()
    return text[:-len(".git")].rstrip("/") if text.endswith(".git") else text


def _origin(repo) -> str | None:
    return _address(git_says(repo, "remote", "get-url", "origin")) or None


def _share_a_commit(a, b) -> bool:
    """Whether one of two repositories holds a commit the other began with. A clone does, and a fork: by their
    origins alone they are two projects. Both ways, since a shallow clone begins in the middle."""
    for here, there in ((a, b), (b, a)):
        first = (git_says(there, "rev-list", "--max-parents=0", "HEAD") or "").split()
        if first and (git_says(here, "rev-list", "--no-walk", "--ignore-missing", *first[:50]) or "").strip():
            return True
    return False


def _whole(written: str) -> Path | None:
    """The folder a profile names, or None when what it says is no whole path. `.` is whatever folder a command
    is typed in: a record that said so was taken for the one of every project that had none."""
    try:
        path = Path(written.strip()).expanduser()
    except RuntimeError:                           # `~name`, and nobody here is called that
        return None
    return path if path.is_absolute() and "\0" not in written else None


def _profile(folder) -> tuple:
    """The repository a record's profile names → (its folder, its remote), None for what it does not say."""
    try:
        text = (Path(folder) / "profile.md").read_text(encoding="utf-8", errors="replace")
    except OSError:
        return None, None
    path, remote = _REPO_PATH.search(text), _REPO_REMOTE.search(text)
    return (_whole(path.group(1)) if path else None), (_address(remote.group(1)) if remote else None)


def anothers(repo, folder: Path) -> Path | None:
    """The checkout a record is about when that is another project than `repo`, or None. A `.qa/` is about the
    checkout it is in, and any other record about the one its profile names. Two are one project when they are
    one repository, have one origin, or have a commit in common."""
    team = folder.name == ".qa" and _is_checkout(folder.parent)
    theirs, remote = (folder.parent, None) if team else _profile(folder)
    if not theirs or not _is_checkout(theirs) or _same_repository(theirs, repo) \
            or (_origin(repo) or "") in (remote, _origin(theirs), _address(str(theirs))):
        return None
    return None if _share_a_commit(theirs, repo) else theirs


# ── the rule, when nobody names a folder ─────────────────────────────────

def own(repo) -> Path:
    """The folder a project's record is in: the `.qa/` of its checkout, else one under the solo home."""
    here = Path(repo).expanduser().resolve()
    for place in (here, checkout(here)):
        if (place / ".qa").is_dir():
            return place / ".qa"
    return _solo(here)


def _solo(here: Path) -> Path:
    """The folder of a project under the solo home: the one of its key, else one whose profile names this
    repository. That one comes first when the key's own folder is about another checkout of the same name."""
    main = Path(main_worktree(here) or here)
    folder = home() / sanitize(main.name)          # project_key.derive_key, with one question to git
    used, names = _holds_record(folder), _profile(folder)[0]
    if used and not (names and _is_checkout(names) and not _same(names, main)):
        return folder
    return _recorded(here, main, moved=not used) or folder


def replaced(folder) -> Path | None:
    """The record under the solo home that a `.qa/` has taken the place of with no run in it yet, or None."""
    folder = Path(folder)
    if folder.name != ".qa" or (folder / "state.json").is_file():
        return None
    was = _solo(folder.parent.resolve())
    return was if (was / "state.json").is_file() and not anothers(folder.parent, was) else None


def older(folder) -> str | None:
    """What to say of such a `.qa/`, or None. Whoever asked for the verdict there was told that there is none,
    when the project's last one was `fail`."""
    if (was := replaced(folder)) is None:
        return None
    try:
        state = json.loads((was / "state.json").read_text(encoding="utf-8"))
        run = f"run {state['run_number']} (`{state['verdict']}`)"
    except (OSError, ValueError, KeyError, TypeError):
        run = "and it cannot be read"
    return (f"The .qa/ in the checkout is the project's record now, with no run in it yet. There is an older one, "
            f"{run}: `verdict-gate {was.name}` reads it. To go on with that one, copy its files into .qa/ before "
            "the next run, or remove .qa/ if nothing is in it")


def key(folder) -> str | None:
    """The project key a folder under the solo home is, or None for any other folder."""
    return Path(folder).name if folder and _same(Path(folder).parent, home()) else None


def _recorded(repo, main, moved: bool) -> Path | None:
    """The record kept under another name than the checkout has now: the one that names its folder, or, when
    the project may have `moved`, the only one with its origin whose own folder is gone. Until it is gone this
    is a second clone, and a gate there is not the project's run."""
    gone = []
    for profile in sorted(home().glob("*/profile.md")):
        path, remote = _profile(profile.parent)
        if path and _same(path, main):
            return profile.parent
        if moved and remote and not (path and os.path.exists(path)):
            gone.append((remote, profile.parent))
    origin = _origin(repo) if gone else None
    left = [folder for remote, folder in gone if remote == origin]
    return left[0] if len(left) == 1 else None


# ── what a command line names ────────────────────────────────────────────

def named(project=None, repo=None) -> tuple:
    """(checkout, project, record folder) for the PROJECT and the `--repo` of a command line. A name is a
    folder under the solo home. A path is a checkout, or a record's folder. With neither, it is the
    checkout the command was typed in."""
    here = Path(repo).expanduser().resolve() if repo else None
    if project and not is_path_like(project):
        folder = home() / project
        return here or Path.cwd(), project, folder if folder.is_dir() else home() / project.lower()
    there = Path(project).expanduser().resolve() if project else here or Path.cwd()
    if project and _is_record(there):
        return here or (there.parent if there.name == ".qa" else Path.cwd()), project, there
    folder = own(there)
    return here or there, (str(folder.parent) if folder.name == ".qa" else folder.name), folder


def _is_record(folder: Path) -> bool:
    """Whether a path is a record's folder. A checkout may hold a `state.json` of its own, and a tester may
    make one under the solo home."""
    if folder.name == ".qa" or not _is_checkout(folder):
        return folder.name == ".qa" or bool(key(folder)) or (folder / "state.json").is_file()
    return bool(key(folder)) and _holds_record(folder)


def wrong(repo, folder, tester=False) -> str | None:
    """Why a run about `repo` is not to be saved in `folder`, or None. `verdict-run` tells its tester
    where to save, so a name typed by mistake is no longer put right by the tester working out another
    folder: it is asked here, before anything is measured or paid for."""
    repo, folder = Path(repo), Path(folder)
    if not repo.is_dir():
        return f"there is no folder {repo}"
    mine = own(repo)
    if theirs := anothers(repo, folder):
        if _same(mine, folder) or anothers(repo, mine):     # the way without a name leads to a refusal too
            free = _free(repo)
            way = f"Give it a record of its own: make the folder {free}, and add {free.name} --repo {repo}"
        else:
            way = f"Add --repo {theirs}, or leave the name out for the record of {repo}"
        return (f"{folder} is the record of {theirs}, and {repo} is another project: its results would be saved "
                f"over that one's. {way}{_or_wrong(folder)}")
    if not folder.is_dir() and (mine / "state.json").is_file() and not anothers(repo, mine):
        return (f"there is no record {folder}, and {repo} has one already: {mine}. Leave the name out to "
                f"use it, or make the folder {folder} first if this project is to have a second one")
    if folder.name == ".qa" and _is_checkout(folder.parent):
        return None                          # where the tester may write, solo home or not
    if tester and home().resolve() not in folder.resolve().parents:
        return (f"{folder} is neither under the solo home nor a checkout's .qa/, so the tester may not write "
                f"its findings there. Type VERDICT_HOME={folder.parent} verdict-run {folder.name}")
    return None


def _free(repo) -> Path:
    """A folder under the solo home that nobody has, for a project whose key is another one's."""
    main = Path(main_worktree(repo) or checkout(repo))
    name = sanitize("-".join(filter(None, (main.parent.name, main.name))))
    names = (name if n == 1 else f"{name}-{n}" for n in count(1))
    return next(home() / free for free in names if not (home() / free).exists())


def taken(who: str, folder, repo) -> str | None:
    """What `who`, about to measure `repo` for the record in `folder`, says instead when that is another
    project's, or None. A tester works the folder out by the project's name, and two may have one."""
    folder = Path(folder)
    if not Path(repo).is_dir() or not (theirs := anothers(repo, folder)):
        return None
    return (f"{who}: refusing the QA root {folder}. It is the record of {theirs}, and {repo} is another project"
            f"{_or_wrong(folder)}. Nothing was written. To keep a record of its own, type this command again with "
            f"--qa-root {_free(repo)}")


def _or_wrong(folder: Path) -> str:
    """What to do when they are one project after all: only a profile can be mistaken about it."""
    return "" if folder.name == ".qa" else f". If the two are one project, correct Repo-Path in {folder / 'profile.md'}"


# ── a session `verdict-run` started ──────────────────────────────────────

def tell(env: dict, repo, folder) -> None:
    """Name the run's checkout and record in the environment of the sessions it starts. A session starts
    in the checkout, where a relative solo home would be another folder."""
    env[REPO_ENV], env[ROOT_ENV] = str(Path(repo).resolve()), str(Path(folder).resolve())
    if env.get("VERDICT_HOME"):
        env["VERDICT_HOME"] = os.path.abspath(os.path.expanduser(env["VERDICT_HOME"]))


def line(repo, folder) -> str:
    """What the launch text adds when the tester would look for its record somewhere else, or ""."""
    return "" if _same(folder, own(repo)) else (
        f"The QA root of this run is {folder}: read the profile and the state there, and save there.")


def told(repo) -> Path | None:
    """The folder this session's run keeps its record in, when `repo` is what the run is about, in any
    worktree. None in a session no run started."""
    about, folder = os.environ.get(REPO_ENV), os.environ.get(ROOT_ENV)
    return Path(folder) if about and folder and _same_repository(about, repo) else None


def refusal(who: str, folder, repo) -> str | None:
    """What `who`, about to write the record of `repo` in `folder`, says instead when this session's run
    keeps it in another one, or None. Another worktree may be measured in a folder of its own, for a
    comparison, but not in the one that would be worked out for it."""
    given = told(repo)
    if given is None or _same(folder, given) or (
            not _same(checkout(repo), checkout(os.environ[REPO_ENV])) and not _same(folder, own(repo))):
        return None
    return (f"{who}: refusing the QA root {folder}. The verdict-run that started this session keeps its "
            "record somewhere else and reads no other folder: a run saved here is lost, and the whole check "
            f"starts again. Nothing was written. Read the profile and the state in {given}, put what you have "
            f"already written there, and type this command again with --qa-root {given}")
