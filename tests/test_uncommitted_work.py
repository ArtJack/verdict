"""A run over work that is not committed yet, and a file edited while the tester reads (2026-12-22).

Asking for a check before the commit is the most ordinary use there is. A true proof about such
work was refused, because a fresh checkout of the commit has none of it, and a suite that was green
only with an uncommitted fix was recorded as `pass` at a commit that fails it, without a word.
"""

import json

import pytest

from conftest import git, judgment
from test_replay_earned import BUG, BY_CODE, BY_TEST, BY_VALUE, FIX, PY, TEST, commit, finding, run, sha
from verdict_mcp import replay, tree_state
from verdict_mcp.anchors import line_sha
from verdict_mcp.facts_verify import verify_findings
from verdict_mcp.gate import _fmt_comment, _fmt_text, evaluate
from verdict_mcp.harness import facts_main, finalize_main

ONE = ("--test-one-cmd", f"{PY} -m pytest -q -p no:cacheprovider {{id}}")
GUARD = "tests/test_total.py::test_total"


def write(repo, files):
    for rel, text in files.items():
        (repo / rel).parent.mkdir(parents=True, exist_ok=True)
        (repo / rel).write_text(text, encoding="utf-8")


def measure(repo, qa_root, *args):
    assert facts_main(["--repo", str(repo), "--qa-root", str(qa_root), *args]) == 0
    return json.loads((qa_root / "facts.json").read_text(encoding="utf-8"))


def judge(qa_root, **judged):
    (qa_root / "judgment.json").write_text(json.dumps(judgment(**{"findings": [], **judged})), encoding="utf-8")
    code = finalize_main(["--qa-root", str(qa_root), "--judgment", str(qa_root / "judgment.json")])
    path = qa_root / "state.json"
    return code, json.loads(path.read_text(encoding="utf-8")) if path.is_file() else None


@pytest.fixture()
def shop(repo):
    """The committed code is right."""
    commit(repo, {"shop.py": FIX, "tests/test_total.py": TEST, "conftest.py": ""})
    return repo


# ── a proof about code nobody has committed ──────────────────────────────────

@pytest.mark.parametrize("meanwhile", ["nothing", "the work is committed", "and then edited again"])
def test_a_true_proof_about_uncommitted_work_holds(meanwhile, shop, qa_root, capsys):
    write(shop, {"shop.py": BUG, "help.py": "h = 1\n"})
    measured = sha(shop)
    measure(shop, qa_root)
    if meanwhile != "nothing":
        commit(shop, {}, "the work, committed while the tester reads it")
    if meanwhile == "and then edited again":
        write(shop, {"shop.py": "# rewritten\n" + FIX})
    code, state = judge(qa_root, findings=[finding(BY_CODE)])
    assert code == 0, capsys.readouterr().err
    (f,) = state["findings"]
    assert state["last_run"]["git_sha"] == measured != ""
    assert f["replay"]["at_head"] == "reproduced" and f["replay"]["uncommitted"] is True
    if meanwhile != "and then edited again":
        assert f["anchors"][0]["line_sha"] == line_sha(b"    return sum(items) - 1")
    assert "measured at HEAD with its uncommitted work" in capsys.readouterr().err


def test_a_proof_whose_code_is_nowhere_any_more_is_not_called_wrong(shop, qa_root, capsys):
    write(shop, {"shop.py": BUG})
    measure(shop, qa_root)
    write(shop, {"shop.py": FIX + "\n"})
    code, state = judge(qa_root, findings=[finding(BY_CODE)])
    said = capsys.readouterr().err
    assert code == 0 and state["findings"][0]["replay"]["at_head"] == "unavailable"
    assert "shop.py was not committed when it was measured, and has changed since" in said


