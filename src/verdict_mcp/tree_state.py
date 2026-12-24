"""The code a run measures is the checkout, and a checkout is not always its commit.

Work that is not committed yet is the most ordinary thing to ask a tester about. Until 2026-12-22
it was measured and recorded under a commit that does not hold it: a suite that was green only
with an uncommitted fix read as `pass` at a commit that fails it. A true proof about such work was
refused, because a fresh checkout of the commit has no such code. And a file somebody edited while
the tester worked was noticed nowhere.

So a measurement keeps which files were not as their commit holds them, with a fingerprint of
each (`read`). From that the harness says what was not committed (`uncommitted`), lays the same
files over a fresh checkout (`lay`), and sees what has changed since (`edited`). The commit stays
the one that was measured: work that is committed meanwhile, unchanged, is no change.

The record names only files its commit has. A team commits the record and may publish it, and a
file nobody committed can be called anything: those are counted.
"""
from __future__ import annotations

import hashlib
import os
import posixpath
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

try:
    from .gitenv import git_env
    from .languages import is_generated, language_of
except ImportError:  # executed as a bare script
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from gitenv import git_env
    from languages import is_generated, language_of

MAX_CHANGED, MAX_NEW = 10_000, 2_000    # more new files than this are somebody's folder of copies
MAX_BYTES = 8 * 1024 * 1024     # read for a fingerprint; past it the size has to do
# Folders a tool fills. Not `languages.is_generated`, which asks what is worth a question: a
# migration, a script in bin/ and a patched vendor/ are somebody's work, and the code needs them.
_INSTALLED = frozenset({
    "node_modules", "bower_components", ".venv", "venv", "site-packages", "__pycache__", ".tox", ".nox",
    ".mypy_cache", ".ruff_cache", ".pytest_cache", ".hypothesis", ".gradle", ".terraform", ".next",
    ".nuxt", ".svelte-kit", ".turbo", ".parcel-cache"})
NAMED = 10
GONE = "gone"


def _git(repo: Path, *args, index=None) -> bytes | None:
    """git's output, or None when it could not say."""
    env = {**git_env(), **({"GIT_INDEX_FILE": str(index)} if index else {})}
    proc = subprocess.run(["git", "-C", str(repo), *args], capture_output=True, env=env)
    return proc.stdout if proc.returncode == 0 else None


def _names(out: bytes) -> list[str]:
    return [os.fsdecode(name) for name in out.split(b"\0") if name]


def _of(data: bytes, size: int) -> str:
    return f"{size}:{hashlib.sha256(data[:MAX_BYTES]).hexdigest()[:16]}"


def _fingerprint(path: Path) -> str:
    """What stands at a path: its content's fingerprint, a link's target, or GONE."""
    try:
        if path.is_symlink():
            return f"link:{os.readlink(path)}"
        if not path.is_file():
            return GONE
        with path.open("rb") as handle:
            return _of(handle.read(MAX_BYTES), path.stat().st_size)
    except OSError:
        return "unreadable"


def read(repo, sha, qa_root=None, most: tuple = (MAX_CHANGED, MAX_NEW), untracked: bool = True) -> dict | None:
    """The files of a checkout that are not as commit `sha` holds them, each with its fingerprint:
    `changed`, which the commit has, and `new`, which it has not. None when git cannot say. The QA
    root is the run's own to write, `.claude/` is where a paid run puts its agent, and an installed
    package is nobody's work. At most `most` of each kind, program source first and folders git knows
    before folders it does not; `left_out` says how many of each were more than that. Without
    `untracked` only what git holds, or is about to."""
    where = _git(repo, "rev-parse", "--git-path", "index") if sha else None
    if where is None:
        return None
    with tempfile.TemporaryDirectory(prefix="verdict-tree-") as scratch:
        # `git diff` writes what it learns about touched files into the index, whatever it is told
        # about locks. The checkout is read, never written, so it gets a copy to write in, with
        # the index's own time: by it git knows a file edited in the same second for unsafe to trust.
        index, real = Path(scratch) / "index", Path(repo) / os.fsdecode(where).strip()
        if real.is_file():
            shutil.copy2(real, index)
        against = _git(repo, "diff", "--name-status", "--no-renames", "--no-ext-diff",
                       "--ignore-submodules=all", "--relative", "-z", str(sha), "--", index=index)
        others = _git(repo, "ls-files", "--others", "--exclude-standard", "-z", index=index) if untracked else b""
        held = _git(repo, "ls-files", "-z", index=index)
    if against is None or others is None:
        return None
    pairs = _names(against)
    status = dict(zip(pairs[1::2], pairs[0::2]))
    own, here = [".qa/", ".claude/"], Path(repo).resolve()
    if qa_root and here in (root := Path(qa_root).resolve()).parents:
        own.append(root.relative_to(here).as_posix() + "/")

    def kept(names):
        return sorted(p for p in names if not p.startswith(tuple(own)))

    changed = kept(p for p, how in status.items() if how != "A")
    # A nested repository is listed as `folder/`: another project's checkout, or a worktree.
    new = kept({p for p, how in status.items() if how == "A"}
               | {p for p in _names(others) if not p.endswith("/") and not _INSTALLED & set(p.split("/")[:-1])})
    known = {p.split("/", 1)[0] for p in _names(held or b"") if "/" in p}
    new.sort(key=lambda p: ("/" in p and p.split("/", 1)[0] not in known, language_of(p) is None, p))
    out = {kind: len(names) - cap for kind, names, cap in (("changed", changed, most[0]), ("new", new, most[1]))
           if len(names) > cap}
    return {"changed": {p: _fingerprint(Path(repo) / p) for p in changed[:most[0]]},
            "new": {p: _fingerprint(Path(repo) / p) for p in new[:most[1]]},
            **({"left_out": out} if out else {})}


