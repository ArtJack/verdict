"""`first || again` where the second try asks only for what failed, in the runner's own words.

`mix test || mix test --failed` was a red gate over a flaky test, and `ctest`, `prove`, `behave`, Cucumber and Robot
Framework were read the same way: only pytest's, Jest's, RSpec's and Playwright's words were known, and a second
name for a report file was another suite (fifth review of 0.97.0, 2026-12-24).
"""

import pytest

from test_green_pass import behind
from verdict_mcp.gate_command import worth

ONLY_WHAT_FAILED = [
    "mix test || mix test --failed", "mix test test/shop || mix test --failed",
    "ctest || ctest --rerun-failed", "ctest --output-on-failure || ctest --rerun-failed --output-on-failure",
    "ctest --test-dir build -j4 || ctest --test-dir build --rerun-failed", "ctest -V || ctest -VV --rerun-failed",
    "prove --state=save t || prove --state=failed t", "prove -j9 --state=save t || prove --state=failed,save",
    "behave -f rerun -o rerun.txt features || behave @rerun.txt", "behave || behave @rerun_failing.features",
    "bundle exec cucumber -f rerun --out rerun.txt || bundle exec cucumber @rerun.txt",
    "cucumber features -t @slow --format rerun --out tmp/a.txt || cucumber -t @slow @tmp/failed.txt",
    "npx cucumber-js --format=progress || npx cucumber-js --format=json:out.json @rerun.txt",
    "robot tests || robot --rerunfailed output.xml tests", "robot -d out tests || robot -R out/output.xml -d two tests",
    "rspec -f p spec/models || rspec -f d --only-failures", "rspec -b -o a.txt || rspec --only-failures --out b.txt",
    "bats -r test || bats -r --filter-status failed test", "jest src/a || jest --onlyFailures",
    "npx jest --coverage || npx jest -f", "npx playwright test e2e || npx playwright test --last-failed",
    "npx playwright test --reporter line || npx playwright test --last-failed --reporter=html",
    # pytest: where a report goes, how the tests are spread and how a traceback looks
    "pytest -n 4 --dist loadfile || pytest --lf", "pytest --junitxml=a.xml || pytest --lf --junitxml b.xml",
    "pytest --cov src tests || pytest tests --lf --cov-append --cov-report=xml", "pytest --cov || pytest --cov --lf",
    "pytest --tb short || pytest --lf --tb=long",
    # through another tool
    "python -m behave features || python -m behave @rerun.txt", "tox || tox -- --lf", "sbt test || sbt testQuick"]
EVERY_TEST = [
    "pytest --lf --lfnf=all || pytest", "pytest --lf --lfnf all || pytest", "prove -j9 t || prove -j 1 t",
    "npx mocha --parallel || npx mocha", "npx mocha -R dot || npx mocha -R spec", "mocha -b || mocha",
    "go test ./... || go test -count=1 ./...", "ctest -j 8 || ctest -j1", "npx jest --maxWorkers=4 || npx jest -i",
    "go test ./... || go test -p 1 ./...", "go test -parallel=8 ./... || go test -parallel 1 ./...",
    "cargo test || cargo test -- --test-threads=1", "cargo test -- --test-threads 4 || cargo test -- --test-threads 1",
    "dotnet test || dotnet test --no-build --no-restore",
    "python -m unittest -b || python -m unittest", "python -m unittest -f || python -m unittest",
    "npx vitest run --reporter=dot || npx vitest run --reporter verbose", "npx jest -b || npx jest",
    "node --test --test-reporter=dot || node --test --test-reporter spec"]
NOBODY_CAN_TELL = [
    "jest a b || jest a --onlyFailures", "jest a b || jest b --onlyFailures", "jest a || jest b --onlyFailures",
    "npx jest a || jest --onlyFailures", "CI=1 mix test a || mix test --failed",
    "cucumber features || cucumber features/a.feature @rerun.txt",
    # pytest looks for what failed in the project's own paths, and runs all of them when it is not there
    "pytest tests/unit || pytest --lf",
    # an option that may pick the tests, or that runs none
    "pytest -m slow || pytest --lf", "ctest -R unit || ctest --rerun-failed", "cucumber -t @a || cucumber @rerun.txt",
    "mix test --only slow || mix test --failed", "cucumber || cucumber -t @failing", "mocha || mocha -f pay",
    "mocha --parallel unit || mocha --parallel e2e", "prove -b t || prove t", "pytest || pytest -V",
    "jest --ci || jest --onlyFailures", "go test -race ./... || go test ./...", "go test -p 1 ./a || go test -p 1 ./b",
    "cargo test || cargo test -- --ignored", "pytest || pytest -p no:randomly",
    "robot tests || robot --rerunfailed output.xml other",
    # another step beside the tests, or one more
    "sh -c 'pytest && eslint .' || sh -c 'pytest && ./more.sh'", "sh -c 'pytest && vitest run' || pytest",
    # what never ran is not among what failed
    "jest -b || jest -f", "ctest --stop-on-failure || ctest --rerun-failed",
    "mix test --max-failures 1 || mix test --failed", "rspec --fail-fast spec/a || rspec --only-failures"]


@pytest.mark.parametrize("command, how", [
    *((command, "failed") for command in ONLY_WHAT_FAILED), *((command, "again") for command in EVERY_TEST),
    *((command, "") for command in NOBODY_CAN_TELL)])
def test_what_a_second_try_is_to_the_first(command, how, tmp_path):
    assert worth(command, tmp_path)[1] == how


@pytest.mark.parametrize("command, first, again", [
    ("mix test || mix test --failed", "Finished in 0.03 seconds (0.00s async, 0.03s sync)\n3 tests, 1 failure\n",
     "Finished in 0.03 seconds\n1 test, 0 failures\n"),
    ("ctest || ctest --rerun-failed", "67% tests passed, 1 tests failed out of 3\n\nThe following tests FAILED:\n"
     "\t  2 - sub (Failed)\nErrors while running CTest\n", "100% tests passed, 0 tests failed out of 1\n"),
    ("ctest || ctest --rerun-failed", "67% tests passed, 1 tests failed out of 3\n", "100% tests passed out of 1\n"),
    ("cucumber || cucumber @rerun.txt", "3 scenarios (1 failed, 2 passed)\n9 steps (1 failed, 8 passed)\n",
     "1 scenario (1 passed)\n3 steps (3 passed)\n"),
    ("robot t || robot --rerunfailed output.xml t", "3 tests, 2 passed, 1 failed\n", "1 test, 1 passed, 0 failed\n")])
def test_a_flaky_test_the_runner_ran_again_by_its_name(command, first, again):
    assert behind([first, again], command) == ["failed_first"]
    assert behind([first, first], command) == ["exit_hidden"], "it failed again, and something hid it"
