"""Three things that keep a tester out of the code under test, each held by one line of
configuration. Taken out all at once on 2026-12-22, they left the whole suite green."""

import asyncio
import json
import re
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent


def test_the_tester_is_given_no_tool_that_edits_code():
    front = (REPO / "agents" / "verdict.md").read_text(encoding="utf-8").split("---\n")[1]
    tools = re.search(r"^tools:\n((?:  - \w+\n)+)", front, re.M).group(1)
    assert re.findall(r"- (\w+)", tools) == ["Read", "Glob", "Grep", "Bash", "Write"], \
        "a new tool here is a new way into the checkout: decide it, then change this line"


def test_every_tool_that_writes_goes_through_its_guard():
    hooks = json.loads((REPO / "hooks" / "hooks.json").read_text(encoding="utf-8"))["hooks"]
    for script, tools in (("enforce_write_scope.py", ("Write", "Edit", "MultiEdit", "NotebookEdit")),
                          ("enforce_bash_scope.py", ("Bash",))):
        assert (REPO / "hooks" / script).is_file()
        for tool in tools:
            guards = [h["command"] for entry in hooks["PreToolUse"] if re.fullmatch(entry["matcher"], tool)
                      for h in entry["hooks"]]
            assert any(script in command for command in guards), f"{tool} is not guarded by {script}"
    for event in ("Stop", "SubagentStop"):
        assert "enforce_run_contract.py" in json.dumps(hooks[event])


def test_every_mcp_tool_says_that_it_only_reads():
    from verdict_mcp.server import mcp
    tools = asyncio.run(mcp.list_tools())
    assert len(tools) >= 10, [t.name for t in tools]
    assert [t.name for t in tools if not (t.annotations and t.annotations.readOnlyHint)] == []
