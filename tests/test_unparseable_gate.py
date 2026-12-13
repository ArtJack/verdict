"""A command the shell could not parse never started: it is not a red suite.

On 2026-12-13 a profile reader that dropped two quotes turned `"<python>" -c "<program>"` into
`<python>" -c "<program>`, and on macOS and Linux the record said `suite: fail`. The shell had
run nothing. It exits 2 when it cannot parse its command line, and bash's report quotes the
line, so a summary the program never printed was counted as the suite's. A gate whose whole
output is the shell's own parse report never started, and its record blames the profile's
command, not the environment.
"""

import os

import pytest

from verdict_mcp.facts_suite import UNPARSEABLE, cannot_start, start_failure
from verdict_mcp.gates_run import run_gates

# What each /bin/sh printed on 2026-12-13 for the broken line, a stray parenthesis, and an
# unclosed quote: bash (macOS) tags a parse error of its -c line `-c: line N:`, dash (Debian,
# Ubuntu) says `Syntax error`.
BASH = ("/bin/sh: -c: line 0: syntax error near unexpected token `'1 failed, 3 passed in 0.01s''\n"
        "/bin/sh: -c: line 0: `/usr/bin/python3\" -c \"import sys; print('1 failed, 3 passed in "
        "0.01s'); sys.exit(1)'\n")
BASH_UNCLOSED = ("/bin/sh: -c: line 0: unexpected EOF while looking for matching `\"'\n"
                 "/bin/sh: -c: line 1: syntax error: unexpected end of file\n")
DASH = "/bin/sh: 1: Syntax error: word unexpected (expecting \")\")\n"


@pytest.mark.parametrize("output", [BASH, BASH_UNCLOSED, DASH])
def test_a_line_the_shell_could_not_parse_never_started(output):
    why = start_failure(2, output, counted=True)    # bash's quote of the line held a count
    assert why == f"{UNPARSEABLE} (exit 2)"
    assert cannot_start(2, output)


@pytest.mark.parametrize("returncode,output", [
    (2, "/bin/sh: line 0: test: 1: unary operator expected\n"),     # bash: parsed, then failed
    (2, "/bin/sh: 1: test: -eq: argument expected\n"),               # dash: the same
    (2, "run_tests.sh: line 3: syntax error near unexpected token `('\n"),  # a script it ran
    (2, BASH + "collected 4 items\n1 failed, 3 passed in 0.01s\n"),  # something else printed
    (1, BASH),                                                       # not the shell's exit
    (2, ""),                                                         # `exit 2`: that ran
])
def test_anything_else_ran(returncode, output):
    assert start_failure(returncode, output) is None


@pytest.mark.skipif(os.name == "nt", reason="cmd.exe is the shell there, and says it otherwise")
def test_a_gate_the_shell_could_not_parse_is_unavailable_and_blames_the_profile(tmp_path):
    results, _ = run_gates(tmp_path, [("suite", "echo '1 failed, 3 passed in 0.01s'; echo (")])
    suite = results["suite"]
    assert suite["result"] == "unavailable" and suite["exit_code"] == 2
    assert suite["unavailable"].startswith(f"{UNPARSEABLE} (exit 2) — the command in the profile")
    assert "environment" not in suite["unavailable"]
    assert "counts" not in suite, "bash quotes the line it could not parse: no test was counted"
    assert "failures" not in suite and "executed_nothing" not in suite
