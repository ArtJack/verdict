#!/usr/bin/env python3
"""verdict-gate — exit-code release gate over Verdict QA state. Stdlib only.

Reads the state file the Verdict agent maintains and turns it into a CI
decision. Runs as an installed console script (`verdict-gate`) or as a bare
script (`python3 src/verdict_mcp/gate.py`) with zero installs — the GitHub
Action's gate mode relies on the latter, so this module must never import
`mcp` or anything else outside the standard library.

Exit codes — distinct on purpose; "the tester never ran" must not look like
"the tester said no":

  0  pass — or "pass with risks" under the default --fail-on fail
  1  fail — or "pass with risks" when --fail-on risks
  2  usage error (argparse convention)
  3  blocked — the tester ran and could not verify
  4  no state / unreadable state — the tester never ran
  5  stale state — --max-age-hours exceeded, run_number below
     --min-run-number, or the code has moved past what was tested
     (--max-commits-behind)
  6  hand-written state — --require-harness set and the run did not go
     through verdict-facts / verdict-finalize

The stale check exists to close the loop race: capture run_number before
launching the QA run, then gate with --min-run-number <n+1> — a run that died
without writing state can no longer launder the previous verdict.

--max-commits-behind closes the other half. A verdict ages in commits as well
as in hours, and this repository's own state once carried a `pass with risks`
whose three open Majors had all been fixed and merged. Gating a merge on a
verdict measured against code that has since moved is a false green at the
most expensive moment there is. Opt-in, like the other two staleness flags,
and deliberately silent when the distance cannot be measured — a gate that
fails on a shallow clone is a gate people route around.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

try:
    from .project_key import derive_key
    from .questions import facts_view as questions_view
    from .dupes import describe as describe_related, load_related
    from .replay import (LOOKS_FIXED, STILL_BROKEN, load_backfill, load_replays, repro_of, same_repro,
                         wants_replay)
    from .state import (code_drift, fix_claims, fold_accepted, harness_signals, home, is_open, is_path_like,
                        known_projects, load_accepted, load_chain_anchor, load_runs, load_state,
                        missing_durable, norm_status, order_findings, parse_timestamp, repo_for_root,
                        resolve_root, verify_chain)
    from .tree_state import notes as tree_notes
    from . import clock, gate_outcome, record_folder
except ImportError:  # executed as a bare script (GitHub Action gate mode)
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import clock
    import gate_outcome
    import record_folder
    from project_key import derive_key
    from tree_state import notes as tree_notes
    from questions import facts_view as questions_view
    from dupes import describe as describe_related, load_related
    from replay import (LOOKS_FIXED, STILL_BROKEN, load_backfill, load_replays, repro_of, same_repro,
                        wants_replay)
    from state import (code_drift, fix_claims, fold_accepted, harness_signals, home, is_open, is_path_like,
                       known_projects, load_accepted, load_chain_anchor, load_runs, load_state,
                       missing_durable, norm_status, order_findings, parse_timestamp, repo_for_root,
                       resolve_root, verify_chain)

MARKER = "<!-- verdict-gate -->"


def _resolve_project(arg):
    if arg and not is_path_like(arg):
        return arg, arg
    if not arg and (given := record_folder.told(".")):
        return str(given), f"the record of the verdict-run that started this session, {given}"
    # `verdict-gate .` in solo mode: a path with no state under it names the
    # checkout, not a key — the same trap the runner had, and the same reading.
    _, project, folder = record_folder.named(arg or ".")
    if is_path_like(project):
        # As it was typed, where that finds it: the answer is posted in a pull request, and a full
        # path is somebody's machine.
        there = Path(arg or ".").expanduser().resolve()
        return (arg or "." if folder in (there, there / ".qa") else project,
                arg or "team-mode .qa/ in the working directory")
    key, source = derive_key(arg or ".")
    source = source if key == project else "a profile that names this repository"
    return project, f"solo key {project!r} (from {source}" + (f", for path {arg!r})" if arg else ")")


def _of_another(arg, project) -> dict | None:
    """The answer for a checkout whose folder name is the key of another project, or None: that one's verdict
    says nothing about this code."""
    if is_path_like(project) or (arg and not is_path_like(arg)) \
            or not record_folder.anothers(arg or ".", home() / project):
        return None
    return {"exit_code": 4, "verdict": None, "project": project, "known_projects": known_projects(),
            "reason": f"no Verdict state found for this project: `{project}` is the record of another one, whose "
                      "folder has the same name"}


# What a person can act on. A standing verdict is not news, however bad: Sales stood at `fail`
# for 18 runs on two items that wait on a person — a decision and one production command — and
# the nightly, which pages only when a night itself breaks, said nothing for weeks. It would have
# said nothing about a new regression either: both nights exit 1 (trace 2026-10-15, wave 3).
NEWS_SEVERITIES = ("Blocker", "Critical", "Major")
_FINDING_NO = re.compile(r"F-(\d+)")


def _finding_no(text):
    """`SALES-F-096`, `F-096` and a blocker line starting "F-096 (Critical/P1) —" are one finding."""
    m = _FINDING_NO.search(str(text or ""))
    return int(m.group(1)) if m else None


def news_of(state, findings, rows, parked, claims=None) -> dict:
    """What the last run changed: the verdict against the run before it, findings at Major or
    worse that are new, came back, or were resolved, the gates that ended otherwise than in the
    run before — and the release blockers split into the ones a parked question has handed to a
    person and the rest. `any` is the one bit a scheduler pages on."""
    run = state.get("run_number") or 0
    prev = next((r for r in reversed(rows) if (r.get("run_number") or 0) < run), None)
    was = prev.get("verdict") if prev else None

    def brief(f):
        return {"id": f.get("id"), "severity": f.get("severity"), "delta": f.get("delta"),
                "title": f.get("title")}

    def came_back(f):           # new, back, or worse than the risk somebody accepted
        return f.get("delta") in ("NEW", "REGRESSED") \
            or (f.get("accepted_outgrown") or {}).get("at_run") == run

    serious = [f for f in findings if f.get("severity") in NEWS_SEVERITIES]
    new = [brief(f) for f in serious if is_open(f) and came_back(f)]
    resolved = [brief(f) for f in serious if f.get("delta") == "RESOLVED"]
    asked = {}
    for q in parked or []:
        asked.setdefault(_finding_no(q.get("finding")), []).append(q.get("id"))
    waiting, blockers = [], []
    for line in state.get("release_blockers") or []:
        no = _finding_no(line)
        head = str(line).split(" — ", 1)[0].strip()
        if no is not None and no in asked:
            waiting.append({"blocker": head, "questions": asked[no]})
        else:
            blockers.append({"blocker": head})
    changed = was is not None and was != state.get("verdict")
    gates = gate_outcome.news((state.get("last_run") or {}).get("gates_before"), state.get("gates"))
    return {"any": bool(new or resolved or changed or gates), "verdict_was": was, "new": new,
            "gates": gates, "gates_not_green": gate_outcome.failing(state.get("gates") or {}),
            "resolved": resolved, "blockers_waiting_on_a_person": waiting, "blockers": blockers,
            "fix_claimed": list(claims or [])}


def news_line(r) -> str:
    """One line for a log or a notification: what changed, or that nothing did."""
    news = r.get("news")
    if not news:
        return ""
    if news["any"]:
        parts = []
        if news.get("verdict_was") is not None and news["verdict_was"] != r.get("verdict"):
            parts.append(f"verdict {news['verdict_was']!r} → {r.get('verdict')!r}")
        parts += news.get("gates") or []
        if news["new"]:
            parts.append(f"{len(news['new'])} new at Major or worse: " + ", ".join(
                f"{f['id']} ({f['severity']}, {f['delta']})" for f in news["new"][:4])
                + (" …" if len(news["new"]) > 4 else ""))
        if news["resolved"]:
            parts.append(f"{len(news['resolved'])} resolved: " + ", ".join(
                str(f["id"]) for f in news["resolved"][:4]) + (" …" if len(news["resolved"]) > 4 else ""))
        return "news — " + "; ".join(parts)
    held = []
    if news.get("gates_not_green"):
        held.append("still not green: " + "; ".join(news["gates_not_green"][:3]))
    if news["blockers_waiting_on_a_person"]:
        held.append("waiting on a person: " + ", ".join(
            f"{b['blocker']} ({', '.join(map(str, b['questions']))})"
            for b in news["blockers_waiting_on_a_person"]))
    if news["blockers"]:
        held.append("blockers: " + ", ".join(b["blocker"] for b in news["blockers"]))
    if news.get("fix_claimed"):
        claimed = news["fix_claimed"]
        held.append("a commit names as fixed, no run has verified: " + ", ".join(
            f"{c['id']} ({c['commit']})" for c in claimed[:5])
            + (f" and {len(claimed) - 5} more" if len(claimed) > 5 else ""))
    return (f"no news — the verdict stands at {r.get('verdict')!r}"
            + (" · " + " · ".join(held) if held else ""))


def evaluate(project, fail_on, max_age_hours, min_run_number, now=None,
             require_harness=False, max_commits_behind=None):
    """Pure gate decision → a dict with exit_code, reason, and the state facts."""
    state, err = load_state(project)
    if err:
        older = record_folder.older(record_folder.named(project)[2]) if is_path_like(project) else None
        return {"exit_code": 4, "verdict": None, "reason": ". ".join(filter(None, (err["error"], older))),
                "known_projects": err.get("known_projects", []), "project": project}
    verdict = state.get("verdict")
    last = state.get("last_run") or {}
    # The maintainer's ledger, applied to a copy: the signed history row is
    # re-derived from `state` itself further down, and folding in place would
    # break the chain this gate is about to verify.
    folded = fold_accepted(state.get("findings", []), load_accepted(state.get("_qa_root") or "."))
    out = {
        "project": state.get("project", project),
        "verdict": verdict,
        "run_number": state.get("run_number"),
        "run_type": state.get("run_type"),
        "last_run_utc": last.get("timestamp_utc"),
        "sha_range": last.get("sha_range"),
        "git_sha": last.get("git_sha"),
        # What the commit alone does not say about the code behind the verdict (`tree_state.py`).
        **{key: last[key] for key in ("uncommitted", "changed_during_run") if last.get(key)},
        "report": last.get("report"),
        "release_blockers": state.get("release_blockers", []),
        "not_tested": state.get("not_tested", []),
        "findings_open": order_findings([f for f in folded if is_open(f)]),
        "accepted_risks": sum(1 for f in folded if norm_status(f.get("status")) == "accepted"),
    }
    # The questions the tester parked for a person, read from the ledger the
    # way the banner and the report read it — pushed to the maintainer on
    # every surface that reaches them, never mailed.
    qv = questions_view(state.get("_qa_root") or ".", clock.today())
    if qv and qv.get("parked"):
        out["questions_parked"] = [{"id": q["id"], "question": q.get("question"),
                                    "finding": q.get("finding"), "age_days": q.get("age_days")}
                                   for q in qv["parked"]]
    rows, _ = load_runs(state.get("_qa_root") or ".")
    out["fix_claims"] = fix_claims(repo_for_root(resolve_root(project)), last.get("git_sha"),
                                   folded)
    out["news"] = news_of(state, folded, rows, (qv or {}).get("parked"), out["fix_claims"])
    _replay_overlay(out, state.get("_qa_root") or ".", str(last.get("git_sha") or ""))
    _tracker_overlay(out, state.get("_qa_root") or ".")
    _backfill_overlay(out, state.get("_qa_root") or ".")
    if verdict not in ("pass", "pass with risks", "blocked", "fail"):
        out.update(exit_code=4, reason=f"state has no usable verdict: {verdict!r}")
        return out
    if min_run_number is not None and (state.get("run_number") or 0) < min_run_number:
        out.update(exit_code=5, reason=(
            f"stale: run_number {state.get('run_number')} < required {min_run_number} "
            "— the expected QA run never wrote state"))
        return out
    if max_age_hours is not None:
        ts = parse_timestamp(str(last.get("timestamp_utc") or ""))
        now = now or clock.now()
        if ts is None or (now - ts).total_seconds() > max_age_hours * 3600:
            out.update(exit_code=5, reason=(
                f"stale: last run at {last.get('timestamp_utc')!r} is older than "
                f"{max_age_hours}h (or unparseable)"))
            return out
    # Drift is measured on every run and gated only on request. Tying the
    # measurement to `--max-commits-behind` meant a gate invoked without the
    # flag could not say the verdict describes a different commit — and the PR
    # comment, the one surface an outside reader actually sees, is exactly the
    # invocation that runs without it. This repository's own comment advertised
    # three long-fixed Majors as `NEW · 0d` with nothing marking the state as
    # measured elsewhere, while the SessionStart banner, computing the same
    # drift unconditionally, said so plainly. Reporting welded to enforcing goes
    # silent the moment enforcing is off, which is the same shape as a check
    # that cannot fire: what the reader sees is a clean, current-looking report.
    # Recorded unconditionally, including `unknown`: a JSON consumer that sees
    # the key can tell "we looked and could not tell" from "we never looked",
    # and those are different facts. Whether any of it is worth *saying* is one
    # decision, made once, in `_drift_note` — which stays silent on `unknown`,
    # because a staleness note nobody can act on costs the real one its
    # credibility.
    drift = out["code_drift"] = code_drift(
        repo_for_root(resolve_root(project)), last.get("git_sha"))
    if max_commits_behind is not None:
        if drift["status"] in ("diverged", "absent"):
            out.update(exit_code=5, reason=(
                "stale: the tested commit is not in this branch's history — the "
                "stored verdict describes code this checkout never had"
                + (" (and this complete clone does not contain the commit at all)"
                   if drift["status"] == "absent" else "")))
            return out
        if drift["status"] == "behind" and drift["commits"] > max_commits_behind:
            out.update(exit_code=5, reason=(
                f"stale: measured {drift['commits']} commits ago, limit is "
                f"{max_commits_behind} — the code has moved past what was tested"))
            return out

    # A state whose recorded verdict contradicts its own recorded findings is
    # not a verdict, it is a contradiction, and serving it green is how a
    # false pass reaches a merge. §10 is the arbiter: an open Blocker admits
    # no verdict but `fail`, and an open Critical caps at `pass with risks`.
    # The gate does not re-adjudicate — it refuses to launder.
    blockers = [f.get("id") for f in out["findings_open"]
                if f.get("severity") == "Blocker"]
    criticals = [f.get("id") for f in out["findings_open"]
                 if f.get("severity") == "Critical"]
    if blockers and verdict != "fail":
        out.update(exit_code=1, reason=(
            f"the recorded verdict {verdict!r} stands over open Blocker(s) "
            f"{', '.join(str(b) for b in blockers)} — §10 admits no verdict but `fail` "
            "over an open Blocker, so this state contradicts itself"))
        return out
    if criticals and verdict == "pass":
        out.update(exit_code=1, reason=(
            f"the recorded verdict is `pass` over open Critical(s) "
            f"{', '.join(str(c) for c in criticals)} — §10 caps that at `pass with risks`, "
            "so this state contradicts itself"))
        return out

    if require_harness:
        signals = harness_signals(state, state.get("_qa_root"))
        # Only the durable traces decide. A team-mode `.qa/` checked out fresh
        # has no facts.json or judgment.json — they are per-run scratch — and
        # refusing over their absence would fail the exact deployment this
        # check exists for.
        # An unsigned history is not a failure — every project is unsigned until
        # its next harness run, and failing them all would be a migration by
        # ambush. It is said out loud, because a project that silently cannot be
        # protected looks exactly like one that is.
        root = state.get("_qa_root") or "."
        rows, _ = load_runs(root)
        if verify_chain(rows, load_chain_anchor(root))["status"] == "unchained":
            out["chain"] = "unchained"
        missing = missing_durable(signals)
        if missing:
            out.update(exit_code=6, harness=signals, reason=(
                "hand-written state: this run did not go through verdict-facts → "
                "judgment.json → verdict-finalize (" + ", ".join(missing) + "). "
                "Everything the harness measures was composed instead of measured"))
            return out
        out["harness"] = signals
    if verdict == "blocked":
        out.update(exit_code=3, reason="blocked: the tester could not verify")
    elif verdict == "fail":
        out.update(exit_code=1, reason="fail")
    elif verdict == "pass with risks":
        if fail_on == "risks":
            out.update(exit_code=1, reason="pass with risks, and --fail-on risks is set")
        else:
            out.update(exit_code=0, reason="pass with risks (accepted under --fail-on fail)")
    else:
        out.update(exit_code=0, reason="pass")
    return out


def _drift_note(r):
    """One line saying the verdict describes different code, or nothing at all.

    Shared by the text and comment renderers so the two surfaces cannot drift
    apart — the failure being fixed here was precisely one surface knowing
    something the other could not say.
    """
    drift = r.get("code_drift") or {}
    if drift.get("status") == "absent":
        return ("measured on a commit this repository does not contain — this verdict "
                "describes code this checkout never had")
    if drift.get("status") == "diverged":
        return ("measured on a commit that is not in this branch's history — this "
                "verdict describes different code")
    if drift.get("status") == "behind" and drift.get("commits"):
        n = drift["commits"]
        return (f"measured {n} commit{'s' if n != 1 else ''} ago — the code has moved "
                "since this verdict was written")
    return None


_REPLAY_RESULTS = ("reproduced", "not reproduced", "could not run")
_REPLAY_MARK = {"reproduced": "✓ reproduced", "not reproduced": "✗ NOT reproduced",
                "could not run": "? could not run"}


def _of_its_proof(row, finding: dict) -> bool:
    """Whether a reading is of the proof the finding has now. An id outlives its proof: a correction may file
    another finding under it (2026-12-25). A row from before 0.97.0 does not say what it asked."""
    asked = repro_of(finding)
    return bool(row and asked) and ("repro" not in row or same_repro(
        {"command": asked["command"], "expect": asked.get("expect")},
        {"command": row["repro"], "expect": row.get("expect")}))


def _elsewhere(replay, gated: str) -> bool:
    """Whether this reading was taken on a commit other than the one the verdict is about."""
    sha = (replay.get("checkout") or replay.get("head_sha")) if isinstance(replay, dict) else None
    return bool(sha and gated and sha != gated)


def _replay_overlay(out, qa_root, gated: str = "") -> None:
    """The latest `verdict-replay` result per open finding, from the sidecar ledger: a mark on
    the row and a tally for the reader. A record nobody replayed shows nothing — the nag for a
    missing `repro` block is finalize's, said once, at the run. A reading of another commit
    than the `gated` one is marked as that and counted nowhere: run from main, the replay of a
    branch's finding said "NOT reproduced" about code the verdict never saw."""
    latest = load_replays(qa_root)
    if not latest:
        return
    tally = {k: [] for k in _REPLAY_RESULTS}
    rows = []
    for f in out["findings_open"]:
        r = latest.get(str(f.get("id")))
        r = r if _of_its_proof(r, f) else None
        if r and _elsewhere(r, gated):
            f = dict(f, replay={"result": None, "at": r.get("at"), "checkout": r["checkout"],
                                "elsewhere": True})
        elif r and r.get("result") in tally:
            f = dict(f, replay={"result": r["result"], "at": r.get("at"),
                                "checkout": r.get("checkout"), "isolated": r.get("isolated", True)})
            tally[r["result"]].append(str(f.get("id")))
        rows.append(f)
    out["findings_open"] = rows
    out["replays"] = {
        "reproduced": tally["reproduced"],
        "not_reproduced": tally["not reproduced"],
        "could_not_run": tally["could not run"],
        "not_isolated": [str(f.get("id")) for f in rows
                         if f.get("replay") and not f["replay"].get("isolated", True)],
        "unreplayed_proven": [str(f.get("id")) for f in rows
                              if wants_replay(f) and f.get("confidence") == "proven"
                              and _replay_result(f.get("replay")) not in _REPLAY_RESULTS],
    }


