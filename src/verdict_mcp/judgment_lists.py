#!/usr/bin/env python3
"""The run's two coverage lists, `basis` and `attacks`: their shape, and how a report shows them.

Stdlib only.

**`basis`: the test basis, one row per stated rule.**
- Test analysis derives its conditions from the requirements, and the agent contract promises every
  condition traces to one (§2). On a code run nothing recorded that, so a rule nobody tested had no line to
  rank and no place to be missed.
- A rule comes from the README, the docs, the profile or a spec. Each row is closed as `finding` (it names
  the finding), `intact` (how it was checked), `not_tested` (why) or `question` (parked for a person).
- A row left open is refused at finalize: an open row is the silent skip `not_tested` exists to prevent.

**`attacks`: the failure patterns the run looked for (§4.6, "say which ones you looked for").**
- Each entry is `probed` (tried; it names the finding when it found one), `ruled_out` (not in play here,
  and why) or `not_reached` (in play, never tried).
- The vibecoder test of 2026-11-29 measured the cost of leaving this unsaid. A run reviewed an app's
  database rules and never said it had looked at every table; 5 of the 41 had no row-level security, and
  the report's "verified intact" read as clean.

**Rules both lists share.**
- Both are optional in a judgment, so a record that predates them keeps working.
- Both are run-scoped: `finalize_merge.RUN_SCOPED_KEYS` keeps them from carrying over from the previous
  state.
- A report always shows both. An absent list reads "not recorded", never like an empty clean one ("a
  failure never looks like empty or not checked").
"""

from __future__ import annotations

BASIS_STATUSES = ("finding", "intact", "not_tested", "question")
ATTACK_STATUSES = ("probed", "ruled_out", "not_reached")
_BASIS_LABEL = {"finding": "finding", "intact": "verified intact", "not_tested": "not tested",
                "question": "question for a person"}
_ATTACK_LABEL = {"probed": "probed", "ruled_out": "ruled out", "not_reached": "not reached"}


def _text(value) -> str:
    return str(value).strip() if value is not None else ""


def basis_shape(carrier: dict) -> list[str]:
    """Problems with `carrier["basis"]`, the judgment's or the state's; [] when absent or sound."""
    rows = carrier.get("basis")
    if rows is None:
        return []
    if not isinstance(rows, list):
        return ["basis must be a list of the stated rules this run tested against, one object per "
                "rule: {source, requirement, status, finding | how}"]
    bad = []
    for i, row in enumerate(rows):
        where = f"basis[{i}]"
        if not isinstance(row, dict):
            bad.append(f"{where} must be an object {{source, requirement, status, finding | how}}, "
                       f"not {type(row).__name__}")
            continue
        name = _text(row.get("id")) or _text(row.get("requirement"))[:60] or where
        if not _text(row.get("requirement")):
            bad.append(f"{where} has no `requirement`: quote the stated rule it tests")
        if not _text(row.get("source")):
            bad.append(f"{where} ({name}) has no `source`: name where the rule is stated "
                       "(README rule 3, docs/refunds.md:12, the profile)")
        status = row.get("status")
        if status not in BASIS_STATUSES:
            bad.append(f"{where} ({name}) is left open: status {status!r} is not one of "
                       f"{', '.join(BASIS_STATUSES)}. Close it as a finding (name it), intact (say "
                       "how it was checked), not_tested (say why) or question (park it): an open "
                       "row is a rule nobody tested and nobody said so")
        elif status == "finding" and not _text(row.get("finding")):
            bad.append(f"{where} ({name}) is closed as a finding but names none: add "
                       "`\"finding\": \"<ID>\"`")
        elif status != "finding" and not _text(row.get("how")):
            bad.append(f"{where} ({name}) is closed as {status} without `how`: say how it was "
                       "checked, why it was not, or what the question is")
    return bad


