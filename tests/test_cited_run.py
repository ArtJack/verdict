"""What one run of a cited test says: it passed, it failed, or nothing, because it was never built or loaded.

Only a test that failed before a fix and passes after it has shown the defect. A Go package that did not compile
or a file Vitest could not load is red too, and says nothing of the code under test (2026-12-23).
"""

import os
import subprocess
import sys

import pytest

from verdict_mcp.facts_verify import _classify, _run_test

RUNS = {
    "fail": {
        "go": (1, "--- FAIL: TestTotal (0.00s)\n    a_test.go:5: got 1\nFAIL\nFAIL\tshop\t0.005s\nFAIL\n"),
        "go -v": (1, "=== RUN   TestTotal\n--- FAIL: TestTotal (0.00s)\nFAIL\nFAIL\tshop\t0.005s\nFAIL\n"),
        "vitest": (1, "\n Test Files  1 failed (1)\n      Tests  1 failed (1)\n   Start at  10:00:00\n"),
        "jest": (1, "Test Suites: 1 failed, 1 total\nTests:       1 failed, 1 total\n"),
        "jest, others skipped": (1, "Test Suites: 1 failed, 1 total\nTests:       1 failed, 4 skipped, 5 total\n"),
        "playwright": (1, "  1 failed\n    [chromium] › a.spec.ts:3:1 › a ─────\n"),
        "playwright, one browser of three": (
            1, "  1 failed\n    [webkit] › a.spec.ts:3:1 › a ─────\n  2 passed (3.2s)\n"),
        "mocha": (1, "\n  0 passing (4ms)\n  1 failing\n\n  1) total\n"),
        "bun": (1, "\n 0 pass\n 1 fail\n 1 expect() calls\nRan 1 test across 1 file. [12.00ms]\n"),
        "pytest": (1, "FAILED tests/a.py::t\n1 failed in 0.12s\n"), "rspec": (1, "1 example, 1 failure\n"),
        "cargo": (101, "test result: FAILED. 0 passed; 1 failed; 0 ignored; 0 measured; 3 filtered out; "
                       "finished in 0.00s\n"),
        "zig": (1, "Build Summary: 1/3 steps succeeded; 1 failed; 1/2 tests passed; 1 failed\n"
                   "test transitive failure\n"),
        "minitest": (1, "1 runs, 1 assertions, 1 failures, 0 errors, 0 skips\n"), "exunit": (2, "1 test, 1 failure\n"),
        "deno": (1, "FAILED | 0 passed | 1 failed (5ms)\n"),
        "unittest": (1, "Ran 1 test in 0.001s\n\nFAILED (failures=1)\n"),
        "dotnet": (1, "Failed!  - Failed:     1, Passed:     0, Skipped:     0, Total:     1, "
                      "Duration: 12 ms - T.dll\n"),
        "phpunit": (1, "Tests: 1, Assertions: 1, Failures: 1.\n"),
        "words nobody sets so": (1, "ran 3 tests: 2 passed, 1 failed\n")},
    "error": {
        "go, not compiled": (
            1, "# shop [shop.test]\n./a_test.go:5:7: undefined: TotalOf\nFAIL\tshop [build failed]\nFAIL\n"),
        "go, no database": (1, "no database\nFAIL\tshop\t0.005s\nFAIL\n"),
        "go, no test of that name": (0, "ok  \tshop\t0.005s [no tests to run]\n"),
        "pytest, no test of that name": (
            0, "ERROR: not found: /shop/test_a.py::test_b\n===== no tests ran in 0.01s =====\n"),
        "vitest, not loaded": (1, "\n Test Files  1 failed (1)\n      Tests  no tests\n   Start at  10:00:00\n"),
        "vitest, outside its tests": (
            1, "\n Test Files  1 passed (1)\n      Tests  1 passed (1)\n     Errors  1 error\n"),
        "jest, not loaded": (1, "Test Suites: 1 failed, 1 total\nTests:       0 total\nSnapshots:   0 total\n"),
        "playwright, not loaded": (
            1, "Error: Cannot find module './shop'\n\n  1 error was not a part of any test, see above for details\n"),
        "mocha, not loaded": (1, "\nError: Cannot find module './shop'\nRequire stack:\n"),
        "bun, not loaded": (1, "\n 0 pass\n 1 fail\n 1 error\nRan 1 test across 1 file. [12.00ms]\n"),
        "pytest, not loaded": (2, "ERROR tests/a.py\n1 error in 0.12s\n"),
        "rspec, not loaded": (1, "0 examples, 0 failures, 1 error occurred outside of examples\n"),
        "cargo, not compiled": (
            101, "error[E0425]: cannot find function `total_of`\nerror: could not compile `shop`\n"),
        "zig, not compiled": (1, "Build Summary: 1/3 steps succeeded; 1 failed\ntest transitive failure\n"),
        "minitest, no such name": (1, "1 runs, 0 assertions, 0 failures, 1 errors, 0 skips\n"),
        "unittest, not loaded": (1, "Ran 1 test in 0.001s\n\nFAILED (errors=1)\n"),
        "phpunit, an error": (2, "Tests: 1, Assertions: 0, Errors: 1.\n"),
        "a suite before it": (
            1, "1 failed, 2 passed in 0.10s\nTest Suites: 1 failed, 1 total\nTests:       0 total\n")},
    "pass": {
        "pytest": (0, "1 passed in 0.12s\n"), "go": (0, "ok  \tshop\t0.005s\n"),
        "mocha": (0, "\n  1 passing (4ms)\n\n"),
        "vitest": (0, " Test Files  1 passed (1)\n      Tests  1 passed | 6 skipped (7)\n"),
        "playwright": (0, "Running 1 test using 1 worker\n\n  1 passed (1.2s)\n"),
        "jest, only its coverage is low": (
            1, "Jest: \"global\" coverage threshold for lines (80%) not met: 12%\nTest Suites: 1 passed, 1 total\n"
               "Tests:       1 passed, 1 total\n")}}