@pytest.mark.parametrize("since", ["still uncommitted", "committed", "mended"])
def test_a_person_replays_the_work_that_was_judged(since, shop, tmp_path, capsys):
    """At the judged commit, which never held the defect, a true finding read NOT reproduced."""
    qa_root = shop / ".qa"
    qa_root.mkdir()
    write(shop, {"shop.py": BUG})
    measure(shop, qa_root)
    assert judge(qa_root, findings=[finding(BY_CODE)])[0] == 0
    if since == "committed":
        commit(shop, {})
    if since == "mended":
        write(shop, {"shop.py": FIX})
    capsys.readouterr()
    assert replay.main([str(shop)]) == (1 if since == "mended" else 0)
    said = capsys.readouterr().err
    assert "the last run judged work that commit" in said and "does not hold (shop.py)" in said
    assert ("uncommitted" in replay.replay_rows(qa_root)[-1]) is (since == "still uncommitted"), \
        "a reading of the checkout as it is, not of the commit"
    assert replay.main([str(shop), "--at", "HEAD~1" if since == "committed" else "HEAD"]) == 1, "asked for that one"


def test_a_true_proof_that_needs_a_new_migration_holds(shop, qa_root, capsys):
    """A folder called `migrations` was passed over as generated code."""
    write(shop, {"app/migrations/m0002.py": "COLUMNS = ['price', 'price']\n"})
    measure(shop, qa_root)
    proof = {"command": f"{PY} -c \"from app.migrations.m0002 import COLUMNS; print('TWICE' if len(COLUMNS) > 1 else '')\"",
             "expect": {"stdout_contains": "TWICE"}}
    code, state = judge(qa_root, findings=[finding(proof, evidence=["app/migrations/m0002.py:1 x"])])
    assert code == 0, capsys.readouterr().err
    assert state["last_run"]["uncommitted"]["new_count"] == 1


def test_a_false_proof_is_still_sent_back(shop, qa_root, capsys):
    write(shop, {"other.py": "o = 1\n"})                    # uncommitted, and nothing to do with it
    measure(shop, qa_root)
    code, _ = judge(qa_root, findings=[finding(BY_CODE)])
    assert code == 2 and "claim `proven` on a repro that did not reproduce" in capsys.readouterr().err


# ── a fix nobody has committed ───────────────────────────────────────────────

@pytest.mark.parametrize("proof, how", [({"repro": BY_CODE}, "repro"), ({"repro": BY_TEST}, "repro"),
                                        ({"repro": None, "verification_test": GUARD}, "cited test")])
def test_an_uncommitted_fix_closes_only_what_the_tester_closes(proof, how, shop, qa_root):
    commit(shop, {"shop.py": BUG})
    filed = finding(proof["repro"], verification_test=proof.get("verification_test"))
    assert run(shop, qa_root, *ONE, findings=[filed])[0] == 0
    write(shop, {"shop.py": FIX})                           # HEAD has not moved
    _, state = run(shop, qa_root, *ONE)
    (f,) = state["findings"]
    assert f["status"] == "open" and "what mends it is not committed yet" in f["fix_suspected"]
    assert how in f["fix_suspected"]
    # named by the tester, it is a fix the harness watched
    _, state = run(shop, qa_root, *ONE, resolved=["W-F-1"])
    (f,) = state["findings"]
    assert f["status"] == "resolved" and f["fix_verified"] is True and f["outcome_basis"] == "measured"


FIVE = ("import pytest\n\n\n@pytest.fixture(autouse=True)\ndef _five(monkeypatch):\n"
        "    import test_total\n    monkeypatch.setattr(test_total, 'total', lambda x: 5)\n")


@pytest.mark.parametrize("bent, why", [
    ({"tests/test_total.py": TEST.replace("== 5", "== 4")}, "the code it cites (shop.py) is the same at both commits"),
    ({"tests/conftest.py": FIVE}, "the code it cites (shop.py) is the same at both commits"),
    ({"tests/conftest.py": FIVE, "shop.py": f"# one short\n{BUG}"},
     "with only shop.py as at HEAD, the previous commit still shows it, so something else changed too")],
    ids=["the test itself", "a new conftest.py", "and the code is touched"])
