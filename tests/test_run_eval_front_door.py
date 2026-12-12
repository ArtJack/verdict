"""The front door has an eval: `/run`, driven through the shipped command file.

`commands/run.md` named no agent, so `/verdict:run` ran in the caller's own thread
(VRD-F2). Naming it changes the command text, and command text is eval-paid. No
fixture drove `/run`, and `--pair` swapped only the agent prompt, which the fix leaves
alone. So `front-door` hands the pricer to `/run`, and a paired run now provisions the
command file at the ref too. Nothing here starts a model.
"""

import argparse
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "eval"))
import run_eval  # noqa: E402


def test_the_front_door_fixture_drives_the_shipped_run_command(tmp_path):
    fixture = run_eval.FIXTURES["front-door"]
    assert fixture["command_file"] == "run.md" and fixture["prompt"].startswith("/run ")
    assert fixture["modes"] == ("baseline",)       # no state yet: /run must pick a baseline
    run_eval.provision(tmp_path, fixture)
    command = (tmp_path / ".claude" / "commands" / "run.md").read_text(encoding="utf-8")
    assert "Use the `verdict-rc` agent to run Verdict" in command


def test_a_command_at_a_ref_is_read_from_git_not_from_the_tree():
    shown = subprocess.run(["git", "show", "HEAD:commands/run.md"], cwd=REPO,
                           capture_output=True, text=True, check=True).stdout
    assert run_eval.command_at("HEAD", "run.md") == shown
    assert run_eval.command_at(None, "run.md") == \
        (REPO / "commands" / "run.md").read_text(encoding="utf-8")


def test_the_control_arm_is_provisioned_with_the_command_at_its_ref(tmp_path):
    fixture = dict(run_eval.FIXTURES["front-door"], command_ref="HEAD")
    run_eval.provision(tmp_path, fixture)
    command = (tmp_path / ".claude" / "commands" / "run.md").read_text(encoding="utf-8")
    assert command == run_eval.command_at("HEAD", "run.md").replace(
        "the `verdict` agent", "the `verdict-rc` agent")


def test_the_paired_summary_names_both_command_files():
    args = argparse.Namespace(fixture="front-door", model="opus", repeat=1, pair="v0",
                              pair_model=None, task_note=None)
    run = {"prompt_sha256": "p", "baseline": {"rows": [], "score": 1, "max": 1,
                                              "hard_fails": []}}
    out = run_eval.paired_summary(args, "baseline", [dict(run, command_sha256="head")],
                                  [dict(run, command_sha256="control")])
    assert out["command_sha256"] == {"head": "head", "control": "control"}