def _replay_result(replay) -> str | None:
    """What a finding's replay measured at HEAD. A sidecar row says `result`; finalize's own
    stamp on the finding says `at_head`, and the stamp is all a row of state carries when no
    sidecar row was written for it — the replay step was refused or ran out of budget, or no
    checkout could be made (`unavailable`)."""
    if not isinstance(replay, dict):
        return None
    return replay.get("result") or replay.get("at_head")


def _replay_mark(replay: dict) -> str:
    """The mark on a finding's row. Read `result` alone, a stamp with no sidecar row behind it
    took the text output down with `KeyError: 'result'` (second-brain run 16, 2026-11-21, sb 261):
    the record was there, `--format json` read it, the default format could not."""
    if replay.get("elsewhere"):
        return f"? replayed at {str(replay.get('checkout'))[:7]}, not the gated commit"
    result = _replay_result(replay)
    mark = _REPLAY_MARK.get(result) or ("? not measured" if result in (None, "unavailable")
                                        else f"? {result}")
    return mark + ("" if replay.get("isolated", True) else ", NOT isolated")


def _tracker_overlay(out, qa_root) -> None:
    """The latest `verdict-dupes` row per open finding: its first related tracker item on the
    row, and one line naming the lead for each searched finding. A lead, never a resolution."""
    latest = load_related(qa_root)
    if not latest:
        return
    rows, leads = [], []
    for f in out["findings_open"]:
        r = latest.get(str(f.get("id")))
        if r and r.get("queries"):
            items = [i for i in r.get("items") or [] if isinstance(i, dict) and i.get("number")][:3]
            f = dict(f, related=[{k: i.get(k) for k in ("number", "title", "state", "kind", "url")}
                                 for i in items])
            leads.append((str(f.get("id")), items[0] if items else None))
        rows.append(f)
    out["findings_open"] = rows
    out["tracker"] = {
        "searched": [fid for fid, _ in leads],
        "leads": {fid: describe_related(it) for fid, it in leads if it},
        "open_prs": [fid for fid, it in leads if it and it.get("kind") == "pr" and it.get("state") == "open"],
    }


