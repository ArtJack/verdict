"""A package of the repository's own that its environment holds as a copy runs from the tree.

`core = { path = "libs/core" }` is installed as a copy unless the project says `editable`. A proof that imports `core`
ran the copy of the day it was installed: the commit with the defect mended still showed it, and the resolution was
refused (an independent review, 2026-12-25). The layout is what `uv sync` leaves (uv, 2026-12-25).
"""

import json
import sys
from pathlib import Path

import pytest

from conftest import git
from test_project_python import _environment, _replay
from verdict_mcp import copied_packages, replay

DEFECT = "def total(n):\n    return n * 3\n"
SHOWN = {"exit": 0, "stdout_contains": "total 6"}
PROOF = "python -c \"from core.price import total; print('total', total(2))\""


def _site(python: Path) -> Path:
    env = python.parent.parent
    return next(iter([*env.glob("lib/python*/site-packages"), *env.glob("Lib/site-packages")]))


def _installed(site: Path, folder: Path, record=True, **said) -> None:
    """`core` as an installer copies it from `folder`, with its note of where it came from."""
    (site / "core").mkdir()
    (site / "core" / "__init__.py").write_text("", encoding="utf-8")
    (site / "core" / "price.py").write_text(DEFECT, encoding="utf-8")
    info = site / "core-0.1.0.dist-info"
    info.mkdir()
    (info / "direct_url.json").write_text(json.dumps({"url": folder.as_uri(), "dir_info": said}), encoding="utf-8")
    if record:
        (info / "RECORD").write_text("core/__init__.py,,0\ncore/price.py,,31\ncore/__pycache__/price.pyc,,\n"
                                     "core-0.1.0.dist-info/RECORD,,\n../../../bin/core,,9\n", encoding="utf-8")


@pytest.fixture()
def app(tmp_path):
    """A commit in which `libs/core` is mended, and an environment that holds it as it was."""
    repo, qa = tmp_path / "app", tmp_path / "qa"
    code = repo / "libs" / "core" / "src" / "core"
    code.mkdir(parents=True)
    (repo / ".gitignore").write_text(".venv/\n", encoding="utf-8")
    (code / "__init__.py").write_text("", encoding="utf-8")
    (code / "price.py").write_text(DEFECT.replace("3", "2"), encoding="utf-8")
    git(["init", "-qb", "main"], repo)
    git(["add", "-A"], repo)
    git(["commit", "-qm", "mended"], repo)
    (qa / "scratch").mkdir(parents=True)
    (qa / "profile.md").write_text("Project-Key: app\n", encoding="utf-8")
    return repo, qa, _site(_environment(repo / ".venv"))


@pytest.mark.parametrize("record", [True, False], ids=["with its list", "without"])
def test_a_proof_runs_the_code_of_the_commit_and_not_the_copy(app, record):
    repo, qa, site = app
    _installed(site, repo / "libs" / "core", record, editable=False)
    row = _replay(repo, qa, PROOF, expect=SHOWN)
    assert row["result"] == "not reproduced" and row["isolated"], row


@pytest.fixture()
def moved(app):
    """The code of `core` is where nobody looks for it, so the tree has none that is known to be the copy's."""
    repo, qa, site = app
    git(["mv", "libs/core/src", "libs/core/sources"], repo)
    git(["commit", "-qm", "moved"], repo)
    _installed(site, repo / "libs" / "core")
    return repo, qa, site


IN_A_TEST = "def test_total():\n    from core.price import total\n    assert total(2) == 4\n"
CAUGHT = ("try:\n    from core.price import total\n    assert total(2) == 4\n"
          "except Exception:\n    print('WRONG')\n    raise SystemExit(1)\n")
IN_A_CHILD = "import subprocess, sys\nsys.exit(subprocess.call([sys.executable, '-c', 'import core.price']))\n"


@pytest.mark.parametrize("code, command", [
    ("", PROOF), (IN_A_TEST, f"{sys.executable} -m pytest -q {{qa_root}}/scratch/p.py"),
    (CAUGHT, "python {qa_root}/scratch/p.py"), (IN_A_CHILD, "python {qa_root}/scratch/p.py"),
], ids=["by name", "in a test", "caught", "in a child"])
def test_a_proof_of_code_that_is_in_no_usual_place_shows_nothing(moved, code, command):
    """Whatever it makes of the error: pytest counted a failed test, and a mended defect was there again (the third
    review, 2026-12-25)."""
    repo, qa, site = moved
    (qa / "scratch" / "p.py").write_text(code, encoding="utf-8")
    if "pytest" in command:                              # the environment of the fixture has none
        command = command.replace(sys.executable, "python")
        (site / "with_pytest.pth").write_text(f"{Path(pytest.__file__).parent.parent}\n", encoding="utf-8")
    row = _replay(repo, qa, command, expect=SHOWN if command == PROOF else {"exit": 1})
    assert row["result"] == "could not run" and row["checks"][0].startswith("`core` is installed"), row


def test_the_next_proof_starts_without_the_mark_of_the_last(moved):
    repo, qa, _ = moved
    scratch, _, problem = replay._fresh_checkout(repo)
    assert scratch, problem
    try:
        said = [replay.replay_one({"id": "F", "repro": {"command": command, "expect": SHOWN}}, repo, scratch, qa, 60,
                                  unattended=True)["result"]
                for command in (PROOF, "python -c \"print('total', 6)\"", PROOF)]
    finally:
        replay._remove_checkout(repo, scratch)
    assert said == ["could not run", "reproduced", "could not run"]


