"""What a JavaScript proof says when it does not show the defect, and when it only seems to.

`node --test` counts a file as a test of its own: one in which no test has the name that was asked for "passed",
exit 0, so a renamed test read as a fixed defect; and one that cannot load "failed", exit 1, as the defect does.
Measured on Node 25.7 and Vitest 4.1 (2026-12-24); Jest's and Mocha's words are those of `suite_closes.py`.
"""

import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

import pytest

from conftest import git
from verdict_mcp import node_reading, replay
from verdict_mcp.replay_reading import errors_alone, nothing_ran, unfinished
from verdict_mcp.replay_reading import test_run as run_of, test_runner as runner_of

needs_node = pytest.mark.skipif(not shutil.which("node"), reason="needs node")
TOTALS = ("ℹ tests {tests}\nℹ suites 0\nℹ pass {passed}\nℹ fail {failed}\nℹ cancelled 0\nℹ skipped {skipped}\n"
          "ℹ todo 0\nℹ duration_ms 103.9\n")
STOPPED = ("file:///qa/scratch/p.mjs:5\n  assert.equal(total, 6, 'charged twice');\n         ^\n\n"
           "{error}\n    at file:///qa/scratch/p.mjs:5:10 {{\n  code: 'X'\n}}\n\nNode.js v25.7.0\n")
WARNED = ("(node:4242) ExperimentalWarning: SQLite is an experimental feature and might change at any time\n"
          "(Use `node --trace-warnings ...` to show where the warning was created)\n")


def spec(*lines, tests=0, passed=0, failed=0, skipped=0, after=""):
    return "\n".join(lines) + "\n" + TOTALS.format(tests=tests, passed=passed, failed=failed, skipped=skipped) + after


def vitest(files, tests, more=""):
    return (f"\n RUN  v4.1.11 /tree\n\n\n Test Files  {files}\n      Tests  {tests}\n{more}"
            "   Start at  23:11:36\n   Duration  180ms (transform 13ms)\n\n")


def jest(suites, tests):
    return (f"FAIL tests/shop.test.js\n\nTest Suites: {suites}\nTests:       {tests}\nSnapshots:   0 total\n"
            "Time:        0.3 s\nRan all test suites matching /shop/i.\n")


@pytest.fixture()
def tree(tmp_path):
    (tmp_path / "tests").mkdir()
    for name in ("tests/shop.test.mjs", "plain.test.mjs", "a b.test.mjs", "notes.json"):
        (tmp_path / name).write_text("", encoding="utf-8")
    return tmp_path


# ── which runner a command starts ────────────────────────────────────────

@pytest.mark.parametrize("argv, runner", [
    (["node", "--test", "a.test.js"], "node --test"), (["tsx", "--test", "a.test.ts"], "node --test"),
    (["/usr/bin/node", "--import", "tsx", "--test"], "node --test"), (["node", "scratch/p1.mjs", "--test"], ""),
    (["node", "/tree/node_modules/vitest/vitest.mjs", "run"], "vitest"), (["vitest", "run"], "vitest"),
    (["node", "node_modules/jest/bin/jest.js"], "jest"), (["/tree/node_modules/.bin/mocha", "a.js"], "mocha"),
    (["node", "node_modules/typescript/bin/tsc", "-p", "."], ""), (["node", "vitest/helper.mjs"], ""),
    ("cd web && npx vitest run a.test.ts", "vitest"), ("NODE_ENV=test node --test a.test.js", "node --test"),
    ("npm ci && node --test --test-name-pattern=x a.test.js", "node --test"), ("node a.mjs jest", ""),
    ("node a.mjs --test", ""), ("python -m pytest", "pytest"), (["python", "-m", "pytest"], "pytest"),
])
def test_which_commands_start_a_runner(argv, runner):
    assert runner_of(argv) == runner


# ── how many tests passed and failed ─────────────────────────────────────

