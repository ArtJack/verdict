"""A JavaScript proof has to say its answer: Node ends with 0 when nothing is left to wait for.

A script calls its `main()`, waits there for an event, and the event has another name by now. Node ends it with 0 and
not a word, as it ends a script that found nothing wrong, and a live Critical closed as a verified fix (an independent
review, 2026-12-25). A script that prints the error it crashed on and ends with 1 is the same the other way about.
"""

import os
import shutil
import subprocess

import pytest

from conftest import git
from verdict_mcp import node_reading, replay, replay_measure
from verdict_mcp.replay_reading import unfinished

needs_node = pytest.mark.skipif(not shutil.which("node"), reason="needs node")
CODE = ("import { EventEmitter } from 'node:events';\n"
        "export const shop = new EventEmitter();\n"
        "export const pay = (n) => setTimeout(() => shop.emit('paid', n * 3), 1);\n")
#: Waits for the shop's event and says what was charged.
PROOF = ("import { once } from 'node:events';\nimport { pathToFileURL } from 'node:url';\n"
         "const { shop, pay } = await import(pathToFileURL(process.argv[2] + '/shop.mjs'));\n"
         "async function main() {\n  SAID\n  pay(2);\n  const [total] = await once(shop, 'paid');\n"
         "  if (total !== 4) { console.log('charged', total); process.exit(1); }\n  RIGHT\n}\nmain();\n")
SHOWN = {"exit": 1, "stdout_contains": "charged 6"}
CRASH = "TypeError: pay is not a function\n    at main (file:///qa/scratch/p.mjs:6:3)\n    at file:///qa/p.mjs:11:1\n"


@pytest.fixture()
def shop(tmp_path):
    repo, qa = tmp_path / "shop", tmp_path / "qa"
    repo.mkdir()
    git(["init", "-qb", "main"], repo)
    (repo / "shop.mjs").write_text(CODE, encoding="utf-8")
    git(["add", "-A"], repo)
    git(["commit", "-qm", "the defect"], repo)
    (qa / "scratch").mkdir(parents=True)
    (qa / "profile.md").write_text("Project-Key: shop\n", encoding="utf-8")
    return repo, qa


