"""The project's lessons reach the questions verdict-local asks.

agents/verdict.md §6 has the agent read `<qa-root>/lessons.md` before it judges: each entry is a
judgment a later run overturned, and it ends on the rule that came out of it. verdict-local never
read the file. A correction written after a miss reached neither the nightly nor any gate this
engine runs, so the same miss could come back every night.

Now the rules are read newest first, inside a fixed budget, and handed to the questions that judge
code. No file is no section, and the prompts are what they were. A file that is there and cannot
be read is said out loud, never taken for an empty one.
"""

import json
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "src"))
from verdict_mcp import local_lessons, small  # noqa: E402
from verdict_mcp.local_lessons import HEADING, LESSONS_BUDGET, RULE_MAX, read_lessons  # noqa: E402

from test_local_delta import _ByPrompt, git  # noqa: E402
from test_local_gate import gate_run, throwaway_root  # noqa: E402
from test_small import FakeModel  # noqa: E402

CODE_Q = "You are a software tester reading one function."
CLAIM_Q = "You are a software tester. A defect has been claimed in this function."
PROBE_Q = "You said this function is wrong:"

LESSONS = """# Lessons

## 2026-01-02 — a total read as a count
The run called the total a count; a later run measured it.
**Rule for future runs:** a total that sums prices is money; read its rounding
before its count.

## 2026-02-03 — a refusal path
The money rule: lowercase prose is not a rule, and neither is contract_rule: here.
Rule: when a new path applies an existing rule, compare it with the old path field by field.

## 2026-03-04 — a guard
The guard began to return None. **Rule: read every caller of a function that can now return None.**
"""

NEWEST_FIRST = [
    "read every caller of a function that can now return None.",
    "when a new path applies an existing rule, compare it with the old path field by field.",
    "a total that sums prices is money; read its rounding before its count.",
]


def qa_with(tmp_path, lessons=None, raw: bytes | None = None):
    qa = throwaway_root(tmp_path)
    if lessons is not None:
        (qa / "lessons.md").write_text(lessons, encoding="utf-8")
    if raw is not None:
        (qa / "lessons.md").write_bytes(raw)
    return qa


# ── reading the file ─────────────────────────────────────────────────────────

def test_no_file_gives_no_section(tmp_path):
    got = read_lessons(tmp_path)
    assert got.status == "none" and got.rules == []
    assert got.block() == "", "no file, no section: the questions are what they were"
    assert got.said() is None, "and nothing to say about a file nobody wrote"


def test_the_rules_come_newest_first_without_their_bold(tmp_path):
    (tmp_path / "lessons.md").write_text(LESSONS, encoding="utf-8")
    got = read_lessons(tmp_path)
    assert got.status == "read" and got.found == 3
    assert got.rules == NEWEST_FIRST
    block = got.block()
    assert block.startswith("\n\n" + HEADING)
    assert "**" not in block and "lowercase prose" not in block


def test_the_budget_holds_and_cuts_the_oldest(tmp_path):
    entries = "".join(f"\n## 2026-01-{i:02d}\nRule: rule number {i} " + "word " * 60 + "\n"
                      for i in range(1, 21))
    (tmp_path / "lessons.md").write_text(entries, encoding="utf-8")
    got = read_lessons(tmp_path)
    assert got.found == 20
    assert sum(len(r) for r in got.rules) <= LESSONS_BUDGET
    assert all(len(r) <= RULE_MAX for r in got.rules)
    assert got.rules[0].startswith("rule number 20 "), "the newest rule goes first"
    assert 1 < len(got.rules) < 20, "the budget keeps some rules and cuts the oldest"
    assert got.rules[-1].startswith(f"rule number {21 - len(got.rules)} ")


def test_one_long_rule_is_cut_and_never_takes_the_whole_budget(tmp_path):
    (tmp_path / "lessons.md").write_text("Rule: " + "long " * 400 + "\n", encoding="utf-8")
    got = read_lessons(tmp_path)
    assert len(got.rules) == 1 and len(got.rules[0]) <= RULE_MAX
    assert got.rules[0].endswith("…")


def test_a_file_with_no_rule_is_said_and_is_not_none(tmp_path):
    (tmp_path / "lessons.md").write_text("# Lessons\n\nNothing learned yet.\n", encoding="utf-8")
    got = read_lessons(tmp_path)
    assert got.status == "no rule" and got.block() == ""
    assert "no `Rule:` line" in got.said()


def test_a_file_that_cannot_be_read_is_unreadable_not_empty(tmp_path):
    (tmp_path / "lessons.md").write_bytes(b"Rule: \xff\xfe broken bytes\n")
    got = read_lessons(tmp_path)
    assert got.status == "unreadable" and got.block() == ""
    assert "could not be read" in got.said() and "UnicodeDecodeError" in got.said()

    folder = tmp_path / "other"
    (folder / "lessons.md").mkdir(parents=True)
    assert read_lessons(folder).status == "unreadable", "a folder in its place is not a file"


