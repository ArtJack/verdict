"""A proof runs on the project's own Python.

The fresh checkout holds what git holds, and that is no virtualenv. On four of five well-known projects the
first proofs could not start (2026-12-24): `{repo}/.venv/bin/python` was no file there, and a bare `python`
was the one on PATH, with none of the project's packages. The tools now come from the checkout the tree was
taken from. The code under test still comes from the tree, and the tree stays as git has it.
"""

import json
import os
import sys
import venv
from pathlib import Path

import pytest

from conftest import git
from verdict_mcp import gate_python, project_python, replay
from verdict_mcp.replay_reading import no_module
from verdict_mcp.repro_shape import _split, fill, shape_note

PY = sys.executable
BIN = "Scripts" if os.name == "nt" else "bin"
EXE = "python.exe" if os.name == "nt" else "python"
DEFECT = "from houserules import RATE\ndef total(n):\n    return n * RATE\n"
FIXED = DEFECT.replace("n * RATE", "n * RATE + 1")
#: Reads the project's code and a package that only its own environment has.
PROBE = ("import os, sys\n"
         "from shop.price import total\n"
         "print('total', total(2), 'of', sys.argv[1:], sys.prefix)\n"
         "sys.exit(0 if total(2) == 6 else 3)\n")
SHOWN = {"exit": 0, "stdout_contains": "total 6"}


def _environment(folder: Path, package="houserules", code="RATE = 3\n") -> Path:
    """A real virtualenv, with a package in it that no other Python has → its interpreter."""
    venv.create(folder, with_pip=False, symlinks=os.name != "nt")
    site = next(iter([*folder.glob("lib/python*/site-packages"), *folder.glob("Lib/site-packages")]))
    (site / f"{package}.py").write_text(code, encoding="utf-8")
    return folder / BIN / EXE


def _project(root: Path, folder="", environment=".venv", gates="") -> tuple[Path, Path]:
    """A repository with the defect at HEAD, its fix uncommitted, and an environment git ignores
    → (the project, its QA root). `folder`: where in the repository the project's code stands."""
    repo = root / "shop"
    code = repo / folder / "src" / "shop"
    code.mkdir(parents=True)
    git(["init", "-qb", "main"], repo)
    (repo / ".gitignore").write_text(".venv/\nvenv/\nenvs/\ndist/\n", encoding="utf-8")
    (code / "__init__.py").write_text("", encoding="utf-8")
    (code / "price.py").write_text(DEFECT, encoding="utf-8")
    git(["add", "-A"], repo)
    git(["commit", "-qm", "the defect"], repo)
    (code / "price.py").write_text(FIXED, encoding="utf-8")     # a proof that ran this tree would say 7
    if environment:
        _environment(repo / folder / environment)
    qa = root / "qa"
    (qa / "scratch").mkdir(parents=True)
    (qa / "scratch" / "probe.py").write_text(PROBE, encoding="utf-8")
    (qa / "profile.md").write_text(f"---\n{gates}---\n\nProject-Key: shop\n" if gates else "Project-Key: shop\n",
                                   encoding="utf-8")
    return repo, qa


def _replay(repo, qa, command, unattended=True, cwd="repo", expect=None):
    finding = {"id": "SHOP-F-1", "status": "open", "severity": "Major",
               "repro": {"command": command, "cwd": cwd, "expect": expect or SHOWN}}
    scratch, _, problem = replay._fresh_checkout(repo)
    assert scratch is not None, problem
    try:
        row = replay.replay_one(finding, repo, scratch, qa, 60, unattended=unattended)
        row["_left"] = sorted(p.name for p in scratch.iterdir() if p.name != ".git")
    finally:
        replay._remove_checkout(repo, scratch)
    return row


@pytest.mark.parametrize("unattended", [True, False], ids=["by itself", "for a person"])
@pytest.mark.parametrize("command, cwd", [
    (f"{{repo}}/.venv/{BIN}/{EXE} {{qa_root}}/scratch/probe.py {{repo}}", "repo"),
    (f".venv/{BIN}/{EXE} {{qa_root}}/scratch/probe.py", "repo"),
    (f"./.venv/{BIN}/{EXE} {{qa_root}}/scratch/probe.py", "repo"),
    (f".venv/{BIN}/{EXE} scratch/probe.py", "qa_root"),
    ("python {qa_root}/scratch/probe.py", "repo"),
    ("python scratch/probe.py {repo}", "qa_root"),
    ("env SHOP_ENV=test python {qa_root}/scratch/probe.py", "repo"),
])
def test_a_proof_runs_on_the_projects_own_python(tmp_path, command, cwd, unattended):
    if os.name == "nt" and not unattended and command.startswith(("env", "./")):
        pytest.skip("cmd.exe has no env, and reads ./ as a command")
    repo, qa = _project(tmp_path)
    row = _replay(repo, qa, command, unattended, cwd)
    assert row["result"] == "reproduced", row
    assert row["isolated"], row
    assert row["_left"] == [".gitignore", "src"], "the tree stays as git has it: nothing is linked into it"


