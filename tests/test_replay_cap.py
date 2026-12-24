"""Which repros are asked when a record holds more than a run asks, and where the rest are named.

Of 14 open findings the one that had been fixed was the last, and it was never compared with the commit before,
on any night: nothing on the finding, on the screen or in the report said so (review of 2026-12-24).
"""

import pytest

from test_replay_earned import PY, commit, finding, run
from verdict_mcp import tree_state
from verdict_mcp.replay_measure import MEASURE_MAX_FINDINGS, measure_findings

BUG, FIX = "def total(items):\n    return sum(items) - 1\n", "def total(items):\n    return sum(items)\n"


def opened(n, **over):
    return {"id": f"W-F-{n}", "severity": "Major", "status": "open", "evidence": [f"m{n}.py:2"],
            "repro": {"command": "ask"}, **over}


def asked(repo, findings, was, qa_root, cap=2, tree=None):
    """→ the ids that were asked, in order, and the notes."""
    ids = []

    def ask(f, *_args, **_kwargs):
        ids.append(f["id"])
        return {"id": f["id"], "result": "reproduced", "checks": []}
    _, notes = measure_findings(repo, findings, was, qa_root, "now", cap=cap, run=ask, tree=tree)
    return list(dict.fromkeys(ids)), notes


@pytest.fixture()
def four(repo):
    before = commit(repo, {f"m{n}.py": BUG for n in range(1, 5)})
    return repo, before


def test_a_finding_whose_file_changed_is_asked_before_the_cut(four, qa_root):
    repo, before = four
    todo = [opened(n) for n in range(1, 5)]
    assert asked(repo, todo, before, qa_root)[0] == ["W-F-1", "W-F-2"], "nothing changed: as they came"
    commit(repo, {"m4.py": FIX, "m3.py": FIX})
    ids, notes = asked(repo, todo, before, qa_root)
    assert ids == ["W-F-3", "W-F-4"]
    assert "replay capped at 2 of 4 open findings with a repro (Major+ first); not asked: W-F-1, W-F-2" in notes
    assert asked(repo, todo, None, qa_root)[0] == ["W-F-1", "W-F-2"], "with no commit before, nothing says what changed"
    assert asked(repo, todo, before, qa_root, cap=4)[0] == [f"W-F-{n}" for n in range(1, 5)]


def test_a_minor_goes_after_every_major_whatever_changed(four, qa_root):
    repo, before = four
    commit(repo, {"m1.py": FIX, "m4.py": FIX})
    todo = [opened(1, severity="Minor"), opened(2), opened(3), opened(4, severity="Critical")]
    assert asked(repo, todo, before, qa_root, cap=3)[0] == ["W-F-4", "W-F-2", "W-F-3"]
    assert asked(repo, todo[:1] + [opened(5, severity="Minor")] + todo[1:], before, qa_root, cap=4)[0] == [
        "W-F-4", "W-F-2", "W-F-3", "W-F-1"], "and among the Minors too"


@pytest.mark.parametrize("cites", [
    {"evidence": ["./m4.py:2"]}, {"evidence": ["m1.py:2", "called from m4.py:1"]},
    {"evidence": ["m1.py:2"], "root_cause": {"class": {"name": "one short", "sites": ["m1.py:2", "m4.py:2"]}}}])
def test_every_place_of_a_finding_counts(cites, four, qa_root):
    repo, before = four
    commit(repo, {"m4.py": FIX})
    assert asked(repo, [opened(1), opened(2), opened(9, **cites)], before, qa_root)[0] == ["W-F-9", "W-F-1"]


def test_work_that_is_not_committed_counts(four, qa_root):
    repo, before = four
    (repo / "m3.py").write_text(FIX, encoding="utf-8")
    ids, _ = asked(repo, [opened(n) for n in range(1, 5)], before, qa_root, tree=tree_state.read(repo, before))
    assert ids == ["W-F-3", "W-F-1"]


def test_a_project_in_a_folder_is_cited_from_there(repo, qa_root):
    before = commit(repo, {f"services/billing/m{n}.py": BUG for n in range(1, 4)})
    commit(repo, {"services/billing/m3.py": FIX, "m1.py": "another\n"})
    ids, _ = asked(repo / "services" / "billing", [opened(n) for n in range(1, 4)], before, qa_root)
    assert ids == ["W-F-3", "W-F-1"]


def test_a_long_list_is_cut_at_a_whole_id(four, qa_root):
    repo, before = four
    _, notes = asked(repo, [opened(n) for n in range(1, 31)], before, qa_root)
    (note,) = [n for n in notes if "capped" in n]
    assert note.endswith("W-F-21, W-F-22 and 8 more")
    _, notes = asked(repo, [opened(n) for n in range(1, 23)], before, qa_root)
    (note,) = [n for n in notes if "capped" in n]
    assert note.endswith("W-F-21, W-F-22")


def test_the_report_says_what_was_not_asked(repo, qa_root, capsys):
    many = range(1, MEASURE_MAX_FINDINGS + 3)
    commit(repo, {f"m{n}.py": BUG for n in many})
    code, state = run(repo, qa_root, findings=[finding(
        {"command": f"{PY} -c \"import m{n}; assert m{n}.total([2, 3]) == 5\"",
         "expect": {"exit": 1, "stderr_contains": "AssertionError"}},
        fid=f"W-F-{n}", severity="Major", evidence=[f"m{n}.py:2 `sum(items) - 1`"]) for n in many])
    assert code == 0 and not [line for line in state["not_tested"] if "capped" in line], capsys.readouterr().err
    last = many[-1]
    commit(repo, {f"m{last}.py": FIX})
    capsys.readouterr()
    code, state = run(repo, qa_root)
    said, by_id = capsys.readouterr().err, {f["id"]: f for f in state["findings"]}
    line = (f"replay capped at {len(many) - 2} of {len(many)} open findings with a repro (Major+ first); not asked: "
            f"W-F-{last - 2}, W-F-{last - 1}")
    assert code == 0 and by_id[f"W-F-{last}"]["status"] == "resolved", said
    assert f"verdict-facts: {line}" in said and state["not_tested"].count(line) == 1
    assert line in (qa_root / state["last_run"]["report"]).read_text(encoding="utf-8")
