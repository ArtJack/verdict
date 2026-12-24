"""What a run carries from the last one: replayed and fresh findings, the outcome stamped
on each, accepted risks folded in, the run's date, and the survivor and read-first
accounting.

Split out of harness.py by the structure pass (2026-11-15) as a pure move: every block below
is byte-identical to what it was there, and harness.py imports back what its callers use.
"""
from __future__ import annotations

import sys
from datetime import date, datetime, timezone
from pathlib import Path

try:
    from .refiled import keep_what_shows_it
    from .replay import major_first, model_written, same_repro
    from .replay_measure import measure_findings
    from .state import accepted_block, covers, is_open, norm_status, outgrown
    from . import clock, tree_state
    from .harness_common import _chosen
except ImportError:  # executed as a bare script
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import clock
    import tree_state
    from refiled import keep_what_shows_it
    from replay import major_first, model_written, same_repro
    from replay_measure import measure_findings
    from state import accepted_block, covers, is_open, norm_status, outgrown
    from harness_common import _chosen


DECIDED = ("confirmed", "refuted")


SEVERITIES_ASKED = ("Blocker", "Critical", "Major")


def _replay_fresh_findings(state: dict, facts: dict, qa_root: Path,
                           previous: dict | None = None, judgment: dict | None = None) -> list[str]:
    """Run the repro of every open finding this run filed - new, regressed, or carrying a repro
    the previous record lacked - on a fresh worktree at HEAD, Major+ first, stamp the reading,
    and name the Major+ ones filed `proven` that did not reproduce. A Minor's repro runs too
    (0.93.0) and its reading is stamped, but only a Major+ claim refuses the run: a capped run
    refused over a Minor near its cap would write no state at all. A repro the record already
    held, that verdict-facts did not reach under its cap, is stamped and refuses nothing: it is
    not this run's claim, and a night with no judge could not mend it. What this run claims is in
    `judgment`: a finding keeps the confidence it was first filed with, so one filed again as
    `probable`, as the refusal says to, was refused again."""
    repo_dir = facts.get("repo")
    repo = Path(repo_dir) if repo_dir and Path(repo_dir).is_dir() else None
    if repo is None:
        return []
    measured = facts.get("replay") if isinstance(facts.get("replay"), dict) else {}
    def unmeasured(f):
        rec = measured.get(str(f.get("id")))
        return not rec or not same_repro(f["repro"], rec)       # re-filed with a new repro
    fresh = major_first(f for f in state.get("findings") or []
                        if isinstance(f.get("repro"), dict) and unmeasured(f) and is_open(f)
                        and str(f["repro"].get("command") or "").strip())
    if not fresh:
        return []
    records, notes = measure_findings(repo, fresh, None, qa_root,
                                      str(facts.get("measured_at") or ""), refs=("HEAD",),
                                      source="finalize", tree=facts.get("tree"),
                                      head=str((facts.get("last_run") or {}).get("git_sha") or "HEAD"))
    for note in notes:
        print(f"verdict-finalize: {note}", file=sys.stderr)
    held = {str(f.get("id")): f.get("repro")
            for f in (previous or {}).get("findings") or [] if isinstance(f, dict)}
    claims = {str(f.get("id")): f.get("confidence")
              for f in (judgment or {}).get("findings") or [] if isinstance(f, dict)}
    problems, minor = [], []
    for f in fresh:
        fid = str(f.get("id"))
        rec = records.get(fid)
        if not rec:
            continue
        f["replay"] = rec
        # Stopped before its check, or ran and did not show the defect: either way this command
        # does not prove the finding, and its author is still here to mend it.
        missed = rec.get("at_head") == "not reproduced" or rec.get("stopped_early")
        claimed = claims.get(fid) or f.get("confidence")
        unproven = missed and claimed == "proven" and rec.get("isolated") is not False \
            and not same_repro(f["repro"], held.get(fid))
        asked = f.get("severity") in SEVERITIES_ASKED
        if not (unproven and asked) and (kept := keep_what_shows_it(f, rec, held.get(fid), measured.get(fid))):
            print(f"verdict-finalize: {kept}", file=sys.stderr)
        elif unproven:
            (problems if asked else minor).append(f"{fid}: {'; '.join(rec.get('checks_head') or [])}")
    if minor:
        print(f"verdict-finalize: {len(minor)} Minor-or-lower finding(s) filed `proven` did not reproduce "
              "on a fresh worktree at HEAD; the reading is on each, the run stands:\n  " + "\n  ".join(minor),
              file=sys.stderr)
    return problems