def less_written(before: dict | None, tree: dict | None) -> dict | None:
    """`tree` without what the project's own suite wrote since `before`: whatever changed and is no
    program source (a database, a snapshot) or is built (`dist/`). Rewritten on every run, one tracked
    file of that kind made every checkout "uncommitted work" and every later run of the suite an
    edit. Their names stay under `written`, so nothing that reads the tree again takes them for more.
    Source that changed meanwhile is somebody at work."""
    if not before or not tree:
        return tree
    was = _files(before)
    written = set(before.get("written") or ()) | {
        p for p, now in _files(tree).items() if was.get(p) != now and (not language_of(p) or is_generated(p))}
    return {**tree, **{kind: {p: v for p, v in tree[kind].items() if p not in written}
                       for kind in ("changed", "new")}, **({"written": sorted(written)} if written else {})}


def _files(tree: dict | None) -> dict:
    return {**(tree or {}).get("changed", {}), **(tree or {}).get("new", {})}


def dirty(tree: dict | None) -> bool:
    """Whether the checkout held work its commit does not: a file of the commit that is not as it
    was, or new program source. A note or a screenshot nobody committed is not work under test."""
    return bool((tree or {}).get("changed")) or any(language_of(p) for p in (tree or {}).get("new", {}))


def edited(was: dict | None, now: dict | None) -> list[str]:
    """The files whose content is not what it was, both trees read against one commit; [] when
    either is unknown."""
    if not was or not now:
        return []
    before, after = _files(was), _files(now)
    cut, written = was.get("left_out") or now.get("left_out"), set(was.get("written") or ())
    out = []
    for path in sorted((before.keys() | after.keys()) - written):
        if before.get(path) == after.get(path):
            continue
        if path not in was["changed"] and path not in now["changed"] and (
                language_of(path) is None or (cut and not (path in before and path in after))):
            continue                        # no source, or only the cut moved
        out.append(path)
    return out


def _block(paths, known) -> dict | None:
    named = [p for p in paths if p in known]
    return {"changed": named[:NAMED], "changed_count": len(named),
            "new_count": len(paths) - len(named)} if paths else None


def stood_on_work(previous: dict | None) -> bool:
    """Whether the last run measured work that the commit in its record does not hold."""
    return bool(((previous or {}).get("last_run") or {}).get("uncommitted"))


def uncommitted(tree: dict | None) -> dict | None:
    """`last_run.uncommitted`: what the measured checkout held that its commit does not."""
    if not dirty(tree):
        return None
    source = [p for p in tree["new"] if language_of(p)]
    return {**_block([*tree["changed"], *source], tree["changed"]),
            **({"and_more": True} if (tree.get("left_out") or {}).get("new") else {})}


def sign(facts: dict, tree: dict | None) -> None:
    """Keep the measured tree with the measurement, and say in the record what was uncommitted."""
    if tree is None:
        return
    facts["tree"] = tree
    if held := uncommitted(tree):
        facts["last_run"]["uncommitted"] = held


def compare(facts: dict, qa_root=None) -> list[str]:
    """What changed in the checkout since `facts` measured it → its paths, kept in `facts["edited"]`
    for the merge, and said in the record as `last_run.changed_during_run`."""
    last, was, repo = facts.get("last_run") or {}, facts.get("tree"), facts.get("repo")
    if not was or not repo or not Path(repo).is_dir():
        return []
    now = read(repo, last.get("git_sha"), qa_root)
    facts["edited"] = paths = edited(was, now)
    if paths:
        last["changed_during_run"] = _block(paths, {**was["changed"], **now["changed"]})
    return paths


