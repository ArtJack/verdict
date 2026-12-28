"""The project's environment: whether probes are off, plaintext env files, facts a run can
reuse, and the measurement step. Which interpreter its gate runs is in gate_python.py.

Split out of small.py by the structure pass (2026-11-15) as a pure move: every block below
is byte-identical to what it was there, and small.py imports back what its callers use.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

try:
    from .anchors import refs_in
    from .harness import _git, collect, split_hygiene
    from .run_marker import MARKER, own_retry, parse_time, sign, stake
    from .filed import archive_findings
    from .profile import assertion_gaps_from, risk_paths_from, sandbox_from, hygiene_filing_from
    from . import sandbox, clock
    from .state import norm_status
except ImportError:  # executed as a bare script
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import sandbox
    import clock
    from anchors import refs_in
    from harness import _git, collect, split_hygiene
    from run_marker import MARKER, own_retry, parse_time, sign, stake
    from filed import archive_findings
    from profile import assertion_gaps_from, risk_paths_from, sandbox_from, hygiene_filing_from
    from state import norm_status


# The name this engine signs its runs with, in `last_run.engine`, the run marker
# and the report's Judge line. A state that does not say who judged it reads the
# same whether an Opus session or an 8B model on the desk wrote it.
ENGINE = "verdict-local"


_PROBES_OFF = ("off", "false", "no")


def probes_off(config: dict, notes: list | None = None) -> bool:
    """The profile's `probes:` setting — `off`, `false` or `no` in any case switches the
    counterfactual off for the project, which is what a project whose public functions
    talk to live accounts sets (audit 2026-10-02, O-S-1 (4): Sales' share runners were
    among the modules the nightly asked the model to probe). Read the way `hygiene:` is:
    a value it cannot read leaves probes on and adds a note, because a typo must never
    pass for a setting that took."""
    value = config.get("probes")
    if isinstance(value, str):
        value = value.strip()
    if not value:
        return False
    if isinstance(value, str) and value.lower() in _PROBES_OFF:
        return True
    if isinstance(value, str) and value.lower() in ("on", "true", "yes"):
        return False
    if notes is not None:
        notes.append(f"probes: '{value}' is not understood — probes stay on")
    return False


def read_reference(path) -> dict | None:
    """Another root's `state.json`, opened to be READ.

    A branch run judges a throwaway QA root, which is what keeps it from writing
    over the project's real record — but it still wants to know which open
    findings the range touches, and that lives in the real state. So the file is
    read, once, here, and nothing downstream is ever handed the path: a function
    that cannot see a filename cannot open it for writing.
    """
    try:
        doc = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        print(f"verdict-local: --reference-state could not be read ({exc}); this range's "
              "relation to the project's open findings is unknown", file=sys.stderr)
        return None
    return doc if isinstance(doc, dict) else None


def touches_findings(reference: dict | None, changed) -> list:
    """Which open findings of the reference state cite a file this range touched."""
    paths = {str(c).replace("\\", "/") for c in changed or []}
    hit = []
    for f in (reference or {}).get("findings") or []:
        if not isinstance(f, dict) or norm_status(f.get("status")) != "open":
            continue
        cited = {str(a.get("path")).replace("\\", "/") for a in f.get("anchors") or []
                 if isinstance(a, dict) and a.get("path")}
        for ref, _line in refs_in([str(t) for t in (f.get("evidence") or [])]):
            cited.add(str(ref).replace("\\", "/"))
        if cited & paths:
            hit.append(str(f.get("id")))
    return hit


def read_json(path) -> dict | None:
    try:
        doc = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None
    return doc if isinstance(doc, dict) else None


# The one isolation fact this engine can measure for any project before it runs a gate: a
# plaintext `.env` at the checkout root. With one there, a test run may reach live services
# with real keys — ifta-agent's profile makes it "every stateful task is blocked". Until
# 2026-10-15 every local report said "Isolation check: pass" from a literal in this file.
_ENV_NOT_SECRET = (".example", ".sample", ".template", ".dist", ".tmpl", ".sops", ".enc",
                   ".age", ".gpg")


def plaintext_env_files(repo: Path) -> list:
    """`.env*` files at the checkout root that are neither examples nor encrypted."""
    try:
        names = sorted(p.name for p in repo.iterdir() if p.name.startswith(".env") and p.is_file())
    except OSError:
        return []
    return [n for n in names
            if "example" not in n.lower() and not n.lower().endswith(_ENV_NOT_SECRET)]


# How old a facts.json may be and still describe "this run". verdict-run's sweep attempt
# measures minutes before this engine starts; the window is facts_main's own
# `--reuse-max-age-min` default.
REUSE_MAX_AGE_MIN = 90.0


def reusable_facts(repo: Path, qa_root: Path) -> dict | None:
    """facts.json, when it was measured for this same HEAD within the reuse window — else None.

    verdict-run tries the model-free sweep first, and the sweep's `verdict-facts` has
    already run the gates, the coverage suite and the fix re-runs, written the id
    ledger and staked the run marker for this commit. Measuring again cost a Sales
    night a second full suite and a second coverage suite (about ten minutes, measured
    2026-10-15), and it read the ledger the first measurement had just rewritten: 36
    tests added on ifta-agent were reported as "+0 / −0", and the tests collected for
    the first time — the one selection that lets a fix's own new regression test
    resolve a finding by measurement — came back empty every drift night.
    """
    facts = read_json(qa_root / "facts.json")
    if not isinstance(facts, dict):
        return None
    if (facts.get("last_run") or {}).get("git_sha") != _git(["rev-parse", "HEAD"], repo):
        return None
    measured = parse_time(facts.get("measured_at"))
    if measured is None:
        return None
    age_min = (clock.now() - measured).total_seconds() / 60
    if age_min < 0 or age_min > REUSE_MAX_AGE_MIN:
        return None
    return facts


def measure(repo: Path, qa_root: Path, gates: list, config: dict, sha_range,
            profile_notes: list, reuse: bool = False) -> dict:
    """The deterministic half, with the whole profile behind it.

    0.88.0 called `collect` with the gate command and nothing else, so
    `test_one_cmd`, `test_ids_cmd` and `coverage_suite_cmd` never reached it: no
    fix could be verified, no id ledger was written, and diff coverage was
    permanently unavailable. Each of those is a measurement this engine's safety
    rules rest on — a resolution needs a verified fix, a carried citation needs
    the id ledger it is checked against, and the reading order needs the changed
    lines nothing executed. The housekeeping `facts_main` does comes with them:
    the run marker before the gates, last run's finding files moved aside, and
    the collected ids written down. So does the profile's `hygiene:` setting,
    which 0.91.0 read in `facts_main` alone: `hygiene: off` filed nothing there
    and everything here, on the engine that runs every night. And the junk rows
    leave the facts for their own file, as they do there, before `run` writes
    facts.json for the first time.
    """
    filing = hygiene_filing_from(config, profile_notes)
    reused = reusable_facts(repo, qa_root) if reuse else None
    if reused is not None:
        # The measurement is this run's own, taken by the sweep attempt a moment ago:
        # its marker, its archived findings, its ledger and its hygiene split all
        # stand. Only the engine's name is this one's to add.
        sign(reused, stake(qa_root, repo, (reused.get("last_run") or {}).get("git_sha"), engine=ENGINE))
        if profile_notes:
            reused["profile_notes"] = list(dict.fromkeys(
                list(reused.get("profile_notes") or []) + list(profile_notes)))
        reused["reused"] = {"measured_at": reused.get("measured_at"),
                            "why": "measured for this same HEAD by verdict-run's sweep "
                                   "attempt; the gates, coverage and fix re-runs were not "
                                   "run a second time, and the test-id delta is that "
                                   "measurement's"}
        reused.setdefault("last_run", {})["engine"] = ENGINE
        return reused
    abandoned = read_json(qa_root / MARKER)
    head = _git(["rev-parse", "HEAD"], repo)
    archived = archive_findings(qa_root, keep=own_retry(abandoned, head, engine=ENGINE),
                                unfinished=abandoned)
    marker = stake(qa_root, repo, head, archived, engine=ENGINE)
    # The assertion-gap census, as verdict-facts runs it (0.91.1): without it this engine's
    # reading order and hints had nothing to steer by — measured 2026-10-17, a local run whose
    # profile said `assertion_gaps: on` carried no census at all.
    gaps_on, gaps_budget = assertion_gaps_from(config, profile_notes)
    # The project's code runs in the box the profile sets (`sandbox.py`), here as in facts.
    sandbox.configure(sandbox.policy_from(sandbox_from(config, profile_notes), qa_root, profile_notes))
    facts = collect(repo, qa_root, gates, config.get("test_ids_cmd"), abandoned=abandoned,
                    test_one_cmd=config.get("test_one_cmd"),
                    coverage_suite_cmd=config.get("coverage_suite_cmd"), sha_range=sha_range,
                    hygiene_filing=filing, engine=ENGINE,
                    assertion_gaps=({"test_one_cmd": config.get("test_one_cmd"), "budget_s": gaps_budget,
                                     "globs": risk_paths_from(config, [])} if gaps_on else None))
    sign(facts, marker)
    facts.pop("_added_test_ids", None)
    ids = facts.pop("_test_ids", None)
    if ids is not None:
        (qa_root / "test-ids.txt").write_text("\n".join(ids) + "\n", encoding="utf-8")
    split_hygiene(facts, qa_root)
    if archived:
        facts["findings_archived"] = archived
    if profile_notes:
        facts["profile_notes"] = profile_notes
    facts["sandbox"] = sandbox.current().as_fact()
    facts.setdefault("last_run", {})["engine"] = ENGINE
    return facts
