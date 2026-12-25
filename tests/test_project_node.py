"""A JavaScript proof runs with the project's own packages.

The fresh checkout holds what git holds, and that is no `node_modules`. The packages come from the checkout the tree
was taken from, one link for each, and are gone when the proof has run. The code under test comes from the tree, and
so does a package of the project's own repository, which `node_modules` links to where it stands.
"""

import json
import os
import shutil
from pathlib import Path

import pytest

from conftest import git
from verdict_mcp import project_node, replay

pytestmark = pytest.mark.skipif(not shutil.which("node"), reason="needs node")
SHOWN = {"exit": 0, "stdout_contains": "total 6"}
#: Reads the project's code, which reads a package that only `node_modules` has.
PROBE = ("import { pathToFileURL } from 'node:url';\n"
         "const { total } = await import(pathToFileURL(process.argv[2] + '/src/price.mjs'));\n"
         "console.log('total', total(2));\n")
DEFECT = "import { RATE } from 'houserules';\nexport const total = (n) => n * RATE;\n"
FIXED = DEFECT.replace("n * RATE", "n * RATE + 1")
#: A test runner as one is installed: a package that says which of its files is the program.
RUNNER = ("import fs from 'node:fs';\nimport { pathToFileURL } from 'node:url';\n"
          "const { total } = await import(pathToFileURL(process.cwd() + '/src/price.mjs'));\n"
          "console.log('runner', process.argv.slice(2).join(' '), 'total', total(2));\n"
          "fs.writeFileSync(process.cwd() + '/node_modules/results.json', '{}');\n")


def _package(folder: Path, name: str, files: dict, **more) -> Path:
    place = folder / "node_modules" / name
    place.mkdir(parents=True)
    said = {"name": name, "version": "1.0.0", "type": "module", "exports": "./index.js", **more}
    (place / "package.json").write_text(json.dumps(said), encoding="utf-8")
    for path, text in files.items():
        (place / path).write_text(text, encoding="utf-8")
    return place


def _link(target: Path, link: Path) -> None:
    link.parent.mkdir(parents=True, exist_ok=True)
    try:
        os.symlink(os.path.relpath(target, link.parent), link, target_is_directory=target.is_dir())
    except OSError:
        pytest.skip("no links on this machine")


def _project(root: Path, folder="", installed=True) -> tuple[Path, Path]:
    """A repository with the defect at HEAD, its fix uncommitted, and packages git ignores → (the project's
    repository, its QA root). `folder`: where in the repository the package with the defect stands."""
    repo = root / "shop"
    code = repo / folder
    (code / "src").mkdir(parents=True)
    git(["init", "-qb", "main"], repo)
    (repo / ".gitignore").write_text("node_modules/\ndist/\n", encoding="utf-8")
    (code / "package.json").write_text(json.dumps({"name": "shop", "type": "module"}), encoding="utf-8")
    (code / "src" / "price.mjs").write_text(DEFECT, encoding="utf-8")
    git(["add", "-A"], repo)
    git(["commit", "-qm", "the defect"], repo)
    (code / "src" / "price.mjs").write_text(FIXED, encoding="utf-8")     # a proof that ran this one would say 7
    if installed:
        _package(code, "houserules", {"index.js": "export const RATE = 3;\n"})
    qa = root / "qa"
    (qa / "scratch").mkdir(parents=True)
    (qa / "scratch" / "probe.mjs").write_text(PROBE, encoding="utf-8")
    (qa / "profile.md").write_text("Project-Key: shop\n", encoding="utf-8")
    return repo, qa


def _replay(repo, qa, command, unattended=True, cwd="repo", expect=None, **more):
    finding = {"id": "SHOP-F-1", "status": "open", "severity": "Major",
               "repro": {"command": command, "cwd": cwd, "expect": expect or SHOWN, **more}}
    scratch, _, problem = replay._fresh_checkout(repo)
    assert scratch is not None, problem
    before = _all(scratch)
    try:
        row = replay.replay_one(finding, repo, scratch, qa, 60, unattended=unattended)
        assert _all(scratch) == before, "the checkout is as git has it when the proof has run"
    finally:
        replay._remove_checkout(repo, scratch)
    return row


