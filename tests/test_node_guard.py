"""The code a JavaScript proof asks for is the fresh tree's, wherever the proof stands.

In team mode the QA root is a folder of the checkout under test. A proof there that imports `../../src/price.mjs`, or
the package by its own name, got the checkout's code and not the commit's: a mended commit was asked, and what lay
beside the proof answered (an independent review, 2026-12-25). Python has had such a guard since the harness replays.
"""

import json
import re
import shutil
import subprocess
from pathlib import Path

import pytest

from conftest import git
from test_project_node import _link, _package, _project, _replay
from verdict_mcp import node_guard, sandbox

NODE = shutil.which("node")
_VERSION = re.match(r"v(\d+)\.(\d+)", subprocess.run([NODE, "--version"], capture_output=True, text=True).stdout
                    if NODE else "")
HOOKS = bool(_VERSION) and tuple(map(int, _VERSION.groups())) >= (22, 15) \
    and not (23, 0) <= tuple(map(int, _VERSION.groups())) < (23, 5)
pytestmark = pytest.mark.skipif(not HOOKS, reason="needs a Node with module.registerHooks")
SHOWS = "console.log('total', total(2));\n"
TEAM = {"exit": 0, "stdout_contains": "total 6"}


@pytest.fixture()
def team(tmp_path):
    """The defect at HEAD, its fix beside it and not committed, and the QA root in the checkout itself."""
    repo, _ = _project(tmp_path)
    (repo / "package.json").write_text(json.dumps({"name": "shop", "type": "module", "exports": "./src/price.mjs"}),
                                       encoding="utf-8")
    git(["add", "package.json"], repo)
    git(["commit", "-qm", "a name of its own"], repo)
    qa = repo / ".qa"
    (qa / "scratch").mkdir(parents=True)
    (qa / "profile.md").write_text("Project-Key: shop\n", encoding="utf-8")
    return repo, qa


@pytest.mark.parametrize("name, text", [
    ("place.mjs", "import { total } from '../../src/price.mjs';\n" + SHOWS),
    ("name.mjs", "import { total } from 'shop';\n" + SHOWS),
    ("late.mjs", "const { total } = await import('../../src/price.mjs');\n" + SHOWS),
    ("old.cjs", "const { total } = require('../../src/price.mjs');\n" + SHOWS),
    ("child.mjs", "import { execFileSync } from 'node:child_process';\nimport { fileURLToPath } from 'node:url';\n"
                  "console.log(execFileSync(process.execPath, [fileURLToPath(new URL('./place.mjs', import.meta.url))]"
                  ").toString());\n"),
])
def test_a_proof_beside_the_code_gets_the_code_of_the_commit(team, name, text):
    repo, qa = team
    (qa / "scratch" / "place.mjs").write_text("import { total } from '../../src/price.mjs';\n" + SHOWS, encoding="utf-8")
    (qa / "scratch" / name).write_text(text, encoding="utf-8")
    row = _replay(repo, qa, f"node {{qa_root}}/scratch/{name}", expect=TEAM)
    assert row["result"] == "reproduced" and row["isolated"], row


def test_a_file_that_the_commit_does_not_have_is_not_there(team):
    repo, qa = team
    (repo / "src" / "new.mjs").write_text("export const total = () => 6;\n", encoding="utf-8")       # not committed
    (qa / "scratch" / "p.mjs").write_text("import { total } from '../../src/new.mjs';\n" + SHOWS, encoding="utf-8")
    row = _replay(repo, qa, "node {qa_root}/scratch/p.mjs", expect=TEAM)
    assert row["result"] == "could not run" and "Cannot find module" in " ".join(row["checks"]), row


def test_a_file_that_only_the_commit_has_is(team):
    repo, qa = team
    (qa / "scratch" / "p.mjs").write_text("import { total } from '../../src/price.mjs';\n" + SHOWS, encoding="utf-8")
    (repo / "src" / "price.mjs").unlink()
    row = _replay(repo, qa, "node {qa_root}/scratch/p.mjs", expect=TEAM)
    assert row["result"] == "reproduced", row


