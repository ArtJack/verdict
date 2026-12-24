"""Which runner a step of a gate's command starts: by its name, and through the tools that may stand before it.

A runner the command starts itself ends it with its own exit code, so what is not known here costs a gate its own
word (`gate_command.py`). A step that runs no test, a checker or an install, is known by its name too.
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

try:
    from .repro_shape import _ENV_ASSIGN, _program
    from .script_line import tool_name
    from .suite_closes import BUILD_TOOL, GO
except ImportError:  # executed as a bare script
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from repro_shape import _ENV_ASSIGN, _program
    from script_line import tool_name
    from suite_closes import BUILD_TOOL, GO

# The runners a step can start itself, by the name each has in `suite_closes.py`: the ones that are a program, and
# the ones that are told to test, `cargo test`.
_NAMED = {"pytest": "pytest", "py.test": "pytest", "unittest": "unittest", "jest": "jest", "vitest": "vitest",
          "mocha": "mocha", "_mocha": "mocha", "ava": "ava", "jasmine": "jasmine", "cucumber-js": "cucumber",
          "rspec": "rspec", "phpunit": "phpunit", "pest": "pest", "behave": "behave", "robot": "robot",
          "cucumber": "cucumber", "ctest": "ctest", "bats": "exunit", "prove": "prove", "gotestsum": "gotestsum"}
_TOLD = {"cargo": (("test",), "cargo"), "dotnet": (("test",), "dotnet"), "go": (("test",), GO),
         "playwright": (("test",), "playwright"), "cypress": (("run",), "cypress"), "deno": (("test",), "deno"),
         "bun": (("test",), "bun"), "mix": (("test",), "exunit"), "swift": (("test",), "swift"),
         "react-scripts": (("test",), "jest"), "manage.py": (("test",), "unittest"), "dart": (("test",), "dart"),
         "flutter": (("test",), "dart"), "artisan": (("test",), "pest")}
# Tools that start the runners and end red when one of them does, unless they are told to go on. Ant's own test
# task goes on, and a Makefile's line may be any shell.
_BUILD_TOOLS = ("mvn", "mvnw", "gradle", "gradlew", "sbt", "lein", "rake", "rails", "tox", "nox", "xcodebuild", "bazel",
                "bazelisk")
# What may stand before a program, and the options there that take the next word.
_THROUGH = tuple(map(str.split, (
    "uv run", "uvx", "poetry run", "pipenv run", "pdm run", "hatch run", "coverage run", "bundle exec", "npm exec --",
    "npm exec", "npx", "pnpm exec", "pnpm", "yarn run", "yarn", "bunx", "cross-env", "dotenv", "env-cmd", "c8", "nyc",
    "xvfb-run", "time", "php")))
_TAKES_A_WORD = ("--with", "--group", "--only-group", "--extra", "--python", "--package", "--project",
                 "--directory", "--env-file", "-p", "--import", "--require", "-r", "--loader", "-e", "-f",
                 "--reporter", "-d")
# Steps that run no test: of the shell, checkers and compilers, and what else these programs are told to do.
_QUIET = ("cd", "echo", "export", "mkdir", "rm", "set", "cp", "mv", "touch", "true", "sleep", "tsc", "eslint",
          "prettier", "stylelint", "biome", "ruff", "mypy", "pyright", "flake8", "black", "isort", "pylint", "gofmt",
          "webpack", "rollup", "esbuild", "tsup", "babel", "rimraf", "shx", "rubocop", "golangci-lint", "shellcheck",
          "phpstan", "psalm", "pint")
_PREPARES = {"npm": ("ci", "install", "i"), "pnpm": ("install", "i"), "yarn": ("install",), "bun": ("install",),
             "uv": ("sync",), "pip": ("install",), "bundle": ("install",), "composer": ("install",),
             "poetry": ("install",), "pipenv": ("install", "sync"), "pdm": ("install", "sync"),
             "go": ("vet", "build", "generate", "mod"), "cargo": ("build", "check", "clippy", "fmt"),
             "dotnet": ("restore", "build", "format", "tool"), "swift": ("build",), "coverage": (
                 "report", "html", "xml", "json", "lcov", "combine", "erase"), "playwright": ("install",),
             "prisma": ("generate", "migrate", "db"), "mix": ("deps", "compile", "format", "ecto"),
             "rails": ("db", "assets"), "rake": ("db", "assets"), "manage.py": (
                 "check", "collectstatic", "makemigrations", "migrate"),
             **dict.fromkeys(("vite", "next", "nuxt", "astro", "ng"), ("build",))}
_TIMEOUT, _SECONDS = ("timeout", "gtimeout"), re.compile(r"\d+(?:\.\d+)?[smhd]?")


def _past_options(words: list[str], wanted) -> list[str]:
    """The words from the first place `wanted` accepts, when only options stand before it, else []."""
    while words and not wanted(words):
        if not words[0].startswith("-"):
            return []
        words = words[2 if words[0] in _TAKES_A_WORD else 1:]
    return words


def _names_runner(words: list[str]) -> str:
    name = tool_name(words[0])
    if name in _BUILD_TOOLS:
        return BUILD_TOOL
    if name in _TOLD:
        told, runner = _TOLD[name]
        return runner if tuple(words[1:1 + len(told)]) == told else \
            "nextest" if words[:3] == ["cargo", "nextest", "run"] else ""
    if name in ("node", "tsx"):
        rest = _past_options(words[1:], lambda rest: rest[0] == "--test" or not rest[0].startswith("-"))
        parts = Path(rest[0]).parts if rest else ()    # node node_modules/jest/bin/jest.js
        return "node" if rest[:1] == ["--test"] else \
            next((_NAMED[part] for part in parts if part in _NAMED), "") if "node_modules" in parts else ""
    if name.startswith(("python", "pypy")):
        kind, value = _program(words)
        rest = words[words.index(value):] if value in words else []
        return _runner(rest) if rest and (kind == "-m" or tool_name(value) == "manage.py") else ""
    return _NAMED.get(name, "")


def _through(words: list[str]) -> list[str]:
    return next((through for through in _THROUGH if words[:len(through)] == through), [])


def _prepares(words: list[str]) -> bool:
    if tool_name(words[0]).startswith("python"):       # `python -m pip install`, `python manage.py migrate`
        words = words[2 if words[1:2] == ["-m"] else 1:] or words
    name = tool_name(words[0])
    told = [word for word in words[1:] if not word.startswith("-") and not _ENV_ASSIGN.match(word)] \
        if name in ("rails", "rake") else words[1:2]                  # `rake db:test:prepare test` does both
    return name in _QUIET or bool(told) and all(
        re.split("[:.]", word)[0] in _PREPARES.get(name, ()) for word in told) or \
        name.startswith("docker") and {"up", "-d"} <= set(words)      # `docker compose up -d`


def _inside(words: list[str]) -> list[str]:
    """The step from its program on, without the environment and the tools it is started through, or []."""
    def known(rest: list[str]) -> bool:
        return bool(_ENV_ASSIGN.match(rest[0]) or _through(rest) or _names_runner(rest) or _prepares(rest))

    while words and not (_names_runner(words) or _prepares(words)):
        if _ENV_ASSIGN.match(words[0]) or words[0] == "env":
            words = words[1:]
        elif tool_name(words[0]) in _TIMEOUT:
            words = _past_options(words[1:], lambda rest: _SECONDS.fullmatch(rest[0]))[1:]
        elif through := _through(words):
            words = words[len(through):]
            if through[0] == "pnpm" and words[:1] and words[0].startswith("-"):
                return []                              # `pnpm -r --no-bail`: many packages, one exit code
            words = _past_options(words, known)
        else:
            return words
    return words


def _runner(words: list[str]) -> str:
    """The runner a step starts itself, so that its exit code is the runner's, or ""."""
    inside = _inside(words)
    return _names_runner(inside) if inside else ""


def _own_words(words: list[str]) -> int:
    """How many words of a step stand before its runner's own arguments, 3 in `npx playwright test a.spec.ts`, or 0
    where nobody knows."""
    inside = _inside(words)
    for n, word in enumerate(inside, len(words) - len(inside) + 1):
        if (name := tool_name(word)) in _TOLD:
            return n + len(_TOLD[name][0])
        if name in _NAMED:
            return n
    return 0


def _runs_no_test(words: list[str]) -> bool:
    if all(map(_ENV_ASSIGN.match, words)):             # `CI=1; pytest`
        return True
    inside = _inside(words)
    return bool(inside) and (_prepares(inside) or (
        inside[0] in ("source", ".") and Path(inside[-1]).name.startswith("activate")))
