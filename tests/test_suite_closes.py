"""The lines a runner closes its tests with, and the same words where they are something else.

Behind a pipe or a script the output is all there is. Of 51 red suites 20 were recorded as passed there, and green
ones went red over a line their code had logged (third review of 0.97.0, 2026-12-23).
"""

import time

import pytest

from verdict_mcp.suite_closes import _TABLE, BUILD, closes
from verdict_mcp.suite_summary import _WRONG, ran_tests, said_of_tests

BAR = "=" * 76
# Red suites as each runner prints them, and what is counted. A runner without a number says only that it is red.
RED = {
    "node": ("ℹ tests 3\nℹ suites 0\nℹ pass 1\nℹ fail 1\nℹ cancelled 0\nℹ skipped 0\nℹ todo 1\nℹ duration_ms 69.8\n",
             {"passed": 1, "failed": 1, "collected": 3}),
    "node, TAP": ("TAP version 13\n# Subtest: adds\nnot ok 1 - adds\n  ---\n  type: 'test'\n  ...\n1..1\n# tests 1\n"
                  "# suites 0\n# pass 0\n# fail 1\n# cancelled 0\n# skipped 0\n", {"failed": 1, "collected": 1}),
    "node, tail": ("ℹ fail 1\nℹ cancelled 0\nℹ skipped 0\nℹ todo 0\nℹ duration_ms 69.8\n", {"failed": 1}),
    "tape": ("1..3\n# tests 3\n# pass  2\n# fail  1\n", {"passed": 2, "failed": 1, "collected": 3}),
    "QUnit": ("1..3\n# pass 2\n# skip 0\n# todo 0\n# fail 1\n", {"passed": 2, "failed": 1}),
    "unittest": ("Ran 5 tests in 0.020s\n\nFAILED (failures=1, errors=1, skipped=1)\n",
                 {"collected": 5, "failed": 1, "errors": 1, "skipped": 1}),
    "unittest, one that should fail": ("Ran 2 tests in 0.001s\n\nFAILED (unexpected successes=1)\n",
                                       {"collected": 2, "unexpected successes": 1}),
    "maven": ("[ERROR] Tests run: 3, Failures: 1, Errors: 0, Skipped: 0\n[INFO] BUILD FAILURE\n",
              {"collected": 3, "failed": 1}),
    "JUnit 4": ("There was 1 failure:\n1) adds(a.T)\n\nFAILURES!!!\nTests run: 3,  Failures: 1\n",
                {"collected": 3, "failed": 1}),
    "JUnit 5's console": ("[         2 tests successful      ]\n[         1 tests failed          ]\n",
                          {"passed": 2, "failed": 1}),
    "JUnit 5's console, a class": (
        "[         1 containers failed     ]\n[         0 tests found           ]\n[         0 tests failed      ]\n",
        {"files not loaded": 1}),
    "TestNG": ("Total tests run: 3, Passes: 2, Failures: 1, Skips: 0\n", {"collected": 3, "failed": 1}),
    "TestNG, before its tests": ("Total tests run: 3, Passes: 0, Failures: 0, Skips: 3\n"
                                 "Configuration Failures: 1, Skips: 2\n", {"collected": 3, "failed": 1, "skipped": 3}),
    "PHPUnit": ("FAILURES!\nTests: 3, Assertions: 3, Failures: 1, Skipped: 1.\n",
                {"collected": 3, "failed": 1, "skipped": 1}),
    "PHPUnit, an error": ("ERRORS!\nTests: 3, Assertions: 2, Errors: 1.\n", {"collected": 3, "errors": 1}),
    "Pest": ("  Tests:    1 deprecated, 1 failed, 1 risky, 5 passed (12 assertions)\n  Duration: 0.12s\n",
             {"passed": 5, "failed": 1}),
    "RSpec": ("3 examples, 1 failure, 1 pending\n", {"collected": 3, "failed": 1, "skipped": 1}),
    "RSpec, a file": ("0 examples, 0 failures, 1 error occurred outside of examples\n",
                      {"errors outside the tests": 1}),
    "Crystal": ("3 examples, 0 failures, 1 errors, 0 pending\n", {"collected": 3, "errors": 1}),
    "minitest": ("4 runs, 2 assertions, 1 failures, 1 errors, 1 skips\n",
                 {"collected": 4, "failed": 1, "errors": 1, "skipped": 1}),
    "test-unit": ("2 tests, 2 assertions, 1 failures, 0 errors, 0 pendings, 0 omissions, 0 notifications\n",
                  {"collected": 2, "failed": 1}),
    "cargo": ("test result: FAILED. 1 passed; 1 failed; 0 ignored; 0 measured; 0 filtered out; finished in 0.00s\n",
              {"passed": 1, "failed": 1}),
    "nextest": ("     Summary [  61.008s] 6 tests run: 3 passed (1 slow), 1 failed, 1 timed out, 1 exec failed, "
                "1 skipped\n", {"passed": 3, "failed": 2, "errors": 1, "skipped": 1}),
    "dotnet": ("Failed!  - Failed:     1, Passed:     2, Skipped:     0, Total:     3, Duration: 12 ms - T.dll "
               "(net8.0)\n",
               {"collected": 3, "passed": 2, "failed": 1}),
    "dotnet, vstest": ("Test Run Failed.\nTotal tests: 3\n     Passed: 2\n     Failed: 1\n Total time: 1.2 Seconds\n",
                       {"collected": 3, "passed": 2, "failed": 1}),
    "dotnet, MTP": ("Test run summary: Failed! - bin/T.dll (net9.0|arm64)\n  total: 3\n  failed: 1\n  succeeded: 2\n"
                    "  skipped: 0\n  duration: 151ms\n", {"collected": 3, "passed": 2, "failed": 1}),
    "dotnet, a host that broke": (
        "Test run summary: Failed! - bin/T.dll (net10.0|arm64)\n  total: 3\n  failed: 0\n  succeeded: 3\n"
        "  skipped: 0\n  duration: 151ms\n", {"collected": 3, "passed": 3, "runs that ended red": 1}),
    "dotnet 10, an error": ("Test run summary: Failed!\n  error: 1\n  total: 3\n  failed: 0\n  succeeded: 3\n",
                            {"collected": 3, "passed": 3, "runs that ended red": 1}),
    "dotnet, terminal logger": ("Test summary: total: 3, failed: 1, succeeded: 2, skipped: 0, duration: 1.2s\n",
                                {"collected": 3, "passed": 2, "failed": 1}),
    "xUnit": ("=== TEST EXECUTION SUMMARY ===\n   T  Total: 5, Errors: 0, Failed: 1, Skipped: 0, Time: 0.150s\n",
              {"collected": 5, "failed": 1}),
    "NUnit": ("Test Run Summary\n  Overall result: Failed\n  Test Count: 3, Passed: 2, Failed: 1, Warnings: 0, "
              "Inconclusive: 0, Skipped: 0\n", {"passed": 2, "failed": 1}),
    "Pester": ("Tests Passed: 2, Failed: 1, Skipped: 0 NotRun: 0\n", {"passed": 2, "failed": 1}),
    "Vitest": (" Test Files  1 failed | 1 passed (2)\n      Tests  1 failed | 2 passed | 1 skipped (4)\n"
               "   Start at  1:0\n",
               {"passed": 2, "failed": 1, "skipped": 1, "collected": 4}),
    "Vitest, a file": (" Test Files  1 failed (1)\n      Tests  no tests\n", {"files not loaded": 1}),
    "Vitest, outside": ("      Tests  2 passed (2)\n     Errors  1 error\n",
                        {"passed": 2, "collected": 2, "errors outside the tests": 1}),
    "Jest": ("Test Suites: 1 failed, 1 total\nTests:       1 failed, 1 skipped, 2 passed, 4 total\n"
             "Snapshots:   0 total\n",
             {"passed": 2, "failed": 1, "skipped": 1, "collected": 4}),
    "Jest, a file": ("Test Suites: 1 failed, 2 passed, 3 total\nTests:       5 passed, 5 total\n",
                     {"passed": 5, "collected": 5, "files not loaded": 1}),
    "Mocha": ("  5 passing (12ms)\n  1 pending\n  1 failing\n\n  1) adds\n", {"passed": 5, "failed": 1}),
    "Mocha, every test": ("  0 passing (4ms)\n  1 failing\n", {"failed": 1}),
    "node-tap": ("Asserts:  9 pass  1 fail  10 of 10 complete\nSuites:   1 pass  1 fail  2 of 2 complete\n",
                 {"passed": 9, "failed": 1}),
    "AVA": ("  ─\n\n  1 test failed\n  1 uncaught exception\n", {"failed": 1, "errors": 1}),
    "Jasmine": ("3 specs, 1 failure, 1 pending spec\n", {"collected": 3, "failed": 1, "skipped": 1}),
    "Karma": ("Chrome Headless 126.0.0.0 (Mac OS 10.15.7): Executed 3 of 3 (1 FAILED) (0.012 secs / 0.004 secs)\n",
              {"collected": 3, "failed": 1}),
    "Karma, an error": ("Chrome Headless 126.0 (Mac OS 10.15.7): Executed 0 of 0 ERROR (0.003 secs / 0 secs)\n",
                        {"runs that ended red": 1}),
    "Playwright": ("  1 failed\n    [chromium] › a.spec.ts:3:1 › adds ─────\n"
                   "  1 flaky\n    [chromium] › b.spec.ts:3:1 › b ──\n"
                   "  1 skipped\n  2 did not run\n  2 passed (3.2s)\n", {"passed": 3, "failed": 1, "skipped": 1}),
    "Playwright, every test": ("  2 failed\n    [chromium] › a.spec.ts:3:1 › a ─────\n"
                               "    [webkit] › a.spec.ts:3:1 › a ─────\n",
                               {"failed": 2}),
    "Playwright, a file": ("  1 error was not a part of any test, see above for details\n", {"errors": 1}),
    "Cypress": ("    ✖  1 of 2 failed (50%)                     00:02        3        2        1        -        -  \n",
                {"failed": 1}),
    "WebdriverIO": ("Spec Files:\t 1 passed, 1 retries, 1 failed, 3 total (100% completed) in 00:00:05\n",
                    {"passed": 1, "failed": 1}),
    "TestCafe": (" ✖ My first test\n\n\n 1/2 failed (3s)\n", {"failed": 1}),
    "Cucumber": ("3 scenarios (1 failed, 1 undefined, 1 passed)\n9 steps (1 failed, 8 passed)\n0m00.012s\n",
                 {"passed": 1, "failed": 1, "undecided": 1}),
    "behave": ("0 features passed, 1 failed, 0 skipped\n1 scenario passed, 1 failed, 0 skipped\n",
               {"passed": 1, "failed": 1}),
    "Robot": ("Tests | FAIL |\n3 tests, 2 passed, 1 failed\n", {"passed": 2, "failed": 1}),
    "Deno": ("FAILED | 0 passed (1 step) | 1 failed (1 step) (5ms)\n\nerror: Test failed\n", {"failed": 1}),
    "Deno, a filter": ("FAILED | 1 passed | 1 failed | 3 filtered out (5ms)\n", {"passed": 1, "failed": 1}),
    "Bun": (" 1 pass\n 1 fail\n 1 error\n 2 expect() calls\nRan 2 tests across 1 file. [12.00ms]\n",
            {"passed": 1, "failed": 1, "errors": 1}),
    "Gradle": ("3 tests completed, 1 failed, 1 skipped\n\nFAILURE: Build failed with an exception.\n",
               {"collected": 3, "failed": 1, "skipped": 1}),
    "ExUnit": ("2 doctests, 3 tests, 1 failure, 1 skipped\n", {"collected": 3, "failed": 1, "skipped": 1}),
    "ExUnit 1.19": ("Result: 52/53 passed (53 doctests, 10 tests)\nFailed: 1\n", {"passed": 52, "failed": 1}),
    "bats": (" ✗ adds\n   (in test file a.bats, line 3)\n\n2 tests, 1 failure\n", {"collected": 2, "failed": 1}),
    "Dart": ("00:01 +2 -1: Some tests failed.\n", {"passed": 2, "failed": 1}),
    "XCTest": ("\t Executed 3 tests, with 1 test skipped and 1 failure (0 unexpected) in 0.012 (0.014) seconds\n",
               {"collected": 3, "failed": 1, "skipped": 1}),
    "Swift Testing": ("✘ Test run with 3 tests in 1 suite failed after 0.012 seconds with 1 issue.\n", {"failed": 1}),
    "xcodebuild": ("** TEST FAILED **\n", {"runs that ended red": 1}),
    "GoogleTest": ("[  PASSED  ] 2 tests.\n[  FAILED  ] 1 test, listed below:\n[  FAILED  ] Shop.Total\n",
                   {"passed": 2, "failed": 1}),
    "Ginkgo": ("FAIL! -- 2 Passed | 1 Failed | 0 Pending | 0 Skipped\n", {"passed": 2, "failed": 1}),
    "Ginkgo 1, before its tests": ("Ran 0 of 3 Specs in 0.000 seconds\n"
                                   "FAIL! -- A BeforeSuite node failed so all tests were skipped.\n",
                                   {"runs that ended red": 1}),
    "Ginkgo 2, before its tests": ("FAIL! - A BeforeSuite node failed so all tests were skipped. -- 0 Passed | 0 Failed"
                                   " | 0 Pending | 3 Skipped\n", {"runs that ended red": 1}),
    "Catch2": ("test cases: 4 | 2 passed | 1 failed | 1 failed as expected\nassertions: 5 | 4 passed | 1 failed\n",
               {"passed": 2, "failed": 1}),
    "doctest": ("[doctest] test cases:  3 |  2 passed | 1 failed | 0 skipped\n"
                "[doctest] assertions: 12 | 10 passed | 2 failed |\n[doctest] Status: FAILURE!\n",
                {"passed": 2, "failed": 1}),
    "CTest": ("67% tests passed, 1 tests failed out of 3\n", {"collected": 3, "failed": 1}),
    "Automake": (f"{BAR}\nTestsuite summary for shop 1.0\n{BAR}\n"
                 f"# TOTAL: 4\n# PASS:  1\n# SKIP:  0\n# XFAIL: 0\n# FAIL:  1\n"
                 f"# XPASS: 1\n# ERROR: 1\n{BAR}\n", {"collected": 4, "passed": 1, "failed": 2, "errors": 1}),
    "Meson": ("\nOk:                2   \nFail:              1   \nTimeout:           1   \n\n"
              "Full log written to log.txt\n",
              {"passed": 2, "failed": 2}),
    "Boost.Test": ("*** 1 failure is detected in the test module \"shop\"\n", {"failed": 1}),
    "Boost.Test, one more than expected": (
        "*** 12 failures are detected (2 failures are expected) in the test module \"shop\"\n", {"failed": 12}),
    "Boost.Test, no count": ("*** Errors where detected in the test module \"shop\"; see standard output\n",
                             {"runs that ended red": 1}),
    "Unity": ("3 Tests 1 Failures 1 Ignored \nFAIL\n", {"collected": 3, "failed": 1, "skipped": 1}),
    "Zig": ("Build Summary: 1/3 steps succeeded; 1 failed; 1/2 tests passed; 1 failed\ntest transitive failure\n",
            {"passed": 1, "failed": 1}),
    "Zig, a step": ("Build Summary: 1/3 steps succeeded; 1 failed\n", {"runs that ended red": 1}),
    "prove": ("t/a.t (Wstat: 256 Tests: 2 Failed: 1)\nFiles=2, Tests=3,  0 wallclock secs ( 0.01 usr =  0.04 CPU)\n"
              "Result: FAIL\n", {"collected": 3, "runs that ended red": 1}),
    "tox": ("  py311: FAIL code 1 (1.23 seconds)\n  evaluation failed :( (1.30 seconds)\n", {"runs that ended red": 1}),
    "gotestsum": ("DONE 13 tests, 1 skipped, 1 failure in 2.100s\n", {"collected": 13, "skipped": 1, "failed": 1}),
    "gotestsum, a package": ("DONE 3 tests, 1 error in 0.200s\n", {"collected": 3, "errors": 1}),
    "Newman": ("│              assertions │                2 │               1 │\n", {"failed": 1}),
    "sbt": ("[error] Failed: Total 3, Failed 1, Errors 0, Passed 2\n", {"passed": 2, "failed": 1}),
    "ScalaTest, a suite that broke": (
        "Suites: completed 1, aborted 1\nTests: succeeded 2, failed 0, canceled 0, ignored 0, pending 0\n",
        {"passed": 2, "files not loaded": 1}),
    "ScalaTest": ("[info] Tests: succeeded 2, failed 1, canceled 0, ignored 0, pending 0\n",
                  {"passed": 2, "failed": 1}),
    "clojure.test": ("Ran 3 tests containing 5 assertions.\n1 failures, 1 errors.\n",
                     {"collected": 3, "failed": 1, "errors": 1}),
    "Tasty": ("1 out of 3 tests failed (0.02s)\n", {"failed": 1}),
    "busted": ("2 successes / 1 failure / 0 errors / 0 pending : 0.012 seconds\n", {"passed": 2, "failed": 1}),
    "testthat": ("[ FAIL 1 | WARN 0 | SKIP 0 | PASS 2 ]\n", {"passed": 2, "failed": 1}),
    "Julia": ("ERROR: LoadError: Some tests did not pass: 2 passed, 1 failed, 1 errored, 0 broken.\n",
              {"passed": 2, "failed": 1, "errors": 1}),
    "Forge": ("Suite result: FAILED. 2 passed; 1 failed; 0 skipped; finished in 1.20ms (1.00ms CPU time)\n",
              {"passed": 2, "failed": 1}),
    "Bazel": ("Executed 3 out of 3 tests: 1 test passes, 1 fails to build and 1 fails locally.\n",
              {"passed": 1, "failed": 1, "errors": 1}),
    "elm-test": ("TEST RUN FAILED\n\nDuration: 120 ms\nPassed:   2\nFailed:   1\n", {"passed": 2, "failed": 1}),
    "Qt Test": ("Totals: 2 passed, 1 failed, 0 skipped, 0 blacklisted, 12ms\n", {"passed": 2, "failed": 1}),
    "stestr": ("Ran: 3 tests in 0.1200 sec.\n - Passed: 2\n - Skipped: 0\n - Expected Fail: 0\n - Failed: 1\n",
               {"passed": 2, "failed": 1}),
    "pytest": ("FAILED tests/test_a.py::test_a\n==== 2 failed, 1 passed, 1 skipped, 1 xfailed, 1 error in 0.30s ====\n",
               {"passed": 1, "failed": 2, "skipped": 1, "xfailed": 1, "errors": 1}),
    "pytest -q": ("1 failed in 75.12s (0:01:15)\n", {"failed": 1}),
    "pytest, no conftest": ("ImportError while loading conftest '/w/conftest.py'.\nconftest.py:1: in <module>\n"
                            "    import nosuch\nE   ModuleNotFoundError: No module named 'nosuch'\n",
                            {"runs that ended red": 1}),
    "pytest, an option": ("ERROR: usage: pytest [options] [file_or_dir] [file_or_dir] [...]\n"
                          "pytest: error: unrecognized arguments: --cov\n  inifile: /w/pytest.ini\n  rootdir: /w\n",
                          {"runs that ended red": 1}),
    "pytest, Python 3.11": ("ERROR: usage: __main__.py [options] [file_or_dir] [file_or_dir] [...]\n"
                            "__main__.py: error: unrecognized arguments: --cov\n", {"runs that ended red": 1}),
    "pytest, its last words": ("python -m pytest: error: unrecognized arguments: --cov\n  rootdir: /w\n",
                               {"runs that ended red": 1}),
    "pytest that broke": ("INTERNALERROR> Traceback (most recent call last):\nINTERNALERROR> KeyError: 'x'\n\n"
                          "no tests ran in 0.01s\n", {"runs that ended red": 1}),
    "pytest, a plugin": ('ERROR: Error importing plugin "nosuch": No module named \'nosuch\'\n',
                         {"runs that ended red": 1}),
    "pytest, no plugin": ("ERROR: Missing required plugins: pytest-nosuch\n", {"runs that ended red": 1}),
    "pytest, a plugin's word": ("=== 1 failed, 2 passed, 1 quarantined in 0.20s ===\n", {"passed": 2, "failed": 1}),
    "Go": ("--- FAIL: TestAdd (0.00s)\n    a_test.go:5: got 1\n--- FAIL: TestSub (0.00s)\n"
           "FAIL\nFAIL\tshop\t0.005s\nFAIL\n",
           {"failed": 2}),
    "Go, a package": ("panic: no\nFAIL\tshop\t0.1s\nFAIL\n", {"errors": 1}),
    "Go, cut short": ("--- FAIL: TestAdd (0.00s)\n", {"failed": 1}),
    "TAP": ("1..4\nok 1 a\nnot ok 2 b\nnot ok 3 c # TODO later\nnot ok 4 d # SKIP no network\n",
            {"passed": 1, "failed": 1}),
    "maven, a class before it": (
        "[ERROR] Tests run: 2, Failures: 1, Errors: 0, Skipped: 0, Time elapsed: 0.1 s <<< FAILURE! -- in a.T\n"
        "[ERROR] Tests run: 3, Failures: 1, Errors: 0, Skipped: 0\n", {"collected": 3, "failed": 1})}