def test_a_test_bent_in_the_same_uncommitted_work_verifies_no_fix(bent, why, shop, qa_root):
    commit(shop, {"shop.py": BUG})
    assert run(shop, qa_root, findings=[finding(BY_TEST)])[0] == 0
    write(shop, bent)
    _, state = run(shop, qa_root, resolved=["W-F-1"])
    (f,) = state["findings"]
    assert f["replay"]["unsettled"] == why and "fix_verified" not in f and f["outcome"] == "unknown"


@pytest.mark.parametrize("proof", [{"repro": BY_VALUE}, {"repro": None, "verification_test": GUARD}],
                         ids=["its repro", "its cited test"])
def test_other_uncommitted_work_beside_a_committed_fix_is_not_the_fix(proof, shop, qa_root):
    """A README in progress kept every fixed finding open: "what mends it is not committed yet"."""
    commit(shop, {"shop.py": BUG, "README.md": "one\n"})
    filed = finding(proof["repro"], verification_test=proof.get("verification_test"))
    assert run(shop, qa_root, *ONE, findings=[filed])[0] == 0
    commit(shop, {"shop.py": FIX})
    write(shop, {"README.md": "two\n", "other.py": "o = 1\n"})
    _, state = run(shop, qa_root, *ONE)
    (f,) = state["findings"]
    assert f["status"] == "resolved" and "fix_suspected" not in f, f
    assert state["last_run"]["uncommitted"]["changed"] == ["README.md"]


@pytest.mark.parametrize("proof", [{"repro": BY_VALUE}, {"repro": None, "verification_test": GUARD}],
                         ids=["repro", "cited test"])
def test_a_defect_found_before_its_commit_closes_when_it_is_mended(proof, shop, qa_root):
    """The commit under that work never held it. Quiet there, its witness was taken for one that never saw the
    defect, and no later fix could close it: "no earlier run saw it do so", and one had (2026-12-24)."""
    write(shop, {"shop.py": BUG})
    measure(shop, qa_root, *ONE)
    code, state = judge(qa_root, findings=[finding(**proof)])
    assert code == 0 and state["last_run"]["uncommitted"]
    opened = commit(shop, {}, "as it was reviewed")
    _, state = run(shop, qa_root, *ONE, still_open=["W-F-1"])
    asked = "replay" if proof["repro"] else "verification"
    assert not {"quiet_at", "showed_at"} & set(state["findings"][0][asked])
    commit(shop, {"shop.py": FIX})
    (f,) = run(shop, qa_root, *ONE)[1]["findings"]
    assert (f["status"], f["fix_verified"], f[asked]["showed_at"]) == ("resolved", True, opened), f


def test_an_older_test_of_that_name_does_not_say_the_fix_is_committed(shop, qa_root):
    """The fix and the test that asks for it are both uncommitted. The commit holds the defect and a
    test of the same name that asks less, and by that one the finding was closed as confirmed."""
    commit(shop, {"shop.py": BUG, "tests/test_total.py": TEST.replace("[2, 3]) == 5", "[]) is not None")})
    assert run(shop, qa_root, *ONE, findings=[finding(None, verification_test=GUARD)])[0] == 0
    write(shop, {"shop.py": FIX, "tests/test_total.py": TEST})
    _, state = run(shop, qa_root, *ONE)
    (f,) = state["findings"]
    assert f["status"] == "open" and "what mends it is not committed yet" in f["fix_suspected"], f
    commit(shop, {})
    _, state = run(shop, qa_root, *ONE)                     # committed, it waits for a tester: the test is new too
    (f,) = state["findings"]
    assert f["status"] == "open" and "as the previous commit had it, the test passes there" in f["fix_suspected"]
    _, state = run(shop, qa_root, *ONE, resolved=["W-F-1"])
    assert state["findings"][0]["status"] == "resolved"