def attacks_shape(carrier: dict) -> list[str]:
    """Problems with `carrier["attacks"]`, the judgment's or the state's; [] when absent or sound."""
    entries = carrier.get("attacks")
    if entries is None:
        return []
    if not isinstance(entries, list):
        return ["attacks must be a list of the failure patterns this run looked for, one object per "
                "pattern: {attack, status, how, finding?}"]
    bad = []
    for i, entry in enumerate(entries):
        where = f"attacks[{i}]"
        if not isinstance(entry, dict):
            bad.append(f"{where} must be an object {{attack, status, how, finding?}}, not "
                       f"{type(entry).__name__}")
            continue
        name = _text(entry.get("attack"))[:60] or where
        if not _text(entry.get("attack")):
            bad.append(f"{where} has no `attack`: name the failure pattern looked for")
        status = entry.get("status")
        if status not in ATTACK_STATUSES:
            bad.append(f"{where} ({name}) has status {status!r}, not one of "
                       f"{', '.join(ATTACK_STATUSES)}: probed (tried it), ruled_out (not in play "
                       "here) or not_reached (in play, never tried)")
        elif not _text(entry.get("how")):
            bad.append(f"{where} ({name}) is {status} without `how`: the evidence a probe left, why "
                       "it is not in play, or why it was not reached")
    return bad


def _cell(value) -> str:
    """One markdown table cell: pipes escaped, line breaks flattened."""
    return " ".join(_text(value).split()).replace("|", "\\|")


def _counts(rows: list, statuses, labels) -> str:
    counts = {s: sum(1 for r in rows if isinstance(r, dict) and r.get("status") == s)
              for s in statuses}
    return ", ".join(f"{n} {labels[s]}" for s, n in counts.items() if n)


def render_basis(state: dict) -> list[str]:
    """The report's "Test basis" section; never omitted."""
    rows = state.get("basis")
    out = ["## Test basis", ""]
    if rows is None:
        return out + ["_Not recorded: this run did not list the stated rules it tested against, so "
                      "none of them can be read as tested._", ""]
    if not rows:
        return out + ["_None found: the run found no stated rule to test against (README, docs, "
                      "profile or spec)._", ""]
    out += [f"{len(rows)} stated rule(s): {_counts(rows, BASIS_STATUSES, _BASIS_LABEL)}.", "",
            "| # | Rule | Stated in | Closed as | Finding or how |", "|---|---|---|---|---|"]
    for i, row in enumerate(r for r in rows if isinstance(r, dict)):
        status = row.get("status")
        ref = row.get("finding") if status == "finding" else row.get("how")
        out.append(f"| {_cell(row.get('id')) or i + 1} | {_cell(row.get('requirement'))} | "
                   f"{_cell(row.get('source'))} | {_BASIS_LABEL.get(status, _cell(status))} | "
                   f"{_cell(ref)} |")
    return out + [""]


def render_attacks(state: dict) -> list[str]:
    """The report's "Attacks tried" section; never omitted."""
    entries = state.get("attacks")
    out = ["## Attacks tried", ""]
    if entries is None:
        return out + ["_Not recorded: this run did not say which failure patterns it looked for, so "
                      "none of them can be read as checked._", ""]
    if not entries:
        return out + ["_None: the run looked for no failure pattern by name._", ""]
    found = sum(1 for e in entries if isinstance(e, dict) and e.get("status") == "probed"
                and _text(e.get("finding")))
    summary = _counts(entries, ATTACK_STATUSES, _ATTACK_LABEL)
    out += [f"{len(entries)} failure pattern(s) looked at: {summary}"
            + (f"; {found} probe(s) found a defect" if found else "") + ".", "",
            "| Attack | Status | Evidence or why |", "|---|---|---|"]
    for entry in (e for e in entries if isinstance(e, dict)):
        how = _cell(entry.get("how"))
        if _text(entry.get("finding")):
            how = f"{_cell(entry.get('finding'))}: {how}" if how else _cell(entry.get("finding"))
        out.append(f"| {_cell(entry.get('attack'))} | "
                   f"{_ATTACK_LABEL.get(entry.get('status'), _cell(entry.get('status')))} | {how} |")
    return out + [""]
