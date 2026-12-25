"""verdict-replay — run a finding's repro again on a fresh checkout, outside the run.

A run's probes live in the QA root's scratch and import the checkout the run was in; a
report built on them says "it reproduced for the tester". The pass that made the Phase 3
reports credible (2026-10-16/17, six projects) was done by hand every time: a fresh clone,
the finding's script, the expected value. This is that pass as a command.

For each open finding with a structured `repro` block — `{"command": …, "cwd": "repo" |
"qa_root", "expect": {"exit": N, "stdout_contains": …, "stderr_contains": …}}` — the
repository is checked out again as a detached git worktree at the commit the last run judged
(`--at REF` for another), the command runs there
with `PYTHONPATH` pointing at the fresh tree first (an editable install's `.pth` names the
original checkout, and would quietly test it), bytecode writing and lazy git fetches off,
and the result is compared with `expect`. Any spelling of the original checkout's path in
the command is rewritten to the fresh tree, for the same reason.

Results go to `<qa-root>/replays.jsonl`, beside the state and outside the signed row — a
replay is evidence about a finding, not a run — and `verdict-gate` shows the latest one per
open finding. The command runs in a shell with the caller's rights: `--show` prints every
command without running one. Exit 0: every replayed finding reproduced; 1: one did not; 2: nothing could be
replayed (no repo, no repro blocks, or a command that could not start).
"""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

try:
    from . import clock, copied_packages, node_guard, node_reading, project_node, project_python, tree_state
    from . import sandbox as box
    from .facts_suite import _ANSI
    from .state import is_open, load_state, repo_for_root
    from .fresh_tree import check_out, drop
    from .gitenv import git_env
    from .harness_common import folder_of, in_checkout
    from .replay_reading import (TEXTS, TRACEBACK, errors_alone, no_module, nothing_ran, said_on_stderr, test_run,
                                 unfinished)
    from .repro_shape import TMP, fill, unattended_argv, _outside_quotes as _outside_quotes
except ImportError:  # executed as a bare script
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import clock
    import copied_packages
    import node_guard
    import node_reading
    import project_node
    import project_python
    import sandbox as box
    import tree_state
    from facts_suite import _ANSI
    from state import is_open, load_state, repo_for_root
    from fresh_tree import check_out, drop
    from gitenv import git_env
    from harness_common import folder_of, in_checkout
    from replay_reading import (TEXTS, TRACEBACK, errors_alone, no_module, nothing_ran, said_on_stderr, test_run,
                                unfinished)
    from repro_shape import TMP, fill, unattended_argv, _outside_quotes as _outside_quotes