@pytest.mark.skipif(os.name == "nt", reason="a virtualenv has no python3 of its own on Windows")
def test_python3_and_a_tool_of_the_environment_are_the_projects_too(tmp_path):
    repo, qa = _project(tmp_path)
    assert _replay(repo, qa, "python3 {qa_root}/scratch/probe.py")["result"] == "reproduced"
    site = next(Path(pytest.__file__).resolve().parents[1].glob("pytest/__init__.py")).parents[1]
    own = next((repo / ".venv").glob("lib/python*/site-packages"))
    (own / "borrowed.pth").write_text(f"{site}\n", encoding="utf-8")
    tool = repo / ".venv" / "bin" / "pytest"
    tool.write_text(f"#!{repo / '.venv/bin/python'}\nimport sys, pytest\nsys.exit(pytest.main())\n", encoding="utf-8")
    tool.chmod(0o755)
    (qa / "scratch" / "test_probe.py").write_text(
        "from shop.price import total\ndef test_total():\n    assert total(2) == 7\n", encoding="utf-8")
    row = _replay(repo, qa, "pytest -q -p no:cacheprovider {qa_root}/scratch/test_probe.py",
                  expect={"exit": 1, "stdout_contains": "assert 6 == 7"})
    assert row["result"] == "reproduced", row


def test_a_project_with_no_environment_runs_on_path_as_it_did(tmp_path):
    repo, qa = _project(tmp_path, environment="")
    row = _replay(repo, qa, f'{PY} -c "print(6 * 7)"', expect={"stdout_contains": "42"})
    assert row["result"] == "reproduced" and "ran_on" not in row, row
    row = _replay(repo, qa, f"{PY} {{qa_root}}/scratch/probe.py")
    assert row["result"] == "could not run", row
    assert "No module named 'houserules'" in row["checks"][-1] and "no environment of its own" in row["checks"][-1], row


def test_the_python_a_proof_names_in_full_is_the_one_that_runs(tmp_path):
    repo, qa = _project(tmp_path)
    row = _replay(repo, qa, f'{PY} -c "import sys; print(sys.prefix)"', expect={"stdout_contains": sys.prefix})
    assert row["result"] == "reproduced", row


def test_a_package_in_a_folder_uses_the_environment_beside_it(tmp_path):
    """A monorepo: the suite runs on the environment at the top, and that is not this package's."""
    repo, qa = _project(tmp_path, folder="packages/api", gates=f"gates:\n  suite: .venv/{BIN}/{EXE} -m pytest -q\n")
    _environment(repo / ".venv", code="RATE = 100\n")
    for command in ("python {qa_root}/scratch/probe.py", f".venv/{BIN}/{EXE} {{qa_root}}/scratch/probe.py"):
        (qa / "scratch" / "probe.py").write_text(PROBE.replace("import os, sys\n", (
            "import os, sys\nsys.path.insert(0, os.path.join(os.getcwd(), 'src'))\n")), encoding="utf-8")
        row = _replay(repo, qa, command, cwd="packages/api")
        assert row["result"] == "reproduced", row


@pytest.mark.parametrize("gate", ["envs/test/{bin}/{exe} -m pytest -q", "cd {repo} && envs/test/{bin}/{exe} -m pytest",
                                  "(cd web && npm test) && (cd envs && test/{bin}/{exe} -m pytest)"])
def test_the_environment_of_the_suite_is_taken_over_a_folder_with_the_usual_name(tmp_path, gate):
    repo, qa = _project(tmp_path, environment="envs/test")
    _environment(repo / ".venv", code="RATE = 100\n")
    gate = gate.format(bin=BIN, exe=EXE, repo=repo.as_posix())
    (qa / "profile.md").write_text(f"---\ngates:\n  lint: ruff check .\n  suite: {gate}\n---\n\nProject-Key: shop\n",
                                   encoding="utf-8")
    row = _replay(repo, qa, "python {qa_root}/scratch/probe.py")
    assert row["result"] == "reproduced", row
    assert row["ran_on"] == f"envs/test/{BIN}/{EXE}", row
    assert row["isolated"], "the probe prints where its Python is, and that is no code of the project"