GREEN = {
    "node": "# tests 2\n# suites 0\n# pass 2\n# fail 0\n# cancelled 0\n",
    "unittest": "Ran 3 tests in 0.001s\n\nOK (skipped=1)\n",
    "unittest, expected": "Ran 3 tests in 0.001s\n\nOK (expected failures=1)\n",
    "maven": "[WARNING] Tests run: 3, Failures: 0, Errors: 0, Skipped: 1, Flakes: 1\n", "JUnit 4": "OK (3 tests)\n",
    "JUnit 5's console": "[         3 tests successful      ]\n[         0 tests failed          ]\n",
    "PHPUnit": "OK (3 tests, 5 assertions)\n", "PHPUnit, risky": "Tests: 3, Assertions: 3, Risky: 1.\n",
    "RSpec": "3 examples, 0 failures\n", "minitest": "4 runs, 2 assertions, 0 failures, 0 errors, 1 skips\n",
    "cargo": "test result: ok. 3 passed; 0 failed; 0 ignored; 0 measured; 0 filtered out; finished in 0.00s\n",
    "nextest": "     Summary [   0.008s] 5 tests run: 5 passed (2 slow), 1 skipped\n",
    "dotnet": "Passed!  - Failed:     0, Passed:     3, Skipped:     0, Total:     3, Duration: 12 ms - T.dll "
              "(net8.0)\n",
    "Vitest": " Test Files  1 passed (1)\n      Tests  2 passed | 1 todo (3)\n",
    "Mocha": "\n  5 passing (12ms)\n  1 pending\n",
    "Jest": "Test Suites: 1 passed, 1 total\nTests:       3 passed, 3 total\n",
    "Deno": "ok | 2 passed | 0 failed (5ms)\n",
    "Playwright": "  1 flaky\n    [chromium] › b.spec.ts:3:1 › b ──\n  5 passed (3.2s)\n",
    "AVA": "  ─\n\n  3 tests passed\n",
    "Cypress": "    ✔  All specs passed!                        00:02        3        3        -        -        -  \n",
    "Bun": " 2 pass\n 0 fail\n 2 expect() calls\nRan 2 tests across 1 file. [12.00ms]\n",
    "bats": "2 tests, 0 failures\n",
    "Catch2": "All tests passed (5 assertions in 3 test cases)\n",
    "CTest": "100% tests passed, 0 tests failed out of 3\n", "CTest of today": "100% tests passed out of 3\n",
    "Catch2, expected": "test cases: 3 | 2 passed | 1 failed as expected\n"
                        "assertions: 5 | 4 passed | 1 failed as expected\n",
    "GoogleTest": "[  PASSED  ] 3 tests.\n", "xcodebuild": "** TEST SUCCEEDED **\n",
    "prove": "Files=1, Tests=2,  0 secs\nResult: PASS\n",
    "Zig": "Build Summary: 3/3 steps succeeded; 2/2 tests passed\n", "tox": "  congratulations :) (1.30 seconds)\n",
    "gotestsum": "DONE 13 tests, 1 skipped in 2.100s\n", "pytest": "3 passed, 1 warning in 0.12s\n",
    "Tasty": "All 3 tests passed (0.02s)\n",
    "Go": "ok  \tshop\t0.005s\nok  \tweb\t(cached)\n?   \tcmd\t[no test files]\n",
    "TAP": "1..2\nok 1 a\nnot ok 2 b # TODO later\n",
    "Swift Testing": "✔ Test run with 3 tests in 1 suite passed after 0.012 seconds.\n",
    "doctest, one that should fail": "[doctest] test cases: 3 | 3 passed | 0 failed | 0 skipped\n"
                                     "[doctest] assertions: 3 | 2 passed | 1 failed |\n[doctest] Status: SUCCESS!\n",
    "Boost.Test": "*** No errors detected\n",
    "Boost.Test, expected": "*** 1 failure is detected (1 failure is expected) in the test module \"shop\"\n",
    "Boost.Test, many expected": "*** 12 failures are detected (12 failures are expected) in the test module \"a\"\n",
    "Automake": "# TOTAL: 3\n# PASS:  2\n# SKIP:  0\n# XFAIL: 1\n# FAIL:  0\n# XPASS: 0\n# ERROR: 0\n"}
