"""The test a finding cites closes it only when it answers the same way every time.

A finding nobody named is closed by its `verification_test` alone: failed at the previous commit,
passes at HEAD. On one run a side a test that fails every other time closed a live defect as a
measured fix, for good, within a few nights, once on a HEAD that had never moved (found by the
independent review of 2026-12-22). A repro has been asked three times a side since the same day.
"""

import os
import subprocess
import sys
import time
from pathlib import Path

import pytest

from conftest import git
from test_replay_earned import BUG, BY_CODE, FIX, commit, sha
from verdict_mcp import tree_state
from verdict_mcp.facts_verify import (_apply_verification, _one_test_cmd, _run_test, _shown_on_a_fresh_head,
                                      verify_findings)
from verdict_mcp.finalize_carry import _stamp_outcome, hold_unmentioned
from verdict_mcp.local_carry import measured_resolution
from verdict_mcp.replay import _cwd_for, _rewrite_paths, _tops
from verdict_mcp.replay_measure import measure_findings

ANSWER = {"F": "fail", "P": "pass", "E": "error"}


class Scripted:
    """Stands in for the project's runner: answers the cited test from a list, per side. `head` is the
    checkout and `fresh` a fresh one of its commit. `before` is the earlier commit with today's test, `bare`
    that commit as it was, and `mended` that commit with a.py as HEAD has it."""

    def __init__(self, before="", head="", fresh="PPP", bare="FFF", mended="PPP", then=None):
        self.answers = {side: list(said) for side, said in (
            ("before", before), ("head", head), ("fresh", fresh), ("bare", bare), ("mended", mended))}
        self.asked, self.tree, self.then = [], None, then

    def __call__(self, template, test_id, cwd, repo, timeout, pythonpath=None):
        if not pythonpath:
            side = "head"
        elif sha(Path(cwd)) == sha(repo):
            side = "fresh"
        elif (Path(cwd) / "a.py").read_bytes() == (Path(repo) / "a.py").read_bytes():
            side = "mended"
        else:
            self.tree = self.tree or cwd
            side = "before" if cwd == self.tree else "bare"
        self.asked.append(side)
        if self.then:
            self.then(self.asked)
        return {"result": ANSWER[self.answers[side].pop(0)], "summary": "", "exit_code": 0}


@pytest.fixture()
def prior(repo):
    commit(repo, {"a.py": "a = 0\n", "tests/test_a.py": "def test_a():\n    pass\n"})
    return {"id": "W-F-1", "status": "open", "severity": "Major", "title": "a race",
            "evidence": ["a.py:1"], "verification_test": "tests/test_a.py::test_a"}


def measured(repo, prior, before, run):
    records, notes = verify_findings(repo, {"findings": [prior]}, "run {id}", before, run=run)
    carried = hold_unmentioned(prior)
    _apply_verification(carried, prior, records, "2026-12-22T00:00:00Z")
    return records["W-F-1"], {**carried, **_stamp_outcome(carried, prior)}, notes


def test_three_answers_a_side_close_a_finding_nobody_named(repo, prior):
    before = sha(repo)
    commit(repo, {"a.py": "a = 1\n"})
    run = Scripted(before="FFF", head="PPP")
    rec, f, _ = measured(repo, prior, before, run)
    assert "unsettled" not in rec and rec["mended_by"] == "a.py"
    assert run.asked == ["head", *["before"] * 3, *["head"] * 2, *["fresh"] * 3, *["bare"] * 3, *["mended"] * 3]
    assert f["status"] == "resolved" and f["outcome"] == "confirmed" and f["outcome_basis"] == "measured"


EARLIER, NOW, AFRESH = "the previous commit", "HEAD", "a fresh checkout of HEAD"


@pytest.mark.parametrize("answers, side", [
    ({"before": "FPF"}, EARLIER), ({"before": "FFP"}, EARLIER), ({"head": "PFP"}, NOW), ({"head": "PPF"}, NOW),
    ({"head": "PEF"}, NOW), ({"fresh": "PPF"}, AFRESH), ({"fresh": "PF"}, AFRESH),
    ({"bare": "FFP"}, EARLIER), ({"mended": "PPF"}, EARLIER)])