def measured_commit(facts: dict) -> str:
    """The commit that holds the code this run measured. Not `HEAD`: somebody may have committed
    while the tester worked, and the record names the commit that was measured. But work that was
    not committed yet is not in that one either, and if it has been committed since, it is at HEAD."""
    return "HEAD" if tree_state.dirty(facts.get("tree")) \
        else str((facts.get("last_run") or {}).get("git_sha") or "HEAD")


def replay_shows_fix(finding: dict) -> bool:
    """Whether the harness watched this finding's own repro stop showing the defect
    (`replay_measure`), which confirms a resolution. Not for a repro a model wrote
    (`verdict-backfill`): one checked by hand on 2026-10-18 tested something near its finding, so
    an unrelated change may be why it went quiet (0.92.0). And not for a repro the finding no
    longer carries."""
    rec = finding.get("replay") if isinstance(finding.get("replay"), dict) else {}
    repro = finding.get("repro")
    return (rec.get("shows_fix") is True and rec.get("isolated") is not False
            and same_repro(repro, rec) and not model_written(repro))


def with_judgment(facts: dict) -> bool:
    """Whether a tester read the code on this run. A sweep reads none, and the engine of a local night names
    every open finding by rule."""
    return facts.get("run_type") != "sweep" \
        and str((facts.get("last_run") or {}).get("engine") or "") != "verdict-local"


def _why_not_settled(entry: dict, rec: dict, prior: dict | None, called_open: bool) -> str:
    """Why a repro that showed the defect at the previous commit and not at HEAD settles nothing."""
    if rec.get("uncommitted") and entry.get("delta") != "RESOLVED":
        return "what mends it is not committed yet"
    if model_written(entry.get("repro") or (prior or {}).get("repro")):
        return "a model wrote it, and it may test something near the finding"
    if rec.get("unsettled"):
        return str(rec["unsettled"])
    if not same_repro(entry.get("repro"), rec):
        return "the finding was filed again with another repro, or with none"
    v = entry.get("verification")
    if isinstance(v, dict) and v.get("at_head") == "fail" and not v.get("not_weighed"):
        return f"its cited test still fails at HEAD ({v.get('test')})"
    if not rec.get("shows_fix"):
        return "the two readings do not show a fix"
    if entry.get("delta") == "RESOLVED":
        return ""                       # a tester's word and the two readings settle it
    if not rec.get("mended_by"):        # with no such word, one file's change has to
        return str(rec.get("waits") or "nothing says which change mends it")
    return "this run's judgment says it is still there" if called_open else ""


def _asks_the_same(entry: dict, prior: dict | None) -> bool:
    """Whether a finding still carries the repro and the cited test it had."""
    return bool(prior) and entry.get("verification_test") == prior.get("verification_test") and (
        same_repro(entry.get("repro"), prior.get("repro")) or not (entry.get("repro") or prior.get("repro")))


def _keep_hints(entry: dict, prior: dict | None, rec: dict | None) -> None:
    """Carry what an earlier night saw and could not settle, until a reading says otherwise. A fix
    nobody confirmed was a hint for one night: the next one compared two commits that both hold
    the fix, saw no change, and said nothing more (2026-12-22)."""
    at_head, cited = (rec or {}).get("at_head"), entry.get("verification") or {}
    still_there = at_head == "reproduced" or (cited.get("at_head") == "fail" and _chosen(cited))
    for hint, over in (("fix_suspected", still_there),
                       ("repro_stopped", at_head in ("reproduced", "not reproduced"))):
        # The entry's own was said a moment ago, by its cited test (`_apply_verification`).
        said = entry.pop(hint, None) or ((prior or {}).get(hint) if _asks_the_same(entry, prior) else None)
        if said and not over and is_open(entry):
            entry[hint] = said


