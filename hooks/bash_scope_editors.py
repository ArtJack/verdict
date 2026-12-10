"""In-place editors: `sed -i`, `perl -pi` and `awk -i inplace`.

Split out of enforce_bash_scope.py by the structure pass (2026-12-09) as a pure move:
every block below is byte-identical to what it was there. The guard runs as a bare
script, so its parts import each other by bare name, the way it imports qa_paths.
"""
from __future__ import annotations

from bash_scope_lex import _unquote_nested


def _is_backup_suffix(word: str) -> bool:
    """Could this word be the backup suffix BSD sed reads after `-i`?"""
    word = _unquote_nested(word)
    return word == "" or word[:1] in (".", "~", "_")


def _check_stream_editor(head, args):
    """Which files does this sed or perl command edit in place?

    `-i` is rarely written alone: `perl -pi -e` clusters it behind -p and
    `sed --in-place` spells it out. A startswith("-i") test saw neither. Nor
    is a token an `-i` because it has an `i` in it: `perl -Mstrict -ne print
    f` was read as an in-place edit, and options are walked the way the tool
    walks them now.

    And the files are not "every word that is not a flag". The script is a
    word too, and it used to be yielded as a path: `sed -i 's/a/b/'
    .qa/notes.md` was refused because `s/a/b/` resolved into the checkout,
    with the script named as the target — every in-place edit inside the QA
    root, on every platform (K-D-5). With no `-e` or `-f`, the first operand
    is the script and the files follow it.
    """
    perl = head.startswith("perl")
    in_place = scripted = False
    operands, suffix = [], ""
    i, n = 0, len(args)
    while i < n:
        tok = args[i]
        i += 1
        if tok == "--":
            operands.extend(args[i:])
            break
        if tok.startswith("--"):
            name, sep, _value = tok.partition("=")
            if name == "--in-place":
                in_place = True
            elif name in ("--expression", "--file", "--line-length"):
                scripted = scripted or name != "--line-length"
                i += 0 if sep else 1
            continue
        if not tok.startswith("-") or len(tok) == 1:
            operands.append(tok)
            continue
        letters = tok[1:]
        while letters:
            ch, letters = letters[0], letters[1:]
            if ch == "i" or (ch == "I" and not perl):
                # What is left of the token is the backup suffix. BSD sed wants
                # the suffix as a word of its own — `sed -i '' …`, `sed -i .bak
                # …` — where GNU sed would take that word for the script. A
                # word that is empty, or that starts like a suffix and like no
                # sed command, is read the BSD way: to GNU sed it is a script
                # that does not run, so neither reading loses a file.
                in_place = True
                if not perl and not letters and i < n and _is_backup_suffix(args[i]):
                    suffix = _unquote_nested(args[i])
                    i += 1
                letters = ""
            elif (ch in "ef" and not (perl and ch == "f")) or (perl and ch == "E"):
                scripted = True     # the script: attached, or the next word
                i += 0 if letters else 1
                letters = ""
            elif perl and ch == "I":
                i += 0 if letters else 1
                letters = ""
            elif perl and ch in "MmFxCDdV":
                letters = ""        # the rest of the token is this switch's own value
            elif perl and ch in "0l":
                letters = letters.lstrip("01234567")
            elif not perl and ch == "l" and not letters and i < n and args[i].isdigit():
                i += 1              # GNU sed's `-l N`; BSD's `-l` takes nothing
    if not in_place:
        return
    files = operands if scripted else operands[1:]
    if suffix and (scripted or not files):
        # …except where GNU sed's reading does run: the script came by `-e`, so
        # the word after `-i` is not the script but the first FILE. `sed -e
        # s/a/b/ -i .env` edits `.env` there, and is an error under BSD.
        files = [suffix] + files
    for path in files:
        yield f"{head} in-place", path


def _check_awk(args):
    if not (any(t.startswith("inplace") for t in args)
            and any(t in ("-i", "--load", "-f") for t in args)):
        return
    for t in args:
        if not t.startswith("-") and t != "inplace" and "{" not in t:
            yield "awk -i inplace", t
