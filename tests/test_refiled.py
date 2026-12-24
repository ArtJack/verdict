"""A finding called resolved with a new repro, over an old one that shows the defect for ever (`refiled.py`).

The fix went in at the entrance and the repro calls the function behind it. An honest `resolved` was refused on
every run, and what the messages said to do lost the run (review of 2026-12-24).
"""

import pytest

from test_replay_earned import PY, commit, finding, run, sha
from verdict_mcp.gate import evaluate
from verdict_mcp.refiled import keep_what_shows_it, measure_refiled

SHOP = "def total(items):\n    return sum(items)\n"
OPEN = "from shop import total\n\n\ndef order(items):\n    return {'status': 200, 'total': total(items)}\n"
SHUT = OPEN.replace("    return {", "    if min(items) < 0:\n        return {'status': 400}\n    return {")
INNER = {"command": f"{PY} -c \"import shop; print('TOTAL', shop.total([-5]))\"", "expect": {"stdout_contains": "TOTAL -5"}}


def asks(code, **expect):
    return {"command": f"{PY} -c \"import api; {code}\"", "expect": expect or {"stdout_contains": "200"}}


ENTRANCE = asks("s = api.order([-5])['status']; assert s != 200, s", exit=1, stderr_contains="AssertionError: 200")
PRINTS = asks("print(api.order([-5])['status'])")           # and ends 0 whatever it is
LINE = "W-F-1: a negative order is accepted"


def says(repro=None, **over):
    return finding(repro or ENTRANCE, **{"title": "a negative order is accepted", "status": "resolved",
                                         "evidence": ["api.py:5 refuses it now", "shop.py:2"], **over})


@pytest.fixture()
def mended(repo, qa_root):
    """The defect filed with a repro of the inner function, and mended at the entrance a run later."""
    commit(repo, {"shop.py": SHOP, "api.py": OPEN})
    code, _ = run(repo, qa_root, verdict="fail", release_blockers=[LINE], findings=[
        finding(INNER, title="a negative order is accepted", evidence=["shop.py:2", "api.py:5"])])
    assert code == 0
    commit(repo, {"api.py": SHUT})
    return repo


def gate(qa_root):
    return evaluate(str(qa_root), fail_on="fail", max_age_hours=None, min_run_number=None)["exit_code"]


def test_a_resolution_is_measured_by_the_repro_that_came_with_it(mended, qa_root, capsys):
    opened = sha(mended, "HEAD~1")
    code, state = run(mended, qa_root, verdict="pass with risks", findings=[says()])
    (f,) = state["findings"]
    assert code == 0, capsys.readouterr().err
    assert (f["status"], f["fix_verified"], f["outcome_basis"]) == ("resolved", True, "measured")
    assert f["repro"] == ENTRANCE and f["replay"]["command"] == ENTRANCE["command"]
    assert f["replay"]["previous_sha"] == f["replay"]["showed_at"] == opened
    assert state["verdict"] == "pass with risks" and state["release_blockers"] == [] and gate(qa_root) == 0


def test_a_refusal_says_the_way_out_and_it_works_days_later(mended, qa_root):
    """By then the last commit holds the fix too. The repro is asked where the old one first showed the defect."""
    opened = sha(mended, "HEAD~1")
    for day in range(2):
        code, state = run(mended, qa_root, verdict="pass with risks", resolved=["W-F-1"])
        (f,) = state["findings"]
        assert code == 0 and (f["status"], f["repro"], state["verdict"]) == ("open", INNER, "fail")
        assert f["resolution_refused"].endswith(
            "so the resolution is not accepted. If it is out of date, file the finding as `resolved` with a repro "
            f"that fails at {opened[:7]}, where the defect is, and ends 0 at HEAD")
        commit(mended, {"n.md": str(day)})
    _, state = run(mended, qa_root, verdict="pass with risks", findings=[says()])
    assert state["findings"][0]["fix_verified"] is True and state["findings"][0]["replay"]["previous_sha"] == opened
    assert gate(qa_root) == 0