def test_a_test_that_answers_both_ways_closes_nothing(answers, side, repo, prior):
    before = sha(repo)
    commit(repo, {"a.py": "a = 1\n"})
    rec, f, _ = measured(repo, prior, before, Scripted(**{"before": "FFF", "head": "PPP", **answers}))
    assert f"three times at {side}, so" in rec["unsettled"] and rec["races"] is True
    assert (rec["at_previous"], rec["at_head"]) == ("fail", "pass"), "what the first run of each said"
    assert f["status"] == "open" and f["outcome"] == "unknown" and "fix_verified" not in f
    # and a tester who names it resolved is believed, not called measured
    named = {**prior, "status": "resolved", "delta": "RESOLVED"}
    _apply_verification(named, prior, {"W-F-1": rec}, "2026-12-22T00:00:00Z")
    assert named["status"] == "resolved" and "fix_verified" not in named
    assert _stamp_outcome(named, prior)["outcome"] == "unknown"


@pytest.mark.parametrize("answers, why", [
    ({"bare": "P"}, "as the previous commit had it, the test passes there, so what shows the defect came with the "
                    "change"),
    ({"bare": "E"}, "as the previous commit had it, the test cannot run there, so what shows the defect came with"),
    ({"bare": "FE"}, "as the previous commit had it, the test cannot run there"),
    ({"mended": "F"}, "with only a.py as at HEAD, the previous commit still fails it, so something else changed too"),
    ({"mended": "E"}, "with only a.py as at HEAD, the previous commit cannot run it, so something else changed too"),
    ({"mended": "PPE"}, "with only a.py as at HEAD, the previous commit cannot run it")])
def test_the_change_of_its_own_file_has_to_be_what_mends_it(answers, why, repo, prior):
    before = sha(repo)
    commit(repo, {"a.py": "a = 1\n"})
    rec, f, _ = measured(repo, prior, before, Scripted("FFF", "PPP", **answers))
    assert why in rec["waits"] and not {"unsettled", "races", "mended_by"} & set(rec)
    assert f["status"] == "open" and why in f["fix_suspected"] and "fix_verified" not in f
    # A tester who names it has the fix confirmed: today's test is red there and green here, three times over.
    named = {**prior, "status": "resolved", "delta": "RESOLVED"}
    _apply_verification(named, prior, {"W-F-1": rec}, "2026-12-22T00:00:00Z")
    assert named["fix_verified"] is True and _stamp_outcome(named, prior)["outcome_basis"] == "measured"


def test_a_commit_that_goes_away_in_the_middle_shows_no_fix(repo, prior):
    """`git gc` ran, or the disk is full: nothing is concluded from a tree nobody could look at."""
    before = sha(repo)
    commit(repo, {"a.py": "a = 1\n"})

    def lose_it(asked):
        held = repo / ".git" / "objects" / before[:2] / before[2:]
        if asked.count("bare") == 3 and held.exists():
            held.chmod(0o644)
            held.unlink()

    rec, f, _ = measured(repo, prior, before, Scripted("FFF", "PPP", then=lose_it))
    assert rec["waits"] == "the previous commit could not be checked out again" and f["status"] == "open"


def test_no_change_is_confirmed_past_the_time_for_it(repo, prior, monkeypatch):
    before = sha(repo)
    commit(repo, {"a.py": "a = 1\n"})
    ticks = iter([0, 9999])
    monkeypatch.setattr(time, "monotonic", lambda: next(ticks))
    run = Scripted("F", "P")
    rec, f, _ = measured(repo, prior, before, run)
    assert "ran out before the change was confirmed" in rec["unsettled"] and run.asked == ["head", "before"]
    assert f["status"] == "open" and "mended_by" not in rec


