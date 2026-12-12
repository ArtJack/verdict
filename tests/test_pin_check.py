"""`eval/pin_check.py` scores a mutant from pytest's summary line, never from
the exit code alone.

pytest exits non-zero for a usage error, an internal error, a failed collection
and "no tests ran" exactly as it does for a failing test. Read as `rc != 0`, a
mutant that leaves a module unimportable is scored as a defended rule when in
truth nothing ran (VERDICT-F-68) — the reading run 11 had already recorded a
lesson about, one release earlier.
"""

import json
import os
import pathlib
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "eval"))

import pin_check  # noqa: E402

classify = pin_check.classify


def test_a_failed_test_is_a_kill():
    assert classify(1, "FAILED tests/test_x.py::test_a - assert 1 == 2\n"
                       "2 failed, 790 passed in 70.11s\n") == "killed"


def test_an_errored_test_is_a_kill():
    """A fixture that blows up under the mutant is the suite noticing too."""
    assert classify(1, "1 error, 5 passed in 1.02s\n") == "killed"
    assert classify(1, "3 errors, 5 passed in 1.02s\n") == "killed"


def test_a_green_suite_is_a_survivor():
    assert classify(0, "795 passed in 70.00s\n") == "survived"


def test_a_collection_error_is_not_a_kill():
    """The exact case: a mutant that breaks an import exits 2 with `1 error`
    on the summary line, and nothing was measured."""
    out = ("ERROR collecting tests/test_hooks.py\n"
           "ImportError while importing test module ...\n"
           "!!!!!!!!!!!!!!!!!!! Interrupted: 1 error during collection !!!!!!!!!!!!!!!!!!!\n"
           "1 error in 0.31s\n")
    assert classify(2, out) == "error"


def test_a_usage_error_is_not_a_kill():
    assert classify(4, "ERROR: usage: pytest [options] [file_or_dir]\n") == "error"


def test_no_tests_ran_is_not_a_kill():
    assert classify(5, "no tests ran in 0.01s\n") == "error"


def test_a_failing_exit_without_a_summary_is_not_a_kill():
    """A traceback from pytest itself, or a runner that never reached the
    summary: exit 1, nothing counted, not a kill."""
    assert classify(1, "Traceback (most recent call last):\n  ...\nRuntimeError: boom\n") == "error"
    assert classify(1, "") == "error"


def test_only_the_final_summary_line_counts():
    """A test that itself runs pytest prints a nested `1 failed in …` into the
    captured output; the verdict is the last summary line, not any line."""
    nested_green = ("--- Captured stdout call ---\n1 failed in 0.10s\n"
                    "795 passed in 70.00s\n")
    assert classify(0, nested_green) == "survived"
    nested_red = "1 failed in 0.10s\n792 passed, 3 failed in 70.00s\n"
    assert classify(1, nested_red) == "killed"
    # exit 1 whose last summary shows nothing failed is the tool disagreeing
    # with itself — not a kill.
    assert classify(1, "1 failed in 0.10s\n795 passed in 70.00s\n") == "error"


def test_a_filter_given_twice_selects_either(capsys):
    """One control run, then the entries a change added and the ones whose anchors it
    moved: `--filter` repeats, and a label matching any of them is measured."""
    catalogue = pin_check.load_catalogue()
    one, two = catalogue[0]["label"], catalogue[-1]["label"]
    assert pin_check.main(["--list", "--filter", one, "--filter", two]) == 0
    listed = capsys.readouterr().out.splitlines()
    assert len(listed) == 2 and one in listed[0] and two in listed[1], listed
    assert pin_check.main(["--list", "--filter", one]) == 0
    assert len(capsys.readouterr().out.splitlines()) == 1