LABELS = ("api-1  | ", "web:test: ", "@shop/api: ", "packages/api test: ", "[test] ", "#12 3.456 ",
          "10:11:12 web.1  | ")


def counted(rows) -> dict:
    """What some closes count, added up."""
    total: dict = {}
    for _, row in rows:
        for what, n in row.items():
            total[what] = total.get(what, 0) + n
    return {what: n for what, n in total.items() if n}


def bad(output: str) -> bool:
    return any(row.get(what) for _, row in said_of_tests(output)[0] for what in _WRONG)


def behind(label: str, output: str) -> str:
    """What a tool prints of a package named `label`: its command first, and nothing before an empty line."""
    return "".join(label + line if line.strip() else line for line in ("$ the tests\n" + output).splitlines(True))


@pytest.mark.parametrize("name", RED)
def test_a_red_suite_is_read_as_its_runner_closes_it(name):
    output, counts = RED[name]
    assert counted(said_of_tests(output)[0]) == counts
    colour = "".join(f"\x1b[31m{line}\x1b[39m\n" for line in output.splitlines())
    assert said_of_tests(colour)[0] == said_of_tests(output)[0], "in colour"


@pytest.mark.parametrize("label", LABELS)
def test_a_red_suite_behind_a_name_is_the_same_suite(label):
    for name, (output, _) in RED.items():
        assert said_of_tests(behind(label, output))[0] == said_of_tests(output)[0], name
        assert said_of_tests(behind("web-1  | ", behind(label, output)))[0] == said_of_tests(output)[0], name


