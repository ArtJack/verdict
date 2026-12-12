"""Git's command slots: settings and environment variables whose value git runs as a command.

`git log` reads. `git -c alias.x='!rm src/app.py' x` deletes a file, and so does a dozen
other spellings, measured on git 2.54: an external diff (`-c diff.external=…`,
`GIT_EXTERNAL_DIFF=… git diff`), `git difftool -x …`, `git grep -O…`, an fsmonitor hook on
`git status`, a hooks directory (`-c core.hooksPath=…`, whose post-index-change hook a plain
`git status` runs). The guard took every `-c` value for an option's argument and never saw
the assignments in front of the command, so the verb was all it judged, and it allowed all
of them.

What is read here is a LIST of the keys and variables that take a command, not every `-c`:
`git -c color.ui=never log` still runs, and so does a pager that only reads (`-c
core.pager=cat`). A command found in a slot is handed back to be judged the way the guard
judges any command, with what git appends to it: an external diff gets the changed paths,
an editor the message file, a `!` alias the words typed after it. A pager gets nothing.

Three settings point git at commands this line does not show, so they are refused unless
their value says they do nothing: a hooks directory (`/dev/null` turns hooks off), an
included config file, and a config file named by `GIT_CONFIG_GLOBAL` or `GIT_CONFIG_SYSTEM`.
Still open, and said in the README: a repository or home directory the line points git at
(`--git-dir`, `GIT_DIR`, `HOME`), whose own config can hold any of these keys.
"""
from __future__ import annotations

import contextlib
import os
import re
import shlex

from bash_scope_paths import _SCOPE


# The environment the command in hand runs with, as far as this command line sets it:
# `GIT_PAGER=… git log`, `env GIT_PAGER=… git log`, and every command those start.
_ENV: dict = {}


@contextlib.contextmanager
def _environment(assigned):
    saved = dict(_ENV)
    _ENV.update(assigned)
    try:
        yield
    finally:
        _ENV.clear()
        _ENV.update(saved)


# key → does git append arguments of its own to the command? Section and key names are
# matched in lower case, the way git compares them.
_COMMAND_KEYS = {
    "core.pager": False, "core.editor": True, "sequence.editor": True,
    "core.sshcommand": True, "core.askpass": True, "core.gitproxy": True,
    "core.fsmonitor": True, "diff.external": True, "gpg.program": True,
    "uploadpack.packobjectshook": True,
}
_COMMAND_PATTERNS = (
    (re.compile(r"pager\..+"), False),
    (re.compile(r"diff\..+\.(?:command|textconv)"), True),
    (re.compile(r"(?:diff|merge)tool\..+\.cmd"), False),
    (re.compile(r"filter\..+\.(?:clean|smudge|process)"), False),
    (re.compile(r"merge\..+\.driver"), False),
    (re.compile(r"gpg\..+\.program"), True),
    (re.compile(r"remote\..+\.(?:uploadpack|receivepack)"), True),
)
_CREDENTIAL = re.compile(r"credential\.(?:.+\.)?helper")
# Keys that also take a boolean, which runs nothing.
_MAY_BE_BOOLEAN = re.compile(r"core\.fsmonitor|pager\..+")
_BOOLEANS = {"true", "false", "yes", "no", "on", "off", "1", "0", ""}
# Keys whose value is a place git reads commands from, which this line does not show.
_HIDDEN = re.compile(r"core\.hookspath|include\.path|includeif\..+\.path")
_OFF = "/dev/null"

# Variables git runs as a command: name → does git append arguments?
_COMMAND_ENV = {
    "GIT_PAGER": False, "PAGER": False, "GIT_EDITOR": True, "VISUAL": True, "EDITOR": True,
    "GIT_SEQUENCE_EDITOR": True, "GIT_EXTERNAL_DIFF": True, "GIT_SSH_COMMAND": True,
    "GIT_SSH": True, "GIT_ASKPASS": True, "SSH_ASKPASS": True, "GIT_PROXY_COMMAND": True,
}
_HIDDEN_ENV = ("GIT_CONFIG_GLOBAL", "GIT_CONFIG_SYSTEM")


def _environ():
    """The variables git will see, as far as this line sets them: its own assignments
    (`export X=…;` included, an unresolved value as None), then the ones in front of it."""
    seen = {name: value for name, value in _SCOPE.items() if name in _COMMAND_ENV
            or name in _HIDDEN_ENV or name.startswith("GIT_CONFIG_")}
    seen.update(_ENV)
    return seen


def setting(flag, words):
    """(key, value) for one `-c key=value` or `--config-env=key=VAR`; the value is None
    when it cannot be read off the line."""
    if flag == "-c":
        key, sep, value = (next(words, "") or "").partition("=")
        return key, (value if sep else "true")
    spec = flag.split("=", 1)[1] if "=" in flag else (next(words, "") or "")
    key, _, var = spec.partition("=")
    env = _environ()
    return key, env[var] if var in env else os.environ.get(var)