def _all(folder: Path) -> list[str]:
    return sorted(str(Path(at, name).relative_to(folder)) for at, dirs, files in os.walk(folder)
                  for name in (*dirs, *files) if ".git" not in Path(at, name).relative_to(folder).parts)


@pytest.fixture()
def shop(tmp_path):
    return _project(tmp_path)


# ── the packages ─────────────────────────────────────────────────────────

@pytest.mark.parametrize("command, cwd", [
    ("node {qa_root}/scratch/probe.mjs {repo}", "repo"), ("node scratch/probe.mjs {repo}", "qa_root")])
def test_a_proof_has_the_packages_of_the_checkout_and_the_code_of_the_tree(shop, command, cwd):
    repo, qa = shop
    row = _replay(repo, qa, command, cwd=cwd)
    assert row["result"] == "reproduced", row
    assert row["isolated"] and row["packages"] == "node_modules", row


def test_the_original_is_as_it_was(shop):
    repo, qa = shop
    (repo / "node_modules" / ".vite").mkdir()
    (repo / "node_modules" / ".vite" / "results.json").write_text("{}", encoding="utf-8")
    was = _all(repo)
    (qa / "scratch" / "writes.mjs").write_text(
        "import fs from 'node:fs';\nconst at = process.argv[2] + '/node_modules';\n"
        "console.log('cache of another run:', fs.existsSync(at + '/.vite'));\n"
        "fs.mkdirSync(at + '/.vite');\nfs.writeFileSync(at + '/.vite/results.json', '[]');\nconsole.log('total 6');\n",
        encoding="utf-8")
    row = _replay(repo, qa, "node {qa_root}/scratch/writes.mjs {repo}")
    assert row["result"] == "reproduced" and "cache of another run: false" in row["output_tail"], row
    assert _all(repo) == was
    assert (repo / "node_modules" / ".vite" / "results.json").read_text(encoding="utf-8") == "{}"


def test_a_package_of_the_repository_is_the_trees_and_not_the_checkouts(shop):
    """A workspace: `node_modules/@shop/tax` is a link to `packages/tax`. Linked on to the checkout, a proof
    would run the code nobody committed."""
    repo, qa = shop
    tax = repo / "packages" / "tax"
    tax.mkdir(parents=True)
    (tax / "package.json").write_text(json.dumps({"name": "@shop/tax", "type": "module", "exports": "./index.js"}),
                                      encoding="utf-8")
    (tax / "index.js").write_text("export const tax = () => 'charged twice';\n", encoding="utf-8")
    (repo / "src" / "tax.mjs").write_text("export { tax } from '@shop/tax';\n", encoding="utf-8")
    git(["add", "-A"], repo)
    git(["commit", "-qm", "the tax"], repo)
    (tax / "index.js").write_text("export const tax = () => 'charged once';\n", encoding="utf-8")
    gone = repo / "packages" / "new"                                # nobody committed this one at all
    gone.mkdir()
    (gone / "index.js").write_text("export const x = 1;\n", encoding="utf-8")
    _link(tax, repo / "node_modules" / "@shop" / "tax")
    _link(gone, repo / "node_modules" / "@shop" / "new")
    (qa / "scratch" / "tax.mjs").write_text(
        PROBE.replace("total }", "tax }").replace("price.mjs", "tax.mjs").replace("'total', total(2)", "tax()"),
        encoding="utf-8")
    row = _replay(repo, qa, "node {qa_root}/scratch/tax.mjs {repo}",
                  expect={"exit": 0, "stdout_contains": "charged twice"})
    assert row["result"] == "reproduced", row