def _measured(shop, code: str, said="", right="", expect=None, proof=PROOF) -> dict:
    """What the harness measures of the finding when HEAD has `code`."""
    repo, qa = shop
    (qa / "scratch" / "p.mjs").write_text(proof.replace("SAID", said).replace("RIGHT", right), encoding="utf-8")
    was = subprocess.run(["git", "-C", str(repo), "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
    (repo / "shop.mjs").write_text(code, encoding="utf-8")
    git(["commit", "-qam", "changes the shop"], repo)
    finding = {"id": "SHOP-F-1", "status": "open", "severity": "Critical", "evidence": ["shop.mjs:3 `n * 3`"],
               "repro": {"command": "node {qa_root}/scratch/p.mjs {repo}", "expect": expect or SHOWN}}
    records, _ = replay_measure.measure_findings(repo, [finding], was, qa, "2026-12-25T00:00:00Z")
    assert records["SHOP-F-1"]["at_previous"] == "reproduced", records
    return records["SHOP-F-1"]


RENAMED = CODE.replace("'paid'", "'charged'").replace("setTimeout(() =>", "setTimeout( () =>")
FIXED = CODE.replace("n * 3", "n * 2")


@needs_node
def test_a_script_that_waits_for_what_never_comes_closes_nothing(shop):
    rec = _measured(shop, RENAMED)
    assert not rec.get("shows_fix") and rec["at_head"] == "could not run", rec
    assert "print what was measured" in str(rec), rec


@needs_node
def test_neither_does_one_that_says_how_far_it_got(shop):
    """What it said before it waited, it said where the defect is as well. That is no answer."""
    rec = _measured(shop, RENAMED, said="console.log('paying');")
    assert not rec.get("shows_fix") and "said nothing that it had not said" in str(rec), rec


@needs_node
@pytest.mark.parametrize("said", ["", "console.log('paying');"])
def test_one_that_says_what_it_measured_does(shop, said):
    rec = _measured(shop, FIXED, said=said, right="console.log('charged', total);")
    assert rec.get("shows_fix") is True, rec


@needs_node
@pytest.mark.parametrize("line", [
    "console.log('store in', (await import('node:fs')).mkdtempSync((await import('node:os')).tmpdir() + '/shop-'));",
    "console.log('pid', process.pid);", "console.log(new Date().toISOString(), 'paying');",
])
def test_a_word_that_is_another_one_each_time_is_no_answer(shop, line):
    """A temporary folder that was printed before the wait closed a live Critical as a verified fix (the second
    review, 2026-12-25)."""
    rec = _measured(shop, RENAMED, said=line)
    assert not rec.get("shows_fix") and "said nothing that it had not said" in str(rec), rec


@needs_node
def test_a_test_in_a_script_is_an_answer_whatever_time_it_took(shop):
    """What holds this one back is an older rule: nobody can say in which file the test stands."""
    proof = ("import test from 'node:test';\nimport assert from 'node:assert';\n" + PROOF.replace("SAID", "").replace(
        "  if (total !== 4) { console.log('charged', total); process.exit(1); }\n  RIGHT\n}\nmain();\n",
        "  assert.equal(total, 4, 'charged twice');\n}\ntest('charges once', main);\n"))
    rec = _measured(shop, FIXED, proof=proof, expect={"exit": 1, "stdout_contains": "charged twice"})
    assert rec["at_head"] == "not reproduced" and "its test may stand in" in rec["unsettled"], rec


@needs_node
def test_an_exit_code_of_0_shows_no_defect_by_itself(shop):
    """The proof asserts the defect itself, so 0 is its bar, and the fixed shop's event has another name."""
    repo, qa = shop
    (qa / "scratch" / "p.mjs").write_text(
        PROOF.replace("total !== 4", "total === 4").replace("SAID", "").replace("RIGHT", ""), encoding="utf-8")
    (repo / "shop.mjs").write_text(RENAMED.replace("n * 3", "n * 2"), encoding="utf-8")
    git(["commit", "-qam", "fixed, and renamed"], repo)
    row = _row(shop, "node {qa_root}/scratch/p.mjs {repo}", {"exit": 0})
    assert row["result"] == "could not run" and "waits for never comes" in row["checks"][-1], row


def _row(shop, command, expect):
    repo, qa = shop
    scratch, _, problem = replay._fresh_checkout(repo)
    assert scratch, problem
    try:
        return replay.replay_one({"id": "SHOP-F-1", "repro": {"command": command, "expect": expect}}, repo, scratch, qa,
                                 60, unattended=True)
    finally:
        replay._remove_checkout(repo, scratch)


@needs_node
@pytest.mark.parametrize("stream", ["error", "log"])
def test_a_crash_that_the_script_prints_itself_shows_no_defect(shop, stream):
    repo, qa = shop
    (qa / "scratch" / "p.mjs").write_text(
        f"async function main() {{ gone(); }}\nmain().catch((e) => {{ console.{stream}(e); process.exit(1); }});\n",
        encoding="utf-8")
    row = _row(shop, "node {qa_root}/scratch/p.mjs", {"exit": 1})
    assert row["result"] == "could not run" and "ReferenceError: gone is not defined" in row["checks"][-1], row
    row = _row(shop, "node {qa_root}/scratch/p.mjs", {"exit": 0, "stdout_contains": "charged twice"})
    assert row["result"] == "could not run" and "it stopped on another error (ReferenceError" in row["checks"][-1], row


@needs_node
def test_a_proof_asks_nobody(shop):
    """Whatever terminal the harness was started from, a proof finds an empty stdin."""
    kept, (read, write) = os.dup(0), os.pipe()
    os.write(write, b"somebody\n")
    os.close(write)
    try:
        os.dup2(read, 0)
        said = _row(shop, "node -p \"require('fs').readFileSync(0, 'utf8') || 'nobody there'\"",
                    {"exit": 0, "stdout_contains": "nobody there"})
    finally:
        os.dup2(kept, 0)
        os.close(read)
        os.close(kept)
    assert said["result"] == "reproduced", said


# ── the reading alone ────────────────────────────────────────────────────

def test_which_command_ends_with_a_script_of_the_proofs_own():
    for own in (["node", "p.mjs"], ["env", "CI=1", "node", "p.mjs"], ["npx", "tsx", "p.ts"], ["node", "-e", "x"],
                "npm ci && node p.mjs", "cd web; node 'a b.mjs'", ["node", "node_modules/tsx/dist/cli.mjs", "p.ts"]):
        assert node_reading.own_script(own), own
    for other in (["node", "--test", "a.mjs"], ["vitest", "run"], ["node", "node_modules/typescript/bin/tsc"],
                  "node p.mjs && python3 check.py", "node p.mjs | grep twice", ["python", "p.py"], []):
        assert not node_reading.own_script(other), other


def test_the_error_a_program_ended_on():
    assert node_reading.crashed(1, "", CRASH) == node_reading.crashed(1, CRASH, "") == "TypeError: pay is not a function"
    assert node_reading.crashed(3, "", CRASH) == "", "nothing but the program ends with 3: that is an answer"
    assert node_reading.crashed(0, CRASH, "") == ""
    assert node_reading.crashed(1, "", "look at the shop:\n    at noon\n") == ""


@pytest.mark.parametrize("was, now, whole, nothing", [
    ("paying\ncharged 6\n", "paying\n", True, True),
    ("paying\ncharged 6\n", "paying\ncharged 4\n", True, False),
    ("charged 6\n", "", True, True),
    # The end of a long output alone: its first lines may have been said before the end began.
    ("line 8\nline 9\ncharged 6\n", "line 1\nline 9\n", False, True),
    ("line 8\nline 9\ncharged 6\n", "line 1\ncharged 4\n", False, False),
    ("charged 6\n", "(node:77) Warning: old\n", True, True),
    # As many lines, and one of them more often: the last case is right now.
    ("ok\nWRONG\n", "ok\nok\n", True, False),
    ("ok\nWRONG\n", "ok\n", True, True),
    # It asked twice more and gave up.
    ("waiting\ncharged 6\n", "waiting\nwaiting\nwaiting\n", True, True),
    # Three runs fit into one second.
    ("at 3:10:07\ncharged 6\n", "at 3:10:09\n", True, True),
    ("2026-12-25T03:10:07Z paying\ncharged 6\n", "2026-12-25T03:10:09Z paying\n", True, True),
])
def test_what_a_script_said_that_it_had_not_said_before(was, now, whole, nothing):
    assert node_reading.nothing_new([was] * 3, [now] * 3, whole) is nothing


@pytest.mark.parametrize("runs, said", [
    (["store in /tmp/a\npaying\n", "store in /tmp/b\npaying\n"], ["store in …", "paying"]),
    (["on 4001\n", "on 4002 again\n"], ["on … …"]),
    # Not as many lines each time: those that every run has.
    (["paying\ntry 1\n", "paying\n"], ["paying"]),
    (["", ""], []),
])
def test_what_a_script_says_every_time(runs, said):
    assert node_reading.steady(runs) == said


def test_an_exit_code_of_its_own_is_an_answer_without_a_word():
    argv = ["node", "p.mjs"]
    assert unfinished(argv, {"exit": 0, "stdout_contains": "x"}, 3, "", "") == ""
    assert "print what was measured" in unfinished(argv, {"exit": 1}, 0, "", "")
    assert unfinished(argv, {"exit": 1}, 0, "charged 4\n", "") == ""
    assert unfinished(["node", "node_modules/typescript/bin/tsc"], {"exit": 2}, 0, "", "") == "", "a compiler is done"


def test_the_await_that_nobody_settled_is_named():
    said = ("Warning: Detected unsettled top-level await at file:///qa/p.mjs:3\nawait main();\n^\n\n\n")
    assert node_reading.last_word(said) == "nothing settles `await main();`"