@pytest.mark.parametrize("out, code, counts", [
    (spec("✔ charges once (0.5ms)", tests=1, passed=1), 0, {"passed": 1}),
    (spec("✖ charges once (0.9ms)", tests=1, failed=1, after="\n✖ failing tests:\n\n✖ charges once (0.9ms)\n"), 1,
     {"failed": 1}),
    (spec("﹣ charges once (0.5ms) # SKIP", tests=1, skipped=1), 0, {"skipped": 1}),
    # A file that held no test of the name asked for: Node says that it passed.
    (spec("✔ plain.test.mjs (57ms)", tests=1, passed=1), 0, {}),
    (spec("✔ a b.test.mjs (57ms)", "✔ charges once (0.5ms)", tests=2, passed=2), 0, {"passed": 1}),
    (spec("✔ {tree}/plain.test.mjs (57ms)", tests=1, passed=1), 0, {}),
    # A file that could not load: Node says that it failed.
    (spec("Error [ERR_MODULE_NOT_FOUND]: Cannot find package 'x' imported from /tree/plain.test.mjs", "Node.js v25.7.0",
          "✖ plain.test.mjs (105ms)", tests=1, failed=1, after="\n✖ failing tests:\n\n✖ plain.test.mjs (105ms)\n"), 1,
     {"errors": 1}),
    (spec("✖ charges once (0.9ms)", "✖ plain.test.mjs (105ms)", tests=2, failed=2), 1, {"failed": 1, "errors": 1}),
    # A test may be named after a file that is there, and `node --test` runs no such file.
    (spec("✔ notes.json (0.5ms)", tests=1, passed=1), 0, {"passed": 1}),
    # A group of tests that is named after a file is no file.
    (spec("▶ tests/shop.test.mjs", "  ✔ adds (0.4ms)", "✔ tests/shop.test.mjs (1.6ms)", tests=1, passed=1), 0,
     {"passed": 1}),
    ("Could not find '/tree/gone.test.mjs'\n", 1, {"errors": 1}),
    ("", 0, {}),
])
def test_a_file_is_no_test_of_nodes_runner(out, code, counts, tree):
    assert run_of(["node", "--test", "a"], code, out.replace("{tree}", tree.as_posix()), "", tree) == \
        ("node --test", counts)


@pytest.mark.parametrize("lines, totals, code, counts", [
    ("ok 1 - charges once\n  ---\n  duration_ms: 1.2\n  type: 'test'\n  ...\n", (1, 1, 0, 0), 0, {"passed": 1}),
    ("ok 1 - plain.test.mjs\n  ---\n  duration_ms: 80.2\n  type: 'test'\n  ...\n", (1, 1, 0, 0), 0, {}),
    ("not ok 1 - plain.test.mjs\n  ---\n  duration_ms: 9.1\n  type: 'test'\n  exitCode: 1\n  ...\n", (1, 0, 1, 0), 1,
     {"errors": 1}),
    ("ok 1 - charges once # SKIP\n  ---\n  type: 'test'\n  ...\n", (1, 0, 0, 1), 0, {"skipped": 1}),
    ("# Subtest: tests/shop.test.mjs\n    ok 1 - adds\n      ---\n      type: 'test'\n      ...\n    1..1\n"
     "ok 1 - tests/shop.test.mjs\n  ---\n  duration_ms: 2.9\n  type: 'suite'\n  ...\n", (1, 1, 0, 0), 0, {"passed": 1}),
])
def test_the_other_form_of_nodes_report_is_read_the_same_way(lines, totals, code, counts, tree):
    tests, passed, failed, skipped = totals
    out = (f"TAP version 13\n{lines}1..1\n# tests {tests}\n# suites 0\n# pass {passed}\n# fail {failed}\n"
           f"# cancelled 0\n# skipped {skipped}\n# todo 0\n# duration_ms 122.7\n")
    assert run_of(["node", "--test", "a"], code, out, "", tree) == ("node --test", counts)


