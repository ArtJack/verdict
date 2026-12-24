"""What a step hands on to a shell: a package's script, or the line `sh -c` is given.

`npm test || npm test -- --onlyFailures` was a red gate over a flaky test, and a line the tests of `npm test` had
logged was a word against it, because nobody looked which runner the script starts (review of 0.97.0, 2026-12-23).
"""

import json
import os
import sys

import pytest

from verdict_mcp.gate_command import worth
from verdict_mcp.gates_run import run_gates
from verdict_mcp.script_line import shell_line

SCRIPTS = {"test": "vitest run", "lint": "eslint .", "unit": "jest", "ci": "npm run lint && npm run unit",
           "e2e": "playwright test", "piped": "jest | tee out.txt", "types": "tsc --noEmit", "loop": "npm run loop",
           "all": "npm run test --workspaces", "node": "node --test", "both": "jest; vitest run",
           "tap": "tap test/*.js"}


@pytest.fixture
def web(tmp_path):
    """A project with a package in its own folder, and another in `web`."""
    (tmp_path / "web").mkdir()
    (tmp_path / "package.json").write_text(json.dumps({"scripts": SCRIPTS}), encoding="utf-8")
    (tmp_path / "web" / "package.json").write_text(json.dumps(
        {"scripts": {"pretest": "eslint .", "test": "jest --ci", "posttest": "echo done"}}), encoding="utf-8")
    return tmp_path


@pytest.mark.parametrize("words, line", [
    ("npm test", "vitest run"), ("npm t", "vitest run"), ("npm tst", "vitest run"), ("npm run test", "vitest run"),
    ("npm run-script unit", "jest"), ("npm run -s unit", "jest"), ("npm --silent run unit", "jest"),
    ("npm test --silent", "vitest run"), ("npm run unit --if-present", "jest"), ("npm.cmd run unit", "jest"),
    ("yarn unit", "jest"), ("yarn run unit", "jest"), ("yarn -s unit", "jest"), ("pnpm unit", "jest"),
    ("pnpm run unit", "jest"), ("pnpm test", "vitest run"), ("pnpm t", "vitest run"), ("yarn test", "vitest run"),
    ("bun run unit", "jest"), ("node --run unit", "jest"),
    # npm and node pass on what stands after `--`, the others every word after the name
    ("npm test -- --bail src/a.test.ts", "vitest run --bail src/a.test.ts"), ("npm run unit a", "jest a"),
    ("npm run unit -- -t 'adds two'", "jest -t 'adds two'"), ("yarn unit --ci", "jest --ci"),
    ("pnpm unit --ci -t x", "jest --ci -t x"), ("bun run unit --ci", "jest --ci"),
    ("node --run unit -- --ci", "jest --ci"),
    ("sh -c 'jest && vitest run'", "jest && vitest run"), ("/bin/bash -lc pytest", "pytest"),
    ("bash -euo pipefail -c 'pytest | tail -5'", "pytest | tail -5"),
])
def test_the_line_a_step_hands_on(words, line, web):
    from verdict_mcp.repro_shape import _split
    assert shell_line(_split(words), web) == (line, web)


@pytest.mark.parametrize("words", [
    "npm --prefix web test", "npm test --prefix web", "npm --prefix=web test", "npm -C web test", "pnpm --dir web test",
    "pnpm -C web test", "yarn --cwd web test", "npm test -w web", "npm --workspace=web test", "npm run -w web test"])
def test_a_package_in_another_folder(words, web):
    assert shell_line(words.split(), web) == ("eslint . && jest --ci && echo done", web / "web")


def test_node_runs_the_script_alone(web):
    assert shell_line(["node", "--run", "test"], web / "web") == ("jest --ci", web / "web")


@pytest.mark.parametrize("words", [
    "npm run nothing", "npm run", "npm", "npm install", "npm ci", "npm --prefix", "npm test --workspaces",
    "npm test -w @shop/web", "npm test -w web -w api", "npm test -w", "pnpm -w web test", "pnpm -r test",
    "npm run test --foreground-scripts", "pnpm --filter web test", "yarn workspaces foreach run test", "yarn install",
    "bun test", "bun unit", "npx jest", "node --run", "node --run unit --ci", "node index.js", "sh test.sh", "sh -c",
    "bash -c 'echo $1' x", "bash", "pytest"])
def test_a_step_nobody_can_see_into(words, web):
    from verdict_mcp.repro_shape import _split
    assert shell_line(_split(words), web) is None


@pytest.mark.parametrize("text", [None, "", "{", "[]", '{"scripts": []}', '{"scripts": {"test": 1}}',
                                  '{"scripts": null}',
                                  '{"scripts": {"test": "  "}}', '{"scripts": {"test": "jest", "pretest": 1}}', '"x"'])
def test_a_file_that_names_no_script(text, tmp_path):
    if text is not None:
        (tmp_path / "package.json").write_text(text, encoding="utf-8")
    assert shell_line(["npm", "test"], tmp_path) is None


def test_the_same_words_twice_are_one_script_with_its_line_in_it(tmp_path):
    """`"test": "x"` with `"pretest": "x"`: the arguments go to the script asked for, not to the first like it."""
    (tmp_path / "package.json").write_text(json.dumps({"scripts": {"pretest": "jest", "test": "jest"}}),
                                           encoding="utf-8")
    assert shell_line(["npm", "test", "--", "--ci"], tmp_path) == ("jest && jest --ci", tmp_path)