@pytest.mark.parametrize("fresh", ["F", "E", "PE"])
def test_a_test_that_is_red_on_a_fresh_checkout_of_head_shows_no_fix(fresh, repo, prior):
    """It passes here and failed on a fresh checkout of the previous commit. A fresh one of HEAD says
    whether that was the fix, or a file git does not hold (VERDICT-F-96)."""
    before = sha(repo)
    commit(repo, {"a.py": "a = 1\n"})
    rec, f, _ = measured(repo, prior, before, Scripted("FFF", "PPP", fresh))
    assert "a file git does not hold" in rec["unsettled"] and "uncommitted" not in rec and "races" not in rec
    assert f["status"] == "open" and "fix_verified" not in f


def test_a_file_git_does_not_hold_is_no_fix(repo):
    """The settings file is ignored, so no fresh checkout has it. The defect lived on, and the first
    commit that moved HEAD closed a Critical as `confirmed`, `measured` (VERDICT-F-96)."""
    test = ("from pathlib import Path\nfrom shop import total\n\n\ndef test_total():\n"
            "    assert Path('local.json').is_file()\n    assert total([]) is not None\n")
    commit(repo, {"shop.py": BUG, "tests/test_total.py": test, "conftest.py": "", ".gitignore": "local.json\n"})
    (repo / "local.json").write_text("{}", encoding="utf-8")
    before = sha(repo)
    commit(repo, {"README.md": "words\n"})
    f = {"id": "W-F-1", "status": "open", "severity": "Critical", "verification_test": "tests/test_total.py::test_total"}
    records, _ = verify_findings(repo, {"findings": [f]}, f'"{sys.executable}" -m pytest -q -p no:cacheprovider {{id}}',
                                 before)
    rec = records["W-F-1"]
    assert (rec["at_previous"], rec["at_head"]) == ("fail", "pass") and "git does not hold" in rec["unsettled"]


def test_a_head_that_cannot_be_checked_out_afresh_shows_no_fix(repo):
    said = _shown_on_a_fresh_head(repo, "0" * 40, None, "tests/test_a.py::test_a", None)
    assert "could not be asked on a fresh checkout of HEAD" in said["unsettled"]


def nights(repo, prior, *scripts):
    """One night after another, each on a commit of its own, each finding the record of the last."""
    out = []
    for n, (before, head) in enumerate(scripts):
        was = sha(repo)
        commit(repo, {"a.py": f"a = {n + 1}\n"})
        rec, prior, _ = measured(repo, prior, was, Scripted(before, head))
        out.append((rec, prior["status"]))
    return out


def test_a_race_seen_once_is_remembered_until_another_test_is_cited(repo, prior):
    """Three runs a side agree by chance too. Without a memory such a test closed its finding for good
    on nights 23, 37, 196 and 226 of four trials, after up to 55 nights that said it races."""
    (first, one), (second, two), (third, three) = nights(repo, prior, ("FPF", "PPP"), ("P", "P"), ("FFF", "PPP"))
    assert first["races"] is second["races"] is third["races"] is True and one == two == three == "open"
    assert third["unsettled"] == first["unsettled"]
    was = sha(repo)
    commit(repo, {"a.py": "a = 9\n", "tests/test_b.py": "def test_b():\n    pass\n"})
    cited = {**prior, "verification": third, "verification_test": "tests/test_b.py::test_b"}
    rec, f, _ = measured(repo, cited, was, Scripted("FFF", "PPP"))
    assert "races" not in rec and f["status"] == "resolved"


def test_two_nights_on_one_commit_are_a_memory_too(repo, prior):
    rec, f, _ = measured(repo, prior, sha(repo), Scripted(head="P"))
    assert rec["head_sha"] == sha(repo) and "races" not in rec
    rec, f, _ = measured(repo, f, sha(repo), Scripted(head="F"))
    assert rec["races"] is True and "it has failed and passed on one commit" in rec["unsettled"]


def test_a_run_that_broke_once_is_no_race(repo, prior):
    (first, one), (second, two) = nights(repo, prior, ("FFF", "PEP"), ("FFF", "PPP"))
    assert first["unsettled"] == "it broke in one of three runs at HEAD" and "races" not in first and one == "open"
    assert "unsettled" not in second and two == "resolved"