def _backfill_overlay(out, qa_root) -> None:
    """What `verdict-backfill` said about open findings: the ones whose drafted repro reproduces
    at the commit they were anchored on and not at HEAD, and the ones whose proof the next run
    attaches. A lead for a run with judgment, never a resolution."""
    rows = load_backfill(qa_root)
    fixed, pending = [], []
    for f in out["findings_open"]:
        verdict = str((rows.get(str(f.get("id"))) or {}).get("verdict") or "")
        if verdict.startswith(LOOKS_FIXED) or f.get("fix_suspected"):
            fixed.append(str(f.get("id")))
        elif verdict.startswith(STILL_BROKEN) and not f.get("repro"):
            pending.append(str(f.get("id")))
    if fixed or pending:
        out["backfill"] = {"looks_fixed": fixed, "proof_pending": pending}


def backfill_line(r) -> str:
    """One line on what verdict-backfill measured, or '' when it said nothing about open findings."""
    b = r.get("backfill")
    if not b:
        return ""
    parts = []
    if b["looks_fixed"]:
        parts.append(f"{len(b['looks_fixed'])} open finding(s) look fixed since the commit they were "
                     f"anchored on ({', '.join(b['looks_fixed'])}) — said, not resolved: read each, "
                     "then resolve or keep it")
    if b["proof_pending"]:
        parts.append(f"{len(b['proof_pending'])} still broken, repro attached at the next run "
                     f"({', '.join(b['proof_pending'])})")
    return "backfill: " + " · ".join(parts)


