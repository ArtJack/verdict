"""The shapes of a JavaScript proof that the harness runs without a person, beside Python's (`repro_shape.py`).

One program and its words, never a shell: `node` on a script or on a string of code, its test runner, and the
runners a project installs. On one public project eleven of fourteen proofs were `node scratch/p1.mjs {repo}`, and
none ran: "`node` is not python or pytest" (2026-12-24).

Nothing is fetched. `npx vitest` is the project's own vitest or none, and an install before the proof is left out:
the packages come from the project's checkout (`project_node.py`). Light, and no newer than Python 3.9: the finding
hook loads it.
"""
from __future__ import annotations

import os
import re
from pathlib import Path

RUNNERS = ("vitest", "jest", "mocha")                  # test runners that a project installs
ON_NODE = ("node", "nodejs", "tsx", "ts-node")         # a program that takes a script, code or `--test`
TOOLS = (*RUNNERS, *ON_NODE[2:])
# What starts a tool of the project's, and the words of its own that may stand before the tool.
_STARTERS = ("npx", "pnpm", "yarn", "bunx", "npm")
_STARTERS_OWN = ("exec", "--no", "--no-install", "-y", "--yes", "--offline", "--")
# The options that take the next word when they hold no `=` (`node --help`, 25.7; the last line is tsx's and
# ts-node's). A word taken for the script that is none would let any file follow it.
_TAKES_A_WORD = frozenset("""
    --allow-fs-read --allow-fs-write --build-sea --build-snapshot-config -C --conditions --cpu-prof-dir
    --cpu-prof-interval --cpu-prof-name --debug-port --diagnostic-dir --disable-proto --disable-warning
    --dns-result-order --env-file --env-file-if-exists --experimental-config-file --experimental-default-type
    --experimental-loader --experimental-sea-config --experimental-test-isolation --heap-prof-dir
    --heap-prof-interval --heap-prof-name --heapsnapshot-near-heap-limit --heapsnapshot-signal --icu-data-dir
    --import --input-type --inspect-port --inspect-publish-uid --loader --localstorage-file --max-http-header-size
    --max-old-space-size-percentage --network-family-autoselection-attempt-timeout --openssl-config
    --redirect-warnings --report-dir --report-directory --report-filename --report-signal -r --require
    --secure-heap --secure-heap-min --snapshot-blob --test-concurrency --test-coverage-branches
    --test-coverage-exclude --test-coverage-functions --test-coverage-include --test-coverage-lines
    --test-global-setup --test-isolation --test-name-pattern --test-reporter --test-reporter-destination
    --test-rerun-failures --test-shard --test-skip-pattern --test-timeout --title --tls-cipher-list --tls-keylog
    --trace-event-categories --trace-event-file-pattern --trace-require-module --unhandled-rejections
    --use-largepages --v8-pool-size
    --tsconfig -P --project -O --compiler-options --cwd --cwd-mode
""".split())
_CODE = ("-e", "--eval", "-p", "--print", "-pe")
# These wait for a person, never end, or start something else than the proof.
_REFUSED = re.compile(r"-i|--interactive|--run|--watch(?:All|-path|-kill-signal)?|--inspect(?:-brk|-wait)?|--ui"
                      r"|--build-(?:sea|snapshot(?:-config)?)|--experimental-sea-config|--prof-process")
_REFUSED_FIRST = {"vitest": ("watch", "dev"), "tsx": ("watch",)}
_WAITS = ("--watch", "--watchAll", "--ui")             # of a runner; `-w` is Jest's word for its workers
_INSTALL = re.compile(r"\s*((?:npm|pnpm|yarn|bun)\s+(?:ci|clean-install|install|i)"
                      r"(?:\s+(?:--?[\w-]+(?:=[^\s;&|<>]+)?|\d?>(?:&\d|\s?/dev/null)))*)\s*&&\s*")
# A program's place in a command, for a shell as well: the first word, after what the command sets for it.
_USES = re.compile(r"(?:^|[;&|(])\s*(?:(?:/usr/bin/)?env\s+)?(?:[A-Za-z_]\w*=\S*\s+)*(?:[^\s;&|]*[\\/])?"
                   r"(?:node|nodejs|npx|npm|pnpm|yarn|bunx|tsc|vitest|jest|mocha|tsx|ts-node)(?:\.exe|\.cmd)?(?=\s|$)")
