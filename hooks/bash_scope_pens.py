"""The maintainer's two pens, `verdict-accept` and `verdict-answer`, as commands: the
tester may read a ledger, never write one.

Split out of enforce_bash_scope.py by the structure pass (2026-12-09) as a pure move:
every block below is byte-identical to what it was there. The guard runs as a bare
script, so its parts import each other by bare name, the way it imports qa_paths.
"""
from __future__ import annotations


# The maintainer's two pens, as commands. The ledger FILES are refused to every
# writer (K-D-12), but the commands that write them were an unknown command to
# this guard: a tester could run `verdict-accept <project> <its own finding>
# --cite … --reason …` through Bash and accept its own findings' risks, or
# answer its own questions with `verdict-answer`. Found while K-D-12 was being
# closed (0.90.3). Reading a ledger is not writing it: `--list` and `--help`
# pass. Module name on the right: `python -m verdict_mcp.<module>` and
# `python …/verdict_mcp/<module>.py` are the same pens by another spelling.
_PENS = {"verdict-accept": "accept", "verdict-answer": "questions"}
_PEN_READS = frozenset({"--list", "--help", "-h"})
_PEN = "\x00pen"


def _check_pen(pen, args):
    """`verdict-accept` / `verdict-answer` in any writing form. `--list` reads."""
    if not _PEN_READS.intersection(args):
        yield f"{pen} (the maintainer's pen)", _PEN


def _python_pen(args):
    """`python -m verdict_mcp.accept …` or `python …/verdict_mcp/accept.py …` → the
    pen it is, or None. Only the first module or script on the line counts."""
    for i, tok in enumerate(args):
        if tok == "-m":
            name = args[i + 1] if i + 1 < len(args) else ""
            for pen, module in _PENS.items():
                if name == "verdict_mcp." + module:
                    return pen
            return None
        if not tok.startswith("-"):
            path = tok.replace("\\", "/")
            for pen, module in _PENS.items():
                if path.endswith("verdict_mcp/" + module + ".py"):
                    return pen
            return None
    return None