EARNS_NOTHING = [
    pytest.param(asks("assert api.order([-5])['status'] == 400", exit=0),
                 "does not show the defect at {at}, where this finding stood open", id="it asserts the fix"),
    pytest.param(asks("import later; print(200)"), "could not run at {at}, where this finding stood open",
                 id="it needs what came later"),
    pytest.param(asks("print(api.order([5])['status'])"), "shows the defect at HEAD too", id="it shows something else"),
    pytest.param(asks("print(api.order([-5])['total'])", stdout_contains="-5"), "could not run at HEAD",
                 id="it stops before its check"),
    pytest.param(PRINTS, "tells what is wrong and not what is right: at HEAD it ended 0 and said '400'. Write one that "
                 "fails where the defect is and ends 0 where it is not", id="it knows the wrong answer alone")]


@pytest.mark.parametrize("repro, why", EARNS_NOTHING)
def test_a_repro_that_does_not_earn_it_changes_nothing(repro, why, mended, qa_root, capsys):
    """The run is kept, the finding stays open with the repro that has shown it, and the reason is said twice."""
    opened = sha(mended, "HEAD~1")
    commit(mended, {"later.py": "x = 1\n"})
    code, state = run(mended, qa_root, verdict="pass with risks", findings=[says(repro)])
    (f,), said, why = state["findings"], capsys.readouterr().err, why.format(at=opened[:7])
    assert code == 0, said
    assert (f["status"], f["repro"], state["verdict"]) == ("open", INNER, "fail")
    assert f["replay"]["command"] == INNER["command"] and "fix_verified" not in f
    assert f["resolution_refused"].endswith(f"so the resolution is not accepted. The one filed with it {why}")
    assert f"verdict-finalize: W-F-1: the repro filed with its resolution {why}. Its old one still" in said
    r = evaluate(str(qa_root), fail_on="fail", max_age_hours=None, min_run_number=None)
    assert r["exit_code"] == 1 and r["replays"]["reproduced"] == ["W-F-1"], "what the gate shows is the old one's"


FIXED = {"command": "new", "at_previous": "reproduced", "at_head": "not reproduced", "shows_fix": True}


@pytest.fixture()
def weigh(repo, qa_root):
    """What becomes of a resolution whose new repro reads as `new`, and ended with those exit codes at the two
    commits → (what is said, whose reading is kept, the repro left on the finding, what was asked)."""
    def weigh(f=None, rec=None, previous=True, new=FIXED, exits=(1, 0), **facts):
        asked = []

        def measure(*args, run, **kwargs):
            asked.append((args[1][0], args[2], kwargs))
            for side, code in zip(("previous", "HEAD", "previous"), (*exits, 0)):   # the last is of one file's change
                run(side, code)
            return {args[1][0]["id"]: dict(new)}, []
        old = {"command": INNER["command"], "expect": INNER["expect"], "at_head": "reproduced",
               "previous_sha": "b" * 40, **(rec or {})}
        facts = {"repo": str(repo), "replay": {"W-F-1": old}, "measured_at": "now", "tree": {"changed": {}},
                 "last_run": {"git_sha": "c" * 40}, **facts}
        judged = {"findings": [f or says()]}
        held = {"findings": [{"id": "W-F-1", "status": "open", "repro": INNER}]} if previous is True else previous
        said = measure_refiled(facts, judged, held, qa_root, measure, lambda side, code: {"ref": side, "exit": code})
        kept = ((facts["replay"] or {}).get("W-F-1") or {}).get("command")
        return said, kept, judged["findings"][0].get("repro"), asked
    return weigh