def tracker_line(r) -> str:
    """One line on what the tracker holds, or '' when no finding was ever searched."""
    t = r.get("tracker")
    if not t or not t.get("searched"):
        return ""
    parts = [f"{fid} ↔ {t['leads'][fid]}" if fid in t["leads"] else f"{fid}: nothing related"
             for fid in t["searched"]]
    shown = parts[:6]
    return ("tracker: " + " · ".join(shown) + (f" · and {len(parts) - 6} more" if len(parts) > 6 else "")
            + (f" — {len(t['open_prs'])} led by an OPEN PR: read it before reporting" if t["open_prs"] else ""))


def replay_line(r) -> str:
    """One line on what a fresh checkout said, or '' when no finding was ever replayed."""
    t = r.get("replays")
    if not t:
        return ""
    parts = [f"{len(t['reproduced'])} reproduced on a fresh checkout"]
    if t["not_reproduced"]:
        parts.append(f"{len(t['not_reproduced'])} NOT reproduced ({', '.join(t['not_reproduced'])})")
    if t["could_not_run"]:
        parts.append(f"{len(t['could_not_run'])} could not run ({', '.join(t['could_not_run'])})")
    if t.get("not_isolated"):
        parts.append(f"{len(t['not_isolated'])} NOT isolated ({', '.join(t['not_isolated'])})")
    if t["unreplayed_proven"]:
        parts.append(f"{len(t['unreplayed_proven'])} proven Major+ never replayed")
    return "replay: " + " · ".join(parts)


