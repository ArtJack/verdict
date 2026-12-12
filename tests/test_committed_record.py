"""The committed record names no one's home directory.

In team mode `.qa/` is committed with the code, and this repository is public. Seventeen of
its files carried the maintainer's home path until 2026-12-12 (VRD-F5): the harness wrote its
own absolute path into every state and report, and reports quoted test output that named
paths under the home directory. The harness now writes `~` for the home, and the files were
scrubbed. A record branch written by an older harness would bring the paths back (PR #231
adds four), so the check runs on whatever `git ls-files .qa` lists.
"""

import re
import subprocess
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent.parent
# `/Users/<name>/` on macOS, `/home/<name>/` on Linux. A path written `~/…` passes.
HOME_PATH = re.compile(r"/(?:Users|home)/[A-Za-z0-9._-]+/")


def _tracked_record() -> list:
    listed = subprocess.run(["git", "ls-files", "-z", ".qa"], cwd=REPO,
                            capture_output=True, text=True)
    if listed.returncode != 0:
        pytest.skip(f"not a git checkout, so there is no committed record: {listed.stderr.strip()}")
    return [rel for rel in listed.stdout.split("\0") if rel]


def test_no_committed_record_file_names_a_home_directory():
    tracked = _tracked_record()
    assert ".qa/state.json" in tracked, "the record this test guards is not in the listing"
    found = []
    for rel in tracked:
        try:
            text = (REPO / rel).read_text(encoding="utf-8", errors="replace")
        except OSError as exc:                      # listed but unreadable: said, not passed over
            found.append(f"{rel}: could not be read ({exc})")
            continue
        for number, line in enumerate(text.splitlines(), 1):
            if HOME_PATH.search(line):
                found.append(f"{rel}:{number}")
    assert not found, ("a committed record file names a home directory; write it `~/…` "
                       "or leave the path out:\n  " + "\n  ".join(found))
