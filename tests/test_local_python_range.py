"""A gate over a range reads the Python the range changed, not the top of every changed file.

Measured 2026-12-10 on Django (`0804aed320`, one commit, 11 files): the local tier offered 399
functions for a 95-line change to `django/template/base.py`. A changed Python file was asked
about at the lines coverage named, and with no coverage measured it was read whole, from the
top, so the cap of 24 functions ran out near line 400 and the `Lexer` code the commit changed,
lower in the same file, was never asked about. Every other language was already read at the
diff's own changed lines.
"""

import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "src"))
from verdict_mcp import small  # noqa: E402

from test_local_delta import ScriptedModel, git  # noqa: E402
from test_local_gate import gate_run, throwaway_root  # noqa: E402

COUNT = 30
LAST = COUNT - 1


def module(changed=()):
    """`COUNT` small functions, `f00` first; the ones in `changed` carry a changed line."""
    note = "  # the change under review"
    return "".join(f"def f{n:02d}(x):\n    return x + {n}{note if n in changed else ''}\n\n\n"
                   for n in range(COUNT))


def suite_for(numbers):
    """A test that calls each numbered function, so coverage counts its body as executed."""
    calls = "".join(f"    assert mod.f{n:02d}(1) == 1 + {n}\n" for n in numbers) or "    assert mod\n"
    return "import mod\n\n\ndef test_runs():\n" + calls


def ranged(tmp_path, changed, exercised=()):
    """A base commit with the module and its test, then one commit changing `changed`."""
    repo = tmp_path / "Ranged"
    repo.mkdir()
    git(repo, "init", "-qb", "main")
    (repo / "mod.py").write_text(module(), encoding="utf-8")
    (repo / "test_mod.py").write_text(suite_for(exercised), encoding="utf-8")
    git(repo, "add", "-A")
    git(repo, "commit", "-qm", "base")
    base = git(repo, "rev-parse", "HEAD")
    (repo / "mod.py").write_text(module(changed=changed), encoding="utf-8")
    git(repo, "commit", "-qam", "the change under review")
    return repo, f"{base}..HEAD"


def asked(model, number):
    return any(f"def f{number:02d}(" in prompt for prompt in model.prompts)


def test_a_changed_function_low_in_a_file_is_asked_about_without_coverage(tmp_path):
    repo, sha_range = ranged(tmp_path, changed={LAST})
    model = ScriptedModel()
    assert gate_run(repo, throwaway_root(tmp_path), sha_range, model=model,
                    budget=small.Budget(functions=3)) == 0
    assert asked(model, LAST), "the function the range changed is the question"
    assert not asked(model, 0), "the top of the file is not read in its place"


def test_exercised_changed_lines_are_still_read_where_they_changed(tmp_path):
    """Coverage measured, and every changed line ran: the file is still read at the change."""
    repo, sha_range = ranged(tmp_path, changed={LAST}, exercised=range(COUNT))
    model = ScriptedModel()
    assert gate_run(repo, throwaway_root(tmp_path, coverage=True), sha_range, model=model,
                    budget=small.Budget(functions=3)) == 0
    assert asked(model, LAST)
    assert not asked(model, 0)


def test_lines_no_test_ran_still_come_before_the_rest_of_the_change(tmp_path):
    """Two changed functions, one exercised and one not, a cap of one question: the unexercised
    one is asked, as before. The diff's lines stand in only where coverage named none."""
    repo, sha_range = ranged(tmp_path, changed={1, LAST}, exercised=range(LAST))
    model = ScriptedModel()
    assert gate_run(repo, throwaway_root(tmp_path, coverage=True), sha_range, model=model,
                    budget=small.Budget(functions=1)) == 0
    assert asked(model, LAST), "the changed line no test ran is the first question"
    assert not asked(model, 1)