@pytest.mark.parametrize("place", ["", "examples/basic"])
def test_a_link_to_the_top_of_the_repository_is_the_trees_too(shop, place):
    """`"shop": "link:../.."` in an example: a public project's layout. The top is the repository's own as much as a folder of it
    is, and its link brought the checkout's uncommitted fix (an independent review, 2026-12-25)."""
    repo, qa = shop
    said = {"name": "shop", "type": "module", "exports": "./src/price.mjs"}
    (repo / "package.json").write_text(json.dumps(said), encoding="utf-8")
    if place:
        (repo / place).mkdir(parents=True)
        (repo / place / "package.json").write_text('{"name": "basic", "type": "module"}', encoding="utf-8")
    (repo / place / "own.mjs").write_text("import { total } from 'example-shop';\nconsole.log('total', total(2));\n",
                                          encoding="utf-8")
    git(["add", "-A", ":!src"], repo)
    git(["commit", "-qm", "an example"], repo)
    _link(repo, repo / place / "node_modules" / "example-shop")
    row = _replay(repo, qa, "node own.mjs", cwd=place or "repo")
    assert row["result"] == "reproduced" and row["isolated"], row
    # The link itself: Node before 22.15 has no guard that would mend it.
    reads = "node -p \"require('fs').readFileSync('node_modules/example-shop/src/price.mjs', 'utf8')\""
    row = _replay(repo, qa, reads, cwd=place or "repo", expect={"exit": 0, "stdout_contains": "n * RATE;"})
    assert row["result"] == "reproduced", row


def test_packages_kept_in_a_store_are_found(shop):
    """pnpm's `node_modules`: each package is a link into `.pnpm`, where it finds the ones it needs beside it."""
    repo, qa = shop
    shutil.rmtree(repo / "node_modules")
    store = repo / "node_modules" / ".pnpm"
    rates = _package(store / "rates@1.0.0", "rates", {"index.js": "export const three = 3;\n"})
    rules = _package(store / "houserules@1.0.0", "houserules",
                     {"index.js": "import { three } from 'rates';\nexport const RATE = three;\n"})
    _link(rates, store / "houserules@1.0.0" / "node_modules" / "rates")
    _link(rules, repo / "node_modules" / "houserules")
    row = _replay(repo, qa, "node {qa_root}/scratch/probe.mjs {repo}")
    assert row["result"] == "reproduced", row


def test_a_package_in_a_folder_has_its_own_and_those_above_it(tmp_path):
    repo, qa = _project(tmp_path, folder="web/api")
    (repo / "package.json").write_text("{}", encoding="utf-8")
    git(["add", "package.json"], repo)
    git(["commit", "-qm", "a workspace"], repo)
    _package(repo, "above", {"index.js": "export const RATE = 9;\n"})
    (qa / "scratch" / "probe.mjs").write_text(PROBE + "import { createRequire } from 'node:module';\n"
                                              "const at = createRequire(process.argv[2] + '/src/price.mjs');\n"
                                              "console.log(at.resolve('above').length > 0, at.resolve('houserules'));\n",
                                              encoding="utf-8")
    row = _replay(repo, qa, "node {qa_root}/scratch/probe.mjs {repo}/web/api")
    assert row["result"] == "reproduced" and "true" in row["output_tail"], row
    assert row["packages"] == "node_modules and 1 more", row
    assert row["isolated"], "an installed package is named where it is installed, and is not the code under test"
    # The profile may name the folder as the project: the packages above it are its own as well.
    row = _replay(repo / "web" / "api", qa, "node {qa_root}/scratch/probe.mjs {repo}")
    assert row["result"] == "reproduced" and "true" in row["output_tail"], row


def test_the_packages_of_another_checkout_bring_none_of_its_code(shop, tmp_path):
    """A worktree whose `node_modules` is a link to the main checkout's, which links on to the main checkout's code."""
    repo, qa = shop
    main = tmp_path / "main"
    (main / "packages" / "tax").mkdir(parents=True)
    (main / "packages" / "tax" / "index.js").write_text("export const tax = 'another branch';\n", encoding="utf-8")
    shutil.move(str(repo / "node_modules"), str(main / "node_modules"))
    _link(main / "packages" / "tax", main / "node_modules" / "tax")
    _link(main / "node_modules", repo / "node_modules")
    (qa / "scratch" / "probe.mjs").write_text(
        PROBE + "import fs from 'node:fs';\n"
        "console.log('tax:', fs.existsSync(process.argv[2] + '/node_modules/tax'));\n", encoding="utf-8")
    row = _replay(repo, qa, "node {qa_root}/scratch/probe.mjs {repo}")
    assert row["result"] == "reproduced" and "tax: false" in row["output_tail"], row