def test_the_readme_badge_states_the_catalogue_size():
    """A badge that goes stale is a claim that quietly stops being true: the
    README carried "mutation kill 66.4%" from an early campaign long after the
    suite had tripled. The pinned-rules entry on the status line states the
    catalogue's scored size, and any change to the catalogue must move it. It is
    text, not an image, since 0.90.5: the plugin page in Claude does not load
    images (tests/test_listing_render.py).

    Until 2026-12-12 it read "N/N killed", which says the whole catalogue was run.
    It never has been: each release measures the entries it adds. So it says that."""
    import re
    root = Path(__file__).resolve().parent.parent
    catalogue = pin_check.load_catalogue()
    scored = sum(1 for m in catalogue if not m.get("equivalent"))
    readme = (root / "README.md").read_text(encoding="utf-8")
    m = re.search(r"pinned rules: (\d+), each killed when pinned", readme)
    assert m, "the README's status line has no pinned-rules entry"
    assert int(m.group(1)) == scored, (
        f"the README says {m.group(1)}, the catalogue scores {scored}")
    assert not re.search(r"pinned rules: \d+/\d+", readme), (
        "N/N says the whole catalogue was run, and no run of it has been published")


def test_the_catalogue_continues_in_numbered_files_read_in_number_order(tmp_path, monkeypatch):
    """The catalogue outgrew one file (`catalogue_files`): every file is read, the first
    one first and its continuations by number, so `-10` comes after `-2`. A file whose
    suffix is no number is not part of it."""
    import json
    first = tmp_path / "cat.json"
    for name, label in (("cat.json", "a"), ("cat-2.json", "b"), ("cat-10.json", "c"),
                        ("cat-old.json", "x")):
        (tmp_path / name).write_text(json.dumps([{"label": label}]), encoding="utf-8")
    monkeypatch.setattr(pin_check, "CATALOGUE", first)
    assert [m["label"] for m in pin_check.load_catalogue()] == ["a", "b", "c"]


def test_the_real_catalogue_has_one_entry_per_label_across_its_files():
    labels = [m["label"] for m in pin_check.load_catalogue()]
    assert len(pin_check.catalogue_files()) >= 2
    assert len(labels) == len(set(labels)), "a label appears in more than one entry"


def test_every_catalogue_anchor_matches_exactly_once():
    """A mutant is applied by exact replacement, and an `old` that does not
    occur exactly once is reported STALE and counted as a survivor. So an edit
    that moves an anchored line quietly takes a rule out of the measurement
    while the badge above goes on counting it. Four scored entries went that
    way and stayed there through 0.89.0: T02 when `_git_operands` repeated the
    tar parser's `--` line (0.80.0), 0.78.0 R2 when the call beside the fold
    gained an argument (0.83.0), 0.78.0 R5 and 0.79.0 S7 when the finding
    checks moved into `validate_finding` one indent shallower (0.84.0). A full
    `pin_check` could not have produced the number the badge stated, and
    nothing in the suite said so — they were found by checking every anchor
    while 0.89.0's own mutants were being added.

    So it is checked on every run of the suite, and the edit that moves the
    line is the edit that goes red. Equivalent entries too: out of the score,
    they are still claims somebody re-measures.

    Mutation runs leave this test out (`pin_check.SUITE` deselects it):
    applying a mutant takes its own anchor out of the tree, so this test goes
    red under the mutant rather than for the rule, and the failure would score
    as a kill.
    """
    stale = []
    for m in pin_check.load_catalogue():
        target = pin_check.ROOT / m["path"]
        if not target.is_file():
            stale.append(f"{m['label']} — {m['path']}: no such file")
            continue
        hits = target.read_text(encoding="utf-8").count(m["old"])
        if hits != 1:
            stale.append(f"{m['label']} — {m['path']}: anchor matched {hits}")
    assert not stale, (
        "pin_check would score these as survivors. Re-anchor each on the rule's current "
        "code (`git log -S` on the old text names the change that moved it):\n  "
        + "\n  ".join(stale))