def test_a_tool_that_keeps_its_environment_elsewhere_is_asked_for_it(tmp_path, monkeypatch):
    """Poetry and pipenv keep it out of the project, and only they know where."""
    repo, qa = _project(tmp_path, environment="", gates="gates:\n  suite: poetry run pytest -q\n")
    elsewhere = _environment(tmp_path / "cache" / "shop-x1")
    asked = []
    monkeypatch.setattr(gate_python, "runner_python", lambda runner, at: asked.append((runner, at)) or str(elsewhere))
    assert _replay(repo, qa, "python {qa_root}/scratch/probe.py")["result"] == "reproduced"
    assert asked == [("poetry", repo)]


def test_an_environment_whose_python_is_gone_is_not_used(tmp_path):
    """A link to an interpreter that was uninstalled: PATH decides, as it did."""
    repo, qa = _project(tmp_path, environment="")
    folder = repo / ".venv" / BIN
    folder.mkdir(parents=True)
    (repo / ".venv" / "pyvenv.cfg").write_text("home = /gone\n", encoding="utf-8")
    assert project_python.own_python(repo, repo, qa) is None
    if os.name != "nt":
        (folder / "python").symlink_to(tmp_path / "gone" / "python")
        assert project_python.own_python(repo, repo, qa) is None


TEST = "from shop.price import total\n\n\ndef test_total():\n    assert total(2) == 7\n"


@pytest.mark.parametrize("command", ["python -m pytest -q {qa_root}/scratch/test_total.py",
                                     "pytest -q {qa_root}/scratch/test_total.py"])
@pytest.mark.parametrize("gate", ["uv run --with pytest pytest -q", "pytest -q"])
def test_a_tool_the_environment_does_not_have_runs_on_path(tmp_path, monkeypatch, command, gate):
    """`uv run --with pytest pytest` puts pytest beside the environment. `python -m pytest` in it ends with 1, as a
    failing test does: the mended commit read as the defect (an independent review, 2026-12-25)."""
    repo, qa = _project(tmp_path, gates=f"gates:\n  suite: {gate}\n")
    (repo / "src" / "shop" / "price.py").write_text("def total(n):\n    return n * 3 + 1\n", encoding="utf-8")
    git(["commit", "-qam", "mended, and needs no package"], repo)
    (qa / "scratch" / "test_total.py").write_text(TEST, encoding="utf-8")
    monkeypatch.setenv("PATH", os.pathsep.join([str(Path(PY).parent), os.environ["PATH"]]))
    row = _replay(repo, qa, command, expect={"exit": 1})
    assert row["result"] == "not reproduced" and row["tests"] == {"passed": 1}, row
    passed_over = f".venv/{BIN}/{EXE} has no pytest: it ran on the Python on PATH"
    assert (passed_over in " ".join(row["checks"])) is gate.startswith("uv"), "said where somebody may wonder"


def test_a_module_of_the_projects_own_is_no_tool_that_is_missing(tmp_path):
    """`python -m shop` comes from the tree: the environment has the packages it needs, and not it."""
    repo, qa = _project(tmp_path)
    (repo / "src" / "shop" / "__main__.py").write_text("from shop.price import total\nprint('total', total(2))\n",
                                                       encoding="utf-8")
    git(["add", "src/shop/__main__.py"], repo)
    git(["commit", "-qm", "a program"], repo)
    row = _replay(repo, qa, "python -m shop", unattended=False)
    assert row["result"] == "reproduced", row


def test_a_leftover_environment_is_not_the_one_the_suite_runs_on(tmp_path, monkeypatch):
    """The suite is a bare `pytest` that PATH answers, and the `.venv` beside it has none: nobody uses that one."""
    repo, qa = _project(tmp_path, gates="gates:\n  suite: pytest -q\n")
    monkeypatch.setenv("PATH", os.pathsep.join([str(Path(PY).parent), os.environ["PATH"]]))
    row = _replay(repo, qa, "python -c 'import pytest; print(pytest.__name__)'", expect={"stdout_contains": "pytest"})
    assert row["result"] == "reproduced" and "ran_on" not in row, row


def test_a_package_that_nobody_has_is_told_as_that(tmp_path):
    """Not "needs its build step", which is for a package of the tree that has to be compiled."""
    repo, qa = _project(tmp_path, environment="")
    _environment(repo / ".venv", package="another")
    said = _replay(repo, qa, "python {qa_root}/scratch/probe.py")["checks"][-1]
    assert f"`houserules` is no package of the tree, and .venv/{BIN}/{EXE} does not have it" in said, said


