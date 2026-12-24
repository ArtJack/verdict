"""The commands projects start their tests with: whose word their 0 is, and what is a word against it.

`mvn test`, `rake test`, `npm test -w web`, `(cd web && npm test)`, `node --test || exit 1` and a script that builds
first were commands nobody could tell the runner of, so one line that a passing test had logged, `Import finished: 8
succeeded, 2 failed`, took the unqualified `pass` from a healthy suite (fifth review of 0.97.0, 2026-12-24).
"""

import json

import pytest

from test_green_pass import behind
from verdict_mcp.gate_command import ends_on_its_word, worth
from verdict_mcp.suite_closes import BUILD_TOOL

LOGGED = "Import finished: 8 succeeded, 2 failed\nPayment status: FAILED\n"


@pytest.fixture
def shop(tmp_path):
    """A project with a package of its own, and one in `web` and one in `api`."""
    for folder, scripts in {
        ".": {"test": "npm run build && node --test", "build": "node build.js", "prebuild": "node clean.js",
              "all": "cd web && npm test", "apart": "cd web; npm test", "hides": "cd web && jest; true",
              "lint-and-test": "node all.js", "check": "npm run lint-and-test && jest", "generate": "jest; tsc",
              "made": "npm run generate && jest", "types": "node types.js", "typed": "npm run types && jest"},
        "web": {"test": "vitest run"}, "api": {"test": "mocha"}}.items():
        (tmp_path / folder).mkdir(exist_ok=True)
        (tmp_path / folder / "package.json").write_text(json.dumps({"scripts": scripts}), encoding="utf-8")
    return tmp_path


@pytest.mark.parametrize("command", [
    "mvn test", "./mvnw -B verify", "./gradlew test --info", "gradle check", "sbt test", "lein test", "rake test",
    "bundle exec rake", "bin/rails test", "rails db:migrate && rails test", "tox -e py311", "python -m tox",
    "uv run --frozen tox -e pytest", "poetry run nox -s tests", "xcodebuild test -scheme Shop", "bazel test //...",
    "npm ci && ./gradlew build", "CI=1 mvn -q test"])
def test_a_build_tool_ends_red_when_a_runner_it_starts_does(command):
    assert worth(command) == ({BUILD_TOOL}, "")
    green = "[INFO] Tests run: 3, Failures: 0, Errors: 0, Skipped: 0\n"
    assert behind(LOGGED + green, command) == [], "what a passing test logged is no word against it"
    assert behind(green + "2 failed, 3 passed in 0.10s\n", command) == ["exit_hidden"], "whoever its runner is"
    assert not ends_on_its_word(command), "and what its output says counts, for a test that is cited too"


@pytest.mark.parametrize("command, known", [
    ("rake db:test:prepare test; rspec", False), ("rails db:migrate test; rspec", False), ("rake; rspec", False),
    ("rake -t db:setup spec; rspec", False), ("rake -t; rspec", False), ("rake db:create db:migrate; rspec", True),
    ("rails db:migrate RAILS_ENV=test; rspec", True), ("rake --trace db:test:prepare; rspec", True)])
def test_a_tool_that_is_given_many_tasks_does_them_all(command, known):
    """Read by its first word alone, a red `rake test` in front of a green suite was a step that runs no test."""
    assert worth(command) == ({"rspec"} if known else set(), "")
    red = "5 runs, 9 assertions, 1 failures, 0 errors, 0 skips\n3 examples, 0 failures\n"
    assert behind(red, command) == ([] if known else ["exit_hidden"])


def test_a_build_tool_and_a_runner_beside_it():
    assert worth("mvn package && pytest") == ({BUILD_TOOL, "pytest"}, "")
    assert behind(LOGGED + "3 passed in 0.10s\n", "mvn package && pytest") == []
    assert behind("[ERROR] Tests run: 3, Failures: 1, Errors: 0, Skipped: 0\n3 passed in 0.10s\n",
                  "mvn package && pytest") == ["exit_hidden"]