@pytest.mark.parametrize("bare, laid, mark", [
    ("fail", "pass pass pass", "uncommitted"), ("error", "pass pass pass", "uncommitted"),
    ("fail", "pass fail", "races"), ("pass pass fail", "", "races"), ("fail", "fail", "unsettled")])
def test_one_lucky_run_does_not_say_a_fix_is_committed(bare, laid, mark, shop):
    before = sha(shop, "HEAD~1")
    write(shop, {"loose.py": "x = 1\n"})
    # This checkout, the commit before it, two more a side, and then the bare commit. Where that is red, the
    # commit with the uncommitted work over it, which has to be green as often.
    answers = iter(f"pass fail fail fail pass pass {bare} {laid}".split())
    seen, _ = verify_findings(shop, {"findings": [{"id": "W-F-1", "status": "open", "verification_test": GUARD}]},
                              "x {id}", before, work=tree_state.read(shop, sha(shop)),
                              run=lambda *_, pythonpath=None: {"result": next(answers), "summary": ""})
    assert mark in seen["W-F-1"] and not list(answers)
    assert ("uncommitted" in seen["W-F-1"]) is (mark == "uncommitted") is not ("unsettled" in seen["W-F-1"])


def test_a_database_the_suite_rewrites_is_no_uncommitted_work(shop, qa_root):
    commit(shop, {"shop.py": BUG, "app.db": "0", "touch.py": "open('app.db', 'a').write('x')\nprint('3 passed in 0.1s')\n"})
    gate = ("--gate", f"suite={PY} touch.py")
    assert run(shop, qa_root, *gate, findings=[finding(BY_VALUE)])[0] == 0
    commit(shop, {"shop.py": FIX})
    _, state = run(shop, qa_root, *gate)
    assert state["findings"][0]["resolved_by"] == "measurement (repro)"
    assert not {"uncommitted", "changed_during_run"} & set(state["last_run"])


def test_a_committed_fix_closes_it_as_ever(shop, qa_root):
    commit(shop, {"shop.py": BUG})
    run(shop, qa_root, findings=[finding(BY_VALUE)])
    write(shop, {"shop.py": FIX})
    run(shop, qa_root)
    commit(shop, {})
    _, state = run(shop, qa_root)
    assert state["findings"][0]["resolved_by"] == "measurement (repro)", \
        "the uncommitted night at the old commit is no race"


# ── what the record says about the code behind it ────────────────────────────

def everywhere(qa_root, state):
    r = evaluate(str(qa_root), fail_on="fail", max_age_hours=None, min_run_number=None)
    report = (qa_root / state["last_run"]["report"]).read_text(encoding="utf-8")
    return {"report": report, "gate": _fmt_text(r, 10), "comment": _fmt_comment(r, 10), "json": json.dumps(r)}


def test_a_pass_that_needs_uncommitted_work_says_so(shop, qa_root, capsys):
    commit(shop, {"shop.py": BUG})
    write(shop, {"shop.py": FIX, "secret_client.py": "s = 1\n"})
    out = measure(shop, qa_root, "--gate", f"suite={PY} -m pytest -q -p no:cacheprovider")
    shown, said = capsys.readouterr()
    assert '"tree"' not in shown and out["tree"]["changed"].keys() == {"shop.py"}, "nothing for a tester to read"
    assert "with work that commit " in said and "does not hold: shop.py and 1 new source file" in said
    code, state = judge(qa_root, verdict="pass")
    assert code == 0 and state["last_run"]["uncommitted"] == {
        "changed": ["shop.py"], "changed_count": 1, "new_count": 1}
    assert "changed_during_run" not in state["last_run"]
    for where, text in everywhere(qa_root, state).items():
        assert "shop.py" in text and ("does not hold" in text or where == "json"), where
        assert "secret_client" not in text, "a team commits this"
    assert "secret_client" not in json.dumps(state)