def test_mutation_runs_leave_the_anchor_test_out():
    """Inside a mutant the test above fails whatever the rule, because the
    mutant has just deleted its own anchor — so a whole-suite run that kept it
    would score every entry killed, including the ones nothing defends.
    pin_check and the sweep both run `pin_check.SUITE`, which deselects it.

    By the function's own name: pytest says nothing about a deselect that
    matches no test, so a rename would quietly put it back into every mutant
    run, and every rule would score killed again."""
    node = f"tests/test_pin_check.py::{test_every_catalogue_anchor_matches_exactly_once.__name__}"
    suite = pin_check.SUITE
    assert any(suite[i:i + 2] == ["--deselect", node] for i in range(len(suite) - 1)), (
        f"pin_check.SUITE runs {node} inside every mutant: {suite}")


def test_a_mutation_is_written_atomically(tmp_path):
    """A kill between the truncate and the flush left a source file EMPTY —
    measured on this repository when a whole-catalogue run was interrupted:
    `harness.py` came back 2286 lines shorter, and the lock had already been
    released, so nothing said the tree was broken.

    Two properties: the swap never truncates the original in place, and the
    file that lands is the whole new content.
    """
    target = tmp_path / "module.py"
    target.write_text("original\n" * 100, encoding="utf-8")
    inode_before = target.stat().st_ino
    pin_check.write_atomic(target, "mutated\n" * 100)
    assert target.read_text(encoding="utf-8") == "mutated\n" * 100
    assert target.stat().st_ino != inode_before, (
        "the file was rewritten in place, so a kill mid-write can still empty it")
    assert not list(tmp_path.glob("*.pin_check.tmp")), "the temp file outlived the swap"


def test_the_restorer_puts_a_file_back_whole(tmp_path):
    """The other end of the same guarantee: what `hold` captured is what
    `restore` writes, atomically.

    Constructing one installs signal handlers and an atexit hook in whatever
    process it runs in, so this test puts both back — a test that leaves the
    runner holding a foreign SIGINT handler is a test that changes what
    Ctrl-C does to the suite.
    """
    import atexit
    import signal

    target = tmp_path / "module.py"
    original = "def rule():\n    return True\n"
    target.write_text(original, encoding="utf-8")
    handlers = {name: signal.getsignal(getattr(signal, name))
                for name in ("SIGINT", "SIGTERM") if hasattr(signal, name)}
    keeper = pin_check.Restorer()
    try:
        keeper.hold(target, original)
        pin_check.write_atomic(target, "def rule():\n    return False\n")
        assert target.read_text(encoding="utf-8") != original
        keeper.restore()
        assert target.read_text(encoding="utf-8") == original
    finally:
        atexit.unregister(keeper.restore)
        for name, handler in handlers.items():
            signal.signal(getattr(signal, name), handler)


def test_the_restorer_is_constructible_where_a_signal_is_missing(monkeypatch):
    """Windows has no SIGHUP, and the tuple that named it raised before the
    `try` that was written to forgive it — so the whole class could not be
    built there, and the except clause naming AttributeError was dead code.
    Simulated rather than skipped, because CI's Windows legs are the only
    place this fires and they must not be the only place it is checked.
    """
    import atexit
    import signal

    monkeypatch.delattr(signal, "SIGHUP", raising=False)
    handlers = {name: signal.getsignal(getattr(signal, name))
                for name in ("SIGINT", "SIGTERM") if hasattr(signal, name)}
    keeper = pin_check.Restorer()          # must not raise
    atexit.unregister(keeper.restore)
    for name, handler in handlers.items():
        signal.signal(getattr(signal, name), handler)


# A green "suite" that writes down the temp directory it was given, and leaves a directory
# in it the way a mutant that breaks a clean-up would.
RECORD_TEMP = ("import pathlib, sys, tempfile; d = tempfile.gettempdir(); "
               "tempfile.mkdtemp(prefix='left-behind-'); "
               "pathlib.Path(sys.argv[1]).open('a', encoding='utf-8').write(d + '\\n')")