@pytest.mark.parametrize("name", GREEN)
def test_a_green_suite_has_nothing_wrong(name):
    assert said_of_tests(GREEN[name])[1] == "", "and no line that may say so"
    assert ran_tests(GREEN[name]) and not bad(GREEN[name]) and not bad(behind("api-1  | ", GREEN[name]))


def test_every_runner_has_a_red_suite_here():
    """A row of the table that no output here reaches would be a guess. The line of a build is no runner's."""
    assert {name for output, _ in RED.values() for _, name, _, _ in closes(output)} == {
        name for name, *_ in _TABLE} - {BUILD}


# ── two at once ──────────────────────────────────────────────────────────────

def test_two_packages_that_print_at_once_are_two():
    mixed = ("api-1  | Ran 3 tests in 0.001s\nweb-1  |  Test Files  1 failed (1)\napi-1  | \n"
             "web-1  |       Tests  1 failed | 2 passed (3)\napi-1  | OK\n")
    assert [(row[0], counted([row])) for row in said_of_tests(mixed)[0]] == [
        ("unittest", {"collected": 3}), ("vitest", {"passed": 2, "failed": 1, "collected": 3})]
    assert not bad(mixed.replace("1 failed (1)", "1 passed (1)").replace("1 failed | 2", "3"))