REPLAYS_FILE = "replays.jsonl"
ORIGINAL_ENV, TREE_ENV = "VERDICT_REPLAY_ORIGINAL", "VERDICT_REPLAY_TREE"
# Runs at interpreter start, after site-packages' `.pth` files and before the command: an
# editable install of the original checkout — a `.pth` line naming it, or meson-python's
# meta-path finder carrying its build directory — would import the original quietly. On
# 2026-10-17 numpy-financial's replay said "reproduced" with every import from the tester's
# own tree, PYTHONPATH notwithstanding. Entries under the interpreter's own prefix stay: the
# checkout's `.venv` is where the dependencies live. What pointed into the original points at the
# same place in the fresh tree, where there is one: a package in `backend/`, installed editable, is
# imported from there. An install names it as a folder on the path, in an attribute of its finder
# (editables, meson-python), or in a table of the finder's module (setuptools).
GUARD = """# written by verdict-replay: the fresh tree is what runs
import os as _os, sys as _sys

def disarm(path, meta_path, originals, prefixes, tree="", modules=None):
    \"\"\"(sys.path, sys.meta_path) without what points into the original checkout: it points at the
    same place in `tree`, or is gone when `tree` has none.\"\"\"
    def norm(p):
        return _os.path.normcase(_os.path.normpath(p))

    roots = [norm(o) for o in originals if o]
    keep = [norm(p) for p in prefixes if p]

    def original(value):
        if not isinstance(value, str) or not value:
            return False
        v = norm(value)
        return (any(v == r or v.startswith(r + _os.sep) for r in roots)
                and not any(v == k or v.startswith(k + _os.sep) for k in keep))

    def strings(obj):
        if isinstance(obj, str):
            yield obj
        elif isinstance(obj, (list, tuple, set, frozenset)):
            for item in obj:
                yield from strings(item)
        elif isinstance(obj, dict):
            for item in list(obj.keys()) + list(obj.values()):
                yield from strings(item)

    def here(value):
        v = norm(value)
        root = max((r for r in roots if v == r or v.startswith(r + _os.sep)), key=len)
        p = tree + v[len(root):]
        return p if tree and (_os.path.exists(p) or _os.path.exists(p + ".py")) else None

    def lost(obj):
        return any(original(s) and here(s) is None for s in strings(obj))

    def moved(obj):
        if isinstance(obj, str):
            return here(obj) if original(obj) else obj
        if isinstance(obj, dict):
            for key in list(obj):
                obj[key] = moved(obj[key])
        elif isinstance(obj, list):
            obj[:] = [moved(item) for item in obj]
        elif isinstance(obj, (tuple, set, frozenset)):
            return type(obj)(moved(item) for item in obj)
        return obj

    kept = []
    for p in path:
        if original(p):
            p = here(p)
            if not p or not _os.path.isdir(p) or p in kept:
                continue
        kept.append(p)
    finders = []
    for f in meta_path:
        module = (modules or {}).get(getattr(f, "__module__", None))
        attrs = dict(getattr(f, "__dict__", None) or {})
        try:
            for table in (getattr(module, "MAPPING", None), getattr(module, "NAMESPACES", None), *attrs.values()):
                for package in list(table) if isinstance(table, dict) else ():
                    if lost(table[package]):
                        del table[package]           # that commit has no such package
                    else:
                        table[package] = moved(table[package])
            if lost(list(attrs.values())):
                continue
            for name, value in attrs.items():
                if any(original(s) for s in strings(value)):
                    setattr(f, name, moved(value))
        except Exception:
            continue
        finders.append(f)
    return kept, finders

_originals = [o for o in _os.environ.get(%r, "").split(_os.pathsep) if o]
if _originals:
    _sys.path[:], _sys.meta_path[:] = disarm(
        list(_sys.path), list(_sys.meta_path), _originals,
        [_sys.prefix, _sys.exec_prefix, _sys.base_prefix, _sys.base_exec_prefix],
        _os.environ.get(%r, ""), _sys.modules)
    for _k in [k for k in _sys.path_importer_cache if isinstance(k, str)]:
        _n = _os.path.normcase(_os.path.normpath(_k))
        if any(_n == _os.path.normcase(_os.path.normpath(o)) or
               _n.startswith(_os.path.normcase(_os.path.normpath(o)) + _os.sep) for o in _originals):
            del _sys.path_importer_cache[_k]
""" % (ORIGINAL_ENV, TREE_ENV)
IMPORT_ERRORS = ("ImportError:", "ModuleNotFoundError:")


def _import_failure(err: str) -> str:
    """The last line of a traceback that is an import failure, else ''. On a fresh tree a
    compiled package has no built extension: numpy-financial's `_cfinancial` (2026-10-17)."""
    lines = [line for line in err.splitlines() if line.strip()]
    if TRACEBACK in err and lines and lines[-1].startswith(IMPORT_ERRORS):
        return lines[-1][:160]
    return ""
CANNOT_START = (126, 127, 9009)
NOT_RECOGNIZED = "is not recognized as an internal or external command"   # cmd.exe, exit 1
SEVERITIES_ASKED = ("Blocker", "Critical", "Major")
TAIL = 1200
# A repro a model wrote rather than a tester (`verdict-backfill`, 0.92.0) runs only inside a
# sandbox with no network and no writes outside its fresh checkout, wherever it runs: the
# backfill, finalize's replay, the nightly's in-run replay, `verdict-replay`. A project with
# `probes: off` turned the local model's calls into its own code off because those functions
# reach live accounts and money; with no network they reach neither. Where no sandbox exists,
# such a repro is not run at all.
MODEL_WRITTEN = "backfill"


BACKFILL_FILE = "backfill.jsonl"
STILL_BROKEN = "still broken"
LOOKS_FIXED = "looks fixed"


def load_backfill(qa_root) -> dict:
    """The latest `verdict-backfill` row per finding id, from `<qa_root>/backfill.jsonl`."""
    out: dict = {}
    try:
        text = (Path(qa_root) / BACKFILL_FILE).read_text(encoding="utf-8")
    except OSError:
        return out
    for line in text.splitlines():
        try:
            row = json.loads(line)
        except json.JSONDecodeError:
            continue
        if isinstance(row, dict) and row.get("id"):
            out[str(row["id"])] = row
    return out


