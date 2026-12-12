"""The shipped command set is a contract, not a directory listing.

Three things drift silently and were each caught by hand rather than by a test:
the README's command table falling behind `commands/`, a command file losing the
front matter that makes it selectable, and the eval harness provisioning a file
under one name while invoking another. A stale row in the table is not cosmetic —
it is a documented command that answers `Unknown command`, which reads to a user
as the plugin being broken.
"""

import re
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent.parent
COMMANDS = REPO / "commands"


def shipped() -> set[str]:
    return {p.stem for p in COMMANDS.glob("*.md")}


def documented() -> set[str]:
    """Command names in the README's `| /verdict:name |` table rows."""
    names = set()
    for line in (REPO / "README.md").read_text(encoding="utf-8").splitlines():
        if line.startswith("| `/verdict:"):
            names.add(line.split("`/verdict:", 1)[1].split("`", 1)[0])
    return names


def test_readme_table_matches_shipped_commands():
    missing, stale = shipped() - documented(), documented() - shipped()
    assert not missing, f"shipped but undocumented: {sorted(missing)}"
    assert not stale, f"documented but not shipped — types as Unknown command: {sorted(stale)}"


def test_run_is_the_front_door():
    assert "run" in shipped(), "the front door is /verdict:run"


@pytest.mark.parametrize("path", sorted(COMMANDS.glob("*.md")), ids=lambda p: p.stem)
def test_every_command_that_runs_hands_the_work_to_the_agent(path: Path):
    """A command that names no agent runs in the caller's own thread, and there neither
    guard arms: they act on an event that names the verdict agent, or under
    VERDICT_STRICT. `/verdict:run`, the front door, was the one that named none (VRD-F2,
    the 2026-12-10 review). `status` reads the stored state and runs nothing, so it is
    the one command that must not hand anything over."""
    body = path.read_text(encoding="utf-8").split("---\n", 2)[2]
    hands_over = "Use the `verdict` agent" in body
    if path.stem == "status":
        assert not hands_over, "status runs no agent"
    else:
        assert hands_over, f"{path.name} names no agent, so the guards do not arm for it"


@pytest.mark.parametrize("path", sorted(COMMANDS.glob("*.md")), ids=lambda p: p.stem)
def test_command_has_front_matter(path: Path):
    text = path.read_text(encoding="utf-8")
    assert text.startswith("---\n"), f"{path.name}: no front matter"
    fm = text.split("---\n", 2)[1]
    assert "description:" in fm, f"{path.name}: no description — unselectable in the picker"
    assert "argument-hint:" in fm, f"{path.name}: no argument-hint"


@pytest.mark.parametrize("path", sorted(COMMANDS.glob("*.md")), ids=lambda p: p.stem)
def test_command_references_resolve(path: Path):
    """A command pointing at a sibling that no longer exists routes into a dead end."""
    import re
    for ref in set(re.findall(r"`/verdict:([a-z-]+)`", path.read_text(encoding="utf-8"))):
        assert ref in shipped(), f"{path.name} routes to /verdict:{ref}, which is not shipped"


def test_no_stale_command_names_outside_history():
    """CHANGELOG and dated eval results record the names used at the time; live docs must not."""
    # Enumerated by hand this listed four paths, and README-pypi.md — the page
    # PyPI renders — was not one of them. Sweep instead: every tracked doc that
    # is not a dated record of what once ran.
    history = {"CHANGELOG.md", "eval/README.md"}
    # standards/ and templates/ were still outside the sweep after it was
    # widened (the remainder of VERDICT-F-15) — the two trees an agent reads *during* a run.
    live = [p for p in [*REPO.glob("*.md"), *REPO.glob("docs/*.md"),
                        *REPO.glob("agents/*.md"), *COMMANDS.glob("*.md"),
                        *REPO.glob("standards/*.md"), *REPO.glob("templates/*.md")]
            if str(p.relative_to(REPO)).replace("\\", "/") not in history]
    assert any(p.name == "README-pypi.md" for p in live), "the sweep must reach the PyPI page"
    assert any(p.name == "release-gate.md" for p in live), "the sweep must reach standards/"
    assert any(p.name == "test-case.md" for p in live), "the sweep must reach templates/"
    # Match commands, not any string starting "/qa-". Widening the sweep first
    # flagged `.../worktrees/qa-nightly` in docs/project-key.md — a directory
    # name, not a command. A guard that cries wolf gets deleted, so it names the
    # eleven commands that have ever existed and nothing else.
    ever = ("baseline", "bug", "cause", "charter", "delta", "flake",
            "regression", "release", "review", "spec", "status")
    stale = re.compile(r"/(?:verdict:)?qa-(?:" + "|".join(ever) + r")\b")
    for f in live:
        hit = stale.search(f.read_text(encoding="utf-8"))
        assert not hit, f"{f.relative_to(REPO)}: stale command name {hit.group(0)!r}"
