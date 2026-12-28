"""The shapes of a JavaScript proof that the harness runs by itself.

On one public project eleven of fourteen proofs were `node scratch/p1.mjs {repo}`, and the record says of each
"`node` is not python or pytest" (2026-12-24). A proof in JavaScript is one program and its words, as one in
Python is, so it runs as one: no shell, a script of the run's or the project's, a string of code, or a test runner.
"""

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

SRC = Path(__file__).resolve().parent.parent / "src"
SYSTEM_PYTHON = "/usr/bin/python3"
from verdict_mcp.node_shape import program, uses_packages, without_install  # noqa: E402
from verdict_mcp.repro_shape import shape_note, unattended_argv  # noqa: E402

INSTALL = "npm ci --prefer-offline --no-audit --no-fund --silent"


@pytest.fixture()
def places(tmp_path):
    tree, qa = tmp_path / "tree", tmp_path / "qa"
    (tree / "tests").mkdir(parents=True)
    (qa / "scratch").mkdir(parents=True)
    return tree, qa


def _asked(places, command, cwd=None):
    tree, qa = places
    said = command.replace("{tree}", tree.as_posix()).replace("{qa}", qa.as_posix())
    return unattended_argv(said, tree, qa, cwd or tree)


@pytest.mark.parametrize("command", [
    "node {qa}/scratch/p1.mjs {tree} amount",
    "node tests/shop.mjs",
    "/opt/homebrew/bin/node tests/shop.mjs",
    "node -e 'process.exit(0)'",
    "node -p '1 + 1'",
    "node -pe '1 + 1'",
    "node --eval='process.exit(0)'",
    "node --input-type=module -e 'import { total } from \"./src/price.mjs\"; process.exit(total(2))'",
    "node --input-type module -e 'process.exit(0)'",
    "node --test",
    "node --test tests/shop.test.mjs",
    "node --test --test-name-pattern=charges {qa}/scratch/shop.test.ts",
    "node --test --test-name-pattern 'charges once' {qa}/scratch/shop.test.ts",
    "node --import tsx --test tests/shop.test.ts",
    "node --experimental-strip-types --no-warnings {qa}/scratch/p1.ts",
    "node --max-old-space-size=4096 tests/shop.mjs",
    "node -r ./tests/setup.cjs tests/shop.mjs",
    "NODE_ENV=test node tests/shop.mjs",
    "env NODE_ENV=test node tests/shop.mjs",
    "tsx {qa}/scratch/p1.ts",
    "tsx --tsconfig tsconfig.json {qa}/scratch/p1.ts",
    "ts-node -T {qa}/scratch/p1.ts",
])
def test_node_on_a_script_a_string_or_its_test_runner_runs_by_itself(places, command):
    argv, _, why = _asked(places, command)
    assert argv is not None, why
    assert why == ""


@pytest.mark.parametrize("command, tool", [
    ("vitest run tests/shop.test.ts", "vitest"),
    ("jest tests/shop.test.js -t 'charges once'", "jest"),
    ("mocha tests/shop.js", "mocha"),
    ("npx vitest run tests/shop.test.ts", "vitest"),
    ("npx --no -- jest tests/shop.test.js", "jest"),
    ("npx --yes tsx tests/shop.ts", "tsx"),
    ("pnpm exec vitest run tests/shop.test.ts", "vitest"),
    ("pnpm vitest run tests/shop.test.ts", "vitest"),
    ("yarn jest tests/shop.test.js", "jest"),
    ("node_modules/.bin/vitest run tests/shop.test.ts", "node_modules/.bin/vitest"),
])
def test_a_runner_the_project_installs_runs_by_itself(places, command, tool):
    argv, _, why = _asked(places, command)
    assert argv is not None, why
    assert argv[0] == tool, "what starts a tool is no part of the proof: nothing is fetched"


@pytest.mark.parametrize("command", ["vitest --watch=false", "npx vitest run --ui=false", "npx jest -w 2",
                                     "jest --watchAll=false", "vitest --watch false", "npx vitest --ui false run"])
def test_what_says_that_it_does_not_wait_does(places, command):
    """`jest -w 2` is Jest's word for two workers."""
    argv, _, why = _asked(places, command)
    assert argv, why