def not_asked(facts: dict) -> list[str]:
    """What the cap on replays left out of this run, for `not_tested`: it was in facts.json alone."""
    return [str(note) for note in facts.get("replay_notes") or [] if str(note).startswith("replay capped at")]


def _way_out(rec: dict) -> str:
    """What a tester who is right that the defect is gone can do about a repro that still shows it."""
    at = str(rec.get("showed_at") or rec.get("previous_sha") or "")[:7]
    return f". The one filed with it {rec['refiled']}" if rec.get("refiled") else (
        f". If it is out of date, file the finding as `resolved` with a repro that fails at {at}, where the defect "
        "is, and ends 0 at HEAD") if at else ""


def _apply_replay(entry: dict, prior: dict | None, replays: dict,
                  measured_at: str | None = None, called_open: bool = False) -> None:
    """Stamp the repro measurement on a finding, and let it decide what prose cannot.

    `at_head: reproduced` refuses a claimed resolution the way a cited test that
    still fails does. A repro that showed the defect at the previous commit and, by
    every rule of `replay_measure`, no longer does is a fix the harness watched: a
    claimed resolution becomes `fix_verified`. A finding held open is resolved by
    measurement when the change in its own file alone does that (`mended_by`), which is
    what a record that carried thirteen fixed findings open was missing (trace
    2026-10-15). But not over a tester who `called_open` what it read on this run: that
    closed a live Critical (2026-12-24). A change that falls short of the rules is said on
    the finding (`fix_suspected`, `repro_stopped`) and settles nothing.
    """
    key = str(entry.get("id") or (prior or {}).get("id") or "")
    rec = replays.get(key) if replays else None
    _keep_hints(entry, prior, rec)
    if not rec:
        return
    entry["replay"] = rec
    if rec.get("at_head") in ("reproduced", "not reproduced") and measured_at:
        entry["last_verified_at"] = measured_at
    if entry.get("delta") == "WITHDRAWN" or norm_status(entry.get("status")) == "withdrawn":
        return               # the tester's own correction: the measurement is kept, not obeyed
    if rec.get("isolated") is False:
        return                                   # the fresh tree may not be what ran
    resolving = entry.get("delta") == "RESOLVED"
    if rec.get("at_head") == "reproduced":
        if resolving:
            entry["status"] = "open"
            entry["delta"] = "STILL_OPEN"
            # Its cited test may have turned green and closed it a moment ago: that word goes too.
            for settled in ("fix_verified", "fixed_at", "resolved_by"):
                entry.pop(settled, None)
            entry["resolution_refused"] = ("its repro still reproduces on a fresh worktree at "
                                           "HEAD — measured by verdict-facts, so the resolution "
                                           f"is not accepted{_way_out(rec)}")
        if "carried_forward" in entry:
            entry["carried_forward"] = ("not named in this run's judgment, and its repro still "
                                        "reproduces at HEAD — held open by measurement")
        return
    if rec.get("at_previous") != "reproduced":
        return
    sha7 = str(rec.get("previous_sha") or "")[:7]
    if rec.get("at_head") != "not reproduced":
        if rec.get("stopped_early") and not resolving:
            entry["repro_stopped"] = (f"its repro shows the defect at {sha7} and stops before its "
                                      f"check at HEAD: {rec['stopped_early']}. Write it again for "
                                      "today's code, or resolve the finding")
        return
    if why := _why_not_settled(entry, rec, prior, called_open):
        if not resolving:
            entry["fix_suspected"] = (f"its repro shows the defect at {sha7} and not at HEAD, and "
                                      f"that settles nothing: {why} — read it, then resolve or keep it")
        return
    line = (f"replay (measured): the repro reproduces at {sha7} and not at HEAD, on fresh "
            "worktrees of each")
    entry.pop("fix_suspected", None)
    if not resolving:
        # The harness settled it: a finding held open, or one nobody named.
        entry.update(status="resolved", delta="RESOLVED", resolved_by="measurement (repro)")
        if "carried_forward" in entry:
            entry["carried_forward"] = ("not named in this run's judgment; its repro "
                                        "reproduces at the previous commit, and not there with "
                                        f"only {rec['mended_by']} as at HEAD — resolved by measurement")
    entry["fix_verified"] = True
    if measured_at:
        entry["fixed_at"] = measured_at[:10]
    entry["evidence"] = [*(str(e) for e in (entry.get("evidence") or [])), line]