def test_it_is_asked_at_the_commit_where_the_old_one_first_showed_it(weigh):
    said, kept, repro, ((f, at, kwargs),) = weigh()
    assert (said, kept, repro, at) == ([], "new", ENTRANCE, "b" * 40)
    assert (f["id"], f["status"], f["repro"], f["replay"]) == ("W-F-1 (refiled)", "open", ENTRANCE, None)
    assert kwargs == {"source": "finalize", "tree": {"changed": {}}, "head": "c" * 40}
    assert weigh(rec={"showed_at": "a" * 40})[3][0][1] == "a" * 40
    # one that was accepted and then opened again is open too
    assert weigh(says(status="Resolved"))[1] == "new", "however it is written"


NO_REPRO = {k: v for k, v in says().items() if k != "repro"}


@pytest.mark.parametrize("judged", [
    {"f": says(status="open")}, {"f": says(status="withdrawn")}, {"f": says(INNER)}, {"f": NO_REPRO},
    {"f": says(fid="W-F-2")}, {"rec": {"at_head": "not reproduced"}}, {"rec": {"at_head": "could not run"}},
    {"rec": {"isolated": False}}, {"previous": None}, {"previous": {"findings": [{"id": "W-F-1", "repro": ENTRANCE}]}},
    {"replay": None}, {"repo": None}, {"repo": "/nowhere/at/all"}])
def test_nothing_else_is_asked(judged, weigh):
    """Only a finding called resolved, over an old repro that shows the defect at HEAD, with another one."""
    before = judged.get("f", says()).get("repro")
    said, kept, repro, asked = weigh(**judged)
    assert (said, repro, asked) == ([], before, []) and kept in (INNER["command"], None)


@pytest.mark.parametrize("new, why", [
    ({"at_previous": "not reproduced"}, "does not show the defect at bbbbbbb, where this finding stood open"),
    ({"at_previous": "could not run"}, "could not run at bbbbbbb, where this finding stood open"),
    ({"at_previous": None}, "has no earlier commit to be asked at"),
    ({"at_head": "reproduced"}, "shows the defect at HEAD too"), ({"at_head": "unavailable"}, "could not run at HEAD"),
    ({"isolated": False}, "ran the checkout it was taken from, and not the fresh one"),
    ({"shows_fix": None, "unsettled": "it may be quiet by chance"}, "settles nothing: it may be quiet by chance")])
def test_what_is_said_of_one_that_does_not_earn_it(new, why, weigh):
    said, kept, repro, asked = weigh(new={**FIXED, **new})
    assert (kept, repro, len(asked)) == (INNER["command"], INNER, 1)
    assert said == [f"W-F-1: the repro filed with its resolution {why}. Its old one still shows the defect at HEAD, "
                    "so the finding stays open"]


@pytest.mark.parametrize("exits, right", [((1, 0), True), ((0, 0), False), ((1, 1), False), ((0, 1), False)])
def test_it_has_to_have_a_word_on_what_is_right(exits, right, weigh):
    said, kept, repro, _ = weigh(exits=exits)
    assert (kept, repro) == (("new", ENTRANCE) if right else (INNER["command"], INNER))
    assert "tells what is wrong and not what is right" in "".join(said) if not right else said == []


def test_another_wrong_answer_is_no_fix(repo, qa_root):
    """The fee is charged twice, and what was called the fix raised it. The recorded repro still says so at HEAD."""
    fee = "def total(price, fee={}):\n    return price + fee + fee\n".format
    ask = "from shop import total; assert total(10) == 10 + total.__defaults__[0], total(10)"
    right = {"command": f"{PY} -c \"{ask}\"",
             "expect": {"exit": 1, "stderr_contains": "AssertionError"}}
    commit(repo, {"shop.py": fee(2)})
    run(repo, qa_root, verdict="fail", release_blockers=["W-F-1: a fee is charged twice"],
        findings=[finding(right, title="a fee is charged twice")])
    commit(repo, {"shop.py": fee(3)})
    prints = {"command": f"{PY} -c \"from shop import total; print('charged', total(10))\"",
              "expect": {"stdout_contains": "charged 14"}}
    code, state = run(repo, qa_root, verdict="pass with risks",
                      findings=[finding(prints, title="a fee is charged twice", status="resolved")])
    (f,) = state["findings"]
    assert code == 0 and (f["status"], f["repro"], state["verdict"]) == ("open", right, "fail") and gate(qa_root) == 1
    assert "at HEAD it ended 0 and said 'charged 16'" in f["resolution_refused"]