@pytest.mark.parametrize("command, runners", [
    ("flutter test", "dart"), ("dart test --coverage=cov", "dart"), ("php artisan test", "pest"),
    ("php vendor/bin/phpunit", "phpunit"), ("php -d xdebug.mode=coverage vendor/bin/pest", "pest"),
    # a step before the tests that runs none
    ("poetry install && poetry run pytest", "pytest"), ("pipenv sync && pipenv run pytest", "pytest"),
    ("python -m pip install -e . && pytest", "pytest"), ("python manage.py migrate && pytest", "pytest"),
    ("bundle exec rails db:migrate && bundle exec rspec", "rspec"), ("rubocop && rake assets:clean && rspec", "rspec"),
    ("mix deps.get && mix ecto.create && mix test", "exunit"), ("swift build && swift test", "swift"),
    ("coverage run -m pytest && coverage report", "pytest"), ("next build && jest", "jest"),
    ("npx playwright install --with-deps && npx playwright test", "playwright"),
    ("docker compose -f ci.yml up -d db && pytest", "pytest"), ("docker-compose up -d; pytest", "pytest"),
    # a way to say that a failure ends the command
    ("pytest || exit 1", "pytest"), ("pytest || exit", "pytest"), ("pytest || exit $?", "pytest"),
    ("pytest || false", "pytest"), ("pytest a || exit 1; pytest b || exit 1", "pytest"),
    ("cd web || exit 1; npm test", "vitest"),
    # a group of steps
    ("(pytest)", "pytest"), ("((pytest))", "pytest"), ("(cd web && npm test)", "vitest"),
    ("(cd web; npm test) && true", "vitest"), ("(cd web && npm test) && (cd api && npm test)", "mocha vitest"),
    ("( cd web && pytest -k 'a or b' ) > out.txt 2>&1", "pytest"), ("bash -c '(cd web && npm test)'", "vitest"),
    # a package's scripts
    ("npm test", "node"), ("npm run all", "vitest"), ("npm run apart", "vitest"), ("npm run typed", "jest"),
    ("npm test -w web", "vitest"), ("npm test --workspace api && npm test -w web", "mocha vitest")])
def test_the_runner_an_ordinary_command_starts(command, runners, shop):
    assert worth(command, shop) == (set(runners.split()), "")


@pytest.mark.parametrize("command", [
    # what may go on over a red runner, or start one nobody sees
    "ant test", "make test", "just test", "composer test", "npx turbo run test", "npx nx test web", "python run.py",
    "node build.js && jest", "docker compose run --rm web pytest", "docker run img pytest", "python -m pip && pytest",
    "docker compose up --exit-code-from web && pytest", "flutter build", "php script.php", "php artisan migrate",
    # what ends 0 over a red one
    "pytest || exit 0", "pytest || exit 0; true", "pytest || false; true", "pytest a || false; pytest b",
    "pytest a || exit 1; pytest b || true", "pytest; exit 1", "set -e; pytest a; pytest b",
    "(pytest || true)", "(pytest || true) || (pytest || true)", "(pytest; true)", "(cd web; pytest a; pytest b)",
    "(pytest | tee a) && pytest", "(pytest &)",
    # other shell with a parenthesis in it
    "$(pytest)", "pytest $(cat a)", "f() (pytest)", "if (pytest); then echo ok; fi", "(pytest", "pytest)",
    # scripts
    "npm run hides", "npm run check", "npm run made", "npm run build", "npm test -w api -w web", "npm test -w nothere"])
def test_a_command_nobody_can_tell_the_runner_of(command, shop):
    assert worth(command, shop) == (set(), "")


@pytest.mark.parametrize("output, how", [
    ("> There were failing tests. See the report at: file:///x\n\nBUILD FAILED in 3s\n", "exit_hidden"),
    ("There were failing tests. See the results at: file:///x\n", "exit_hidden"),
    ("[ERROR] There are test failures.\n\nPlease refer to /x for the results.\n[INFO] BUILD SUCCESS\n", "exit_hidden"),
    # `ignoreFailures`, or a plugin that ran them again: Gradle does not say which
    ("There were failing tests. See the report at: file:///x\n\nBUILD SUCCESSFUL in 2s\n", "exit_unsure")])
@pytest.mark.parametrize("command", ["make test", "./gradlew test"])
def test_a_build_tool_s_own_sentence_on_failed_tests(command, output, how):
    assert behind(output, command) == [how]