def _stamp_outcome(finding: dict, prior: dict | None = None) -> dict:
    """Derive the outcome from what the finding did — never from asking.

    Three things settle a finding. It regressed (it was fixed and came back, so
    it was real). It was resolved and the fix was verified by re-injection (§6:
    absence is not evidence, a failing guard is). Or the tester withdrew it,
    which is the one event that says it was never real.

    A settled outcome then *sticks*. Without that, a finding confirmed by
    regression on run 12 and still open on run 13 would quietly return to
    undecided, and the track record would erode every time a finding changed
    state. Withdrawal is the sole exception: an explicit correction outranks an
    earlier inference, because it is the tester saying it got this wrong.
    """
    delta, status = finding.get("delta"), norm_status(finding.get("status"))
    if delta == "WITHDRAWN" or status == "withdrawn":
        return {"outcome": "refuted",
                "outcome_reason": "withdrawn by the tester as never real"}
    prior_outcome = (prior or {}).get("outcome")
    if prior_outcome in DECIDED:
        return {"outcome": prior_outcome,
                "outcome_reason": (prior or {}).get("outcome_reason")
                or "settled by an earlier run"}
    if status == "accepted":
        # The maintainer's word, recorded through `verdict-accept` and folded
        # in by `_fold_accepted`: the defect is real and the fix is declined.
        # Confirmed, on a basis of its own — neither a measurement nor the
        # tester's claim — and the tally keeps the three apart.
        acc = finding.get("accepted") or {}
        return {"outcome": "confirmed", "outcome_basis": "accepted",
                "outcome_reason": (f"risk accepted by {acc.get('by')} on {acc.get('on')}: "
                                   "the maintainer confirmed the defect and declined the "
                                   f"fix ({acc.get('citation')})")}
    if delta == "REGRESSED":
        return {"outcome": "confirmed",
                "outcome_reason": "regressed: it was fixed and came back, so it was real"}
    # Measurement outranks the claim; silence does not. `fix_verified` reaches a
    # finding from two places — the harness sets it when its own re-injection
    # measured fail→pass, and a judgment may claim it for a re-injection done by
    # hand — and the branch that turns a resolution into a ledger row could not
    # tell them apart, so it recorded `confirmed` over a measurement that never
    # happened (VERDICT-F-32).
    #
    # 0.62.0 fixed that by demoting a claim whenever a measurement had been
    # *attempted*, and which test gets attempted is the prose lottery of
    # VERDICT-F-26: the same hand-verified claim landed `confirmed` when the
    # write-up quoted no node id and `unknown` when it did. Four findings
    # verified identically, two outcomes, decided by prose (VERDICT-F-35). So an
    # inconclusive measurement — pass at both commits, an error, nothing
    # runnable — is silence, and silence changes nothing. Only a measurement
    # that *contradicts* the claim does, and `_apply_verification` has already
    # reopened the finding by the time one does.
    #
    # What the ledger keeps is which of the two it was: `outcome_basis`, so a
    # tally can separate what the harness proved from what the tester asserted
    # rather than adding them up as one integer (VERDICT-F-36).
    v = finding.get("verification")
    attempted = isinstance(v, dict)
    # …on a test somebody chose. A fail→pass on a test merely quoted in prose
    # is recorded and settles nothing (VERDICT-F-72).
    shows_fix = (attempted and v.get("at_previous") == "fail" and v.get("at_head") == "pass"
                 and _chosen(v) and not v.get("unsettled"))
    # …but not one the harness itself declined to weigh. `_apply_verification`
    # stamps `not_weighed` on a test chosen by prose order from several
    # candidates and refuses to reopen the finding with it; reading the same
    # record here as a contradiction denied the row anyway, under a reason that
    # said the opposite of the note beside it (VERDICT-F-40).
    contradicts = (attempted and v.get("at_head") == "fail"
                   and not v.get("not_weighed"))
    r = finding.get("replay") if isinstance(finding.get("replay"), dict) else {}
    shows_fix_by_repro = replay_shows_fix(finding)
    contradicts = contradicts or (r.get("at_head") == "reproduced" and r.get("isolated") is not False)
    claimed = finding.get("fix_verified") is True
    if delta == "RESOLVED" and shows_fix:
        return {"outcome": "confirmed", "outcome_basis": "measured",
                "outcome_reason": "fix-verified: the guarding test failed on re-injection"}
    if delta == "RESOLVED" and shows_fix_by_repro:
        return {"outcome": "confirmed", "outcome_basis": "measured",
                "outcome_reason": "fix-verified: the repro reproduces at the previous commit "
                                  "and not at HEAD"}
    if delta == "RESOLVED" and claimed and contradicts:
        return {"outcome": "unknown",
                "outcome_reason": "claimed fix-verified, but the cited test still fails at HEAD"}
    if delta == "RESOLVED" and claimed:
        return {"outcome": "confirmed", "outcome_basis": "claimed",
                "outcome_reason": "fix-verified: claimed by the tester, and no harness "
                                  "measurement contradicts it"}
    if delta == "RESOLVED" and finding.get("carried_forward"):
        # Weaker still than an unverified resolution: nobody claimed anything.
        return {"outcome": "unknown",
                "outcome_reason": "not re-reported; no one verified anything"}
    if delta == "RESOLVED":
        return {"outcome": "unknown",
                "outcome_reason": "resolved but not fix-verified — absence is not proof"}
    return {"outcome": "unknown", "outcome_reason": "still open; nothing has settled it"}