@pytest.mark.parametrize("command, said", [
    ("node", "no script"),
    ("node -", "no script"),
    ("node --version", "no script"),
    ("node -i", "`-i`"),
    ("node /etc/passwd.js", "outside the QA root and the fresh checkout"),
    ("node ../elsewhere.mjs", "outside the QA root and the fresh checkout"),
    ("node --import tsx /etc/x.ts", "outside the QA root and the fresh checkout"),
    ("node --run test", "`--run`"),
    ("node --watch tests/shop.mjs", "`--watch`"),
    ("node --inspect-brk tests/shop.mjs", "`--inspect-brk`"),
    ("node --inspect-brk=9229 tests/shop.mjs", "`--inspect-brk`"),
    ("vitest --watch", "`--watch`"),
    ("vitest -w", "`-w`"),
    ("npx mocha -w", "`-w`"),
    ("vitest --watch=true", "`--watch=true`"),
    ("vitest --watch true", "`--watch`"),
    ("npx jest --watchAll=true", "`--watchAll=true`"),
    ("vitest --ui=true", "`--ui=true`"),
    ("vitest watch", "`watch`"),
    ("tsx watch tests/shop.ts", "`watch`"),
    ("npm test", "a script of package.json"),
    ("npm run test:unit", "a script of package.json"),
    ("pnpm test", "`pnpm test`"),
    ("npx eslint .", "`npx eslint`"),
    ("npx", "`npx`"),
    ("npm install left-pad", "a script of package.json"),
    ("LD_PRELOAD=/tmp/x.so node tests/shop.mjs", "LD_PRELOAD"),
    ("node tests/shop.mjs > out.txt", "shell operator"),
    ("node tests/shop.mjs && node tests/other.mjs", "shell operator"),
    ("deno test", "is not python"),
])
def test_what_is_no_proof_of_one_program_does_not(places, command, said):
    argv, env, why = _asked(places, command)
    assert argv is None and env == {}, argv
    assert said in why, why


def test_the_word_after_an_option_that_takes_one_is_no_script():
    """`node --import tsx x.ts`: `tsx` is what `--import` takes. Read as the script, any file could follow it."""
    assert program(["node", "--import", "tsx", "x.ts"]) == ("script", "x.ts")
    assert program(["node", "--import=tsx", "x.ts"]) == ("script", "x.ts")
    assert program(["node", "-r", "dotenv/config", "x.js", "--test"]) == ("script", "x.js")
    assert program(["node", "--test_name_pattern", "a", "--test", "b.js"]) == ("--test", "")    # node reads `_` as `-`
    assert program(["node", "--", "x.js"]) == ("script", "x.js")
    assert program(["node", "--test", "--", "x.js"]) == ("--test", "")
    assert program(["node", "-e", "process.exit(1)", "x.js"]) == ("-e", "process.exit(1)")
    assert program(["node", "--no-warnings"]) == (None, "")


def test_a_tool_in_the_trees_packages_is_the_projects_own(places, tmp_path):
    """`node node_modules/typescript/bin/tsc -p .`: the packages of the fresh checkout are links to the ones the
    project installed, so where the file really lies is outside the checkout."""
    tree, qa = places
    installed = tmp_path / "shop" / "node_modules" / "typescript"
    (installed / "bin").mkdir(parents=True)
    (installed / "bin" / "tsc").write_text("", encoding="utf-8")
    (tree / "node_modules").mkdir()
    try:
        os.symlink(installed, tree / "node_modules" / "typescript", target_is_directory=True)
        os.symlink(tmp_path / "shop", tree / "shop", target_is_directory=True)
    except OSError:
        pytest.skip("no links on this machine")
    argv, _, why = _asked(places, "node node_modules/typescript/bin/tsc -p .")
    assert argv, why
    (tmp_path / "shop" / "x.mjs").write_text("", encoding="utf-8")
    argv, _, why = _asked(places, "node shop/x.mjs")
    assert argv is None and "outside the QA root" in why, "a link of the project's leads out of the checkout"


@pytest.mark.parametrize("command, rest, install", [
    (f"{INSTALL} && node --test x.test.ts", "node --test x.test.ts", INSTALL),
    ("npm install && npx vitest run", "npx vitest run", "npm install"),
    ("  pnpm i --frozen-lockfile &&  pnpm exec vitest run", "pnpm exec vitest run", "pnpm i --frozen-lockfile"),
    ("yarn install --immutable && yarn jest", "yarn jest", "yarn install --immutable"),
    ("npm ci >/dev/null 2>&1 && node x.mjs", "node x.mjs", "npm ci >/dev/null 2>&1"),
    ("npm ci --loglevel=error && node x.mjs && node y.mjs", "node x.mjs && node y.mjs", "npm ci --loglevel=error"),
    ("npm install left-pad && node x.mjs", "npm install left-pad && node x.mjs", ""),    # not one of the project's
    ("npm ci ; node x.mjs", "npm ci ; node x.mjs", ""),
    ("npm run build && node x.mjs", "npm run build && node x.mjs", ""),
    ("node x.mjs", "node x.mjs", ""),
    ("echo 'npm ci && node x.mjs'", "echo 'npm ci && node x.mjs'", ""),
])
def test_an_install_before_a_proof_is_told_from_the_proof(command, rest, install):
    assert without_install(command) == (rest, install)