def _fmt_text(r, n):
    lines = [f"VERDICT: {r.get('verdict') or 'no state'} → exit {r['exit_code']} ({r['reason']})"]
    if r.get("run_number") is not None:
        lines.append(f"run {r['run_number']} ({r.get('run_type')}) · {r.get('last_run_utc')} · {r.get('sha_range')}")
    if note := _drift_note(r):
        lines.append(note)
    lines += tree_notes(r)
    if line := news_line(r):
        lines.append(line)
    if r.get("release_blockers"):
        lines.append("release blockers: " + ", ".join(map(str, r["release_blockers"])))
    if r.get("accepted_risks"):
        lines.append(f"accepted risks: {r['accepted_risks']} (the maintainer's decision, "
                     "recorded with verdict-accept — out of the open list; out of the verdict "
                     "from the next run)")
    if line := replay_line(r):
        lines.append(line)
    if line := tracker_line(r):
        lines.append(line)
    if line := backfill_line(r):
        lines.append(line)
    for f in (r.get("findings_open") or [])[:n]:
        lines.append(f"  {f.get('delta', '?'):<10} {f.get('id')} "
                     f"{f.get('severity')}/{f.get('priority')} {f.get('title', '')}"
                     + (f" · replay {_replay_mark(f['replay'])}" if f.get("replay") else "")
                     + (f" · tracker {describe_related(f['related'][0])}" if f.get("related") else ""))
    if r.get("questions_parked"):
        qs = r["questions_parked"]
        lines.append(f"needs human decision: {len(qs)} parked — "
                     + "; ".join(f"{q['id']}: {str(q.get('question') or '')[:90]}" for q in qs[:3])
                     + (f"; and {len(qs) - 3} more" if len(qs) > 3 else "")
                     + f" (answer with `verdict-answer {r.get('project')} <Q-id> --answer …`)")
    if r.get("not_tested"):
        lines.append("not tested: " + "; ".join(map(str, r["not_tested"])))
    if r.get("chain") == "unchained":
        lines.append("note: this run history is unsigned — one verdict-finalize run "
                     "signs it, after which a hand-edited state cannot pass")
    if r.get("report"):
        lines.append(f"report: {r['report']}")
    if r.get("known_projects"):
        lines.append("known projects: " + ", ".join(r["known_projects"]))
    return "\n".join(lines)


