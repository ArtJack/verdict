"""The SWE-bench ledgers name no one's home directory.

`eval/swebench/results.jsonl` and `results-plain.jsonl` are committed, and this repository
is public. Until 2026-12-12, 94 of their lines named the maintainer's home directory: the
run's archive and log, the plugin root, the instruction files a session loaded, the test
command, and tracebacks quoted in a note. The ledger now writes the home directory as `~`,
and the one reader that opens a path from a row, the rescore's archive, expands it back.
"""

import json
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "eval"))

import swebench  # noqa: E402


def _home(tmp_path, monkeypatch):
    home = tmp_path / "home" / "someone"
    home.mkdir(parents=True)
    monkeypatch.setenv("HOME", str(home))
    monkeypatch.setenv("USERPROFILE", str(home))    # what Windows reads for `~`, not HOME
    return home


def _names(home, text):
    """Whether `text` names the home directory: as written, or as JSON escapes it (on
    Windows every backslash is doubled, so the plain form never appears in a ledger)."""
    return str(home) in text or json.dumps(str(home))[1:-1] in text


def test_a_ledger_row_is_written_with_the_home_directory_as_a_tilde(tmp_path, monkeypatch):
    home = _home(tmp_path, monkeypatch)
    ledger = tmp_path / "results.jsonl"
    row = {"instance_id": "a__b-1", "archive": f"{home}/.cache/verdict-swebench/runs/a__b-1",
           "note": f'withheld tests do not pass: File "{home}/.cache/w/x.py", line 3',
           "run": {"instructions": [f"{home}/.claude/CLAUDE.md"]}}
    swebench.append_result(row, ledger)
    assert not _names(home, ledger.read_text(encoding="utf-8")), "appended with the home in it"
    assert row["archive"].startswith(str(home)), "the caller's row is not changed"

    swebench.rewrite_result({**row, "score": {"any_hit": True}}, ledger)    # the rescore path
    assert not _names(home, ledger.read_text(encoding="utf-8")), "rewritten with the home in it"
    (back,) = swebench.load_results(ledger)
    assert back["archive"] == "~/.cache/verdict-swebench/runs/a__b-1"
    assert back["note"] == 'withheld tests do not pass: File "~/.cache/w/x.py", line 3'
    assert back["run"]["instructions"] == ["~/.claude/CLAUDE.md"]
    assert back["score"] == {"any_hit": True}


def test_a_directory_that_only_starts_like_the_home_directory_is_left_alone(tmp_path,
                                                                           monkeypatch):
    home = _home(tmp_path, monkeypatch)
    row = {"archive": f"{home}2/runs/x"}
    assert json.loads(swebench.ledger_line(row)) == row


def test_the_home_directory_alone_is_written_as_a_tilde_too(tmp_path, monkeypatch):
    """Not only `<home>/`: a working directory that is the home itself, a quoted path that
    ends at it, a search path that lists it (the local gate on 2026-12-12 found the first)."""
    home = _home(tmp_path, monkeypatch)
    line = swebench.ledger_line({"cwd": str(home), "note": f"ran in '{home}': exit 1",
                                 "env": f"PATH={home}:/usr/bin"})
    assert not _names(home, line)
    assert json.loads(line) == {"cwd": "~", "note": "ran in '~': exit 1",
                                "env": "PATH=~:/usr/bin"}
    others = {"a": f"{home}.bak/x", "b": f"{home}-old", "c": f"{home}_2"}
    assert json.loads(swebench.ledger_line(others)) == others


def test_rescore_finds_an_archive_the_ledger_wrote_with_a_tilde(tmp_path, monkeypatch):
    home = _home(tmp_path, monkeypatch)
    qa = home / ".cache" / "verdict-swebench" / "runs" / "a__b-1" / "qa"
    qa.mkdir(parents=True)
    row = {"instance_id": "a__b-1", "archive": "~/.cache/verdict-swebench/runs/a__b-1"}
    assert swebench.archived_qa(row, "a__b-1") == qa and qa.is_dir()