# Silence closes nothing. A finding leaves the record by a measurement, or because a run named it:
# in `resolved`, or in a file with `status: resolved` or `withdrawn`. Until 2026-12-22 a judgment
# that stopped mentioning a finding resolved it, unless five or more went unmentioned and they
# were more than half of the backlog. Both limits were crossed by ordinary runs: a merge gate
# closed 62 open Sales findings, 14 of them Critical (2026-09), and a charter about typing closed
# 20, 4 of them Critical, because it re-reported most of the rest (Sales run 56, 2026-10-29). No
# count of ids tells a run that looked from one that did not; only the run can say.
NOT_REREAD = ("not named in this run's judgment, so not re-read: still open. A run that finds it "
              "gone names it in `resolved`")


# What a run says of a finding for itself. `_keep_hints` carries the two hints on, by its own rule.
ONE_RUN_ONLY = ("re_reported", "resolution_refused", "fix_suspected", "repro_stopped")


def hold_unmentioned(prior: dict) -> dict:
    """An open finding this run's judgment never named, carried open and marked as not re-read."""
    return {**{k: v for k, v in prior.items() if k not in ONE_RUN_ONLY},
            "status": "open", "delta": "STILL_OPEN", "carried_forward": NOT_REREAD}


def unmentioned_line(state: dict, judgment: dict) -> str:
    """What finalize tells the tester about the open findings its judgment did not name, or ""."""
    ids = [str(f.get("id")) for f in state.get("findings") or []
           if is_open(f) and f.get("carried_forward") == NOT_REREAD]
    if not ids:
        return ""
    shown = ", ".join(ids[:12]) + (f" and {len(ids) - 12} more" if len(ids) > 12 else "")
    return (f"{len(ids)} open finding(s) are not in this judgment, and stay open, marked not "
            f"re-read: {shown}. Name one in `resolved` if you found it gone"
            + (" (`full_sweep` closes nothing any more)" if judgment.get("full_sweep") else ""))


def run_date(facts: dict | None) -> date:
    """The calendar date of the run, read from the run's own UTC timestamp.

    Not `date.today()`. Every other clock in this module is UTC, and the local
    one disagrees with them for part of every day — seven hours wide on the
    machine where this was found, which filed five findings dated the day
    before the state, report filename and INDEX row that carry them
    (VERDICT-F-54). Reading the date off `last_run.timestamp_utc` rather than
    off a second clock call also makes the two agree by construction when a
    long run straddles midnight. The stamp is permanent — `first_seen` is
    copied forward for the life of a finding, and `age_days` is measured from
    it — so a wrong date never washes out.
    """
    stamp = str(((facts or {}).get("last_run") or {}).get("timestamp_utc") or "")
    try:
        when = datetime.fromisoformat(stamp.replace("Z", "+00:00"))
    except ValueError:
        return clock.today()
    if when.tzinfo is not None:
        when = when.astimezone(timezone.utc)
    return when.date()