def reader(facts: dict):
    """Where a cited file is read so that it is the one the tester read: `path -> commit`, or None
    for the disk. The disk, unless the file was edited since; then its commit, unless the version
    that was measured was never committed, and then the disk is the nearest there is."""
    sha, held = str((facts.get("last_run") or {}).get("git_sha") or ""), _files(facts.get("tree"))
    since = set(facts.get("edited") or ())

    def at(path) -> str | None:
        name = posixpath.normpath(str(path).replace("\\", "/"))
        return sha if sha and name in since and name not in held else None
    return at


def _committed_since(repo, name: str, was: str) -> bytes | None:
    """What HEAD holds at `name`, when that is the content with the fingerprint `was`."""
    # As a checkout holds it: where git ends lines its own way (Windows) or a filter
    # runs, the committed bytes are not the ones that were measured on disk.
    blob = _git(repo, "cat-file", "--filters", f"HEAD:./{name}")
    return blob if blob is not None and _of(blob, len(blob)) == was else None


def content(repo, tree: dict | None, name: str) -> bytes | None:
    """What an uncommitted file held when `tree` was read, or None when it was no plain file or has changed
    since and was never committed as it was."""
    was, source = str(_files(tree).get(name)), Path(repo) / name
    try:
        if _fingerprint(source) == was and source.is_file() and not source.is_symlink():
            return source.read_bytes()
    except OSError:
        return None
    return _committed_since(repo, name, was)


def lay(repo, tree: dict | None, dest) -> str:
    """Put the uncommitted files of `tree` over `dest`, a fresh checkout of its commit → "", or why
    that is not the code that was measured. A file edited since is taken from HEAD when it was
    committed as it was."""
    if more := ((tree or {}).get("left_out") or {}).get("changed"):
        return (f"{more} more files are changed than a run keeps, so the code that was measured cannot be "
                "put together")
    # The checkout is the whole repository's, and the project may be a folder of it.
    dest = Path(dest) / os.fsdecode(_git(repo, "rev-parse", "--show-prefix") or b"").strip()
    root = dest.resolve()
    files = sorted(_files(tree).items(), key=lambda item: item[1] != GONE)     # the deletions first
    for name, was in files:
        source, target = Path(repo) / name, dest / name
        if root not in (target.parent.resolve(), *target.parent.resolve().parents):
            return f"{name} would land outside the fresh checkout"
        try:
            if target.is_symlink() or target.is_file():
                target.unlink()
            elif target.is_dir():
                shutil.rmtree(target)
            if was == GONE:
                continue
            target.parent.mkdir(parents=True, exist_ok=True)
            if _fingerprint(source) == was and was.startswith("link:"):
                os.symlink(os.readlink(source), target)
            elif _fingerprint(source) == was:
                shutil.copy(source, target)
            elif (blob := _committed_since(repo, name, was)) is None:
                return (f"{name} was not committed when it was measured, and has changed since: "
                        "the code that was measured is nowhere to put in a fresh checkout")
            else:
                target.write_bytes(blob)
        except OSError as exc:
            return f"{name} could not be put in the fresh checkout ({exc.strerror or exc})"
    return ""


def work(facts: dict) -> dict | None:
    """The uncommitted work `facts` measured, for the rule that asks what the change wrote: the
    commit it stood on, and its files. None when there was none."""
    tree = facts.get("tree")
    return {"since": str((facts.get("last_run") or {}).get("git_sha") or "HEAD"),
            "files": sorted(_files(tree))} if dirty(tree) else None


def digest(tree: dict | None) -> str:
    """One name for the uncommitted files a checkout held, or "": the same work, the same tree."""
    files = _files(tree)
    return hashlib.sha256(repr(sorted(files.items())).encode("utf-8", "replace")).hexdigest()[:12] \
        if files else ""


def said(block: dict | None) -> str:
    """`a.py, b.py and 1 new source file`."""
    block = block or {}
    names = [str(p).encode("utf-8", "replace").decode("utf-8") for p in block.get("changed") or []][:5]
    more, new = int(block.get("changed_count") or 0) - len(names), int(block.get("new_count") or 0)
    parts = [", ".join(names) + (f" and {more} more" if more > 0 else "")] if names else []
    if new:
        parts.append(f"{new}{' or more' if block.get('and_more') else ''} new source file{'' if new == 1 else 's'}")
    return " and ".join(parts)


def notes(last: dict) -> list[str]:
    """What a reader of the record has to know about the code behind it, one sentence each."""
    out = []
    if block := last.get("uncommitted"):
        out.append(f"measured with work that commit {str(last.get('git_sha') or '?')[:7]} does not "
                   f"hold: {said(block)}")
    if block := last.get("changed_during_run"):
        out.append(f"the code changed while this run was in progress: {said(block)}. The gates ran "
                   "before that; the findings and the verdict may be about either version")
    return out