def adopt_backfill(findings, rows: dict) -> list:
    """Attach a still-broken row's repro to its open finding when that finding has none → the ids
    adopted. Finalize calls it; from then on every run replays the repro, in the sandbox."""
    adopted = []
    for f in findings or []:
        row = rows.get(str(f.get("id")))
        if (not row or f.get("repro") or not is_open(f)
                or not str(row.get("verdict") or "").startswith(STILL_BROKEN)
                or not model_written(row.get("repro"))):
            continue
        f["repro"] = dict(row["repro"])
        adopted.append(str(f.get("id")))
    return adopted


def model_written(repro) -> bool:
    """The repro was drafted by a model and kept because it reproduced, not written by a tester."""
    return isinstance(repro, dict) and str(repro.get("origin") or "").startswith(MODEL_WRITTEN)


def sandbox_prefix(writable: Path) -> list | None:
    """The argv prefix that runs a model-written command in the box, or None where this machine
    has no sandbox.

    The box is `sandbox.profile`, the same SBPL every run of the project's code gets (0.94.0),
    minus loopback: no network at all. Writes go only under `writable`, never into a checkout's
    `.git` or `.claude`. The owner's credential stores cannot be read; the QA root is read
    back in."""
    if not box.available():
        return None
    qa_root = box.current().qa_root
    return [box.SANDBOX_EXEC, "-p",
            box.profile([writable], loopback=False, guarded=box._checkouts([writable]),
                        read_back=[qa_root] if qa_root else [],
                        no_write=[qa_root] if qa_root else [])]


def repro_of(finding: dict) -> dict | None:
    """The structured repro block, or None when the finding has none worth running."""
    r = finding.get("repro")
    if isinstance(r, dict) and isinstance(r.get("command"), str) and r["command"].strip():
        return r
    return None


def same_repro(repro, other) -> bool:
    """Whether two repro blocks, or a block and the reading of one, ask the same thing: the
    command, where it runs, and what it has to show. Compared by the command alone, a Critical
    filed again with a new `expect` was closed as a verified fix by the reading of the old one
    (2026-12-22)."""
    if not (isinstance(repro, dict) and isinstance(other, dict)):
        return False
    return all((repro.get(key) or usual) == (other.get(key) or usual)
               for key, usual in (("command", ""), ("cwd", "repo"), ("expect", {"exit": 0})))


def wants_replay(finding: dict) -> bool:
    """An open Major-or-worse finding: the ones a repro is asked of (`repro_rule`), and named
    when they carry none."""
    return is_open(finding) and str(finding.get("severity") or "") in SEVERITIES_ASKED


def replayable(finding: dict) -> bool:
    """An open finding that carries a repro, whatever its severity (0.93.0): a Minor with a
    command that shows its defect is evidence too. Measured 2026-10-19: a capped asked run filed
    a third of what it found at Minor, and no repro of those ever ran."""
    return is_open(finding) and repro_of(finding) is not None


def major_first(findings) -> list:
    """Major-or-worse first, the rest after, each group in its own order: a cap or a budget that
    cuts the list cuts Minors first."""
    findings = list(findings or [])
    return [f for f in findings if wants_replay(f)] + [f for f in findings if not wants_replay(f)]


def without_repro(findings) -> list[str]:
    """Ids of the open, proven Major+ findings that carry no structured repro — the ones
    `verdict-replay` cannot check, whose evidence stays prose."""
    return [str(f.get("id")) for f in findings or []
            if wants_replay(f) and f.get("confidence") == "proven" and repro_of(f) is None]


def _cwd_for(raw, scratch: Path, project: Path, qa_root: Path) -> tuple[Path | None, str]:
    """`repo` (default), `qa_root`, or a relative path inside the fresh checkout: from the project, or
    from the top of the repository the project is a folder of."""
    name = str(raw or "repo")
    if name == "qa_root":
        return qa_root, ""
    for candidate in ((project / ("." if name == "repo" else name)).resolve(), (scratch / name).resolve()):
        if os.path.isabs(name) or candidate != scratch.resolve() and scratch.resolve() not in candidate.parents:
            return None, f"cwd {name!r} is outside the fresh checkout"
        if candidate.is_dir():
            return candidate, ""
    return None, f"cwd {name!r} is not a directory in the checkout"


def _fresh_checkout(repo: Path, ref: str = "HEAD") -> tuple[Path | None, str, str]:
    """(worktree path, the commit's sha, problem). A detached worktree at `ref`: the same
    tree the run saw, in a place the run's scratch never touched."""
    base = Path(tempfile.mkdtemp(prefix="verdict-replay-")).resolve()   # git reports resolved paths
    scratch = base / "tree"
    head = subprocess.run(["git", "-C", str(repo), "rev-parse", "--verify", f"{ref}^{{commit}}"],
                          capture_output=True, text=True, env=git_env())
    if head.returncode != 0:
        shutil.rmtree(base, ignore_errors=True)
        return None, "", (f"not a git repository: {repo}" if ref == "HEAD"
                          else f"commit {ref[:12]} is not in this repository")
    problem = check_out(repo, head.stdout.strip(), scratch)
    if problem:
        shutil.rmtree(base, ignore_errors=True)
        return None, head.stdout.strip(), problem
    return scratch, head.stdout.strip(), ""


