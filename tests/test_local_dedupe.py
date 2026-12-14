"""One defect, one finding.

On 2026-12-11 a local gate filed two findings on one web project at the same line of one route
file: the same off-by-one in a length check, read once in the function and once in the markup
excerpt beside it. The harness knew a finding by its path and its title, so two titles made two
findings (P-64).
"""

import json
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "src"))
from verdict_mcp.local_dedupe import also_claimed, cited_site, same_defect  # noqa: E402

from test_local_delta import ScriptedModel, git  # noqa: E402
from test_local_gate import gate_run, throwaway_root  # noqa: E402


def claim(path="web/route.tsx", line=135, title="title longer than 60 is cut at 59",
          kind="REAL_DEFECT", confidence="hypothesis"):
    return {"title": title, "failure_classification": kind, "confidence": confidence,
            "evidence": [f"{path}:{line} — read against the function's own contract",
                         "excerpt:\n..."]}


def test_the_cited_site_is_the_first_path_and_line_of_the_evidence():
    assert cited_site(claim()) == ("web/route.tsx", 135)
    proven = claim()
    proven["evidence"].insert(0, "COUNTERFACTUAL (both runs in the scratch copy at /tmp/x): …")
    assert cited_site(proven) == ("web/route.tsx", 135)
    assert cited_site({"evidence": ["src/app/og/[card]/page.tsx:9 — read"]}) == \
        ("src/app/og/[card]/page.tsx", 9)
    assert cited_site({"evidence": ["no site here"]}) is None


def test_the_same_line_and_kind_is_the_same_defect_and_nothing_else_is():
    first = claim()
    filed = [first]
    assert same_defect(claim(title="off by one in the title cut"), filed) is first
    assert same_defect(claim(line=136), filed) is None, "another line"
    assert same_defect(claim(path="web/other.tsx"), filed) is None, "another file"
    assert same_defect(claim(kind="BRITTLE_TEST"), filed) is None, "another kind of defect"
    assert same_defect(claim(), filed, keep_id=True) is None, "a regression keeps its own id"
    assert same_defect(claim(confidence="proven"), filed) is None, \
        "a proof is never folded under a hypothesis"
    assert same_defect(claim(), [claim(confidence="proven")]) is not None


def test_a_fold_keeps_the_second_title_and_adds_no_line_twice():
    twin = claim()
    again = claim(title="off by one in the title cut")
    again["evidence"].append("a line only the second reading had")
    merged = also_claimed(twin, again)
    assert merged[:2] == twin["evidence"]
    assert "the same line, read again: off by one in the title cut" in merged
    assert merged.count("excerpt:\n...") == 1 and merged[-1] == "a line only the second reading had"
    assert also_claimed(twin, claim()) == twin["evidence"], "the same identity adds no title"


# ── a run ────────────────────────────────────────────────────────────────────

MOD = ('def count_long(items):\n'
       '    """How many items are longer than 60."""\n'
       '    def long(item):\n'
       '        return len(item) > 60\n'
       '    return sum(1 for i in items if long(i))\n')


def nested_repo(tmp_path):
    """One changed line that sits in two chunks: the inner function and the outer one."""
    repo = tmp_path / "Nest"
    repo.mkdir()
    git(repo, "init", "-qb", "main")
    (repo / "mod.py").write_text(MOD.replace("> 60", ">= 60"), encoding="utf-8")
    git(repo, "add", "-A")
    git(repo, "commit", "-qm", "base")
    base = git(repo, "rev-parse", "HEAD")
    (repo / "mod.py").write_text(MOD, encoding="utf-8")
    git(repo, "commit", "-qam", "the change")
    return repo, f"{base}..HEAD"


def mismatch():
    return {"verdict": "mismatch", "line": 4, "mechanism": "an item of exactly 60 is not counted"}


def real(title):
    return {"is_real": True, "severity": "Minor", "title": title}


def test_two_readings_of_one_line_file_one_finding(tmp_path):
    repo, sha_range = nested_repo(tmp_path)
    qa = throwaway_root(tmp_path)
    model = ScriptedModel([mismatch(), real("an item of exactly 60 is left out"),
                           mismatch(), real("off by one in the length check")])
    assert gate_run(repo, qa, sha_range, model=model) == 0
    files = sorted((qa / "findings").glob("*.json"))
    found = [json.loads(p.read_text(encoding="utf-8")) for p in files]
    assert len(found) == 1, [f["title"] for f in found]
    evidence = found[0]["evidence"]
    assert any(e.startswith("the same line, read again: ") for e in evidence), evidence


def test_one_line_read_twice_is_one_lead_in_a_project_with_a_record(tmp_path):
    """With a record, an unproven claim is a lead, not a finding; one defect is one lead too."""
    from test_local_delta import delta, project
    repo, qa = project(tmp_path)
    (repo / "mod.py").write_text(MOD, encoding="utf-8")
    git(repo, "add", "-A")
    git(repo, "commit", "-qm", "a nested function")
    model = ScriptedModel([mismatch(), real("an item of exactly 60 is left out"),
                           mismatch(), real("off by one in the length check")])
    assert delta(repo, qa, model) == 0
    leads = json.loads((qa / "leads.json").read_text(encoding="utf-8"))["leads"]
    at = [x for x in leads if x["path"] == "mod.py" and x["line"] == 4]
    assert len(at) == 1, leads