@pytest.mark.parametrize("word", ["unsettled", "uncommitted"])
def test_the_free_checker_closes_nothing_its_own_record_calls_open(word):
    rec = {"at_previous": "fail", "at_head": "pass", "selected_by": "explicit", "mended_by": "a.py"}
    assert measured_resolution({"verification": {"W-F-1": rec}}, "W-F-1") is rec
    said = {k: v for k, v in rec.items() if k != "mended_by"}
    assert measured_resolution({"verification": {"W-F-1": {**said, "waits": "x"}}}, "W-F-1") is None
    assert measured_resolution({"verification": {"W-F-1": {**rec, word: True}}}, "W-F-1") is None


@pytest.fixture()
def monorepo(repo, monkeypatch):
    """The package sits in backend/ and is installed editable from there: a path into the checkout,
    whichever commit's tests run."""
    test = "from shop import total\n\n\ndef test_total():\n    assert total([2, 3]) == 5\n"
    commit(repo, {"backend/shop.py": BUG, "backend/tests/test_total.py": test})
    monkeypatch.setenv("PYTHONPATH", str(repo / "backend"))
    return repo


def test_a_command_that_names_the_checkout_runs_in_the_one_it_was_given(repo, tmp_path):
    """`cd /full/path && pytest {id}` ran today's tests, whichever commit was asked about."""
    earlier = tmp_path / "earlier"
    earlier.mkdir()
    for tree, said in ((repo, "1 passed in 0.10s"), (earlier, "1 failed in 0.10s")):
        (tree / "suite.py").write_text(f"print('{said}')\n", encoding="utf-8")
    ask = f'cd "{repo}" && "{sys.executable}" suite.py {{id}}'
    assert _run_test(ask, "t", repo, repo, 60)["result"] == "pass"
    assert _run_test(ask, "t", earlier, repo, 60, pythonpath=[str(earlier)])["result"] == "fail"


def test_the_earlier_commits_run_imports_the_earlier_commits_code(monorepo):
    """It imported today's: a test that had been red read as green before the fix, so no fix of such a
    project was ever verified."""
    before = sha(monorepo)
    commit(monorepo, {"backend/shop.py": FIX})
    f = {"id": "W-F-1", "status": "open", "verification_test": "backend/tests/test_total.py::test_total"}
    records, _ = verify_findings(monorepo, {"findings": [f]},
                                 f'"{sys.executable}" -m pytest -q -p no:cacheprovider {{id}}', before)
    assert (records["W-F-1"]["at_previous"], records["W-F-1"]["at_head"]) == ("fail", "pass")
    assert "unsettled" not in records["W-F-1"]


def test_a_repro_imports_the_package_of_its_own_tree(monorepo, qa_root):
    f = {"id": "W-F-1", "status": "open", "severity": "Major", "repro": BY_CODE}
    before = sha(monorepo)
    head = commit(monorepo, {"backend/shop.py": FIX})
    records, notes = measure_findings(monorepo, [f], before, qa_root, "2026-12-22T00:00:00Z", head=head)
    assert (records["W-F-1"]["at_previous"], records["W-F-1"]["at_head"]) == ("reproduced", "not reproduced"), notes


SETUPTOOLS = """import sys
from importlib.util import spec_from_file_location
from pathlib import Path
MAPPING = {mapping!r}
class _EditableFinder:
    @classmethod
    def find_spec(cls, fullname, path=None, target=None):
        file = Path(MAPPING.get(fullname, "-")) / "__init__.py"
        return spec_from_file_location(fullname, file) if file.exists() else None
sys.meta_path.append(_EditableFinder)
"""