def _fmt_comment(r, n):
    v = r.get("verdict") or "no state"
    head = [MARKER,
            f"## Verdict: **{v}** — {r.get('project')} "
            f"(run {r.get('run_number')}, {r.get('run_type')})",
            "", f"_{r['reason']}_", ""]
    # Above the findings table, not below it: every row beneath this line has to
    # be read differently once you know the verdict was measured elsewhere, and
    # a note under the table arrives after the reader has already believed it.
    if note := _drift_note(r):
        head += ["> [!WARNING]", f"> Stale: {note}.", ""]
    for note in tree_notes(r):
        head += [f"> {note[0].upper()}{note[1:]}.", ""]
    if r.get("release_blockers"):
        head.append("**Release blockers:** " + ", ".join(map(str, r["release_blockers"])))
        head.append("")
    if r.get("accepted_risks"):
        head.append(f"**Accepted risks:** {r['accepted_risks']} — the maintainer's decision, "
                    "listed in the report")
        head.append("")
    if line := replay_line(r):
        head.append(f"**Replay:** {line[len('replay: '):]}")
        head.append("")
    if line := tracker_line(r):
        head.append(f"**Tracker:** {line[len('tracker: '):]}")
        head.append("")
    if line := backfill_line(r):
        head.append(f"**Backfill:** {line[len('backfill: '):]}")
        head.append("")
    rows = (r.get("findings_open") or [])[:n]
    if rows:
        head += ["| Δ | ID | Sev/Pri | Age | Finding |", "|---|---|---|---|---|"]
        for f in rows:
            title = str(f.get("title", "")).replace("|", "\\|")
            if f.get("replay"):
                title += f" · replay {_replay_mark(f['replay'])}"
            if f.get("related"):
                title += f" · tracker {describe_related(f['related'][0])}"
            head.append(
                f"| {f.get('delta', '')} | {f.get('id', '')} "
                f"| {f.get('severity', '')}/{f.get('priority', '')} "
                f"| {f.get('age_days', '')}d | {title} |")
        overflow = len(r.get("findings_open") or []) - len(rows)
        if overflow > 0:
            head.append(f"\n<sub>…and {overflow} more open findings — see the report.</sub>")
        head.append("")
    if r.get("questions_parked"):
        head.append(f"**Needs human decision ({len(r['questions_parked'])} parked):**")
        for q in r["questions_parked"][:5]:
            text = str(q.get("question") or "").replace("|", "\\|")
            head.append(f"- `{q['id']}` — {text}")
        head.append("")
    if r.get("not_tested"):
        head.append("**Not tested:** " + "; ".join(map(str, r["not_tested"])))
        head.append("")
    tail = [f"<sub>Report: `{r.get('report')}` · {r.get('sha_range')} · "
            f"last run {r.get('last_run_utc')} · gate exit {r['exit_code']}</sub>"]
    return "\n".join(head + tail)