@pytest.mark.parametrize("unattended", [True, False], ids=["by itself", "for a person"])
def test_a_module_that_python_does_not_have_is_no_defect(tmp_path, unattended):
    repo, qa = _project(tmp_path)
    row = _replay(repo, qa, f".venv/{BIN}/{EXE} -m pytest -q", unattended, expect={"exit": 1})
    assert row["result"] == "could not run", row
    where = f" in .venv/{BIN}/{EXE}" if unattended else ""
    assert row["checks"] == [f"the command could not start (exit 1: No module named pytest{where})"], row


def test_only_python_itself_says_that_it_has_no_module():
    argv = ["python", "-m", "shop.cli"]
    for line, said in (
            (argv, "/x/.venv/bin/python: No module named shop"), (argv, "C:\\x\\python.exe: No module named shop.cli"),
            (argv, "warned\n/usr/bin/python3.12: No module named shop.cli.__main__; 'shop.cli' is a package"),
            ("cd web && python -Bm shop.cli -q", "python: No module named shop.cli"),
            (argv, "python: Error while finding module specification for 'shop.cli' "
                   "(ModuleNotFoundError: No module named 'shop')")):
        assert "No module named" in no_module(line, 1, said + "\n"), said
    for code, said in ((1, "ModuleNotFoundError: No module named 'shop'"), (1, ""), (3, "python: No module named shop"),
                       (1, "Traceback (most recent call last)\npython: No module named shop"),
                       (1, "python: No module named shopping"), (1, "python: No module named uvicorn")):
        assert no_module(argv, code, said) == "", said
    assert no_module("python serve.py", 1, "python: No module named shop") == ""


def test_a_program_of_the_projects_that_lacks_its_own_module_is_a_defect(tmp_path):
    """`shop serve` starts `python -m uvicorn`, which nobody declared (the second review, 2026-12-25)."""
    repo, qa = _project(tmp_path)
    (qa / "scratch" / "serve.py").write_text(
        "import subprocess, sys\nsys.exit(subprocess.call([sys.executable, '-m', 'uvicorn_gone', 'shop:app']))\n",
        encoding="utf-8")
    row = _replay(repo, qa, "python {qa_root}/scratch/serve.py",
                  expect={"exit": 1, "stderr_contains": "No module named uvicorn_gone"})
    assert row["result"] == "reproduced", row


@pytest.mark.parametrize("flags", ["-I", "-E", "-IB", "-X utf8 -I", "-I -W error"])
def test_a_proof_that_shuts_the_variables_out_runs_the_tree_all_the_same(tmp_path, flags):
    """Python reads no PYTHONPATH then, and that is how it knows the tree from the checkout installed beside it."""
    repo, qa = _project(tmp_path)
    site = next(iter([*(repo / ".venv").glob("lib/python*/site-packages"),
                      *(repo / ".venv").glob("Lib/site-packages")]))
    (site / "shop.pth").write_text(f"{repo / 'src'}\n", encoding="utf-8")                     # `pip install -e .`
    row = _replay(repo, qa, f"python {flags} -c \"from shop.price import total; print('total', total(2))\"")
    assert row["result"] == "reproduced" and row["isolated"], row


def test_an_environment_that_holds_the_checkout_hides_none_of_it(tmp_path):
    """`python -m venv .` at the top: the whole checkout is that environment's folder, and its code is still its code."""
    repo, qa = _project(tmp_path, environment="")
    _environment(repo)
    assert replay._names_original(f'File "{repo}/src/shop/price.py", line 2', repo, repo)
    assert replay._names_original(f'File "{repo}/src/shop/price.py", line 2', repo, tmp_path)
    assert not replay._names_original(f"{repo}/envs/test/bin/python", repo, repo / "envs" / "test")


def test_only_the_tools_come_from_the_original_checkout(tmp_path):
    """What the project built is its code: a stale `dist/` must not stand in for the commit under test."""
    repo, qa = _project(tmp_path)
    (repo / "dist").mkdir()
    (repo / "dist" / "out.txt").write_text("built last week\n", encoding="utf-8")
    row = _replay(repo, qa, "python -c \"print(open('{repo}/dist/out.txt').read())\"",
                  expect={"stdout_contains": "built last week"})
    assert row["result"] == "could not run", row