def test_a_package_that_setuptools_installed_editable_is_the_earlier_commits(repo, tmp_path):
    """`pip install -e backend` of a flat package puts no folder on the path: it leaves a finder, with
    the folders in a table of its module. The base read `pass`, so no fix was ever verified."""
    test = "from app import total\n\n\ndef test_total():\n    assert total([2, 3]) == 5\n"
    commit(repo, {"backend/app/__init__.py": BUG, "backend/tests/test_total.py": test})
    before = sha(repo)
    commit(repo, {"backend/app/__init__.py": FIX})
    venv = tmp_path / "Widget-venv"                       # beside the checkout, and it starts like it
    subprocess.run([sys.executable, "-m", "venv", "--without-pip", str(venv)], check=True)
    python = venv / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
    site = Path(subprocess.run([str(python), "-c", "import sysconfig; print(sysconfig.get_paths()['purelib'])"],
                               capture_output=True, text=True, check=True).stdout.strip())
    (site / "__editable___app_finder.py").write_text(
        SETUPTOOLS.format(mapping={"app": str(repo / "backend" / "app")}), encoding="utf-8")
    (site / "__editable__.app.pth").write_text("import __editable___app_finder\n", encoding="utf-8")
    (site / "deps.pth").write_text(f"{Path(pytest.__file__).parents[1]}\n", encoding="utf-8")
    f = {"id": "W-F-1", "status": "open", "verification_test": "backend/tests/test_total.py::test_total"}
    records, notes = verify_findings(repo, {"findings": [f]}, f'"{python}" -m pytest -q -p no:cacheprovider {{id}}',
                                     before)
    assert (records["W-F-1"]["at_previous"], records["W-F-1"]["at_head"]) == ("fail", "pass"), (records, notes)


def test_a_package_beside_the_project_is_the_earlier_commits_too(repo, monkeypatch):
    """A monorepo: the change is in libs/, and the project that is measured imports it."""
    project = repo / "services" / "billing"
    test = "from shop import total\n\n\ndef test_total():\n    assert total([2, 3]) == 5\n"
    commit(repo, {"libs/shop.py": BUG, "services/billing/test_total.py": test})
    before = sha(repo)
    commit(repo, {"libs/shop.py": FIX})
    monkeypatch.setenv("PYTHONPATH", str(repo / "libs"))
    f = {"id": "W-F-1", "status": "open", "verification_test": "test_total.py::test_total"}
    records, _ = verify_findings(project, {"findings": [f]},
                                 f'"{sys.executable}" -m pytest -q -p no:cacheprovider {{id}}', before)
    assert (records["W-F-1"]["at_previous"], records["W-F-1"]["at_head"]) == ("fail", "pass")


def test_the_top_of_a_repository_is_counted_from_the_real_folder(repo, tmp_path):
    commit(repo, {"services/billing/a.py": "x = 1\n"})
    project, tree = repo / "services" / "billing", tmp_path / "fresh" / "services" / "billing"
    assert _tops(project, tree) == [repo, tmp_path / "fresh"] and _tops(repo, tree) == [repo, tree]
    link = tmp_path / "somewhere" / "billing"
    link.parent.mkdir()
    try:
        link.symlink_to(project, target_is_directory=True)
    except OSError:
        pytest.skip("no links here")
    assert _tops(link, tree) == [repo.resolve(), tmp_path / "fresh"]


@pytest.mark.parametrize("name, moved", [("Widget-venv/bin/python", False), ("Widget.bak/x", False), ("Widget2/x", False),
                                         ("Widget/a.py", True), ("Widget", True), ("Widget/.venv/bin/python", False)])
def test_only_a_whole_path_into_the_checkout_is_rewritten(name, moved, repo, tmp_path):
    """`app-venv/` beside `app/` was taken for a folder of it: "No such file or directory", and no fix of
    that project was verified any more."""
    tree = tmp_path / "fresh"
    tree.mkdir()
    (tree / "a.py").write_text("x = 1\n", encoding="utf-8")
    path = str(repo.parent / name)
    for spelled in (f"{path} x", f"'{path}' x", f"--root={path}", f"cd {path}; ls", f"cd {path}&&ls",
                    f"pytest {path}::test_x", f"PYTHONPATH={path}:/y x", f"cc -I{path} x", f"file://{path}"):
        said = _rewrite_paths(spelled, repo, tree)
        assert (said != spelled) is moved, said
        assert not moved or str(tree) in said
    for outside in (f"/srv{repo.as_posix()}/a.py", f".{repo.as_posix()}/a.py"):
        assert _rewrite_paths(outside, repo, tree) == outside, "a longer path that ends the same way"