def test_a_suite_run_has_a_temp_directory_of_its_own_and_it_goes_with_the_run(tmp_path):
    """On 2026-12-12 the system's temp directory held 298 census copies and 310 replay
    checkouts that suites had left, and a suite under a mutant that breaks a clean-up
    leaves one every time. So each run gets a temp directory of its own under the root
    it is given, and the run takes it along when it ends."""
    system = tmp_path / "system-temp"
    system.mkdir()
    seen, under = tmp_path / "seen.txt", tmp_path / "scratch" / "tmp"
    env = {**os.environ, "TMPDIR": str(system), "TEMP": str(system), "TMP": str(system)}
    proc = pin_check.run_suite(env, tmp_path, under,
                               suite=[sys.executable, "-c", RECORD_TEMP, str(seen)])
    assert proc.returncode == 0, proc.stderr
    (given,) = [Path(t) for t in seen.read_text(encoding="utf-8").split()]
    assert given.parent == under, given
    assert not given.exists() and list(under.iterdir()) == []
    assert list(system.iterdir()) == [], "the suite wrote to the temp directory it inherited"


def test_pytest_s_basetemp_stays_in_the_suite_s_own_temp_directory(tmp_path):
    """On 2026-12-12 five or six suites shared one `pytest-of-<user>`, and one session lost
    its basetemp partway through: 497 FileNotFoundErrors, which `classify` scores as a kill.
    A suite pin_check runs keeps pytest's basetemp in its own temp directory, even when the
    caller's environment names another root with PYTEST_DEBUG_TEMPROOT."""
    system = tmp_path / "system-temp"
    system.mkdir()
    project, seen, under = tmp_path / "project", tmp_path / "basetemp.txt", tmp_path / "scratch" / "tmp"
    project.mkdir()
    (project / "test_where.py").write_text(
        "def test_where(tmp_path_factory):\n"
        f"    open({str(seen)!r}, 'w', encoding='utf-8').write(str(tmp_path_factory.getbasetemp()))\n",
        encoding="utf-8")
    env = {**os.environ, "TMPDIR": str(system), "TEMP": str(system), "TMP": str(system),
           "PYTEST_DEBUG_TEMPROOT": str(system)}
    proc = pin_check.run_suite(env, project, under, suite=[
        sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", "-o", "addopts=",
        "test_where.py"])
    assert proc.returncode == 0, proc.stdout + proc.stderr
    basetemp = Path(seen.read_text(encoding="utf-8"))
    assert basetemp.resolve().is_relative_to(under.resolve()), basetemp
    assert not basetemp.exists() and list(under.iterdir()) == []
    assert list(system.iterdir()) == [], "pytest kept its basetemp in the shared temp directory"


def test_a_clean_up_never_reaches_above_the_scratch_copy(tmp_path):
    """A run removes the `pin_check-*` directory its copy is in, and only that: a path that
    is not a scratch copy raises instead of having its parent removed."""
    base = tmp_path / "pin_check-abc123"
    assert pin_check.scratch_base(base / "tree") == base
    for stray in (tmp_path / "tree", base, base / "tree" / "pkg", tmp_path / "pin_check-x" / "src"):
        with pytest.raises(ValueError, match="not a scratch copy"):
            pin_check.scratch_base(stray)


def _fake_repo(tmp_path):
    root = tmp_path / "repo"
    (root / "pkg").mkdir(parents=True)
    target = root / "pkg" / "rule.py"
    original = "def rule():\n    return True\n"
    target.write_text(original, encoding="utf-8")
    catalogue = root / "catalogue.json"
    catalogue.write_text(json.dumps([{
        "label": "T1 the rule stops holding", "path": "pkg/rule.py",
        "old": "    return True\n", "new": "    return False\n"}]), encoding="utf-8")
    return root, target, original, catalogue


