"""Files the profile says hold defects on purpose are not read as the project's code.

On 2026-12-11 a local gate over 89 of Verdict's own commits filed 11 findings, and 8 of them cited
`eval/fixtures/`: two skip markers its answer key plants, and six "defects" in a fixture whose
defects are the point. The profile says so in its prose; the engine read only its front matter
(P-64). The prose is now read for them, and a `seeded:` list in the front matter, when there is
one, says it outright.
"""

import json
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "src"))
from verdict_mcp.local_seeded import (is_seeded, listed_seeded, seeded_of,  # noqa: E402
                                     seeded_paths, without_seeded)
from verdict_mcp.profile import load as load_profile  # noqa: E402

from test_local_delta import ScriptedModel, git  # noqa: E402
from test_local_gate import GATE, gate_run  # noqa: E402

PROFILE = """---
gates:
  suite: {gate}
# seeded fixtures in `front/matter/` are a comment, not prose
---

# QA Profile — seedy

Project-Key: seedy

## Layout

- `src/` — the product.
- `lab/` — the scorer (`score.py`), answer keys, and fixtures containing
  **intentionally seeded defects**.
- `docs/fixtures/` — sample payloads for the docs.

## Rules

1. `pytest.ini` keeps `testpaths = tests`: the seeded-defect fixtures under
   `lab/fixtures/` must never be collected by the project suite.
2. Planted bugs also live in `samples/broken/`, for the reader's eval.
3. Test fixtures under `tests/` and `helpers/` are fair game.
"""


def test_the_prose_names_the_seeded_folders_and_nothing_beside_them():
    got = seeded_paths(PROFILE.format(gate="true"))
    assert [p for p, _ in got] == ["lab/fixtures/", "samples/broken/"]
    lines = PROFILE.splitlines()
    for path, line in got:
        statement = lines[line - 1]
        assert statement.lstrip().startswith(("1.", "2.")), (path, line, statement)
    # `lab/` holds the scorer too; `docs/fixtures/` and `tests/` are named by no statement about
    # planted defects; the front matter's comment is not prose.


LISTED = """---
gates:
  suite: true
seeded: lab/fixtures/, ./samples/one.py, /abs/fixtures/, ../outside/
---

# QA Profile — listed

Planted bugs also live in `samples/broken/`, for the reader's eval.
"""


def test_an_explicit_list_is_taken_and_the_prose_is_not_read_beside_it(tmp_path):
    notes: list = []
    assert listed_seeded(LISTED, notes) == [("lab/fixtures/", 4), ("samples/one.py", 4)]
    assert [n.split("'")[1] for n in notes] == ["/abs/fixtures/", "../outside/"], notes
    assert all("not a path inside the repository" in n for n in notes), notes
    (tmp_path / "profile.md").write_text(LISTED, encoding="utf-8")
    assert [p for p, _ in seeded_of(tmp_path)] == ["lab/fixtures/", "samples/one.py"]


def test_without_a_list_the_prose_is_read_and_a_bare_key_says_nothing_is_seeded(tmp_path):
    prose = PROFILE.format(gate="true")
    assert listed_seeded(prose) is None
    (tmp_path / "profile.md").write_text(prose, encoding="utf-8")
    assert [p for p, _ in seeded_of(tmp_path)] == ["lab/fixtures/", "samples/broken/"]
    (tmp_path / "profile.md").write_text(prose.replace("\n---\n\n#", "\nseeded:\n---\n\n#", 1),
                                         encoding="utf-8")
    assert seeded_of(tmp_path) == [], "an empty list is an answer: nothing is seeded"


def test_the_profile_counts_seeded_among_the_keys_it_reads(tmp_path):
    (tmp_path / "profile.md").write_text(LISTED, encoding="utf-8")
    config, notes = load_profile(tmp_path)
    assert config["seeded"].startswith("lab/fixtures/")
    assert not [n for n in notes if "not read by the harness" in n], notes


def test_a_folder_is_a_prefix_and_a_file_is_itself():
    seeded = [("lab/fixtures/", 9), ("samples/one.py", 10)]
    assert is_seeded("lab/fixtures/pricer/test_pricer.py", seeded)
    assert is_seeded("./lab/fixtures/x.py", seeded)
    assert not is_seeded("lab/fixtures-old/x.py", seeded)
    assert not is_seeded("lab/score.py", seeded)
    assert is_seeded("samples/one.py", seeded) and not is_seeded("samples/one.pyc", seeded)
    assert without_seeded(["a.py", "lab/fixtures/b.py"], seeded) == (["a.py"], ["lab/fixtures/b.py"])
    assert without_seeded(["a.py"], []) == (["a.py"], [])


# ── a run ────────────────────────────────────────────────────────────────────