def test_a_project_in_a_folder_of_its_repository_is_run_in_that_folder(repo):
    """The earlier commit's test was looked for at the top of the checkout, where there is none: no fix
    of such a project was ever verified."""
    project = repo / "services" / "billing"
    test = "from shop import total\n\n\ndef test_total():\n    assert total([2, 3]) == 5\n"
    commit(repo, {"services/billing/shop.py": BUG, "services/billing/test_total.py": test})
    before = sha(repo)
    commit(repo, {"services/billing/shop.py": FIX})
    f = {"id": "W-F-1", "status": "open", "verification_test": "test_total.py::test_total"}
    ask = f'"{sys.executable}" -m pytest -q -p no:cacheprovider {{id}}'
    records, _ = verify_findings(project, {"findings": [f]}, ask, before)
    assert (records["W-F-1"]["at_previous"], records["W-F-1"]["at_head"]) == ("fail", "pass")
    (project / "loose.py").write_text("x = 1\n", encoding="utf-8")
    work = tree_state.read(project, sha(repo))
    records, _ = verify_findings(project, {"findings": [f]}, ask, before, work=work)
    assert tree_state.dirty(work)
    assert "uncommitted" not in records["W-F-1"], "the commit is green in that folder too"


@pytest.mark.parametrize("cwd", [None, "tests", "services/billing/tests"])
def test_a_repro_of_a_project_in_a_folder_runs_in_that_folder(cwd, repo, qa_root):
    """It ran at the top of the repository, where the project's test is not: a true proof was refused."""
    project = repo / "services" / "billing"
    test = "from shop import total\n\n\ndef test_total():\n    assert total([2, 3]) == 5\n"
    head = commit(repo, {"services/billing/shop.py": BUG, "services/billing/tests/test_total.py": test})
    f = {"id": "W-F-1", "status": "open", "severity": "Major", "repro": {
        "command": f'"{sys.executable}" -m pytest -q -p no:cacheprovider {"" if cwd else "tests/"}test_total.py',
        **({"cwd": cwd} if cwd else {}), "expect": {"exit": 1}}}
    records, notes = measure_findings(project, [f], None, qa_root, "2026-12-22T00:00:00Z", head=head)
    assert records["W-F-1"]["at_head"] == "reproduced", (records, notes)
    assert _cwd_for("../..", repo, project, qa_root)[0] == repo.resolve(), "its own repository's top"
    assert "outside" in _cwd_for("../../..", repo, project, qa_root)[1]
    assert "not a directory" in _cwd_for("nowhere", repo, project, qa_root)[1]


def test_a_venvs_python_is_run_by_its_own_name(repo):
    """`.venv/bin/python -m pytest {id}` is how the docs spell it, and that python is a link. Followed,
    it is the bare interpreter with none of the project's packages, and every cited test read `error`."""
    link = repo / ".venv" / "bin" / "python"
    link.parent.mkdir(parents=True)
    try:
        link.symlink_to(sys.executable)
    except OSError:
        pytest.skip("no links here")
    assert _one_test_cmd(".venv/bin/python -m pytest {id}", "t.py::a", repo).startswith(f"{link} -m pytest ")


def test_a_reading_that_did_not_change_is_asked_once(repo, prior):
    before = sha(repo)
    commit(repo, {"a.py": "a = 1\n"})
    run = Scripted(before="F", head="F")
    rec, f, _ = measured(repo, prior, before, run)
    assert run.asked == ["head", "before"] and rec["at_head"] == "fail" and f["status"] == "open"


def test_a_commit_is_never_the_previous_one_to_itself(repo, prior):
    run = Scripted(head="P")
    rec, f, notes = measured(repo, prior, sha(repo), run)
    assert run.asked == ["head"] and rec["at_previous"] == "unavailable" and f["status"] == "open"
    assert notes == ["HEAD has not moved since the previous run — verification ran at HEAD only"]
    git(["worktree", "prune"], repo)
