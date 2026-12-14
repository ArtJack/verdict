"""The committed record and the eval's ledgers name no one's home directory.

In team mode `.qa/` is committed with the code, and this repository is public. Seventeen of
its files carried the maintainer's home path until 2026-12-12 (VRD-F5): the harness wrote its
own absolute path into every state and report, and reports quoted test output that named
paths under the home directory. The harness now writes `~` for the home, and the files were
scrubbed. A record branch written by an older harness would bring the paths back (PR #231
adds four), so the check runs on whatever `git ls-files .qa` lists.

The eval's JSONL ledgers are committed too: the SWE-bench ledgers named the home directory
in 94 lines until the same day, and their writer now writes `~` (tests/test_swebench_home.py).
`tests/` and `docs/` are left out: the home paths in them are made up (`/Users/x/`).

A gate's throwaway checkout strips the record from disk and keeps only the profile, while
the index still lists every record file. A tracked file gone from disk is read from the
index, which holds what a commit would carry, so the check still runs there and a clean
branch is not failed by its own gate. A file in neither place is said, not passed over.
"""

import re
import subprocess
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent.parent
# `/Users/<name>/` on macOS, `/home/<name>/` on Linux. A path written `~/…` passes.
HOME_PATH = re.compile(r"/(?:Users|home)/[A-Za-z0-9._-]+/")
GUARDED = (".qa", ":(glob)eval/**/*.jsonl")


def _tracked() -> list:
    listed = subprocess.run(["git", "ls-files", "-z", "--", *GUARDED], cwd=REPO,
                            capture_output=True, text=True)
    if listed.returncode != 0:
        pytest.skip(f"not a git checkout, so nothing is committed: {listed.stderr.strip()}")
    return [rel for rel in listed.stdout.split("\0") if rel]


def _read(rel: str, repo: Path = REPO) -> str:
    """The file as it is on disk, or, when a checkout removed it, as the index holds it."""
    path = repo / rel
    if path.exists():
        return path.read_text(encoding="utf-8", errors="replace")
    shown = subprocess.run(["git", "show", f":{rel}"], cwd=repo, capture_output=True)
    if shown.returncode != 0:
        raise OSError("not on disk and not in the index: "
                      + shown.stderr.decode("utf-8", errors="replace").strip())
    return shown.stdout.decode("utf-8", errors="replace")


def test_no_committed_record_or_eval_ledger_names_a_home_directory():
    tracked = _tracked()
    assert ".qa/state.json" in tracked, "the record this test guards is not in the listing"
    assert any(rel.startswith("eval/") for rel in tracked), "no eval ledger is in the listing"
    found = []
    for rel in tracked:
        try:
            text = _read(rel)
        except OSError as exc:                      # listed but unreadable: said, not passed over
            found.append(f"{rel}: could not be read ({exc})")
            continue
        for number, line in enumerate(text.splitlines(), 1):
            if HOME_PATH.search(line):
                found.append(f"{rel}:{number}")
    assert not found, (f"{len(found)} committed lines name a home directory; write the path "
                       "`~/…` or leave it out:\n  " + "\n  ".join(found))


def _index_only(tmp_path: Path) -> Path:
    subprocess.run(["git", "init", "-q"], cwd=tmp_path, check=True)
    (tmp_path / ".qa").mkdir()
    (tmp_path / ".qa" / "state.json").write_text('{"path": "/Users/x/p"}\n', encoding="utf-8")
    subprocess.run(["git", "add", ".qa/state.json"], cwd=tmp_path, check=True)
    (tmp_path / ".qa" / "state.json").unlink()
    return tmp_path


def test_a_record_file_a_gate_stripped_from_disk_is_read_from_the_index(tmp_path):
    repo = _index_only(tmp_path)
    assert HOME_PATH.search(_read(".qa/state.json", repo))


def test_a_file_in_neither_place_is_said(tmp_path):
    repo = _index_only(tmp_path)
    with pytest.raises(OSError, match="not on disk and not in the index"):
        _read(".qa/runs.jsonl", repo)