@pytest.mark.parametrize("runner, code, out, err, counts", [
    ("vitest", 0, vitest("1 passed (1)", "1 passed (1)"), "", {"passed": 1}),
    ("vitest", 1, vitest("1 failed | 1 passed (2)", "1 failed | 3 passed | 1 skipped (5)"), "",
     {"passed": 3, "failed": 1, "skipped": 1}),
    ("vitest", 0, vitest("1 skipped (1)", "1 skipped (1)"), "", {"skipped": 1}),
    ("vitest", 1, vitest("1 failed (1)", "no tests"), "", {"errors": 1}),
    ("vitest", 1, vitest("2 failed | 1 passed (3)", "4 passed (4)"), "", {"passed": 4, "errors": 2}),
    ("vitest", 1, vitest("1 passed (1)", "2 passed (2)", "     Errors  1 error\n"), "", {"passed": 2, "errors": 1}),
    ("vitest", 1, "\nNo test files found, exiting with code 1\n\nfilter: gone.test.ts\n", "", {"errors": 1}),
    ("jest", 0, "", jest("1 passed, 1 total", "2 passed, 2 total"), {"passed": 2}),
    ("jest", 1, "", jest("1 failed, 1 total", "1 failed, 1 passed, 2 total"), {"passed": 1, "failed": 1}),
    ("jest", 1, "", jest("1 failed, 1 total", "0 total"), {"errors": 1}),
    ("jest", 0, "", jest("1 skipped, 0 of 1 total", "3 skipped, 3 total"), {"skipped": 3}),
    ("mocha", 0, "\n  shop\n    ✓ adds\n\n\n  1 passing (4ms)\n\n", "", {"passed": 1}),
    ("mocha", 1, "\n  0 passing (4ms)\n  1 failing\n\n  1) shop\n       adds:\n", "", {"failed": 1}),
    ("mocha", 1, "", "\nError: Cannot find module 'nothere'\nRequire stack:\n- /tree/a.js\n", {"errors": 1}),
])
def test_the_runners_a_project_installs_are_read_by_their_own_words(runner, code, out, err, counts, tree):
    assert run_of([runner, "a"], code, out, err, tree) == (runner, counts)


def test_colour_is_no_part_of_a_count(tree):
    out = vitest("\x1b[1m\x1b[32m1 passed\x1b[39m\x1b[22m\x1b[90m (1)\x1b[39m", "\x1b[1m\x1b[32m2 passed\x1b[39m (2)")
    assert run_of(["vitest"], 0, out, "", tree) == ("vitest", {"passed": 2})


# ── a run that proves nothing ────────────────────────────────────────────

SHOWS = {"exit": 1, "stdout_contains": "charged twice"}


@pytest.mark.parametrize("argv, expect, code, out, err, why", [
    (["node", "--test", "a"], SHOWS, 0, spec("✔ charges once (0.5ms)", tests=1, passed=1), "", ""),
    (["node", "--test", "a"], SHOWS, 0, spec("✔ plain.test.mjs (57ms)", tests=1, passed=1), "", "no test ran"),
    (["node", "--test", "a"], SHOWS, 0, spec("﹣ charges once (0.5ms) # SKIP", tests=1, skipped=1), "", "1 skipped"),
    (["node", "--test", "a"], SHOWS, 1, spec("✖ charges once (0.9ms)", tests=1, failed=1), "", "1 failed"),
    (["vitest", "run"], SHOWS, 0, vitest("1 passed (1)", "1 passed (1)"), "", ""),
    (["vitest", "run"], SHOWS, 0, vitest("1 skipped (1)", "1 skipped (1)"), "", "1 skipped"),
    (["jest"], SHOWS, 1, "", jest("1 failed, 1 total", "0 total"), "1 with an error"),
    # A plain program.
    (["node", "p.mjs"], SHOWS, 0, "total 6\n", "", ""),
    (["node", "p.mjs"], {"exit": 0, "stdout_contains": "TWICE"}, 3, "not shown\n", "", ""),
    (["node", "p.mjs"], {"exit": 0, "stdout_contains": "TWICE"}, 1, "not shown\n", WARNED, ""),
    (["node", "p.mjs"], {"exit": 0, "stdout_contains": "TWICE"}, 1, "", "no such order\n", "no such order"),
    (["node", "p.mjs"], {"exit": 0, "stdout_contains": "TWICE"}, 1, "", STOPPED.format(error="TypeError: x is null"),
     "stopped on another error (TypeError: x is null)"),
    (["node", "p.mjs"], SHOWS, 9, "", "/usr/bin/node: bad option: --tset\n", "bad option"),
    (["node", "p.mjs"], {"exit": 0, "stdout_contains": "TWICE"}, 13, "", "Warning: Detected unsettled top-level await\n",
     "exit 13"),
    # Its last words are those of a runner, whoever started it.
    (["node", "a.test.mjs"], SHOWS, 0, spec("✔ charges once (0.5ms)", tests=1, passed=1), "", ""),
    (["node", "a.test.mjs"], SHOWS, 0, spec("﹣ charges once (0.5ms) # SKIP", tests=1, skipped=1), "", "1 skipped"),
    (["node", "scripts/test.js"], SHOWS, 0, "", jest("1 skipped, 0 of 1 total", "3 skipped, 3 total"), "3 skipped"),
    (["python3", "ci.py"], {"exit": 1}, 0, spec("﹣ charges once (0.5ms) # SKIP", tests=1, skipped=1), "", "1 skipped"),
    (["node", "p.mjs"], SHOWS, 0, spec("﹣ adds (0.5ms) # SKIP", tests=1, skipped=1) + "total 6, as it is\n", "", ""),
])
def test_only_a_run_that_got_to_its_check_says_the_defect_is_gone(argv, expect, code, out, err, why, tree):
    said = unfinished(argv, expect, code, out, err, tree)
    assert why in said and bool(said) is bool(why), said