@pytest.mark.parametrize("unattended", [True, False], ids=["by itself", "for a person"])
def test_a_space_in_a_path_ends_no_word(tmp_path, unattended):
    """No proof under `{qa_root}` had ever run in a project whose path holds a space."""
    repo, qa = _project(tmp_path / "my work & more")
    row = _replay(repo, qa, "python {qa_root}/scratch/probe.py {repo} {tmp}", unattended)
    assert row["result"] == "reproduced", row
    row = _replay(repo, qa, f"{{repo}}/.venv/{BIN}/{EXE} -c \"print(r'{{qa_root}}')\"", unattended,
                  expect={"stdout_contains": "my work & more"})
    assert row["result"] == "reproduced", row
    finding = {"id": "SHOP-F-1", "repro": {"command": "python {qa_root}/scratch/probe.py {repo}"}}
    assert shape_note(finding, qa, repo) == ""


def test_a_path_is_quoted_only_where_a_shell_would_split_it():
    places = {"repo": "/a b/shop", "qa_root": "/q", "tmp": "/t"}

    def filled(command, windows=False):
        return fill(command, lambda name, rest: places[name], windows=windows)
    assert filled("python {qa_root}/x.py {repo}/src {tmp}") == "python /q/x.py '/a b/shop'/src /t"
    assert filled("python -c \"open('{repo}/x')\"") == "python -c \"open('/a b/shop/x')\"", "it is quoted already"
    assert filled("python {repo}/x.py {qa_root}", windows=True) == 'python "/a b/shop/x.py" /q'
    places["repo"] = r"C:\Users\O'Hara\shop"
    said = filled("python {repo}/x.py --at={repo}", windows=True)
    assert _split(said, windows=True) == ["python", r"C:\Users\O'Hara\shop/x.py", r"--at=C:\Users\O'Hara\shop"]


@pytest.mark.parametrize("command, words", [
    ("node --test --test-name-pattern='charges once' a.mjs", ["node", "--test", "--test-name-pattern=charges once", "a.mjs"]),
    (r"""'C:\my work\python.exe' -c "print(r'C:\q')" """, [r"C:\my work\python.exe", "-c", r"print(r'C:\q')"]),
    (r"python \\server\x.py a#b ''", ["python", r"\\server\x.py", "a#b", ""]),
    ("python -c 'print(\"a b\")'", ["python", "-c", 'print("a b")']),
])
def test_a_command_on_windows_comes_apart_where_a_person_reads_it(command, words):
    """Quotes inside a word held nothing together there, and a backslash is a path's."""
    assert _split(command, windows=True) == words


def test_a_bare_program_is_paths_on_windows_too(tmp_path):
    """Windows looks beside Verdict's own interpreter before it looks at PATH, and in `cmd` files after it."""
    first, second = tmp_path / "first", tmp_path / "second"
    for folder, name in ((first, "python.cmd"), (first, "pytest.cmd"), (second, "python.exe"), (second, "pytest.exe")):
        folder.mkdir(exist_ok=True)
        (folder / name).write_text("", encoding="utf-8")
        (folder / name).chmod(0o755)
    path = os.pathsep.join(map(str, (first, second)))

    def on(program, python=None, windows=True):
        return [Path(word).as_posix() for word in project_python.found([program, "-q"], python, path, windows)[:1]][0]
    assert on("python") == on("python.exe") == (second / "python.exe").as_posix()
    assert on("pytest", Path("/e/python.exe")) == (second / "pytest.exe").as_posix()
    assert on("python", Path("/e/python.exe")) == "/e/python.exe" and on("gone") == "gone"
    assert on("C:/x/python.exe") == "C:/x/python.exe" and on("python", windows=False) == "python"


def test_a_relative_tool_after_a_cd_is_left_to_the_shell(tmp_path):
    """After `cd web` nobody here knows which folder `.venv` is looked for in: the environment at the top
    must not stand in for the one the command names."""
    repo, qa = _project(tmp_path)
    tree = tmp_path / "tree"
    tree.mkdir()
    tool = f".venv/{BIN}/{EXE}"
    assert project_python.with_lent_tools(f"{tool} x.py", tree, repo, repo) == f"{repo / tool} x.py"
    said = f"cd web && {tool} x.py"
    assert project_python.with_lent_tools(said, tree, repo, repo) == said


def test_the_record_says_which_python_ran_and_not_where_the_home_folder_is(tmp_path, monkeypatch):
    repo, qa = _project(tmp_path)
    assert _replay(repo, qa, "python {qa_root}/scratch/probe.py")["ran_on"] == f".venv/{BIN}/{EXE}"
    monkeypatch.setattr(Path, "home", lambda: tmp_path)
    assert project_python.shown(tmp_path / "cache" / "x" / "bin" / "python", repo) == "~/cache/x/bin/python"
    assert json.dumps(_replay(repo, qa, "python {qa_root}/scratch/probe.py")["ran_on"])