def test_what_the_project_builds_is_not_lent(shop):
    """A `dist/` of last week is no package: a proof that needs it says it could not run."""
    repo, qa = shop
    (repo / "dist").mkdir()
    (repo / "dist" / "price.mjs").write_text("export const total = () => 6;\n", encoding="utf-8")
    (qa / "scratch" / "built.mjs").write_text(PROBE.replace("/src/", "/dist/"), encoding="utf-8")
    row = _replay(repo, qa, "node {qa_root}/scratch/built.mjs {repo}")
    assert row["result"] == "could not run", row


def test_a_script_in_the_qa_root_is_told_how_to_ask_for_a_package(shop):
    """Node looks in the folders above the script, and the QA root is not in the checkout."""
    repo, qa = shop
    (qa / "scratch" / "asks.mjs").write_text("import { RATE } from 'houserules';\nconsole.log('total', 2 * RATE);\n",
                                             encoding="utf-8")
    row = _replay(repo, qa, "node {qa_root}/scratch/asks.mjs {repo}")
    assert row["result"] == "could not run", row
    said = " ".join(row["checks"])
    assert "createRequire" in said and "`houserules`" in said, row
    # Said of the project's own code, it would be no help: that finds the packages that are installed.
    (repo / "src" / "price.mjs").write_text(DEFECT.replace("houserules", "nothere"), encoding="utf-8")
    git(["commit", "-qam", "asks for one that nobody installed"], repo)
    row = _replay(repo, qa, "node {qa_root}/scratch/probe.mjs {repo}")
    assert row["result"] == "could not run" and "createRequire" not in " ".join(row["checks"]), row


def test_a_python_proof_gets_no_packages(shop):
    repo, qa = shop
    (qa / "scratch" / "look.py").write_text(
        "import os, sys\nprint('packages:', os.path.exists(os.path.join(sys.argv[1], 'node_modules')))\n",
        encoding="utf-8")
    row = _replay(repo, qa, "python3 {qa_root}/scratch/look.py {repo}",
                  expect={"exit": 0, "stdout_contains": "packages: False"})
    assert row["result"] == "reproduced" and "packages" not in row, row


def test_where_no_link_can_be_made_the_proof_says_so(shop, monkeypatch):
    repo, qa = shop

    def refused(*_, **__):
        raise OSError(1314, "A required privilege is not held by the client")
    monkeypatch.setattr(project_node.os, "symlink", refused)
    row = _replay(repo, qa, "node {qa_root}/scratch/probe.mjs {repo}")
    assert row["result"] == "could not run", row
    assert "required privilege" in " ".join(row["checks"]), row


# ── a tool that the project installs ─────────────────────────────────────

def _runner(repo: Path, name="vitest", **more) -> None:
    _package(repo, name, {"run.mjs": RUNNER}, **{"bin": "./run.mjs", **more})


@pytest.mark.parametrize("command", [
    "vitest run a.test.ts", "npx vitest run a.test.ts", "pnpm exec vitest run a.test.ts",
    "{repo}/node_modules/.bin/vitest run a.test.ts", "node node_modules/vitest/run.mjs run a.test.ts"])
def test_a_runner_is_the_one_the_project_installed(shop, command):
    repo, qa = shop
    _runner(repo)
    _link(repo / "node_modules" / "vitest" / "run.mjs", repo / "node_modules" / ".bin" / "vitest")
    row = _replay(repo, qa, command, expect={"exit": 0, "stdout_contains": "runner run a.test.ts total 6"})
    assert "runner run a.test.ts total 6" in row["output_tail"], row
    assert not (repo / "node_modules" / "results.json").exists(), "a runner writes its results into the tree"