def test_an_exit_code_alone_shows_no_defect_when_no_test_ran():
    skipped, failed = {"skipped": 1}, {"failed": 1}
    assert nothing_ran({"exit": 0}, "node --test", skipped) and nothing_ran({}, "vitest", {})
    assert not nothing_ran({"exit": 1}, "node --test", failed)
    assert not nothing_ran({"exit": 1, "stdout_contains": "No test files found"}, "vitest", {"errors": 1})
    assert nothing_ran({"exit": 0}, "pytest", skipped) and nothing_ran({"exit": 0}, "its test run", skipped)
    assert not nothing_ran({"exit": 0}, "pytest", {}) and not nothing_ran({"exit": 0}, "", {})
    assert errors_alone({"exit": 1}, {"errors": 1}) and not errors_alone({"exit": 1}, failed)


# ── a program's own words, and its source ────────────────────────────────

def test_the_line_of_source_that_node_repeats_is_not_what_the_program_said():
    """`assert.equal(shop.total(2), 6, 'charged twice')` holds the words on every commit where it stops earlier."""
    broke, showed = (STOPPED.format(error=e) for e in ("TypeError: total is not a function",
                                                       "AssertionError [ERR_ASSERTION]: charged twice"))
    for argv in (["node", "p.mjs"], "node p.mjs"):
        assert "charged twice" not in node_reading.own_words(argv, "", broke)[1]
        assert "charged twice" in node_reading.own_words(argv, "", showed)[1]
    code = ("[eval1]:1\nimport shop from './gone.mjs'; if (x) throw Error('charged twice')\n^\n\nError: gone\n\n"
            "Node.js v25.7.0\n")
    assert "charged twice" not in node_reading.own_words(["node", "-e", "x"], "", code)[1]
    own = "[shop]:12\ncharged twice\n   ^\n"
    assert node_reading.own_words(["node", "p.mjs"], "", own)[1] == own, "a table of the program's own"


@pytest.mark.parametrize("argv, said", [
    (["node", "--test", "a"], spec("﹣ charges once (0.1ms) # SKIP", tests=1, skipped=1)),
    (["node", "--test", "a"], "TAP version 13\nok 1 - charges once # SKIP\n"),
    (["vitest", "run"], vitest("1 skipped (1)", "1 skipped (1)", " ↓ tests/a.test.ts > charges once\n")),
    (["jest"], "PASS ./a.test.js\n    ✓ is there (1 ms)\n    ○ skipped charges once\n"),
    (["mocha", "a.js"], "\n  shop\n    - charges once\n    ✔ is there\n\n  1 passing (2ms)\n  1 pending\n"),
])
def test_the_name_of_a_test_that_did_not_run_is_no_word_of_it(argv, said):
    """`stdout_contains: "charges once"` was met by the line that says the test was skipped."""
    assert "charges once" not in node_reading.own_words(argv, said, "")[0]
    if argv != ["mocha", "a.js"]:                          # Jest says it all on stderr, and Mocha nothing
        assert "charges once" not in node_reading.own_words(argv, "", said)[1]
    ran = "✔ charges once (0.5ms)\n"
    assert "charges once" in node_reading.own_words(["node", "--test", "a"], ran, "")[0]


