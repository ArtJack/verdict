"""A record file that cannot be read is a damaged record, never an absent one.

Found 2026-12-22: `state.json` with an ordinary merge conflict in it read as "no previous state".
The next run was run 1 with no findings, and the gate exited 0 over the Critical it had lost.
"""

import json

import pytest

from conftest import judgment
from verdict_mcp import small
from verdict_mcp.harness import facts_main, finalize_main


class NeverAsked(small.Model):
    def ask(self, prompt, max_tokens=1200):
        raise AssertionError("a run over a damaged record asks nothing")


def conflicted(value) -> str:
    text = json.dumps(value, indent=1)
    return f"<<<<<<< HEAD\n{text}\n=======\n{text}\n>>>>>>> other\n"


STATE = {"project": "W", "run_number": 7, "verdict": "fail",
         "findings": [{"id": "W-F-1", "status": "open", "severity": "Critical"}]}


def run_writer(writer, repo, root) -> int:
    if writer == "facts":
        return facts_main(["--repo", str(repo), "--qa-root", str(root), "--gate", "suite=true"])
    if writer == "finalize":
        (root / "facts.json").write_text(json.dumps({"project": "W", "run_number": 1}), encoding="utf-8")
        (root / "judgment.json").write_text(json.dumps(judgment()), encoding="utf-8")
        return finalize_main(["--qa-root", str(root), "--judgment", str(root / "judgment.json")])
    return small.run(repo, root, NeverAsked("m", "http://gateway.test", "t"), 4, "true", 0, delta=True)


@pytest.mark.parametrize("name", ["state.json", "outcomes.json", "questions.json"])
@pytest.mark.parametrize("writer", ["facts", "finalize", "local"])
def test_no_writer_takes_a_damaged_record_for_a_missing_one(writer, name, repo, qa_root, capsys):
    if name != "state.json":
        (qa_root / "state.json").write_text(json.dumps(STATE), encoding="utf-8")
    text = conflicted(STATE)
    (qa_root / name).write_text(text, encoding="utf-8")
    before = sorted(p.name for p in qa_root.iterdir())
    assert run_writer(writer, repo, qa_root) != 0
    err = capsys.readouterr().err
    assert "refusing to run over a damaged record" in err and name in err and "cannot be read" in err
    assert (qa_root / name).read_text(encoding="utf-8") == text, "the damaged file is left as it was"
    assert not (qa_root / "state.json.prev").exists()
    written = {"facts.json", "judgment.json"} if writer == "finalize" else set()
    assert set(p.name for p in qa_root.iterdir()) == set(before) | written, "nothing else was written"
    assert ("restore state.json.prev" in err) is (name == "state.json"), "only the state has a copy"


@pytest.mark.parametrize("text", ["", "[]", "null", "{"])
def test_a_state_that_holds_no_object_is_damaged_too(text, repo, qa_root, capsys):
    (qa_root / "state.json").write_text(text, encoding="utf-8")
    assert run_writer("facts", repo, qa_root) == 2
    assert "state.json cannot be read" in capsys.readouterr().err


def test_a_missing_record_is_still_a_first_run(repo, qa_root):
    assert run_writer("facts", repo, qa_root) == 0
    facts = json.loads((qa_root / "facts.json").read_text(encoding="utf-8"))
    assert (facts["run_number"], facts["run_type"]) == (1, "baseline")