def test_a_clean_run_says_nothing(shop, qa_root):
    out = measure(shop, qa_root)
    _, state = judge(qa_root)
    assert not {"uncommitted", "changed_during_run"} & set(state["last_run"]) and "tree" not in state
    assert out["tree"] == {"changed": {}, "new": {}}


def test_a_file_edited_while_the_tester_reads_is_noticed(shop, qa_root, capsys):
    """`edit_unseen.sh`: measured, edited, judged, and nothing said a word."""
    measure(shop, qa_root)
    write(shop, {"shop.py": "# a new first line\n" + FIX})
    capsys.readouterr()
    code, state = judge(qa_root, findings=[finding(None, confidence="probable",
                                                   evidence=["shop.py:2 `return sum(items)`"])])
    said = capsys.readouterr().err
    assert code == 0 and "the code changed while this run was in progress: shop.py." in said
    assert state["last_run"]["changed_during_run"] == {"changed": ["shop.py"], "changed_count": 1, "new_count": 0}
    assert all("changed while this run was in progress: shop.py" in text
               for where, text in everywhere(qa_root, state).items() if where != "json")
    assert state["findings"][0]["anchors"][0]["line_sha"] == line_sha(b"    return sum(items)"), \
        "and the line it cites is the one the tester read"


def test_a_folder_of_a_bigger_repository_is_not_its_root(shop, qa_root):
    """The line was read from the file of that name at the repository's root."""
    commit(shop, {"src/x.py": "ROOT = 1\nROOT = 2\n", "pkg/src/x.py": "PKG = 1\nPKG = 2\n"})
    measure(shop / "pkg", qa_root)
    write(shop, {"pkg/src/x.py": "# moved down\nPKG = 1\nPKG = 2\n"})
    _, state = judge(qa_root, findings=[finding(None, confidence="probable", evidence=["src/x.py:2 `PKG = 2`"])])
    assert state["findings"][0]["anchors"][0]["line_sha"] == line_sha(b"PKG = 2")
    assert state["last_run"]["changed_during_run"]["changed"] == ["src/x.py"]


def test_another_branch_checked_out_meanwhile_is_a_change_and_a_new_note_is_not(shop, qa_root):
    git(["checkout", "-qb", "feature"], shop)
    commit(shop, {"shop.py": BUG})
    measure(shop, qa_root)
    write(shop, {"notes.md": "looked at total()\n"})
    commit(shop, {}, "a note")
    _, state = judge(qa_root)
    assert "changed_during_run" not in state["last_run"]
    measure(shop, qa_root)
    git(["checkout", "-q", "main"], shop)
    _, state = judge(qa_root)
    assert state["last_run"]["changed_during_run"]["changed"] == ["notes.md", "shop.py"]


# ── a measurement is reused only for the same code ───────────────────────────

def test_a_measurement_a_run_was_written_from_is_used_up(shop, qa_root, capsys):
    """Reused after its run was finalized, it carried that run's number: "run_number did not advance"."""
    assert measure(shop, qa_root)["run_number"] == 1 and judge(qa_root)[0] == 0
    assert measure(shop, qa_root, "--reuse-if-fresh")["run_number"] == 2
    code, state = judge(qa_root)
    assert code == 0 and state["run_number"] == 2, capsys.readouterr().err


def test_an_uncommitted_edit_makes_an_old_measurement_old(shop, qa_root, capsys):
    ran = shop / "ran"
    gate = ("--gate", f"suite={PY} -c \"open('ran','a').write('x')\"")
    (shop / ".git" / "info" / "exclude").write_text("ran\n", encoding="utf-8")
    measure(shop, qa_root, *gate)
    measure(shop, qa_root, *gate, "--reuse-if-fresh")
    assert ran.read_text() == "x", "the same code: the gates are not run again"
    write(shop, {"shop.py": BUG})
    capsys.readouterr()
    measure(shop, qa_root, *gate, "--reuse-if-fresh")
    assert ran.read_text() == "xx"
    assert "the code changed since those facts were measured (shop.py); measuring again" in capsys.readouterr().err