def _remove_checkout(repo: Path, scratch: Path | None) -> None:
    """Remove the fresh worktree; a removal that failed is said, with the way to finish it —
    a locked file on Windows leaves the directory, and git then carries a stale entry."""
    if scratch is None:
        return
    mine = scratch.parent.name.startswith("verdict-replay-")   # only the directory this module made
    problem = drop(repo, scratch) if mine else "it is not a checkout this command made"
    if mine:
        shutil.rmtree(scratch.parent, ignore_errors=True)
    if problem or scratch.exists():
        print(f"verdict-replay: the fresh worktree at {scratch} was not fully removed"
              f"{': ' + problem[:120] if problem else ''} — "
              f"remove the directory and run `git -C {repo} worktree prune`", file=sys.stderr)


def _guard_dir(base: Path) -> Path:
    site = base / "site"
    site.mkdir(exist_ok=True)
    (site / "sitecustomize.py").write_text(GUARD, encoding="utf-8")
    return site


def _tops(repo: Path, tree: Path) -> list[Path]:
    """The tops of two checkouts of one repository, from where one project stands in each: what the
    project imports may lie beside it."""
    inside = Path(folder_of(repo)).parts

    def top(p: Path) -> Path:
        if not inside:
            return p
        # git counts from the real folder: a link to one has other folders above it
        return (p if p.parts[-len(inside):] == inside else p.resolve()).parents[len(inside) - 1]
    return [top(Path(p)) for p in (repo, tree)]


def guard_env(base: Path, repo: Path, tree: Path, paths) -> dict:
    """The environment in which python runs `tree` and not the checkout it was taken from: the guard
    first, then `paths`, then what the caller's PYTHONPATH holds."""
    inherited = [os.environ["PYTHONPATH"]] if os.environ.get("PYTHONPATH") else []
    whole, fresh = _tops(repo, tree)
    return {"PYTHONPATH": os.pathsep.join([str(_guard_dir(base)), *map(str, paths), *inherited]),
            ORIGINAL_ENV: os.pathsep.join(dict.fromkeys([str(whole.resolve()), str(whole)])),
            TREE_ENV: str(fresh)}


def _names_original(text: str, repo: Path, lent=None) -> bool:
    """The output cites a path into the original checkout — an import, a traceback frame —
    other than its hidden directories (`.venv`, `.git`, `.qa`), a venv by any usual name, the packages
    installed in any folder of it and the environment it ran on (`lent`), unless that one holds the checkout."""
    plain = text.replace("\\", "/")
    apart = lent and not {Path(lent), Path(lent).resolve()} & {repo, repo.resolve(), *repo.resolve().parents}
    for tool in {str(lent), str(Path(lent).resolve())} if apart else ():
        plain = re.sub(re.escape(tool.replace("\\", "/")) + r"(?![\w.-])", "", plain)
    for root in {str(repo.resolve()), str(repo)}:
        if re.search(re.escape(root.replace("\\", "/")) + r"/(?!\.|venv/|env/|(?:[^\s:'\"()]*/)?node_modules/)", plain):
            return True
    return False


def _verdict(expect: dict, returncode: int, out: str, err: str, own=None) -> tuple[str, list[str]]:
    """What the result says against `expect`. With no expectation at all, exit 0 is the bar. `own`: the words on
    stdout and stderr that are the program's, where they are not all."""
    own = dict(zip(("stdout_contains", "stderr_contains"), own or (out, err)))
    checks = []
    if not isinstance(expect, dict) or not expect:
        expect = {"exit": 0}
    ok = True
    if "exit" in expect:
        want = expect["exit"]
        hit = returncode == want
        ok &= hit
        checks.append(f"exit {returncode}{'' if hit else f' (expected {want})'}")
    for key, text in (("stdout_contains", out), ("stderr_contains", err)):
        if key in expect:
            want = str(expect[key])
            hit = want in own[key] and (key == "stdout_contains" or said_on_stderr(want, own[key]))
            ok &= hit
            elsewhere = "" if hit or want not in text else (
                " (only in a line of code the traceback repeats)" if want in own[key] else
                " (only in a line of code that is shown again, in the name of a test that did not run, or in the count "
                "of a file with no test in it)")
            checks.append(f"{key} {'found' if hit else 'MISSING'}: {want[:60]!r}{elsewhere}")
    return ("reproduced" if ok else "not reproduced"), checks