def test_the_in_tree_campaign_swaps_and_restores_the_file_it_mutates(tmp_path, monkeypatch):
    """The driver, not the helper. `write_atomic` is covered directly above,
    and both of its call sites live in a loop nothing exercised — running the
    real one means running the whole suite once per mutant, so the campaign
    itself was the untested part, and the whole-suite check said so by leaving
    both call sites alive.

    So the loop is run for real against a trivial "suite" and a one-entry
    catalogue in a temp root: the file must be swapped rather than rewritten in
    place, and put back byte for byte afterwards.
    """
    root, target, original, catalogue = _fake_repo(tmp_path)
    swapped = {}
    real_write = pin_check.write_atomic

    def spy(path, text):
        swapped.setdefault(str(path), []).append(pathlib.Path(path).stat().st_ino)
        return real_write(path, text)

    monkeypatch.setattr(pin_check, "ROOT", root)
    monkeypatch.setattr(pin_check, "CATALOGUE", catalogue)
    monkeypatch.setattr(pin_check, "SUITE", [sys.executable, "-c", "pass"])   # a green "suite"
    monkeypatch.setattr(pin_check, "write_atomic", spy)

    rc = pin_check.main(["--in-tree"])
    assert rc == 1, "a green suite means the mutant survived, which is a failing run"
    assert target.read_text(encoding="utf-8") == original, "the tree was left mutated"
    inodes = swapped.get(str(target), [])
    assert len(inodes) == 2, f"expected an atomic apply and an atomic restore, saw {inodes}"
    assert not list(root.rglob("*.pin_check.tmp")), "a temp file outlived the swap"


def test_the_default_campaign_never_touches_the_tree(tmp_path, monkeypatch):
    """Run 14's runner, adopted: the mutant lands in a scratch copy of the
    tree and the real file is not written at all — not swapped, not restored,
    not read while mutated. The copy is what gets measured, and it is gone
    afterwards. Each suite ran with a temp directory of its own beside the copy,
    and that is gone as soon as the suite is."""
    root, target, original, catalogue = _fake_repo(tmp_path)
    seen = tmp_path / "suite-temp-dirs.txt"
    inode = target.stat().st_ino
    written, copies = {}, []
    real_write, real_copy = pin_check.write_atomic, pin_check.scratch_copy

    def spy(path, text):
        written.setdefault(str(path), []).append(text)
        return real_write(path, text)

    def remember(r):
        copies.append(real_copy(r))
        return copies[-1]

    monkeypatch.setattr(pin_check, "ROOT", root)
    monkeypatch.setattr(pin_check, "CATALOGUE", catalogue)
    monkeypatch.setattr(pin_check, "SUITE", [sys.executable, "-c", RECORD_TEMP, str(seen)])  # green
    monkeypatch.setattr(pin_check, "write_atomic", spy)
    monkeypatch.setattr(pin_check, "scratch_copy", remember)
    # Inside the scratch the import must resolve to the scratch; the fake repo
    # has no package to import, so the check is stood in for by the answer it
    # would give on a good copy.
    monkeypatch.setattr(pin_check, "runs_its_own_code", lambda scratch, env: None)

    rc = pin_check.main([])
    assert rc == 1, "a green suite means the mutant survived, which is a failing run"
    assert str(target) not in written, "the real file was written"
    assert target.stat().st_ino == inode and target.read_text(encoding="utf-8") == original
    assert len(copies) == 1
    scratch_target = str(copies[0] / "pkg" / "rule.py")
    assert [t.count("False") for t in written.get(scratch_target, [])] == [1, 0], (
        "expected the mutant applied to the copy, then the copy put back")
    assert not (root / ".pin_check.lock").exists(), "the scratch mode needs no tree lock"
    temps = [Path(t) for t in seen.read_text(encoding="utf-8").split()]
    assert len(temps) == 2, temps                        # the control and the one mutant
    assert all(t.parent == copies[0].parent / "tmp" for t in temps), temps
    assert not any(t.exists() for t in temps), "a suite's temp directory outlived it"