_SARIF_LEVEL = {"Blocker": "error", "Critical": "error",
                "Major": "warning", "Minor": "note", "Trivial": "note"}
_EVIDENCE_LOC = re.compile(r"([\w./\\-]+\.[A-Za-z0-9_]+):(\d+)")


def _fmt_sarif(r):
    """SARIF 2.1.0 over the open findings — one result each, level mapped from
    severity, location parsed from the first file:line in the evidence. Feed it
    to github/codeql-action/upload-sarif and findings land in the Security tab."""
    results, rules = [], {}
    for f in r.get("findings_open") or []:
        fid = str(f.get("id") or "VERDICT-F-?")
        sev = str(f.get("severity") or "").strip().capitalize()
        if fid not in rules:
            rules[fid] = {
                "id": fid,
                "shortDescription": {"text": str(f.get("title") or fid)[:120]},
            }
        message = str(f.get("title") or fid)
        evidence = [str(e) for e in f.get("evidence") or []]
        if evidence:
            message += " — evidence: " + "; ".join(evidence)[:400]
        result = {
            "ruleId": fid,
            "level": _SARIF_LEVEL.get(sev, "warning"),
            "message": {"text": message},
        }
        for ev in evidence:
            m = _EVIDENCE_LOC.search(ev)
            if m:
                result["locations"] = [{
                    "physicalLocation": {
                        "artifactLocation": {"uri": m.group(1).replace("\\", "/")},
                        "region": {"startLine": int(m.group(2))},
                    }
                }]
                break
        results.append(result)
    return json.dumps({
        "$schema": "https://raw.githubusercontent.com/oasis-tcs/sarif-spec/master/Schemata/sarif-schema-2.1.0.json",
        "version": "2.1.0",
        "runs": [{
            "tool": {"driver": {
                "name": "verdict-gate",
                "informationUri": "https://github.com/ArtJack/verdict",
                "rules": list(rules.values()),
            }},
            "results": results,
        }],
    }, indent=2)