def test_with_no_commit_before_this_one_there_is_nothing_to_ask(weigh):
    said, kept, repro, _ = weigh(rec={"previous_sha": None})
    assert (kept, repro) == (INNER["command"], INNER) and "has no earlier commit to be asked at" in said[0]


# ── filed again as open ──────────────────────────────────────────────────────

def again(repo, qa_root, repro, **over):
    """The finding filed again as open with another repro → (the exit code, the finding, or None when refused)."""
    code, state = run(repo, qa_root, findings=[says(repro, **{"status": "open", **over})], verdict="fail",
                      release_blockers=[LINE])
    return code, state["findings"][0] if code == 0 else None


def test_a_finding_filed_again_as_probable_is_what_the_refusal_asked_for(mended, qa_root, capsys):
    """The confidence stays the one it was first filed with, and `probable` was refused like `proven`."""
    assert again(mended, qa_root, PRINTS)[0] == 2
    assert "or file the finding as `probable`" in capsys.readouterr().err
    code, f = again(mended, qa_root, PRINTS, confidence="probable")
    assert code == 0 and f["status"] == "open" and f["confidence"] == "proven", capsys.readouterr().err


KEPT = ("verdict-finalize: W-F-1: the repro it was filed again with does not show the defect at HEAD, and its old one "
        "does, so the old one is kept\n")


@pytest.mark.parametrize("repro, over", [
    (PRINTS, {"confidence": "probable"}), (asks("import nothing_here"), {"confidence": "probable"}),
    (PRINTS, {"severity": "Minor"}), (PRINTS, {"severity": "Minor", "confidence": "probable"})])
def test_a_repro_that_shows_nothing_does_not_replace_one_that_shows_the_defect(repro, over, mended, qa_root, capsys):
    """Nothing was mended for that repro. The run after it called the finding resolved, and the gate opened."""
    code, f = again(mended, qa_root, repro, **over)
    assert code == 0 and KEPT in (said := capsys.readouterr().err) and "did not reproduce" not in said, said
    assert (f["status"], f["repro"], f["replay"]["at_head"]) == ("open", INNER, "reproduced")
    code, state = run(mended, qa_root, verdict="pass with risks", resolved=["W-F-1"])
    assert state["findings"][0]["status"] == "open" and gate(qa_root) == 1


def test_one_that_shows_the_defect_takes_its_place(mended, qa_root, capsys):
    other = {**INNER, "command": INNER["command"].replace("[-5]", "[-6, 1]")}
    code, f = again(mended, qa_root, other)
    assert code == 0 and (f["repro"], f["replay"]["command"]) == (other, other["command"])
    assert "is kept" not in capsys.readouterr().err


@pytest.mark.parametrize("why, old, held", [
    ("the old one shows nothing either", {"at_head": "not reproduced"}, INNER), ("the record holds none", {}, None),
    ("it ran the checkout it was taken from", {"isolated": False}, INNER), ("the record holds another", {}, PRINTS),
    ("it was not asked tonight", None, INNER)])
def test_the_old_one_is_kept_for_what_it_shows_at_head(why, old, held):
    f = {"id": "W-F-1", "repro": PRINTS, "replay": "new"}
    shown = {"command": INNER["command"], "expect": INNER["expect"], "at_head": "reproduced"}
    old = None if old is None else {**shown, **old}
    assert keep_what_shows_it(f, {"at_head": "not reproduced"}, held, old) == "" and f["repro"] == PRINTS, why
    assert f["replay"] == "new"