def test_a_scratch_that_runs_the_original_checkout_is_refused(tmp_path, monkeypatch, capsys):
    """The instrument control run 9 wrote a lesson about: a re-injection in a
    scratch copy that measured the original checkout, because the editable
    install outranked the copy. A copy that cannot prove it runs its own code
    produces no number at all — not a control, not a mutant.

    The suite here is GREEN on purpose: a red one would make `main` return 1
    for the wrong reason and the refusal could be deleted unnoticed (it was —
    the first version of this test let mutant G5 survive)."""
    root, target, original, catalogue = _fake_repo(tmp_path)
    monkeypatch.setattr(pin_check, "ROOT", root)
    monkeypatch.setattr(pin_check, "CATALOGUE", catalogue)
    monkeypatch.setattr(pin_check, "SUITE", [sys.executable, "-c", "pass"])   # green
    monkeypatch.setattr(pin_check, "IMPORT_CHECK",
                        [sys.executable, "-c", f"print({str(target)!r})"])   # resolves OUTSIDE
    rc = pin_check.main([])
    out, err = capsys.readouterr()
    assert rc == 1
    assert "ISOLATION FAILED" in err and str(target) in err, err
    assert "control:" not in out and "SURVIVED" not in out, (
        "the suite ran against a copy that had not proved itself")
    assert target.read_text(encoding="utf-8") == original


def test_runs_its_own_code_reads_the_resolved_path(tmp_path, monkeypatch):
    inside = tmp_path / "scratch" / "src" / "verdict_mcp" / "__init__.py"
    inside.parent.mkdir(parents=True)
    inside.write_text("", encoding="utf-8")
    scratch = tmp_path / "scratch"
    monkeypatch.setattr(pin_check, "IMPORT_CHECK", [sys.executable, "-c", f"print({str(inside)!r})"])
    assert pin_check.runs_its_own_code(scratch, dict(os.environ)) is None
    outside = tmp_path / "elsewhere" / "verdict_mcp" / "__init__.py"
    monkeypatch.setattr(pin_check, "IMPORT_CHECK", [sys.executable, "-c", f"print({str(outside)!r})"])
    assert pin_check.runs_its_own_code(scratch, dict(os.environ)) == str(outside)


def test_the_scratch_copy_is_the_working_tree_not_the_last_commit(tmp_path):
    """`git archive HEAD` would snapshot the commit; the mutants a maintainer
    runs before committing must see the edits in hand. Tracked, modified and
    new files come along; ignored ones stay behind."""
    import subprocess
    repo = tmp_path / "repo"
    repo.mkdir()
    subprocess.run(["git", "init", "-q", "-b", "main", str(repo)], check=True)
    (repo / "tracked.py").write_text("v1\n", encoding="utf-8")
    (repo / ".gitignore").write_text(".venv/\n", encoding="utf-8")
    subprocess.run(["git", "-C", str(repo), "add", "-A"], check=True)
    subprocess.run(["git", "-C", str(repo), "-c", "user.name=t", "-c", "user.email=t@t",
                    "commit", "-q", "-m", "one"], check=True)
    (repo / "tracked.py").write_text("v2 — edited, not committed\n", encoding="utf-8")
    (repo / "new.py").write_text("untracked but not ignored\n", encoding="utf-8")
    (repo / ".venv").mkdir()
    (repo / ".venv" / "big").write_text("ignored\n", encoding="utf-8")
    scratch = pin_check.scratch_copy(repo)
    try:
        assert (scratch / "tracked.py").read_text(encoding="utf-8").startswith("v2")
        assert (scratch / "new.py").is_file()
        assert not (scratch / ".venv").exists()
        # A repository of its own — code that lists files as git sees them runs in it (the
        # control went red on 2026-09-18 without one) — holding the tree in hand, not the
        # original's history.
        def git(*args):
            return subprocess.run(["git", "-C", str(scratch), *args], capture_output=True,
                                  text=True).stdout.split("\n")
        assert [x for x in git("log", "--format=%s") if x] == ["pin_check scratch"]
        assert sorted(x for x in git("ls-files") if x) == [".gitignore", "new.py", "tracked.py"]
    finally:
        import shutil
        shutil.rmtree(pin_check.scratch_base(scratch), ignore_errors=True)