def test_each_package_counts_its_own_failed_go_tests():
    output = "--- FAIL: TestA (0.00s)\nFAIL\tshop\t0.1s\nok  \tweb\t0.1s\nFAIL\tcmd [build failed]\n"
    assert [counted([row]) for row in said_of_tests(output)[0]] == [{"failed": 1}, {"passed": 1}, {"errors": 1}]


def test_what_a_green_go_package_printed_is_no_failed_test():
    assert not bad("--- FAIL: TestA (0.00s)\nok  \tshop\t0.1s\n")


def test_a_tool_that_counts_the_go_tests_itself_has_the_last_word():
    """`gotestsum --rerun-fails`: a test that failed at first may have passed since, and its line does not say."""
    output = "--- FAIL: TestA (0.00s)\nFAIL\tshop\t0.1s\nok  \tshop\t0.1s\nDONE 2 runs, 13 tests, 1 failure in 2.100s\n"
    rows, line = said_of_tests(output)
    assert [name for name, _ in rows] == ["gotestsum"] and not bad(output)
    assert line.startswith("DONE 2 runs, 13 tests, 1 failure")


def test_a_class_that_failed_may_have_passed_when_it_ran_again():
    """Surefire says it of each class, and the module's line after them has the last word."""
    one = "[ERROR] Tests run: 2, Failures: 1, Errors: 0, Skipped: 0, Time elapsed: 0.1 s <<< FAILURE! -- in a.T"
    rows, line = said_of_tests(f"{one}\n[WARNING] Tests run: 2, Failures: 0, Errors: 0, Skipped: 0, Flakes: 1\n")
    assert [name for name, _ in rows] == ["surefire"] and counted(rows) == {"collected": 2} and line == ""
    assert not bad(one) and said_of_tests(one)[1] == one, "cut off before it"
    assert said_of_tests(one.replace("ERROR", "INFO").replace("Failures: 1", "Failures: 0"))[1] == ""