def _either_sep(root: str) -> str:
    """A regex for `root` spelled with either separator — Windows commands name the checkout
    both ways."""
    return r"[\\/]".join(re.escape(part) for part in re.split(r"[\\/]", root))   # a leading '/' is a part


def _rewrite_paths(command: str, repo: Path, tree: Path) -> str:
    """A path into the original checkout would quietly test the original — rewritten to the
    fresh tree when the fresh tree has it. What the tree lacks stays where it is: the
    interpreter in the checkout's own `.venv` is untracked, and the fresh tree has no venv.
    A whole path only: `app-venv/` beside the checkout `app/` is no folder of it, and an
    interpreter there was looked for in the fresh tree."""
    whole, fresh = _tops(repo, tree)
    ends = r"\s'\"`;&|<>():,"             # what ends a path in a command: `a.py::test_x`, `src:lib`, `sub;`

    def swap(m):
        before, rest = m.group("before"), m.group("rest")
        target = fresh / rest.lstrip("/\\") if rest else fresh
        # What stands before it in the same word is an option (`-I/x/app`), or a longer path that
        # ends the same way (`/srv/x/app`).
        if (before.startswith("-") or not re.search(r"[\w.~]", before)) and target.exists():
            return before + str(fresh) + rest
        return m.group(0)
    for root in {str(whole.resolve()), str(whole)}:
        command = re.sub(rf"(?P<before>[^={ends}]*?){_either_sep(root)}(?![^\\/{ends}])(?P<rest>(?:[\\/][^{ends}]*)?)",
                         swap, command)
    return command


def replay_one(finding: dict, repo: Path, scratch: Path, qa_root: Path, timeout: int,
               unattended: bool = False, sandbox=sandbox_prefix) -> dict:
    r = repro_of(finding)
    if r is None:
        return {"id": str(finding.get("id")), "command": "", "cwd": "", "expect": {},
                "result": "could not run", "exit": None, "output_tail": "",
                "checks": ["no structured repro (`repro.command`) on the finding"]}
    # Unattended shape and the sandbox, whoever asked, for one that a model wrote.
    alone = unattended or model_written(r)
    with project_node.packages(str(r["command"]), *_tops(repo, in_checkout(repo, scratch)), alone) as node:
        return _replay(finding, r, node, repo, scratch, qa_root, timeout, alone, sandbox)


