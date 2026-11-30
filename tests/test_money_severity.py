"""Money the code gets wrong is Critical; whether it is charged yet is priority (2026-11-30).

Every run on the cause fixture rated its rounding defect Critical, a cent short per quote and
per invoice line, until #205. Then two runs in a row rated it Major with `pass with risks`: a
cent per line, in the customer's favour, Critical only if charged. The templates every run
copies carried that reasoning as their worked example ("Not a blocker — the amounts are
quotes, not charges"), and the summary #205 added said it again. §10, the severity standard,
the catalogue, the release-risk skill and both templates now say one thing.
"""

import json
from pathlib import Path

from verdict_mcp.harness import finding_template, judgment_template

REPO = Path(__file__).resolve().parent.parent


def flat(path):
    return " ".join((REPO / path).read_text(encoding="utf-8").split())


def test_section_10_rates_wrong_money_critical_and_sends_reach_to_priority():
    prompt = flat("agents/verdict.md")
    ten = prompt[prompt.index("## 10. Severity"):prompt.index("## 11. ")]
    for said in ("**Money the code gets wrong is `Critical`**", "at any size and in either direction",
                 "a cent short or a cent over", "whether it runs in production yet is Priority",
                 "makes it `P1`, not `P0`", "it never makes it `Major`",
                 "for doubt about the harm itself"):
        assert said in ten, said


def test_the_standard_the_catalogue_and_the_skill_say_the_same():
    assert ("Money the code gets wrong is a financial error: `Critical` at any size"
            in flat("standards/severity-priority.md"))
    catalogue = flat("docs/silent-failures.md")
    assert "a cent per order is a Major" not in catalogue
    assert "Either is wrong money: `Critical` at any size (§10)" in catalogue
    skill = flat("skills/verdict-release-risk/SKILL.md")
    assert "Money the code gets wrong is `Critical` at any size" in skill
    assert "sets the priority, never the severity" in skill


def test_the_worked_example_rates_its_cent_short_quote_critical():
    finding = json.loads(finding_template().read_text(encoding="utf-8"))
    assert (finding["severity"], finding["priority"]) == ("Critical", "P1")
    judgment = json.loads(judgment_template().read_text(encoding="utf-8"))
    assert judgment["verdict"] == "fail" and judgment["release_blockers"] == [finding["id"]]


def test_the_worked_example_never_lowers_wrong_money_on_where_it_goes():
    judgment = json.loads(judgment_template().read_text(encoding="utf-8"))
    said = " ".join(judgment["prose"].values()) + " " + json.dumps(judgment["questions"])
    for excuse in ("not charges", "Not a blocker", "Nothing has to stop a release", "Major"):
        assert excuse not in said, excuse
    assert "how soon, not how serious" in judgment["prose"]["summary"]
