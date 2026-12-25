"""Which folder a project's record is in, and the one `verdict-run` gave the sessions it started.

`verdict-run` read the folder it was given by name, and the tester it started worked one out from the
checkout (§0 of the agent). `verdict-run webshop --repo …/repo` measured in `$VERDICT_HOME/webshop`
and its tester saved a whole run in `$VERDICT_HOME/repo`; the runner saw no state, said the attempt was
lost, and paid for a second session that saved there as well (2026-12-24). A `.qa/` with no state in it
yet, a path typed from another folder and a relative `$VERDICT_HOME` did the same.

So the folder is worked out here, by the rule in docs/project-key.md, and named to every session a run
starts. A command that would write that run's record anywhere else refuses, and says where it goes.
"""
from __future__ import annotations

import os
import re
import sys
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


# ── whose folder is whose ────────────────────────────────────────────────

def _same(a, b) -> bool:
    """Whether two paths are one folder, there or not."""
    try:
        return os.path.samefile(a, b)
    except OSError:
        return os.path.normcase(os.path.realpath(a)) == os.path.normcase(os.path.realpath(b))


def _is_checkout(folder) -> bool:
    return (Path(folder) / ".git").exists()        # a directory in a clone, a file in a worktree


def checkout(folder) -> Path:
    """The top of the checkout a folder is in, which may hold more than the project; outside git, the
    folder itself. Read from the disk: the session hooks ask at the end of every turn."""
    here = Path(folder).expanduser().resolve()
    return next((place for place in (here, *here.parents) if _is_checkout(place)), here)


def _same_repository(a, b) -> bool:
    mains = [main_worktree(folder) or checkout(folder) for folder in (a, b)]
    return _same(*mains)


def _address(url) -> str:
    """A remote's address without the way there: `git@github.com:o/r.git` is `https://github.com/o/r`."""
    text = re.sub(r"^[\w+.-]+://", "", (url or "").strip().replace("\\", "/"))
    text = re.sub(r"^([^/:]+):", r"\1/", re.sub(r"^[^/@]*@", "", text)).rstrip("/").lower()
    return text[:-len(".git")] if text.endswith(".git") else text


def _origin(repo) -> str | None:
    return _address(git_says(repo, "remote", "get-url", "origin")) or None


def _profile(folder) -> tuple:
    """The repository a record's profile names → (its folder, its remote), None for what it does not say."""
    try:
        text = (Path(folder) / "profile.md").read_text(encoding="utf-8", errors="replace")
    except OSError:
        return None, None
    path, remote = _REPO_PATH.search(text), _REPO_REMOTE.search(text)
    return (Path(path.group(1).strip()).expanduser() if path else None), (_address(remote.group(1)) if remote else None)


# ── the rule, when nobody names a folder ─────────────────────────────────

def own(repo) -> Path:
    """The folder a project's record is in: the `.qa/` of its checkout, else the one of its key under the
    solo home, else one there whose profile names this repository."""
    here = Path(repo).expanduser().resolve()
    for place in (here, checkout(here)):
        if (place / ".qa").is_dir():
            return place / ".qa"
    main = Path(main_worktree(here) or here)
    solo = home() / sanitize(main.name)          # project_key.derive_key, with one question to git
    used = any((solo / name).is_file() for name in ("state.json", "profile.md"))
    return solo if used else _recorded(here, main) or solo


def key(folder) -> str | None:
    """The project key a folder under the solo home is, or None for any other folder."""
    return Path(folder).name if folder and _same(Path(folder).parent, home()) else None


def _recorded(repo, main) -> Path | None:
    """The record kept under another name than the checkout has now. By its origin only once the folder
    it names is gone: until then this is a second clone, and a gate there is not the project's run."""
    gone = []
    for profile in sorted(home().glob("*/profile.md")):
        path, remote = _profile(profile.parent)
        if path and _same(path, main):
            return profile.parent
        if remote and not (path and path.exists()):
            gone.append((remote, profile.parent))
    origin = _origin(repo) if gone else None
    moved = [folder for remote, folder in gone if remote == origin]
    return moved[0] if len(moved) == 1 else None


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
    """Whether a path is a record's folder. A checkout may hold a `state.json` of its own."""
    return folder.name == ".qa" or bool(key(folder)) or (
        (folder / "state.json").is_file() and not _is_checkout(folder))


def wrong(repo, folder, tester=False) -> str | None:
    """Why a run about `repo` is not to be saved in `folder`, or None. `verdict-run` tells its tester
    where to save, so a name typed by mistake is no longer put right by the tester working out another
    folder: it is asked here, before anything is measured or paid for."""
    repo, folder = Path(repo), Path(folder)
    if not repo.is_dir():
        return f"there is no folder {repo}"
    if folder.name == ".qa" and _is_checkout(folder.parent):
        return None                          # it is in the checkout it is about
    theirs, remote = _profile(folder)
    if theirs and _is_checkout(theirs) and not _same_repository(theirs, repo) \
            and (_origin(repo) or "") not in (remote, _origin(theirs), _address(str(theirs))):
        return (f"{folder} is the record of {theirs}, and {repo} is another repository. Its results would "
                f"be saved over that project's. Add --repo {theirs}, or leave the name out for the record "
                f"of {repo}. If the project moved, correct Repo-Path in {folder / 'profile.md'}")
    if not folder.is_dir() and ((mine := own(repo)) / "state.json").is_file():
        return (f"there is no record {folder}, and {repo} has one already: {mine}. Leave the name out to "
                f"use it, or make the folder {folder} first if this project is to have a second one")
    if tester and home().resolve() not in folder.resolve().parents:
        return (f"{folder} is neither under the solo home nor a checkout's .qa/, so the tester may not write "
                f"its findings there. Type VERDICT_HOME={folder.parent} verdict-run {folder.name}")
    return None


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