@pytest.mark.parametrize("says, name", [(says, name) for says, runs in RUNS.items() for name in runs])
def test_a_run_of_one_test_is_read_as_its_runner_ends_it(says, name):
    code, output = RUNS[says][name]
    assert _classify(subprocess.CompletedProcess([], code, output, ""), output) == says


def test_a_run_behind_a_pipe_is_read_by_what_it_printed(tmp_path):
    """`npx mocha -g … | tail -5` ends 0 whatever the test said. What a test printed is no word against the
    runner that ended 0 itself."""
    (tmp_path / "test_says.py").write_text(
        "def test_a():\n    print('\\n  0 passing (4ms)\\n  1 failing\\n')\n", encoding="utf-8")
    ask = f'"{sys.executable}" -m pytest -q -s -p no:cacheprovider {{id}}'
    piped = f'{ask} | "{sys.executable}" -c "import sys; print(sys.stdin.read())"'
    for command, says in ((ask, "pass"), (piped, "fail")):
        assert _run_test(command, "test_says.py::test_a", tmp_path, tmp_path, 60)["result"] == says
        # Nor does a test pass that is not there any more.
        assert _run_test(command, "test_says.py::test_gone", tmp_path, tmp_path, 60)["result"] == "error"


@pytest.mark.skipif(os.name == "nt", reason="the stand-in for the tool is a shell script")
def test_a_build_tool_may_go_on_over_the_test_that_failed(tmp_path):
    """`mvn test -Dmaven.test.failure.ignore` ends 0: the tool's word, and the runner it started printed its own."""
    tool = tmp_path / "mvnw"
    tool.write_text("#!/bin/sh\necho 'Tests run: 1, Failures: 1, Errors: 0, Skipped: 0'\n"
                    "echo 'Tests run: 4, Failures: 0, Errors: 0, Skipped: 0'\n", encoding="utf-8")
    tool.chmod(0o755)
    assert _run_test("./mvnw test -Dtest={id}", "ShopTest", tmp_path, tmp_path, 60)["result"] == "fail"