def test_the_wrong_side_of_mochas_diff_is_no_skipped_test():
    said = ("\n  shop\n    - refunds\n    1) charges once\n\n  0 passing (4ms)\n  1 pending\n  1 failing\n\n"
            "  1) shop\n       charges once:\n\n      + expected - actual\n\n       {\n      -  \"total\": 6\n"
            "      +  \"total\": 4\n       }\n")
    own = node_reading.own_words(["mocha", "a.js"], said, "")[0]
    assert '-  "total": 6' in own and "refunds" not in own
    assert node_reading.own_words(["mocha", "a.js"], "    - refunds\n", "")[0] == "    - refunds\n", "no totals"


def test_a_list_of_the_programs_own_is_no_skipped_test():
    said = "  - charges once\n"
    assert node_reading.own_words(["vitest", "run"], said, "")[0] == said


@pytest.mark.parametrize("frame", [
    " ❯ tests/shop.test.ts:4:22\n      3| test('adds', () => {\n"
    "      4|   expect(shop.gone(1), 'charged twice').toBe(9);\n"
    "       |               ^\n      5| });\n",
    "    > 4 |   expect(shop.gone(1), 'charged twice').toBe(9);\n        |               ^\n      5 | });\n",
])
def test_the_lines_of_source_that_a_runner_shows_are_not_either(frame):
    err = f"TypeError: shop.gone is not a function\n{frame}\n"
    assert "charged twice" not in node_reading.own_words(["vitest", "run"], "", err)[1]
    table = " 4 | charged twice\n 5 | charged once\n"
    assert node_reading.own_words(["vitest", "run"], table, "")[0] == table, "a table of the program's own is no source"


def test_a_long_output_is_read_in_no_time():
    """A program may print a table of a hundred thousand rows, or as many lines of dots."""
    table = "".join(f"  {n} | charged twice\n" for n in range(100_000))
    dots = ("." * 80 + "\n") * 20_000
    began = time.monotonic()
    assert node_reading.own_words(["vitest", "run"], table, "")[0] == table
    assert node_reading.not_loaded(dots) == "" and node_reading.closing_runner(dots, table) == ""
    assert node_reading.counts("vitest", 1, table, dots) == {"errors": 1}
    assert time.monotonic() - began < 20


@pytest.mark.parametrize("code", [
    "node_reading.closing_runner('  1 passing (4ms)\\n' + 'Time:' * 40 + '\\nand more', '') == ''",
    "node_shape.without_install('npm i ' + '--- ' * 40 + '; node p.mjs')[1] == ''",
], ids=["what stands below the totals", "the options of an install"])
def test_nobody_waits_for_a_line_of_many_equal_words(code):
    """Each word doubled the time (GitHub's code scan, 2026-12-25). In a process of its own, for nothing ends that."""
    subprocess.run([sys.executable, "-c", f"from verdict_mcp import node_reading, node_shape\nassert {code}"], check=True,
                   timeout=30)


@pytest.mark.parametrize("below, last", [
    ("\n   Start at  03:10:07\n   Duration  312ms (transform 20ms)\n", "vitest"),
    ("   Duration  312ms", "vitest"), ("\nSnapshots:   0 total\n\nTime:        0.4 s\nRan all test suites.\n", "vitest"),
    ("   Duration  312ms\ncharged twice\n", ""), ("charged twice\n   Duration  312ms\n", ""),
])
def test_what_a_runner_says_below_its_totals_is_no_word_of_the_program(below, last):
    said = "\n Test Files  1 passed (1)\n      Tests  1 passed (1)\n"
    assert node_reading.closing_runner(said + below, "") == last


def test_what_a_python_proof_says_is_left_as_it_is():
    said = STOPPED.format(error="Error: x")
    assert node_reading.own_words(["python", "p.py"], said, said) == (said, said)


def test_the_totals_a_proof_waits_for_count_no_file(tree):
    """`stdout_contains: "ℹ pass 1"` is met by a file in which no test has the name that was asked for."""
    empty = spec("✔ plain.test.mjs (57ms)", tests=1, passed=1)
    broken = spec("✖ plain.test.mjs (57ms)", tests=1, failed=1)
    real = spec("✔ charges once (0.5ms)", tests=1, passed=1)
    argv = ["node", "--test", "a"]
    assert "ℹ pass 0" in node_reading.own_words(argv, empty, "", tree)[0]
    assert "ℹ fail 0" in node_reading.own_words(argv, broken, "", tree)[0]
    assert node_reading.own_words(argv, real, "", tree)[0] == real