CODE = "def kept(x):\n    \"\"\"Add one.\"\"\"\n    return x + 1\n"
PLANTED = "def broken(x):\n    \"\"\"Add one.\"\"\"\n    return x + 2\n"
SKIPPED = ("import pytest\n\n\n@pytest.mark.skip(reason=\"flaky, look later\")\n"
           "def test_broken():\n    assert True\n")


def seedy(tmp_path, stated=True):
    """A repo whose range changes its own code and a seeded fixture, and a QA root whose
    profile says (or, for the control, does not say) that the fixture is seeded."""
    repo = tmp_path / "Seedy"
    (repo / "lab" / "fixtures").mkdir(parents=True)
    git(repo, "init", "-qb", "main")
    (repo / "mod.py").write_text(CODE, encoding="utf-8")
    (repo / "lab" / "fixtures" / "planted.py").write_text(PLANTED, encoding="utf-8")
    (repo / "lab" / "fixtures" / "test_planted.py").write_text(SKIPPED, encoding="utf-8")
    git(repo, "add", "-A")
    git(repo, "commit", "-qm", "base")
    base = git(repo, "rev-parse", "HEAD")
    (repo / "mod.py").write_text(CODE.replace("x + 1", "x + 1  # the change"), encoding="utf-8")
    (repo / "lab" / "fixtures" / "planted.py").write_text(
        PLANTED.replace("x + 2", "x + 2  # planted"), encoding="utf-8")
    git(repo, "commit", "-qam", "the change")
    qa = tmp_path / "seedy.qa"
    qa.mkdir()
    profile = PROFILE.format(gate=GATE)
    if not stated:
        profile = profile.replace("seeded-defect fixtures", "fixtures").replace(
            "intentionally seeded defects", "examples")
    (qa / "profile.md").write_text(profile, encoding="utf-8")
    return repo, qa, f"{base}..HEAD"


def findings_of(qa):
    return [json.loads(p.read_text(encoding="utf-8")) for p in (qa / "findings").glob("*.json")]


def cites(finding, prefix):
    return any(str(e).startswith(prefix) for e in finding.get("evidence") or [])


def test_a_range_never_reads_or_scans_what_the_profile_calls_seeded(tmp_path, capsys):
    repo, qa, sha_range = seedy(tmp_path)
    model = ScriptedModel()
    assert gate_run(repo, qa, sha_range, model=model) == 0
    asked = "\n".join(model.prompts)
    assert "def kept(" in asked, "the project's own change is still read"
    assert "def broken(" not in asked, "the seeded fixture is not"
    assert not [f for f in findings_of(qa) if cites(f, "lab/fixtures/")], \
        "neither its code nor its skip marker is filed"
    state = json.loads((qa / "state.json").read_text(encoding="utf-8"))
    line = next(t for t in state["not_tested"] if "on purpose" in str(t))
    assert "`lab/fixtures/` (profile.md line" in line and "2 file(s)" in line, line
    assert "lab/fixtures/" in capsys.readouterr().err


def test_without_the_statement_the_fixture_is_read_like_any_code(tmp_path):
    """The control: the same repo, the profile silent about it. If this stopped reading the
    fixture, the test above would prove nothing."""
    repo, qa, sha_range = seedy(tmp_path, stated=False)
    model = ScriptedModel()
    assert gate_run(repo, qa, sha_range, model=model) == 0
    assert "def broken(" in "\n".join(model.prompts)
    assert [f for f in findings_of(qa) if cites(f, "lab/fixtures/test_planted.py")], \
        "the skip marker is filed when nobody said it is planted"


def test_a_baseline_skips_the_seeded_skip_markers_too(tmp_path):
    repo, qa, _ = seedy(tmp_path)
    model = ScriptedModel()
    assert gate_run(repo, qa, None, model=model) == 0
    assert "def broken(" not in "\n".join(model.prompts)
    assert not [f for f in findings_of(qa) if cites(f, "lab/fixtures/")]


def test_a_range_never_reads_what_the_seeded_list_names(tmp_path, capsys):
    """The prose silent about the fixture, the front matter naming it."""
    repo, qa, sha_range = seedy(tmp_path, stated=False)
    profile = (qa / "profile.md").read_text(encoding="utf-8")
    (qa / "profile.md").write_text(profile.replace(
        "\n---\n\n#", "\nseeded: lab/fixtures/, /abs/fixtures/\n---\n\n#", 1), encoding="utf-8")
    model = ScriptedModel()
    assert gate_run(repo, qa, sha_range, model=model) == 0
    asked = "\n".join(model.prompts)
    assert "def kept(" in asked and "def broken(" not in asked
    state = json.loads((qa / "state.json").read_text(encoding="utf-8"))
    line = next(t for t in state["not_tested"] if "on purpose" in str(t))
    assert "`lab/fixtures/` (profile.md line 5)" in line, line
    facts = json.loads((qa / "facts.json").read_text(encoding="utf-8"))
    assert [n for n in facts.get("profile_notes") or [] if "'/abs/fixtures/'" in n], facts.get(
        "profile_notes")