def _fmt_github_output(r):
    return "\n".join([
        f"verdict={r.get('verdict') or 'none'}",
        f"exit-code={r['exit_code']}",
        f"blockers={json.dumps(r.get('release_blockers', []))}",
        f"report-path={r.get('report') or ''}",
    ])


def main(argv=None) -> int:
    try:
        # The comment format contains Δ and · — Windows consoles default to a
        # legacy codepage that cannot encode them.
        sys.stdout.reconfigure(encoding="utf-8")
    except (AttributeError, OSError):
        pass
    ap = argparse.ArgumentParser(
        prog="verdict-gate",
        description="Exit-code release gate over Verdict QA state.",
        epilog="Exit codes: 0 gate passes · 1 verdict fails the gate · 2 usage "
               "· 3 blocked · 4 no state (tester never ran) · 5 stale state.")
    ap.add_argument("project", nargs="?", default=None,
                    help="project key or repo path; default: team .qa/ here, "
                         "else the solo key derived from this checkout")
    ap.add_argument("--fail-on", choices=("fail", "risks"), default="fail",
                    help="which verdicts fail the gate; 'risks' also fails "
                         "'pass with risks'. 'blocked' always exits 3.")
    ap.add_argument("--max-age-hours", type=float, default=None)
    ap.add_argument("--min-run-number", type=int, default=None)
    ap.add_argument("--max-commits-behind", type=int, default=None,
                    help="fail when the tested commit is more than N behind "
                         "HEAD, or not in its history at all")
    ap.add_argument("--require-harness", action="store_true",
                    help="exit 6 unless the state was produced by verdict-facts / "
                         "verdict-finalize rather than written by hand")
    ap.add_argument("--findings", type=int, default=10, metavar="N",
                    help="max findings rendered (default 10)")
    ap.add_argument("--format",
                    choices=("text", "json", "github-comment", "github-output", "sarif"),
                    default="text")
    args = ap.parse_args(argv)

    project, how = _resolve_project(args.project)
    result = _of_another(args.project, project) or evaluate(
        project, args.fail_on, args.max_age_hours, args.min_run_number,
        max_commits_behind=args.max_commits_behind, require_harness=args.require_harness)
    result["resolved_via"] = how

    if args.format == "json":
        print(json.dumps(result, indent=2))
    elif args.format == "github-comment":
        print(_fmt_comment(result, args.findings))
    elif args.format == "github-output":
        print(_fmt_github_output(result))
    elif args.format == "sarif":
        print(_fmt_sarif(result))
    else:
        print(_fmt_text(result, args.findings))
    return result["exit_code"]


if __name__ == "__main__":
    sys.exit(main())