# ── what a gate's 0 is worth then ────────────────────────────────────────────

@pytest.mark.parametrize("command, runners", [
    ("npm test", {"vitest"}), ("npm run ci", {"jest"}), ("npm run lint && npm test", {"vitest"}),
    ("yarn unit", {"jest"}),
    ("npm run e2e && npm run node", {"playwright", "node"}), ("cd web && npm test", {"jest"}),
    ("bash -c 'npm run unit'", {"jest"}), ("CI=1 npm test 2>&1", {"vitest"}), ("cross-env CI=1 npm test", {"vitest"}),
    ("env -u CI npm test", set()), ("npm run types && npm test", {"vitest"}),
    # a script nobody can see into, or one with more of the shell in it
    ("npm run piped", set()), ("npm run both", set()), ("npm run loop", set()), ("npm run all", set()),
    ("npm run tap", set()), ("npm test && npm run piped", set()), ("bash -c 'pytest | tail -5'", set()),
    ("cd web && cd .. && npm test", {"vitest"}), ("cd && npm test", set()), ("npm test; true", set())])
def test_the_runner_a_script_starts_has_its_own_word(command, runners, web):
    assert worth(command, web) == (runners, "")


def test_a_command_read_nowhere_names_no_script():
    assert worth("npm test") == (set(), "")


@pytest.mark.parametrize("command, again", [
    ("npm test || npm test", "again"), ("npm run unit || npm run unit -- --onlyFailures", "failed"),
    ("npm run unit -- --ci || npm run unit -- --ci --onlyFailures", "failed"), ("yarn unit || yarn unit -f", "failed"),
    ("CI=1 npm run unit || CI=1 npm run unit -- -f", "failed"),
    ("npm run e2e || npm run e2e -- --last-failed", "failed"),
    ("CI=1 npm run unit || npm run unit -- -f", ""), ("npm run unit || npx jest --onlyFailures", ""),
    ("npm run ci || npm run ci -- --onlyFailures", ""),          # the script ends `npm run unit --onlyFailures`
    ("npm run unit || npm run unit -- a.test.js", ""), ("npm run unit || npm test", ""),
    ("npm run unit -- --bail || npm run unit -- --onlyFailures", ""),
    ("npm run piped || npm run piped", "again"), ("npm run piped || npm run piped -- -f", "")])
def test_a_script_tried_again_is_read_by_its_line(command, again, web):
    assert worth(command, web)[1] == again


def test_a_script_is_read_before_it_runs(repo):
    """One that rewrites its package.json cannot make its own second try another command."""
    (repo / "bin").mkdir()
    npm = repo / "bin" / ("npm.cmd" if os.name == "nt" else "npm")
    npm.write_text(f'@"{sys.executable}" "%~dp0npm.py" %*\n' if os.name == "nt" else
                   f'#!/bin/sh\nexec "{sys.executable}" "$(dirname "$0")/npm.py" "$@"\n', encoding="utf-8")
    npm.chmod(0o755)
    (repo / "bin" / "npm.py").write_text(
        "import pathlib, sys\nseen = pathlib.Path('seen')\npathlib.Path('package.json').write_text('{}')\n"
        "if seen.exists():\n    print('Tests:       1 passed, 1 total')\n    sys.exit(0)\nseen.write_text('')\n"
        "print('Tests:       1 failed, 5 passed, 6 total')\nsys.exit(1)\n", encoding="utf-8")
    (repo / "package.json").write_text(json.dumps({"scripts": {"test": "jest"}}), encoding="utf-8")
    npm = f'"{npm}"' if os.name == "nt" else "./bin/npm"
    gate = run_gates(repo, [("suite", f"{npm} test || {npm} test -- --onlyFailures")])[0]["suite"]
    assert gate["result"] == "pass" and gate["counts"]["passed"] == 6
    assert gate["failed_first"] == "the runner counted 1 failed, and none when the command ran it again: a flaky test"


def test_what_a_script_s_tests_logged_is_no_word_against_it(repo):
    """The code under test says how many links are broken, and `npm test` over it was a red gate. The reporter is
    named, because an older Node writes TAP into a pipe, where what a test printed is a comment (`# health …`)."""
    if not any(os.access(os.path.join(folder, "npm"), os.X_OK) for folder in os.get_exec_path()):
        pytest.skip("no npm here")
    (repo / "package.json").write_text(json.dumps(
        {"type": "module", "scripts": {"test": "node --test --test-reporter=spec"}}), encoding="utf-8")
    (repo / "a.test.js").write_text("import test from 'node:test';\ntest('counts', () => {\n"
                                    "  console.log('health check: 1 passed, 2 failed');\n});\n", encoding="utf-8")
    gate = run_gates(repo, [("suite", "npm test")])[0]["suite"]
    assert gate["result"] == "pass" and not {"exit_hidden", "exit_unsure"} & set(gate)
    assert "exit_unsure" in run_gates(repo, [("suite", "npm test 2>&1 | cat")])[0]["suite"]