def _replay(finding: dict, r: dict, node, repo: Path, scratch: Path, qa_root: Path, timeout: int,
            unattended: bool, sandbox) -> dict:
    """`replay_one` for a finding with a repro `r`, on a tree that holds the packages it runs with (`node`)."""
    project = in_checkout(repo, scratch)
    command = _rewrite_paths(node.command, repo, project)
    places = {"qa_root": qa_root}
    if TMP in command:
        # Beside the fresh tree, so it goes when the checkout does; one per repro.
        places["tmp"] = tempfile.mkdtemp(prefix="repro-", dir=scratch.parent)
    command = fill(command, lambda name, rest: places.get(name) or project_python.lender(rest, project, repo))
    cwd, problem = _cwd_for(r.get("cwd"), scratch, project, qa_root)
    if cwd is None:
        return {"id": str(finding.get("id")), "command": command, "cwd": str(r.get("cwd")),
                "expect": r.get("expect") if isinstance(r.get("expect"), dict) else {"exit": 0},
                "result": "could not run", "exit": None, "checks": [problem], "output_tail": ""}
    tops = _tops(repo, project)
    command, python, passed_over = project_python.lend(command, cwd, repo, tops, qa_root)
    row = {"id": str(finding.get("id")), "command": command, "cwd": str(cwd),
           "repro": str(r["command"]),      # as the finding writes it: the same in every tree
           "expect": r.get("expect") if isinstance(r.get("expect"), dict) else {"exit": 0}}
    if node.laid:
        row["packages"] = project_node.shown(node.laid, tops[1])
    if node.left_out:
        row["left_out"] = node.left_out
    argv, own_env = command, {}
    wrap = None
    if model_written(r):
        wrap = sandbox(scratch.parent) if sandbox else None
        if not wrap:
            row.update(result="could not run", exit=None, output_tail="",
                       checks=["a model-written repro runs only inside a sandbox with no network "
                               "and no writes outside its checkout, and this machine has none"])
            return row
    if unattended:
        argv, own_env, refusal = (None, {}, node.refusal) if node.refusal else \
            unattended_argv(command, scratch, qa_root, cwd)
        if argv is None:
            row.update(result="could not run", exit=None, output_tail="",
                       checks=[f"not run unattended: {refusal}. The harness runs python or node "
                               "on a script in the QA root or the fresh tree or on a string of code, and a "
                               "test runner; `verdict-replay` runs any command when a person asks"])
            return row
        argv, missing = project_node.started(argv, cwd, project, tops[1])
        if argv is None:
            row.update(result="could not run", exit=None, output_tail="", checks=[missing])
            return row
    extra = dict(own_env)
    if python and "PATH" not in own_env:
        extra.update(project_python.active(python, os.environ.get("PATH", "")))
    if unattended:
        argv = project_python.found(argv, None if "PATH" in own_env else python,
                                    extra.get("PATH") or os.environ.get("PATH", ""))
    if unattended and (own := project_python.ran_on(argv[0], python, tops[0])):
        python, row["ran_on"] = own, project_python.shown(own, repo)
    if node.laid and not unattended:
        extra["PATH"] = project_node.on_path(cwd, project, tops[1], extra.get("PATH") or os.environ.get("PATH", ""))
    own_path = extra.pop("PYTHONPATH", "")
    copies, lost = copied_packages.found(python, *tops)
    extra.update(guard_env(scratch.parent, repo, project,
                           [project / "src", project, *copies, *([own_path] if own_path else [])]))
    copied_packages.refuse(scratch.parent / "site", lost)
    if on_node := node_reading.of_node(argv):
        passed = not wrap and (box.current().mode == "off" or "NODE_OPTIONS" in box.current().env_names)
        extra["NODE_OPTIONS"] = node_guard.options(
            scratch.parent / "site", (ORIGINAL_ENV, TREE_ENV),
            own_env.get("NODE_OPTIONS") or passed and os.environ.get("NODE_OPTIONS") or "")
    extra["PYTHONDONTWRITEBYTECODE"] = "1"
    extra["GIT_NO_LAZY_FETCH"] = "1"
    # Node writes UTF-8 whatever the locale is, and a proof that asks somebody on a terminal is none.
    speaks = {"stdin": subprocess.DEVNULL, **({"encoding": "utf-8"} if on_node else {})}
    try:
        if wrap:
            # A scrubbed environment as well: nothing the caller's shell holds (a token, a
            # password, a gateway key) is there for a script a model wrote to read or print,
            # and `~` is the checkout's own scratch, not the owner's home.
            # `USER` and `LOGNAME` are kept: the box has no line to the service that looks the
            # user up (`sandbox_base`), and `getpass.getuser()` reads these two first.
            tmp = scratch.parent / "tmp"
            tmp.mkdir(exist_ok=True)
            keep = ("PATH", "LANG", "LC_ALL", "SYSTEMROOT", "PYTHONPATH",
                    "PYTHONDONTWRITEBYTECODE", "USER", "LOGNAME", ORIGINAL_ENV, TREE_ENV, *own_env,
                    *(["NODE_OPTIONS"] if on_node else []))
            env = {k: v for k, v in {**os.environ, **extra}.items() if k in keep}
            env.update(TMPDIR=str(tmp), HOME=str(tmp))
            # Its own session, killed whole on return, under the file-size ceiling (`sandbox._call`).
            proc = box._call([*wrap, *argv], shell=not unattended, cwd=str(cwd), env=env,
                             text=True, errors="replace", timeout=timeout, **speaks)
            failed = box.exec_failure(proc, argv[0])   # could not start: never its own exit
            if failed:
                raise failed
        else:
            # A tester's repro runs the project's code: the box every target run gets
            # (`sandbox.py`). Its fresh tree's parent holds the checkout, the guard and tmp.
            proc = box.run(argv, shell=not unattended, cwd=str(cwd), writable=[scratch.parent],
                           extra_env=extra, errors="replace", timeout=timeout, **speaks)
    except subprocess.TimeoutExpired:
        row.update(result="could not run", exit=None, checks=[f"timed out after {timeout}s"],
                   output_tail="")
        return row
    except OSError as exc:
        row.update(result="could not run", exit=None, checks=[str(exc)[:200]], output_tail="")
        return row
    if copy := copied_packages.stopped_at(scratch.parent / "site"):
        row.update(result="could not run", exit=proc.returncode, checks=[copy], not_imported=copy,
                   output_tail=(proc.stdout + proc.stderr)[-TAIL:])
        return row
    lacks = no_module(argv, proc.returncode, proc.stderr)
    if proc.returncode in CANNOT_START or NOT_RECOGNIZED in proc.stderr or lacks:
        lacks = lacks and f": {lacks}" + (f" in {row['ran_on']}" if row.get("ran_on") else "")
        row.update(result="could not run", exit=proc.returncode,
                   checks=[f"the command could not start (exit {proc.returncode}{lacks})"],
                   output_tail=(proc.stdout + proc.stderr)[-TAIL:])
        return row
    out, err = proc.stdout, proc.stderr
    if not any("\x1b" in str(want) for want in row["expect"].values()):
        out, err = _ANSI.sub("", out), _ANSI.sub("", err)        # vitest colours what it writes to a file too
    result, checks = _verdict(row["expect"], proc.returncode, out, err, node_reading.own_words(argv, out, err, cwd))
    runner, counts = test_run(argv, proc.returncode, out, err, cwd)
    if counts:
        row["tests"] = counts
    if result == "reproduced" and nothing_ran(row["expect"], runner, counts):
        result = "could not run"
        checks.append(f"{runner}: {node_reading.summary(counts)}, and an exit code alone cannot tell that from the "
                      "defect")
    if result == "reproduced" and errors_alone(row["expect"], counts):
        result = "could not run"
        checks.append("the tests ended in errors and none failed — an exit code alone cannot tell "
                      "a broken fixture from the defect")
    if result == "reproduced" and TRACEBACK in err and "stderr_contains" not in row["expect"]:
        # An exit code alone cannot tell the defect from a crash on the way to it.
        result = "could not run"
        checks.append("crashed with a traceback, and `expect` names no stderr text — an exit "
                      "code alone cannot tell a crash from the defect")
    if result == "reproduced" and on_node and not runner and not TEXTS & set(row["expect"]) \
            and (why := node_reading.exit_alone(argv, proc.returncode, out, err)):
        result = "could not run"
        checks.append(f"{why}, and `expect` names no text — an exit code alone does not show the defect")
    if result == "not reproduced" and (failure := _import_failure(err) or node_reading.unloaded(
            argv, counts, out, err)):
        # The command never reached the defect: the fresh tree could not be imported.
        result = "could not run"
        row["not_imported"] = failure[:160]
        checks.append(f"the fresh tree could not be imported ({failure[:160]}) — "
                      + (project_node.why_not_loaded(node, failure, qa_root) if on_node else
                         project_python.why_not_imported(failure, python, repo, [project / "src", project, *copies])))
    elif result == "not reproduced" and (why := unfinished(argv, row["expect"], proc.returncode, out, err, cwd)):
        # It ended before the place that tells the defect from its absence.
        result = "could not run"
        row["stopped_early"] = why
        checks.append(why)
    isolated = not _names_original(out + err, tops[0], python and python.parent.parent)
    if not isolated:
        checks.append("the output names the original checkout: the fresh tree may not be what ran")
    if passed_over:
        checks.append(passed_over)
    if node.left_out:
        checks.append("its install step was left out: it ran with the packages installed in the project's checkout")
    row.update(result=result, exit=proc.returncode, checks=checks, isolated=isolated, output_tail=(out + err)[-TAIL:])
    return row


