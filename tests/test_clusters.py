"""Where defects cluster (§8, principle 4), computed by the harness, not recalled by the tester.

The ISTQB audit of 2026-11-29 found clusters computed by hand in the one run that tried. `hotspots()`
already ranked them, but only the MCP server called it. Now verdict-facts hands the ranking over the
previous record to the tester, and the report shows the record's clusters with the runs behind them.
"""

import json

from verdict_mcp.harness import collect, render_report
from verdict_mcp.report_sections import _render_clusters


def finding(fid, path, severity="Major", status="open"):
    return {"id": fid, "title": f"defect in {path}", "severity": severity, "priority": "P1",
            "status": status, "confidence": "proven", "failure_classification": "REAL_DEFECT",
            "evidence": [f"{path}:3 the guard is missing"]}


def record(findings, run_number=4):
    return {"project": "widget", "run_number": run_number, "verdict": "fail", "findings": findings}


def test_facts_carry_the_clusters_of_the_previous_record(repo, qa_root):
    findings = [finding("W-F-1", "src/orders.py", "Critical"), finding("W-F-2", "src/orders.py"),
                finding("W-F-3", "src/orders.py", status="resolved"), finding("W-F-4", "src/ui.py", "Minor")]
    (qa_root / "state.json").write_text(json.dumps(record(findings)), encoding="utf-8")
    facts = collect(repo, qa_root, [])
    top = facts["hotspots"]["hotspots"][0]
    assert top == {"path": "src/orders.py", "findings": 3, "open": 2, "weight": 9.0}
    assert facts["hotspots"]["runs_of_history"] == 4


def test_no_previous_findings_means_no_clusters_in_the_facts(repo, qa_root):
    assert "hotspots" not in collect(repo, qa_root, [])
    (qa_root / "state.json").write_text(json.dumps(record([])), encoding="utf-8")
    assert "hotspots" not in collect(repo, qa_root, [])


def test_the_report_names_files_with_two_or_more_findings_and_the_runs_behind_them():
    state = record([finding("W-F-1", "src/orders.py", "Critical"), finding("W-F-2", "src/orders.py"),
                    finding("W-F-4", "src/ui.py", "Minor")], run_number=2)
    lines = _render_clusters(state)
    text = "\n".join(lines)
    assert "## Where defects cluster" in text
    assert "- `src/orders.py`: 2 finding(s), 2 open, weight 7.0" in text
    assert "src/ui.py" not in text, "one finding in a file is not a cluster"
    assert "over 2 run(s): a snapshot, not yet a pattern." in text
    assert "## Where defects cluster" in render_report({**state, "not_tested": ["x"]})


def test_one_finding_per_file_renders_no_cluster_section():
    state = record([finding("W-F-1", "src/a.py"), finding("W-F-2", "src/b.py")])
    assert _render_clusters(state) == []
    assert "Where defects cluster" not in render_report({**state, "not_tested": ["x"]})


def test_a_long_record_drops_the_snapshot_warning():
    state = record([finding("W-F-1", "src/a.py"), finding("W-F-2", "src/a.py")], run_number=7)
    assert "over 7 run(s)." in "\n".join(_render_clusters(state))