def _fold_accepted(entry: dict, ledger: dict | None) -> None:
    """Apply the maintainer's ledger to one finding, in place, before its
    outcome is derived.

    The tester writes `open`; the ledger says whether the maintainer has
    accepted that finding's risk. In force: the finding reads `accepted`,
    delta `ACCEPTED`, and carries who, when, the citation and the reason.
    Gone or revoked while the state still says `accepted`, or given for a lesser
    severity than the finding has now (`state.covers`): the finding is open again,
    `STILL_OPEN`, with the revocation or the outgrown acceptance on it. Resolved and withdrawn
    findings are never touched — a defect that is gone has nothing left to
    accept, and a resolution can still be fix-verified as usual.
    """
    row = (ledger or {}).get(str(entry.get("id") or ""))
    status = norm_status(entry.get("status"))
    entry.pop("accepted_outgrown", None)
    if status in ("open", "accepted") and (was := outgrown(row, entry)):
        entry["accepted_outgrown"] = was
    if status == "open" and covers(row, entry):
        entry["status"] = "accepted"
        entry["delta"] = "ACCEPTED"
        entry["accepted"] = accepted_block(row)
        entry.pop("accepted_revoked", None)
    elif status == "open":
        # A judgment may not carry the maintainer's block, and one that does
        # is stripped rather than folded: a tester could otherwise decorate
        # its own finding with an acceptance nobody made, and the block would
        # sit in the trust artifact verbatim (run 13, reported not filed).
        entry.pop("accepted", None)
    elif status == "accepted":
        if covers(row, entry):
            entry["delta"] = "ACCEPTED"
            entry["accepted"] = accepted_block(row)
        else:
            entry["status"] = "open"
            entry["delta"] = "STILL_OPEN"
            entry.pop("accepted", None)
            if row and isinstance(row.get("revoked"), dict):
                entry["accepted_revoked"] = dict(row["revoked"])


READ_FIRST_ACCOUNTED = 10


def survivor_accounting(facts: dict, state: dict) -> dict | None:
    """The census's survivor functions, accounted like read_first's items; stamped on the state
    as `assertion_gaps_accounting` when the census ran and found any."""
    survived = ((facts.get("assertion_gaps") or {}).get("survived")) or []
    items, seen = [], set()
    for g in survived:
        key = (str(g.get("path") or ""), str(g.get("function") or ""))
        if key[0] and key[1] and key not in seen:
            seen.add(key)
            items.append({"path": key[0], "function": key[1]})
    if not items:
        state.pop("assertion_gaps_accounting", None)
        return None
    acc = read_first_accounting(items, state.get("findings") or [], state.get("not_tested") or [])
    state["assertion_gaps_accounting"] = {"functions": len(items), **acc}
    return acc


def read_first_accounting(items, findings, not_tested) -> dict:
    """Each ranked function: cited by an open or resolved finding (the file among its anchors
    or evidence, and the function's name in its text), named in `not_tested`, or neither."""
    nt = " ".join(str(x) for x in not_tested or []).lower()
    cited, untested, unaccounted = [], [], []
    for it in items:
        path = str(it.get("path") or "")
        fn = str(it.get("function") or "")
        short = fn.rsplit(".", 1)[-1].lower() if fn and fn != "(module)" else ""
        key = f"{path}::{fn}" if fn else path
        base = path.rsplit("/", 1)[-1].lower()

        def cites(f):
            text = " ".join([str(f.get("title") or "")] + [str(e) for e in f.get("evidence") or []]).lower()
            files = {str((a or {}).get("path") or "").replace("\\", "/") for a in f.get("anchors") or []
                     if isinstance(a, dict)}
            in_file = path in files or any(p.endswith("/" + path) or path.endswith("/" + p) for p in files if p) \
                or base in text
            return in_file and (not short or short in text)

        if any(isinstance(f, dict) and cites(f) for f in findings or []):
            cited.append(key)
        elif (short and short in nt) or (path and path.lower() in nt):
            untested.append(key)
        else:
            unaccounted.append(key)
    return {"cited": cited, "declared_untested": untested, "unaccounted": unaccounted}