@pytest.mark.parametrize("line", [
    "Error [ERR_MODULE_NOT_FOUND]: Cannot find package 'nothere' imported from /tree/a.mjs",
    "Error: Cannot find module '../src/gone' imported from /tree/tests/a.test.ts",
    "    Cannot find module 'nothere' from 'tests/a.test.js'",
    "SyntaxError: The requested module './price.mjs' does not provide an export named 'total'",
    "Error: Failed to resolve import \"./gone\" from \"tests/a.test.ts\". Does the file exist?",
    "Error: Failed to resolve entry for package \"@shop/sdk\". The package may have incorrect main/module/exports",
    "Error: Failed to load url ../src/gone (resolved id: ../src/gone). Does the file exist?",
    "Error [ERR_PACKAGE_PATH_NOT_EXPORTED]: Package subpath './x' is not defined by \"exports\" in /tree/package.json",
    "Could not find '/tree/gone.test.mjs'",
])
def test_what_could_not_be_loaded_is_told(line):
    assert node_reading.not_loaded(f"some words\n{line}\n    at x\n") == line.strip()[:160]
    assert node_reading.not_loaded("TypeError: x is null\nthe shop cannot find module names\n") == ""


# ── the replay, with Node ────────────────────────────────────────────────

CODE = "export const total = (n) => n * 3;\n"
TEST = ("import test from 'node:test';\nimport assert from 'node:assert';\nimport { total } from '../src/price.mjs';\n"
        "test('charges once', () => { console.log('total', total(2)); assert.equal(total(2), 7); });\n")


@pytest.fixture()
def shop(tmp_path):
    repo, qa = tmp_path / "shop", tmp_path / "qa"
    for path, text in (("src/price.mjs", CODE), ("tests/price.test.mjs", TEST), ("package.json", "{}")):
        (repo / path).parent.mkdir(parents=True, exist_ok=True)
        (repo / path).write_text(text, encoding="utf-8")
    git(["init", "-qb", "main"], repo)
    (qa / "scratch").mkdir(parents=True)
    (qa / "profile.md").write_text("Project-Key: shop\n", encoding="utf-8")
    return repo, qa


def _row(shop, command, expect, files=None):
    repo, qa = shop
    for path, text in (files or {}).items():
        (repo / path).write_text(text, encoding="utf-8")
    git(["add", "-A"], repo)
    git(["commit", "-qm", "as it is now", "--allow-empty"], repo)
    scratch, _, problem = replay._fresh_checkout(repo)
    assert scratch, problem
    try:
        finding = {"id": "SHOP-F-1", "status": "open", "severity": "Major",
                   "repro": {"command": command, "expect": expect}}
        return replay.replay_one(finding, repo, scratch, qa, 60, unattended=True)
    finally:
        replay._remove_checkout(repo, scratch)


BY_TEST = "node --test tests/price.test.mjs"
BY_NAME = "node --test --test-name-pattern='charges once' tests/price.test.mjs"
SPEC, TAP = (BY_NAME.replace("--test ", f"--test --test-reporter={form} ") for form in ("spec", "tap"))      # Node 22: tap