def test_a_proof_that_never_imports_the_copy_has_nothing_to_do_with_it(moved):
    """One such package in the environment switched every check of the project's Python proofs off: a live defect
    whose proof still showed it closed on the tester's word (the second review, 2026-12-25)."""
    repo, qa, _ = moved
    row = _replay(repo, qa, "python -c \"import json; print('total', 6)\"", expect=SHOWN)
    assert row["result"] == "reproduced" and row["isolated"], row


def test_the_project_itself_beside_the_copy_is_imported_all_the_same(moved):
    """`core` of the tree's own top is not the environment's."""
    repo, qa, _ = moved
    (repo / "core").mkdir()
    (repo / "core" / "__init__.py").write_text("", encoding="utf-8")
    (repo / "core" / "price.py").write_text(DEFECT, encoding="utf-8")
    git(["add", "-A"], repo)
    git(["commit", "-qm", "at the top"], repo)
    row = _replay(repo, qa, PROOF, expect=SHOWN)
    assert row["result"] == "reproduced" and row["isolated"], row


@pytest.mark.parametrize("listed, looked_for", [
    ("../../../bin/core,,9\ncore-0.1.0.dist-info/RECORD,,\n", []),        # scripts alone
    ("core-stubs/__init__.pyi,,\n", []),                                  # types alone
    ("core.py,,9\n", ["core"]),
    ("core/__init__.py,,\ncore/sub/__init__.py,,\nextra/__init__.py,,\n", ["core", "extra"]),
    # Below a namespace that others share: `import acme` is nobody's.
    ("acme/new/__init__.py,,\nacme/new/price.py,,\n", ["acme.new"]),
    ("acme/fees.py,,\n", ["acme.fees"]),
])
def test_only_what_a_package_put_there_to_import_is_looked_for(moved, listed, looked_for):
    repo, _, site = moved
    (site / "core-0.1.0.dist-info" / "RECORD").write_text(listed, encoding="utf-8")
    python = next(iter((repo / ".venv").glob("*/python*")))
    assert copied_packages.found(python, repo, repo) == ([], looked_for)


def test_a_namespace_is_shared_with_the_package_that_nobody_found(app):
    """`acme.new` is nowhere in the tree, and a proof of `acme.shop` has nothing to do with it (the third review)."""
    repo, qa, site = app
    for name, code in (("new", "NEW = 1\n"), ("shop", DEFECT)):
        (site / "acme" / name).mkdir(parents=True)
        (site / "acme" / name / "__init__.py").write_text(code, encoding="utf-8")
        info = site / f"acme_{name}-0.1.0.dist-info"
        info.mkdir()
        (info / "RECORD").write_text(f"acme/{name}/__init__.py,,\n", encoding="utf-8")
        (info / "direct_url.json").write_text(json.dumps({"url": (repo / "libs" / name).as_uri()}), encoding="utf-8")
    code = repo / "libs" / "shop" / "src" / "acme" / "shop"
    code.mkdir(parents=True)
    (code / "__init__.py").write_text(DEFECT.replace("3", "2"), encoding="utf-8")
    git(["add", "-A"], repo)
    git(["commit", "-qm", "acme.shop, mended"], repo)
    proof = "python -c \"from acme.NAME; print('total', TOTAL)\""
    row = _replay(repo, qa, proof.replace("NAME", "shop import total").replace("TOTAL", "total(2)"), expect=SHOWN)
    assert row["result"] == "not reproduced" and row["isolated"], row
    row = _replay(repo, qa, proof.replace("NAME", "new import NEW").replace("TOTAL", "NEW * 6"), expect=SHOWN)
    assert row["result"] == "could not run" and row["checks"][0].startswith("`acme.new` is installed"), row


def test_two_names_of_one_package_may_stand_in_two_places(app):
    repo, _, site = app
    _installed(site, repo / "libs" / "core")
    (repo / "libs" / "core" / "tools.py").write_text("", encoding="utf-8")
    with (site / "core-0.1.0.dist-info" / "RECORD").open("a", encoding="utf-8") as listed:
        listed.write("tools.py,,\ngone.py,,\n")
    python = next(iter((repo / ".venv").glob("*/python*")))
    places, lost = copied_packages.found(python, repo, repo)
    assert [p.relative_to(repo).as_posix() for p in places] == ["libs/core/src", "libs/core"] and lost == ["gone"]


def test_what_is_no_copy_of_this_repository_is_left_alone(app, tmp_path):
    repo, _, site = app
    python = next(iter((repo / ".venv").glob("*/python*")))
    assert copied_packages.found(python, repo, repo) == ([], []), "nothing is installed from a folder"
    _installed(site, repo / "libs" / "core", editable=True)
    assert copied_packages.found(python, repo, repo) == ([], []), "an editable install is the guard's business"
    info = site / "core-0.1.0.dist-info" / "direct_url.json"
    for said in (json.dumps({"url": (tmp_path / "other").as_uri()}), json.dumps({"url": "https://host/core.whl"}),
                 "{}", "[]", "not json"):
        info.write_text(said, encoding="utf-8")
        assert copied_packages.found(python, repo, repo) == ([], []), said
    assert copied_packages.found(None, repo, repo) == ([], [])