def replay_rows(qa_root) -> list:
    """Every row of `replays.jsonl` that names a finding, oldest first; [] when there is none."""
    rows = []
    try:
        lines = (Path(qa_root) / REPLAYS_FILE).read_text(encoding="utf-8").splitlines()
    except OSError:
        return rows
    for line in lines:
        try:
            row = json.loads(line)
        except ValueError:
            continue
        if isinstance(row, dict) and row.get("id"):
            rows.append(row)
    return rows


def load_replays(qa_root) -> dict:
    """The latest replay per finding id, from `replays.jsonl`; {} when there is none."""
    return {str(row["id"]): row for row in replay_rows(qa_root)}


def main(argv=None) -> int:
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8")   # the Windows cp1252 trap, every CLI
        except (AttributeError, ValueError):
            pass
    ap = argparse.ArgumentParser(prog="verdict-replay", description=__doc__.split("\n\n")[0])
    ap.add_argument("project", help="project key or a repo path whose .qa/ holds state.json")
    ap.add_argument("ids", nargs="*", help="finding ids to replay (default: every open finding "
                                           "with a structured repro, Major+ first)")
    ap.add_argument("--show", action="store_true",
                    help="print each finding's repro command and expectation; run nothing")
    ap.add_argument("--keep", action="store_true", help="keep the fresh worktree afterwards")
    ap.add_argument("--at", default=None, metavar="REF",
                    help="replay on another commit (default: the one the last run judged)")
    ap.add_argument("--timeout", type=int, default=600, help="seconds per command (default 600)")
    args = ap.parse_args(argv)

    state, err = load_state(args.project)
    if err:
        print(f"verdict-replay: {err['error']}", file=sys.stderr)
        return 2
    qa_root = Path(state["_qa_root"])
    repo = repo_for_root(qa_root)
    if repo is None:
        print("verdict-replay: the QA root names no repository (team mode needs <repo>/.qa; "
              "solo mode needs Repo-Path in profile.md)", file=sys.stderr)
        return 2
    # A person's replay runs the project's code too: the box the profile sets (`sandbox.py`).
    box.configure(box.from_profile(qa_root))
    wanted = {i for i in args.ids}
    findings = [f for f in state.get("findings") or []
                if (str(f.get("id")) in wanted if wanted else (wants_replay(f) or replayable(f)))]
    skipped = [str(f.get("id")) for f in findings if repro_of(f) is None]
    todo = major_first(f for f in findings if repro_of(f) is not None)
    for fid in skipped:
        print(f"verdict-replay: {fid} has no structured repro (`repro.command`) — nothing to "
              "replay; the run's evidence is prose", file=sys.stderr)
    if not todo:
        print("verdict-replay: nothing to replay", file=sys.stderr)
        return 2
    if args.show:
        # The command runs with the caller's rights, in a shell: read it before running it.
        for f in todo:
            r = repro_of(f)
            print(f"{f.get('id')}  cwd={r.get('cwd') or 'repo'}  expect={json.dumps(r.get('expect') or {'exit': 0})}\n"
                  f"    {r['command']}")
        return 0
    # The commit the record judged, not whatever the checkout has out: in solo mode every
    # worktree shares one record, and a finding about a branch read "not reproduced" from main.
    last = state.get("last_run") or {}
    gated = str(last.get("git_sha") or "") or "HEAD"
    # Work that was not committed when it was judged is in no commit, or in a later one: HEAD, with
    # what is uncommitted in the checkout now.
    loose, work = bool(last.get("uncommitted")) and not args.at, None
    scratch, head, problem = _fresh_checkout(repo, args.at or ("HEAD" if loose else gated))
    if loose and scratch is not None:
        print(f"verdict-replay: the last run judged work that commit {gated[:7]} does not hold "
              f"({tree_state.said(last['uncommitted'])}), so this replays the checkout as it is now",
              file=sys.stderr)
        work = tree_state.read(repo, head, qa_root)
        if problem := tree_state.lay(repo, work, scratch):
            _remove_checkout(repo, scratch)
            scratch = None
    if scratch is None:
        print(f"verdict-replay: {problem}" + ("" if args.at else ", and the last run judged it. "
              "Fetch it, or name another commit with --at"), file=sys.stderr)
        return 2
    print(f"verdict-replay: fresh checkout of {repo} at {head[:7]} → {scratch}", file=sys.stderr)
    rows = []
    try:
        for f in todo:
            print(f"verdict-replay: running {f.get('id')}: {repro_of(f)['command']}", file=sys.stderr)
            row = replay_one(f, repo, scratch, qa_root, args.timeout)
            row.update(at=clock.stamp(), run_number=state.get("run_number"), checkout=head,
                       scratch=str(scratch), **({"uncommitted": tree_state.digest(work)}
                                                if tree_state.dirty(work) else {}))
            rows.append(row)
            mark = {"reproduced": "✓", "not reproduced": "✗", "could not run": "?"}[row["result"]]
            print(f"verdict-replay: {mark} {row['id']} {row['result']}"
                  + (" (NOT isolated)" if row.get("isolated") is False else "")
                  + " — " + "; ".join(row["checks"]), file=sys.stderr)
    finally:
        if not args.keep:
            _remove_checkout(repo, scratch)
    with (qa_root / REPLAYS_FILE).open("a", encoding="utf-8") as handle:
        for row in rows:
            handle.write(json.dumps(row, sort_keys=True) + "\n")
    results = [r["result"] for r in rows]
    leaky = [r["id"] for r in rows if r.get("isolated") is False]
    print(f"verdict-replay: {results.count('reproduced')} reproduced · "
          f"{results.count('not reproduced')} not reproduced · "
          f"{results.count('could not run')} could not run · {len(skipped)} without a repro"
          + (f" · {len(leaky)} not isolated ({', '.join(leaky)})" if leaky else "")
          + f" → {qa_root / REPLAYS_FILE}", file=sys.stderr)
    if results.count("reproduced") == len(results):
        return 0
    return 1 if "not reproduced" in results else 2


if __name__ == "__main__":
    sys.exit(main())
