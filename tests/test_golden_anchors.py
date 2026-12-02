"""The golden run-2 record carries evidence anchors, so the seeded delta measures drift.

Until 2026-12-02 the record the seeded pricer mode plants had none: it was authored
before 0.83.0 anchored evidence. `evidence_drift` then read "unavailable", a tester told
to defer to that fact re-filed every finding, and the `still-open-by-id` row went
unearned in every pair after 2026-09-07. The anchors are computed against rev-A with the
harness's own functions, so they are what a finalize would have written.
"""

import json
from pathlib import Path

from verdict_mcp.anchors import anchors_for, blob_sha, evidence_drift
from verdict_mcp.finalize_ids import _anchor_texts

FIXTURES = Path(__file__).resolve().parent.parent / "eval" / "fixtures"
GOLDEN = json.loads((FIXTURES / "golden" / "state.json").read_text(encoding="utf-8"))
OPEN = [f for f in GOLDEN["findings"] if f.get("status") == "open"]


def _lf(path: Path) -> bytes:
    """The file as git stores it. A Windows checkout carries CRLF, which moves the whole
    file's blob hash and never a line's (CI, 2026-12-02)."""
    return path.read_bytes().replace(b"\r\n", b"\n")


def _no_blob(anchors):
    return [{k: v for k, v in a.items() if k != "blob"} for a in anchors]


def test_every_open_finding_is_anchored_as_a_finalize_on_rev_a_would_anchor_it():
    for f in OPEN:
        got = f.get("anchors", [])
        assert _no_blob(got) == _no_blob(anchors_for(FIXTURES / "pricer", _anchor_texts(f))), f["id"]
        for a in got:
            assert a["blob"] == blob_sha(_lf(FIXTURES / "pricer" / a["path"]))[:12], a["ref"]
    refs = sum(len(f.get("anchors", [])) for f in OPEN)
    assert GOLDEN["evidence_anchors"] == {"status": "measured", "refs": refs, "unresolvable": 0}


def test_rev_b_keeps_the_floor_line_moves_two_test_lines_and_changes_one():
    """What a seeded delta reads: one finding to carry as is, two to carry where they moved,
    one whose cited assertion rev-B rewrote."""
    drift = evidence_drift(FIXTURES / "pricer_rev_b", OPEN, [], [])
    assert drift["status"] == "measured"
    assert {fid: v["drift"] for fid, v in drift["findings"].items()} == {
        "PRICER-F-001": "unchanged", "PRICER-F-002": "moved",
        "PRICER-F-006": "moved", "PRICER-F-007": "changed"}