def _env_settings(env):
    """`GIT_CONFIG_COUNT` with `GIT_CONFIG_KEY_<n>`/`GIT_CONFIG_VALUE_<n>`, and
    `GIT_CONFIG_PARAMETERS`: what `-c` says, said through the environment."""
    pairs = []
    try:
        count = int(env.get("GIT_CONFIG_COUNT") or 0)
    except ValueError:
        count = 0
    for n in range(min(count, 64)):
        if f"GIT_CONFIG_KEY_{n}" in env:
            pairs.append((env[f"GIT_CONFIG_KEY_{n}"] or "", env.get(f"GIT_CONFIG_VALUE_{n}")))
    raw = env.get("GIT_CONFIG_PARAMETERS")
    if raw:
        try:
            words = shlex.split(raw)
        except ValueError:
            words = raw.split()
        for word in words:
            key, sep, value = word.partition("=")
            pairs.append((key, value if sep else "true"))
    return pairs


def _appends(key):
    """None when `key` takes no command; else whether git appends arguments to it."""
    if key in _COMMAND_KEYS:
        return _COMMAND_KEYS[key]
    for pattern, appends in _COMMAND_PATTERNS:
        if pattern.fullmatch(key):
            return appends
    return None


def _run(command, appends):
    return command + ' "$@"' if appends else command


def _as_command(appends):
    return ("(git runs it as a command, and hands it arguments of its own as \"$@\")"
            if appends else "(git runs it as a command)")


def _verb_options(verb, rest):
    """`git difftool -x CMD` and `git grep -O[CMD]`: a command handed to one verb."""
    for i, word in enumerate(rest):
        if word == "--":
            return
        name, eq, value = word.partition("=")
        if verb == "difftool":
            if name.startswith("--ext") and "--extcmd".startswith(name):
                yield "difftool --extcmd", value if eq else (rest[i + 1] if i + 1 < len(rest) else "")
            elif word.startswith("-") and not word.startswith("--"):
                for j, ch in enumerate(word[1:], 1):
                    if ch in "xt":
                        if ch == "x":
                            yield "difftool -x", word[j + 1:] or (rest[i + 1] if i + 1 < len(rest) else "")
                        break
        elif verb == "grep":
            if name.startswith("--open") and "--open-files-in-pager".startswith(name) and eq:
                yield "grep --open-files-in-pager", value
            elif word.startswith("-") and not word.startswith("--"):
                for j, ch in enumerate(word[1:], 1):
                    if ch in "efABCm":
                        break
                    if ch == "O":
                        if word[j + 1:]:
                            yield "grep -O", word[j + 1:]
                        break


def slot_commands(config, verb, rest):
    """Yield (what, kind, payload) for every command git takes from this line's settings,
    environment and options. kind "shell": payload is a command line, as git runs it.
    kind "git": payload is the git command an alias stands for. kind "hidden": the commands
    are somewhere this line does not show."""
    env = _environ()
    verb_key = f"alias.{verb.lower()}" if verb else None
    for key, value in list(config) + _env_settings(env):
        k = (key or "").strip().lower()
        shown = f"git -c {key}"
        if k.startswith("alias."):
            if k != verb_key:
                continue
            if value is None:
                yield f"{shown} (an alias whose value is not on the line)", "hidden", None
            elif value.startswith("!"):
                words = " ".join(shlex.quote(w) for w in rest)
                yield f"{shown} (git runs the alias as a shell command)", "shell", \
                    value[1:] + (" " + words if words else "")
            else:
                try:
                    expansion = shlex.split(value)
                except ValueError:
                    expansion = value.split()
                yield f"{shown} (the alias stands for `git {value}`)", "git", expansion + list(rest)
            continue
        if _HIDDEN.fullmatch(k):
            if value is None or value.strip() != _OFF:
                yield f"{shown} (git reads commands from a place this line does not show)", \
                    "hidden", None
            continue
        if _CREDENTIAL.fullmatch(k):
            if value is None:
                yield f"{shown} (git runs a helper whose value is not on the line)", "hidden", None
            elif value.startswith(("!", "/", "~")):
                yield f"{shown} {_as_command(True)}", "shell", _run(value.lstrip("!"), True)
            continue
        appends = _appends(k)
        if appends is None:
            continue
        if value is None:
            yield f"{shown} (git runs a command whose value is not on the line)", "hidden", None
        elif not (_MAY_BE_BOOLEAN.fullmatch(k) and value.strip().lower() in _BOOLEANS):
            yield f"{shown} {_as_command(appends)}", "shell", _run(value, appends)
    for name, appends in _COMMAND_ENV.items():
        if name not in env:
            continue
        if env[name] is None:
            yield f"{name} (git runs a command whose value is not on the line)", "hidden", None
        elif env[name].strip():
            yield f"{name} {_as_command(appends)}", "shell", _run(env[name], appends)
    for name in _HIDDEN_ENV:
        if name in env and (env[name] or "").strip() != _OFF:
            yield f"{name} (git reads a config file this line does not show)", "hidden", None
    for what, command in _verb_options(verb, rest):
        if command.strip():
            yield f"git {what} {_as_command(True)}", "shell", _run(command, True)


def toplevel(path):
    """The working tree `path` is in: where git runs a `!` alias, a pager and an external
    diff from, whatever directory the command was typed in."""
    d = path
    while d:
        if os.path.exists(os.path.join(d, ".git")):
            return d
        parent = os.path.dirname(d)
        if parent == d:
            break
        d = parent
    return path