@needs_node
@pytest.mark.parametrize("command, expect, files, result", [
    (BY_TEST, {"exit": 1}, {}, "reproduced"),
    (BY_NAME, {"exit": 1}, {}, "reproduced"),
    (SPEC, {"exit": 1, "stdout_contains": "✖ charges once"}, {}, "reproduced"),
    (TAP, {"exit": 1, "stdout_contains": "not ok 1 - charges once"}, {}, "reproduced"),
    (BY_TEST, {"exit": 1}, {"src/price.mjs": CODE.replace("n * 3", "n * 3 + 1")}, "not reproduced"),
    # None of these is a fixed defect, and none of them shows it.
    (BY_TEST, {"exit": 1}, {"tests/price.test.mjs": TEST.replace("test('", "test.skip('")}, "could not run"),
    (BY_NAME, {"exit": 1}, {"tests/price.test.mjs": TEST.replace("charges once", "adds the fee")}, "could not run"),
    (BY_TEST, {"exit": 1}, {"src/price.mjs": CODE.replace("total", "sum")}, "could not run"),
    (BY_TEST, {"exit": 1}, {"tests/price.test.mjs": TEST.replace("../src/", "../lib/")}, "could not run"),
    ("node --test tests/gone.test.mjs", {"exit": 1}, {}, "could not run"),
    # The other way about: the test passes while the defect is there.
    (SPEC, {"exit": 0, "stdout_contains": "ℹ pass 1"}, {"tests/price.test.mjs": TEST.replace(", 7)", ", 6)")},
     "reproduced"),
    (TAP, {"exit": 0, "stdout_contains": "# pass 1"}, {"tests/price.test.mjs": TEST.replace(", 7)", ", 6)")},
     "reproduced"),
    (SPEC, {"exit": 0, "stdout_contains": "ℹ pass 1"}, {"tests/price.test.mjs": TEST.replace("charges", "adds")},
     "could not run"),
    (TAP, {"exit": 0, "stdout_contains": "# pass 1"}, {"tests/price.test.mjs": TEST.replace("charges", "adds")},
     "could not run"),
    (BY_NAME, {"exit": 0}, {"tests/price.test.mjs": TEST.replace("charges", "adds")}, "could not run"),
    # A plain program.
    ("node -e 'process.exit(1)'", {"exit": 1}, {}, "reproduced"),
    ("node -e 'gone()'", {"exit": 1}, {}, "could not run"),
    ("node -e 'throw new Error(\"charged twice\")'", {"exit": 1, "stderr_contains": "charged twice"}, {}, "reproduced"),
    ("node -e 'gone(); throw new Error(\"charged twice\")'", {"exit": 1, "stderr_contains": "charged twice"}, {},
     "could not run"),
    ("node -e 'console.log(\"charged twice\"); gone()'", {"exit": 1, "stdout_contains": "charged twice"}, {},
     "reproduced"),
    ("node tests/gone.mjs", {"exit": 1}, {}, "could not run"),
    ("node tests/gone.mjs", {"exit": 0, "stdout_contains": "TWICE"}, {}, "could not run"),
])
def test_a_javascript_proof_is_read_as_what_it_showed(command, expect, files, result, shop):
    row = _row(shop, command, expect, files)
    assert row["result"] == result, row
    assert row["isolated"] if row.get("exit") is not None else True, row


@needs_node
def test_the_reason_a_proof_could_not_run_names_the_error(shop):
    row = _row(shop, "node tests/gone.mjs", {"exit": 0, "stdout_contains": "TWICE"})
    assert "Cannot find module" in " ".join(row["checks"]) and row["not_imported"], row
    row = _row(shop, "node -e 'gone()'", {"exit": 0, "stdout_contains": "TWICE"})
    assert "ReferenceError: gone is not defined" in " ".join(row["checks"]), row
    assert "Node.js v" not in " ".join(row["checks"]), row


@needs_node
def test_a_defect_that_was_mended_is_measured_and_a_renamed_test_is_not(shop, monkeypatch):
    from verdict_mcp import replay_measure
    repo, qa = shop
    git(["add", "-A"], repo)
    git(["commit", "-qm", "the defect"], repo)
    was = subprocess.run(["git", "-C", str(repo), "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
    finding = {"id": "SHOP-F-1", "status": "open", "severity": "Major", "evidence": ["src/price.mjs:1 `n * 3`"],
               "repro": {"command": BY_NAME, "expect": {"exit": 1}}}
    for path, text, gone in (("tests/price.test.mjs", TEST.replace("charges once", "adds the fee"), False),
                             ("src/price.mjs", CODE.replace("n * 3", "n * 3 + 1"), True)):
        git(["checkout", "-q", "-B", "next", was], repo)
        (repo / path).write_text(text, encoding="utf-8")
        git(["commit", "-qam", f"changes {path}"], repo)
        records, _ = replay_measure.measure_findings(repo, [finding], was, qa, "2026-12-24T00:00:00Z")
        rec = records["SHOP-F-1"]
        assert rec["at_previous"] == "reproduced", rec
        assert bool(rec.get("shows_fix")) is gone, rec
        assert rec["at_head"] == ("not reproduced" if gone else "could not run"), rec


def test_the_module_loads_as_a_bare_script():
    src = Path(node_reading.__file__).resolve().parent
    proc = subprocess.run([sys.executable, "-c", "import node_reading; print(node_reading.NODE_TEST)"], cwd=src,
                          capture_output=True, text=True, env={**os.environ, "PYTHONIOENCODING": "utf-8"})
    assert proc.stdout.strip() == "node --test", proc.stderr