# ── the questions ────────────────────────────────────────────────────────────

def test_the_code_and_the_claim_questions_carry_the_lessons():
    chunk = small.Chunk("m.py", "alpha", 4, 6, "def alpha(price, floor):\n    return price > floor")
    model = FakeModel([{"verdict": "mismatch", "line": 5, "mechanism": "returns price > floor"},
                       {"is_real": True, "severity": "Major", "title": "floor refused"}])
    small.examine(model, chunk, lessons="\n\nLESSONS-BLOCK")
    assert [p.endswith("LESSONS-BLOCK") for p in model.asked] == [True, True]


def test_without_lessons_the_questions_are_unchanged():
    chunk = small.Chunk("m.py", "alpha", 4, 6, "def alpha(price, floor):\n    return price > floor")
    plain, empty = FakeModel([None]), FakeModel([None])
    small.examine(plain, chunk)
    small.examine(empty, chunk, lessons="")
    assert plain.asked == empty.asked
    assert HEADING not in plain.asked[0]


def test_the_probe_question_carries_the_lessons(tmp_path):
    repo = tmp_path / "repo"
    repo.mkdir()
    (repo / "m.py").write_text("def f(x):\n    return x + 1\n", encoding="utf-8")
    chunk = small.Chunk("m.py", "f", 1, 2, "def f(x):\n    return x + 1")
    model = FakeModel([None])
    small.counterfactual(model, repo, chunk, {"mechanism": "off by one", "line": 2},
                         sys.executable, lessons="\n\nLESSONS-BLOCK")
    assert model.asked and model.asked[0].startswith(PROBE_Q)
    assert model.asked[0].endswith("LESSONS-BLOCK")


# ── a run ────────────────────────────────────────────────────────────────────

def changed_repo(tmp_path):
    repo = tmp_path / "Proj"
    repo.mkdir()
    git(repo, "init", "-qb", "main")
    (repo / "mod.py").write_text("def kept(x):\n    return x + 1\n", encoding="utf-8")
    git(repo, "add", "-A")
    git(repo, "commit", "-qm", "base")
    base = git(repo, "rev-parse", "HEAD")
    (repo / "mod.py").write_text("def kept(x):\n    return x + 2\n", encoding="utf-8")
    git(repo, "commit", "-qam", "the change")
    return repo, f"{base}..HEAD"


MISMATCH = {"verdict": "mismatch", "line": 2, "mechanism": "adds two where the name says one"}
REAL = {"is_real": True, "severity": "Minor", "title": "kept adds two"}


def test_a_run_hands_the_rules_to_the_code_and_claim_questions(tmp_path, capsys):
    repo, sha_range = changed_repo(tmp_path)
    qa = qa_with(tmp_path, LESSONS)
    model = _ByPrompt([(CODE_Q, MISMATCH), (CLAIM_Q, REAL)])
    assert gate_run(repo, qa, sha_range, model=model) == 0
    judged = [p for p in model.prompts if CODE_Q in p or CLAIM_Q in p]
    assert len(judged) == 2
    for prompt in judged:
        assert HEADING in prompt and NEWEST_FIRST[0] in prompt
    assert "3 of the 3 rule(s) in lessons.md" in capsys.readouterr().err


def test_a_run_with_no_lessons_asks_what_it_asked_before(tmp_path, capsys):
    repo, sha_range = changed_repo(tmp_path)
    model = _ByPrompt([(CODE_Q, MISMATCH), (CLAIM_Q, REAL)])
    assert gate_run(repo, qa_with(tmp_path), sha_range, model=model) == 0
    assert model.prompts and not [p for p in model.prompts if HEADING in p]
    assert "lessons.md" not in capsys.readouterr().err


def test_a_run_says_an_unreadable_lessons_file_out_loud(tmp_path, capsys):
    repo, sha_range = changed_repo(tmp_path)
    qa = qa_with(tmp_path, raw=b"Rule: \xff\xfe\n")
    model = _ByPrompt([])
    assert gate_run(repo, qa, sha_range, model=model) == 0
    assert "lessons.md is in the QA root and could not be read" in capsys.readouterr().err
    state = json.loads((qa / "state.json").read_text(encoding="utf-8"))
    assert any("lessons.md" in str(line) and "could not be read" in str(line)
               for line in state.get("not_tested") or []), state.get("not_tested")
    assert not [p for p in model.prompts if HEADING in p]


def test_the_module_keeps_its_budget_small():
    """About 300 tokens: enough for the newest few rules, small next to a 120-line function."""
    assert local_lessons.LESSONS_BUDGET <= 1600 and local_lessons.RULE_MAX <= 400