NOT_INSTALLED = ("it installs its packages first, and the harness installs nothing: it lends the ones installed in the "
                 "project's checkout, which has no node_modules")
_IN_QUOTES = re.compile(r"'[^']*'|\"(?:\\.|[^\"\\])*\"")


def named(word: str) -> str:
    """The name of the program a word starts."""
    name = re.split(r"[\\/]", word)[-1].lower()
    return re.sub(r"\.(?:exe|cmd|ps1)$", "", name)


def is_node(name: str) -> bool:
    """Whether a program is one of those this module knows, or starts one."""
    return name in ON_NODE or name in RUNNERS or name in _STARTERS


def uses_packages(command: str) -> bool:
    """Whether a command starts Node, or something that a project installs for it."""
    return bool(_USES.search(_IN_QUOTES.sub("''", command)))


def without_install(command: str) -> tuple[str, str]:
    """(the command without the step that installs the project's packages before it, that step), and an empty step
    where there is none. A package that a step names is not one of the project's, and that step stays."""
    m = _INSTALL.match(command)
    return (command[m.end():], m[1]) if m else (command, "")


def past_the_starter(words: list) -> list:
    """`npx --no vitest run` and `pnpm exec vitest run` start vitest."""
    if words and named(words[0]) in _STARTERS:
        words = words[1:]
        while words and words[0] in _STARTERS_OWN:
            words = words[1:]
    return words


def program(words: list) -> tuple[str | None, str]:
    """What a program of `ON_NODE` runs, read as Node reads its options: ("-e", code), ("--test", ""), ("script",
    path), or (None, "") for none of them. An option that is refused is (None, option)."""
    test, i = False, 1
    while i < len(words):
        word = words[i]
        if word == "--":
            script = words[i + 1] if i + 1 < len(words) else ""
            return ("--test", "") if test else ("script", script) if script else (None, "")
        if word == "-":
            return None, ""
        if not word.startswith("-"):
            return ("--test", "") if test else ("script", word)
        name, given, value = word.partition("=")
        name = name[:2] + name[2:].replace("_", "-")
        if _REFUSED.fullmatch(name):
            return None, name
        if name in _CODE:
            return "-e", value if given else " ".join(words[i + 1:i + 2])
        test = test or name == "--test"
        i += 2 if name in _TAKES_A_WORD and not given else 1
    return ("--test", "") if test else (None, "")


def _of_the_project(script: str, cwd: Path, roots) -> bool:
    """Whether a script lies in one of `roots`: where it really is, and for a package of the project's, which is a
    link to the one installed in its own checkout, where it is written. Node reads `..` as text, and so does this."""
    written = Path(os.path.normpath(Path(cwd).resolve() / script))
    tops = [top for root in roots for top in (Path(root), Path(root).resolve())]
    places = (written.resolve(), *([written] if "node_modules" in written.parts else []))
    return any(place == top or top in place.parents for place in places for top in tops)


def unattended(words: list, cwd: Path, roots) -> tuple[list | None, str]:
    """(the program and its words, "") when they are of a shape the harness runs by itself, else (None, why). What
    starts a tool, `npx` or `pnpm exec`, is taken off: it may go and fetch one, and the project's own is meant."""
    first = named(words[0])
    if first in _STARTERS:
        rest = past_the_starter(words)
        if not rest or named(rest[0]) not in TOOLS:
            asked = " ".join(words[:2])
            return None, (f"`{asked}` runs a script of package.json, in a shell: name the program it starts"
                          if first == "npm" else
                          f"`{asked}` starts none of {', '.join(TOOLS)}, and the harness fetches no package")
        words, first = rest, named(rest[0])
    if words[1:2] and words[1] in _REFUSED_FIRST.get(first, ()):
        return None, f"`{words[1]}` waits for a change and never ends"
    if first in RUNNERS:
        asks = (*_WAITS, *(() if first == "jest" else ("-w",)))
        odd = next((word for word, then in zip(words[1:], [*words[2:], ""])
                    if word.partition("=")[0] in asks and not word.endswith("=false") and then != "false"), "")
        return (None, f"`{odd}` waits for a change and never ends") if odd else (words, "")
    kind, value = program(words)
    if kind is None:
        return None, (f"`{value}` is no part of a proof that runs by itself" if value else
                      f"{first} with no script, `-e` or `--test` reads its program from stdin")
    if kind == "script" and not _of_the_project(value, cwd, roots):
        return None, f"the script {value} is outside the QA root and the fresh checkout"
    return words, ""
