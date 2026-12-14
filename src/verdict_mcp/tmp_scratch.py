"""The `/tmp/verdict-*` scratch a tester made, cleared when its run is over.

The tester reproduces in a scratch copy under `/tmp` (agents/verdict.md: reproduce "in a
scratch copy of the tree (`/tmp` …)") and names the copy itself, as in
`/tmp/verdict-pricer-run3`. Nothing removed those copies. Eleven entries, 154 MB, from the
2026-12-09 pricer evals were still there two days later (LEG-I4, the 2026-12-10 review).

A run can tell which entries are its own: they were not there when its session started, and
its transcripts name them. `verdict-run` removes those once the run has written its state,
and keeps them when it has not, since a lost run's scratch is the evidence for what went
wrong. The eval moves them into the run's workdir, which goes with the run unless the run is
kept. Every other entry under `/tmp` belongs to someone else and stays.

Not covered:
- a tester started outside `verdict-run` and the eval, such as an agent a desktop session
  spawns: nothing wraps that session;
- a copy only a relative path or a variable names, since the transcript never spells it out;
- two runs at once whose testers pick the same name: the first to finish takes the entry.
"""

from __future__ import annotations

import re
import shutil
from pathlib import Path

try:
    from .usage import session_transcripts
except ImportError:  # bare-script execution
    from usage import session_transcripts

TMP = Path("/tmp")
PREFIX = "verdict-"
# `/tmp/verdict-…`, or `/private/tmp/verdict-…` as macOS resolves it. The name stops at a
# slash, a quote or a backslash, so a path inside the copy and a JSON escape are not in it.
NAMED = re.compile(r"(?:/private)?/tmp/(" + PREFIX + r"[A-Za-z0-9._-]+)")


def snapshot(root: Path = TMP) -> set[str]:
    """The `verdict-*` entries directly under `root` now."""
    try:
        return {p.name for p in root.iterdir() if p.name.startswith(PREFIX)}
    except OSError:
        return set()


def named_in(files) -> set[str]:
    """Every `/tmp/verdict-*` name the transcripts spell out. A name at the end of a
    sentence is also taken without its full stop."""
    names: set[str] = set()
    for path in files:
        try:
            text = Path(path).read_text(encoding="utf-8", errors="replace")
        except OSError:
            continue
        for name in NAMED.findall(text):
            names.update({name, name.rstrip(".")})
    return names


def own(before: set[str], files, root: Path = TMP) -> list[str]:
    """The entries that are new since `before` and that the transcripts name."""
    return sorted((snapshot(root) - before) & named_in(files))


def tidy(names, into: Path | None = None, root: Path = TMP) -> dict:
    """Move each entry under `into`, or remove it when `into` is None.
    → {"done": [...], "failed": {name: why}}. A link is removed as a link, never followed."""
    done, failed = [], {}
    for name in names:
        path = root / name
        try:
            if into is not None:
                into.mkdir(parents=True, exist_ok=True)
                shutil.move(str(path), str(into / name))
            elif path.is_symlink() or not path.is_dir():
                path.unlink()
            else:
                shutil.rmtree(path)
            done.append(name)
        except OSError as exc:
            failed[name] = str(exc)
    return {"done": done, "failed": failed}


def after_run(before: set[str], sessions, config_dir=None, finished: bool = True,
              root: Path = TMP) -> str | None:
    """`verdict-run`'s step once its sessions are over → a line to print, or None when the
    tester left nothing under `root`.

    Never raises. The run has written its state by now, and a box that keeps the Claude
    directory unreadable raised out of `verdict-run` here, past its gate result (the
    2026-12-12 branch gate: 29 tests red inside the box, green outside it). The transcripts
    are what tell the run's own entries from everyone else's, so without them nothing is
    removed, and the line says so rather than reading as nothing left."""
    try:
        files = [f for sid in sessions for f in session_transcripts(sid, config_dir)]
    except OSError as exc:
        return (f"the tester's scratch under {root} is left as it is: the transcripts that "
                f"name it could not be read ({exc})")
    mine = own(before, files, root)
    if not mine:
        return None
    listed = ", ".join(str(root / n) for n in mine)
    if not finished:
        return f"the tester's scratch is kept, because the run wrote no state: {listed}"
    out = tidy(mine, root=root)
    said = ([f"removed the tester's scratch: {', '.join(str(root / n) for n in out['done'])}"]
            if out["done"] else [])
    said += [f"could not remove the tester's scratch at {root / n}: {why}"
             for n, why in out["failed"].items()]
    return "; ".join(said)


def settle(before: set[str], sessions, config_dir=None, finished: bool = True) -> None:
    """`after_run`, said on stdout when it cleared or kept something."""
    line = after_run(before, sessions, config_dir, finished)
    if line:
        print(f"verdict-run: {line}")