@pytest.mark.parametrize("command, wants", [
    ("node scratch/p1.mjs {repo}", True), ("NODE_ENV=test npx vitest run", True), ("tsx a.ts", True),
    ("env A=1 /usr/local/bin/node a.mjs", True), ("node_modules/.bin/jest a.js", True), ("cd web && npx vitest run", True),
    ("python scratch/p1.py {repo}", False), ("python -c 'print(\"node a\")'", False), ("pytest tests/node", False),
    ("cat node.txt", False), (f"{INSTALL} && node --test x.test.ts", True),
])
def test_which_commands_need_the_projects_packages(command, wants):
    assert uses_packages(command) is wants


def _root(tmp_path):
    home, repo = tmp_path / "home", tmp_path / "repo"
    qa = home / "shop"
    (qa / "findings").mkdir(parents=True)
    repo.mkdir()
    (qa / "facts.json").write_text(json.dumps({"repo": str(repo)}), encoding="utf-8")
    return home, qa, repo


def _finding(command, cwd="repo"):
    return {"id": "SHOP-F-1", "title": "the total is charged twice", "severity": "Major", "priority": "P1",
            "status": "open", "confidence": "proven", "evidence": ["src/price.mjs:2 — the fee is added again"],
            "repro": {"command": command, "cwd": cwd, "expect": {"exit": 0, "stdout_contains": "TWICE"}}}


def test_a_tester_reads_no_note_on_a_javascript_proof(tmp_path):
    _, qa, repo = _root(tmp_path)
    for command in ("node scratch/p1.mjs {repo}", "node {qa_root}/scratch/p1.mjs {repo}"):
        assert shape_note(_finding(command, "qa_root"), qa, repo) == ""
    assert shape_note(_finding("npx vitest run tests/shop.test.ts"), qa, repo) == ""


def test_the_note_says_that_node_is_one_of_the_shapes(tmp_path):
    _, qa, repo = _root(tmp_path)
    note = shape_note(_finding("deno test tests/shop.test.ts"), qa, repo)
    assert "`deno`" in note and "`node`" in note and "vitest" in note, note
    assert "node_modules" in note, "a tester who knows the packages are there writes no `npm ci &&`"


def test_an_install_step_gets_a_note_only_where_nothing_is_installed(tmp_path):
    """34 of the 62 JavaScript proofs on the maintainer's machine begin with `npm ci … &&`. The harness leaves the
    step out where the project's own checkout has its packages, and has no network to install them with."""
    _, qa, repo = _root(tmp_path)
    finding = _finding(f"{INSTALL} && node --test {{qa_root}}/scratch/shop.test.ts")
    assert "installs nothing" in shape_note(finding, qa, repo)
    (repo / "node_modules").mkdir()
    assert shape_note(finding, qa, repo) == ""


@pytest.mark.skipif(not os.path.exists(SYSTEM_PYTHON), reason="no system python3 here")
def test_the_hook_reads_a_javascript_proof_on_the_oldest_python(tmp_path):
    home, qa, _ = _root(tmp_path)
    path = qa / "findings" / "SHOP-F-1.json"
    path.write_text(json.dumps(_finding("node --watch scratch/p1.mjs", "qa_root")), encoding="utf-8")
    event = json.dumps({"hook_event_name": "PostToolUse", "tool_name": "Write", "tool_input": {"file_path": str(path)}})
    proc = subprocess.run([SYSTEM_PYTHON, str(SRC / "verdict_mcp" / "validate.py")], input=event, capture_output=True,
                          text=True, encoding="utf-8", env={**os.environ, "VERDICT_HOME": str(home)})
    assert "Traceback" not in proc.stderr and proc.returncode == 0, proc.stderr
    assert "`--watch`" in json.loads(proc.stdout)["hookSpecificOutput"]["additionalContext"]


def test_the_module_loads_as_a_bare_script():
    proc = subprocess.run([sys.executable, "-c", "import node_shape; print(node_shape.program(['node', 'a.js']))"],
                          cwd=SRC / "verdict_mcp", capture_output=True, text=True)
    assert proc.stdout.strip() == "('script', 'a.js')", proc.stderr