def test_a_runner_is_found_from_the_qa_root_too(shop):
    repo, qa = shop
    _runner(repo, bin={"vitest": "run.mjs", "other": "gone.mjs"})
    argv, why = project_node.started(["vitest", "run"], qa, repo, repo)
    assert argv[1:] == [str(repo / "node_modules" / "vitest" / "run.mjs"), "run"] and not why


def test_a_runner_nobody_installed_is_said_and_not_fetched(shop):
    repo, qa = shop
    row = _replay(repo, qa, "npx vitest run a.test.ts")
    assert row["result"] == "could not run", row
    assert "`vitest` is not installed in the project" in " ".join(row["checks"]), row


def test_a_package_without_a_program_is_no_tool(shop):
    repo, _ = shop
    _package(repo, "jest", {"index.js": ""})
    assert project_node.started(["jest"], repo, repo, repo)[0] is None
    (repo / "node_modules" / "jest" / "package.json").write_text("not json", encoding="utf-8")
    assert project_node.started(["jest"], repo, repo, repo)[0] is None


# ── an install before the proof ──────────────────────────────────────────

def test_an_install_before_the_proof_is_left_out_and_said(shop):
    repo, qa = shop
    command = "npm ci --prefer-offline --silent && node {qa_root}/scratch/probe.mjs {repo}"
    row = _replay(repo, qa, command)
    assert row["result"] == "reproduced", row
    assert row["left_out"] == "npm ci --prefer-offline --silent" and row["repro"] == command, row
    assert not row["command"].startswith("npm"), row
    assert "install" in " ".join(row["checks"]), row


def test_an_install_where_nothing_is_installed_is_refused_with_the_reason(tmp_path):
    repo, qa = _project(tmp_path, installed=False)
    row = _replay(repo, qa, "npm ci && node {qa_root}/scratch/probe.mjs {repo}")
    assert row["result"] == "could not run", row
    assert "the harness installs nothing" in " ".join(row["checks"]), row


# ── a person's `verdict-replay`, in a shell ──────────────────────────────

@pytest.mark.skipif(os.name == "nt", reason="a POSIX shell")
def test_a_person_gets_the_packages_and_the_tools_too(shop):
    repo, qa = shop
    _runner(repo)
    _link(repo / "node_modules" / "vitest" / "run.mjs", repo / "node_modules" / ".bin" / "vitest")
    (repo / "node_modules" / "vitest" / "run.mjs").write_text(
        "#!/usr/bin/env node\n" + (repo / "node_modules" / "vitest" / "run.mjs").read_text(encoding="utf-8"),
        encoding="utf-8")
    (repo / "node_modules" / "vitest" / "run.mjs").chmod(0o755)
    row = _replay(repo, qa, "node {qa_root}/scratch/probe.mjs {repo} && vitest run", unattended=False)
    assert row["result"] == "reproduced" and "runner run total 6" in row["output_tail"], row


@pytest.mark.skipif(os.name == "nt", reason="a POSIX shell")
def test_a_person_who_installs_gets_an_empty_place_to_do_it_in(shop):
    """`npm ci` on links to the checkout's packages is no install of its own, and a tool that follows one would
    change the project's."""
    repo, qa = shop
    row = _replay(repo, qa, "ls node_modules || echo 'npm ci' && true && (npm ci --version >/dev/null; echo total 6)",
                  unattended=False)
    assert row["result"] == "reproduced" and "packages" not in row, row
    assert "houserules" not in row["output_tail"], row


def test_the_module_loads_as_a_bare_script():
    import subprocess
    import sys
    src = Path(project_node.__file__).resolve().parent
    proc = subprocess.run([sys.executable, "-c", "import project_node; print(project_node.LEFT_OUT[0])"], cwd=src,
                          capture_output=True, text=True)
    assert proc.stdout.strip() == ".vite", proc.stderr
