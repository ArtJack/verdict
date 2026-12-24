"""How a gate ended, said in words, and whether it ended as the record says.

Three readers need the same answer. A night on an unchanged head re-runs the gates and repeats the
standing verdict only when every gate ends as the last run recorded (`runner_recheck.py`). The
session banner opens with the gates that did not pass, because a `fail` whose only cause is a
red suite named no blocker and no finding, and so the banner said nothing about why
(second-brain's record, 2026-12-07: verdict `fail`, no release blocker, suite 1 failed, 22
errors). And the gate's news: a suite that turned red under a standing `fail` was "no news"
(Sales run 75, 2026-12-05), so nobody was told for a day.

Kept free of every other Verdict module: the banner hook imports it under the system Python.
"""
from __future__ import annotations

import re

_ANSI = re.compile(r"\x1b\[[0-9;]*[A-Za-z]")
#: The counts that say a test did not pass, in every dialect facts_suite reads.
BAD = ("failed", "errors")
IDLE = "ran no test"            # a suite that ended well with nothing in it: all skipped, or none found


def _bad(gate: dict) -> int:
    counts = gate.get("counts") if isinstance(gate.get("counts"), dict) else {}
    total = 0
    for key in BAD:
        try:
            total += int(counts.get(key) or 0)
        except (TypeError, ValueError):
            continue
    return total


def plain(text) -> str:
    """A runner's summary line without its colours, on one line."""
    return " ".join(_ANSI.sub("", str(text or "")).split())


def describe(gate: dict) -> str:
    """`pass`, `ran no test`, `fail (1 failed, 22 errors)`, `fail (exit 2)`, `could not start
    (exit 127)` or, of a gate whose exit code hid it, `fail (the command ended 0 and its runner
    counted 1 failed)`."""
    result = gate.get("result")
    if result == "pass":
        return IDLE if gate.get("executed_nothing") else "pass"
    if result == "unavailable":
        return f"could not start (exit {gate.get('exit_code')})"
    counts = gate.get("counts") if isinstance(gate.get("counts"), dict) else {}
    named = [f"{counts[k]} {k}" for k in BAD if counts.get(k)]
    if not named and gate.get("exit_hidden"):          # the counts are another suite's
        named = [str(gate["exit_hidden"]).split(":")[0]]
    return f"fail ({', '.join(named)})" if named else f"fail (exit {gate.get('exit_code')})"


def changes(recorded: dict, fresh: dict) -> list[str]:
    """Each gate in `fresh` that did not end as `recorded` says, in words; [] when all did.

    Ended the same: the same result, and, for a gate that did not pass, the same number of
    failed and erroring tests. Counts of a gate that passed both times are not compared, only
    whether it ran a test: a type checker at its baseline passes with 36 errors one night and 35
    the next. A gate the record has and `fresh` lacks was not re-run, which the caller says; it is
    not a change.
    """
    recorded = recorded if isinstance(recorded, dict) else {}
    out = []
    for name in sorted(fresh or {}):
        now, before = fresh[name], recorded.get(name)
        if not isinstance(now, dict):
            continue
        if not isinstance(before, dict):
            out.append(f"gate {name} was not in the record and ended {describe(now)}")
            continue
        if before.get("result") != now.get("result") or (describe(before) == IDLE) != (describe(now) == IDLE) \
                or (now.get("result") != "pass" and _bad(before) != _bad(now)):
            out.append(f"gate {name}: {describe(before)} → {describe(now)}")
    return out


def how_gates_ended(gates: dict | None) -> dict:
    """Each gate's result and how many of its tests did not pass: what a run keeps of the gates
    of the run before it (`last_run.gates_before`), to say what is news."""
    out = {}
    for name, gate in (gates or {}).items():
        if not isinstance(gate, dict) or not gate.get("result"):
            continue
        out[name] = {"result": gate["result"], **({"executed_nothing": True} if describe(gate) == IDLE else {})}
        if gate["result"] != "pass":
            counts = gate.get("counts") if isinstance(gate.get("counts"), dict) else {}
            out[name].update({k: v for k, v in (("exit_code", gate.get("exit_code")), ("counts", {
                k: counts[k] for k in BAD if counts.get(k)})) if v is not None and v != {}})
    return out


def known(gate: dict) -> str:
    """Which of a red gate's tests were failing before the change (`known_failures.py`), in words,
    or "": what a reader has to know before blaming the change for them."""
    found = gate.get("failures") if isinstance(gate.get("failures"), dict) else {}
    before = found.get("before") if isinstance(found.get("before"), dict) else {}
    tests = before.get("tests") if isinstance(before.get("tests"), dict) else {}
    already = [t for t, said in tests.items() if str(said).startswith("failing already")]
    if not already:
        return ""
    moved = [t for t in already if tests[t] != "failing already"]
    total, at = max(int(found.get("tests_total") or 0), len(tests)), str(before.get("commit") or "?")[:7]
    if len(already) == total:
        who = "it was" if total == 1 else f"all {total} were"
    else:
        who = (f"{len(already)} of {total} ({', '.join(already[:3])}"
               + (", …" if len(already) > 3 else "") + f") {'was' if len(already) == 1 else 'were'}")
    return f"{who} failing already at {at}, before this change" + (
        "" if not moved else (", but" if len(moved) == len(already) else f", {len(moved)} of them")
        + f" with other values: {'it' if len(moved) == 1 else 'they'} may have got worse")


def news(before: dict | None, gates: dict | None) -> list[str]:
    """The gates that did not end as they did the run before, in words, each with the tests it
    named. `before` is `how_gates_ended` of that run; None on a first run, and in a record an older
    version wrote, where nothing is said. A gate nobody ran before is news only when it did not
    pass."""
    if not isinstance(before, dict):
        return []
    out = []
    for name, gate in sorted((gates or {}).items()):
        if not isinstance(gate, dict) or (name not in before and gate.get("result") == "pass"):
            continue
        for line in changes(before, {name: gate}):
            tests = (gate.get("failures") or {}).get("tests") or []
            more = (gate.get("failures") or {}).get("tests_total", len(tests)) - 3
            out.append(line + (": " + ", ".join(map(str, tests[:3]))
                               + (f" and {more} more" if more > 0 else "") if tests else "")
                       + (f" ({was_red})" if (was_red := known(gate)) else ""))
    return out


def failing(gates: dict) -> list[str]:
    """`name: summary` for each gate that did not pass: the runner's own summary line, or, with
    none, how the gate ended. A gate that could not start says so before what it printed, and so
    does one whose last summary is a green suite's."""
    out = []
    for name, gate in sorted((gates or {}).items()):
        if not isinstance(gate, dict) or gate.get("result") == "pass":
            continue
        summary = plain(gate.get("summary"))[:120]
        lead = describe(gate) if gate.get("result") == "unavailable" or not summary \
            or (gate.get("exit_hidden") and not _bad(gate)) else ""
        out.append(f"{name}: " + " — ".join(part for part in (lead, summary, known(gate)) if part))
    return out