def test_a_result_without_its_plan_is_nobody_s():
    rows, line = said_of_tests("ok 1 a\nnot ok 2 b\n")
    assert "failed" not in counted(rows) and line == "not ok 2 b"


def test_a_command_that_ran_tests_whoever_counted_them():
    for output in ("5 examples, 1 failure\n", "Ran 12 tests: 10 passed, 2 failed\ndone\n",
                   "\x1b[32m5 passed\x1b[0m in 0.10s\n"):
        assert ran_tests(output)
    assert not ran_tests("done\n") and not ran_tests("")


# ── the same words, and somebody else's ──────────────────────────────────────

@pytest.mark.parametrize("line", [
    "health check: 1 passed, 2 failed", "  2 failed", "2 failed in 0.3s", "3 failed, 10 synced in 2.50s", "1 failed",
    "  1 failed upload", "retry policy: 2 failed in 0.30s", "1 failed, 4 passed in 0.1s", "= 1 failed in 0.10s",
    "2 failing",
    "expected: 3 examples, 1 failure", "* 3 examples, 1 failure", "2 examples, 0 failures and 1 error",
    "    ✔ prints Tests: 1 failed, 2 passed, 3 total", "Tests: 1 failed, 2 passed, 3 total (cached)",
    "tests/test_x.py::test_a[1 failed, 4 passed in 0.10s] PASSED", "test result: FAILED", "Tests run: 3, Failures: 1",
    "[ERROR] Tests run: 3, Failures: 1, Errors: 0, Skipped: 0, Time elapsed: 0.1 s <<< FAILURE! -- in a.T",
    "FAILED (failures=1)", "FAILED | 1 passed", "pass 1, fail 1", "fail 1", "    --- FAIL: TestA/sub (0.00s)", "FAIL",
    "Executed 3 tests", "Total: 3, Failed: 1", "# fails 1", "  ok 1 a", "    not ok 2 b", "Result: FAIL",
    "** BUILD FAILED **", "mytool: error: unrecognized arguments: --cov", "ImportError: cannot import name 'x'",
    "ERROR: usage: mytool [options] file", "ERROR: file or directory not found: tests/x.py"])
def test_a_line_in_other_words_is_no_close(line):
    assert not bad(f"{line}\n") and not bad(f"api-1  | {line}\n")


def test_one_line_of_a_log_does_not_make_a_package():
    for line in ("sync: 2 failed in 0.30s", "retry policy: 2 failed in 0.30s", "[sync] 2 failed in 0.30s"):
        rows, doubt = said_of_tests(f"{line}\nstarted\n")
        assert rows == [] and doubt == line, "nobody can tell"
        assert bad(f"{line.split('2')[0]}$ pytest -q\n{line}\n")
    for name in ("api-1  | ", "#12 3.456 "):
        assert bad(f"{name}2 failed in 0.30s\n"), "docker sets a name so, and no log does"


def test_many_short_lines_are_read_in_time():
    """Rows of numbers are how Bun's close begins, and 20,000 of them took 15 seconds to read."""
    began = time.monotonic()
    assert not bad(" 1 x\n" * 20_000)
    assert time.monotonic() - began < 5


def test_a_line_no_runner_closes_with_is_not_searched():
    assert not bad("1 failed, " + "1 skipped, " * 60 + "1 passed in 0.10s\n")
    assert bad("7" * 60_000 + "\n1 failed in 0.10s\n")