def test_what_stands_beside_the_proof_is_its_own(team):
    """A helper in the QA root is no code of the project, and neither is a package, also one the tree has no link to."""
    repo, qa = team
    (qa / "scratch" / "help.mjs").write_text("export const say = (n) => console.log('total', n);\n", encoding="utf-8")
    _package(repo / "tools", "ruler", {"index.js": "export const TWICE = 2;\n"})
    (qa / "scratch" / "p.mjs").write_text(
        "import { say } from './help.mjs';\nimport { RATE } from 'houserules';\n"
        "import { TWICE } from '../../tools/node_modules/ruler/index.js';\nsay(RATE * TWICE);\n", encoding="utf-8")
    row = _replay(repo, qa, "node {qa_root}/scratch/p.mjs", expect=TEAM)
    assert row["result"] == "reproduced", row


def test_an_installed_plugin_gets_the_trees_package_too(team):
    """It asks from its own folder, which is the checkout's, and finds the link of the checkout there."""
    repo, qa = team
    _package(repo, "shop-plugin", {"index.js": "export { total } from 'shop';\n"})
    _link(repo, repo / "node_modules" / "shop")
    (qa / "scratch" / "p.mjs").write_text("import { total } from 'shop-plugin';\n" + SHOWS, encoding="utf-8")
    row = _replay(repo, qa, "node {qa_root}/scratch/p.mjs", expect=TEAM)
    assert row["result"] == "reproduced", row


def test_what_a_proof_sets_for_node_itself_still_holds(team):
    repo, qa = team
    (qa / "scratch" / "p.mjs").write_text(
        "import { total } from '../../src/price.mjs';\nconsole.log(process.title, 'total', total(2));\n", encoding="utf-8")
    row = _replay(repo, qa, "NODE_OPTIONS=--title=till node {qa_root}/scratch/p.mjs",
                  expect={"exit": 0, "stdout_contains": "till total 6"})
    assert row["result"] == "reproduced", row


def test_what_the_shell_sets_for_node_holds_where_there_is_no_box(team, monkeypatch):
    """With the box off a proof has the whole environment of the person who asks, and that is part of it."""
    repo, qa = team
    monkeypatch.setenv("NODE_OPTIONS", "--stack-trace-limit=77")      # a title stays with a window of Windows
    (qa / "scratch" / "p.mjs").write_text("import { total } from '../../src/price.mjs';\n"
                                          "console.log('limit', Error.stackTraceLimit, 'total', total(2));\n",
                                          encoding="utf-8")
    said = {}
    for mode in ("off", "auto"):
        policy = sandbox.configure(sandbox.Policy(mode))
        try:
            said[mode] = _replay(repo, qa, "node {qa_root}/scratch/p.mjs", expect=TEAM)["output_tail"]
        finally:
            sandbox.configure(None)
    assert policy.mode == "auto" and "limit 77 total 6" in said["off"] and "limit 10 total 6" in said["auto"], said


def test_the_guard_does_nothing_where_node_has_no_hooks(tmp_path):
    """Node 20 has none, and a proof runs there as it did."""
    said = node_guard.options(tmp_path, ("SHOP_FROM", "SHOP_TREE"), "--title=till")
    guard = (tmp_path / node_guard.NAME).as_posix()
    assert said == f'--require "{guard}" --title=till' and node_guard.options(tmp_path, ("A", "B")) == \
        f'--require "{guard}"'
    old = "require('module').registerHooks = undefined;"
    proc = subprocess.run([NODE, "-e", f"{old} require({json.dumps(guard)}); console.log('ran')"],
                          capture_output=True, text=True)
    assert proc.stdout.strip() == "ran", proc.stderr
    assert "registerHooks" in Path(guard).read_text(encoding="utf-8")
