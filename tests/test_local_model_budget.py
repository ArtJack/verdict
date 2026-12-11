"""A reply a reasoning model cut at its budget is asked again with room, not at the same budget.

Measured 2026-12-10 on Django through `chat-120b` (gpt-oss-120b on Azure): 10 of 12 probe
questions came back cut at their 800 tokens. The model's reasoning is billed against
`max_tokens`, `/no_think` does not stop it, and the text block arrived empty or broken, so
every proof was refused as "the model did not answer with JSON" after three asks at 800. The
same question at 2,400 took 1,687 tokens and answered.
"""

import json
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO / "src"))
from verdict_mcp import local_model  # noqa: E402

from test_local_delta import _Reply  # noqa: E402

ANSWER = '{"verdict": "matches"}'


class Reasoner(local_model.Model):
    """Reasons for `need` tokens before it answers. Cut short, it returns what the gateway
    returns for such a reply: no text. With `prose`, it ends on its own without JSON."""

    def __init__(self, need, prose=False):
        super().__init__("gpt-oss", "http://gateway.test:4000", "token")
        self.need, self.prose, self.budgets = need, prose, []

    def ask(self, prompt, max_tokens=1200):
        self.budgets.append(max_tokens)
        self.calls += 1
        if not self.prose and max_tokens < self.need:
            self.last_stop = "max_tokens"
            return ""
        self.last_stop = "end_turn"
        return "The function looks fine to me." if self.prose else ANSWER


def test_a_reply_cut_at_its_budget_is_asked_again_with_room():
    model = Reasoner(need=1700)
    assert model.ask_json("q", max_tokens=800) == {"verdict": "matches"}
    assert model.budgets == [800, 2400]
    assert (model.answered, model.retries, model.unanswered) == (1, 1, 0)


def test_the_room_has_a_ceiling():
    model = Reasoner(need=10_000)
    assert model.ask_json("q", max_tokens=800) is None
    assert model.budgets == [800, 2400, local_model.MAX_REPLY_TOKENS] == [800, 2400, 4800]
    assert (model.answered, model.unanswered) == (0, 1)


def test_a_reply_that_ended_on_its_own_is_asked_again_at_the_same_budget():
    model = Reasoner(need=0, prose=True)
    assert model.ask_json("q", max_tokens=800) is None
    assert model.budgets == [800, 800, 800], "prose needs a blunter question, not more room"


def test_the_client_reads_why_the_gateway_ended_the_reply():
    """Through the real `ask`, with the HTTP call passed in: the reasoning block is not the
    answer, and the stop reason is."""
    replies = [
        {"content": [{"type": "thinking", "thinking": "weighing it " * 300},
                     {"type": "text", "text": '{"verdict": "mis'}],
         "stop_reason": "max_tokens", "usage": {"input_tokens": 672, "output_tokens": 800}},
        {"content": [{"type": "thinking", "thinking": "weighing it"}, {"type": "text", "text": ANSWER}],
         "stop_reason": "end_turn", "usage": {"input_tokens": 700, "output_tokens": 1687}},
    ]
    sent = []

    def urlopen(req, timeout=None):
        sent.append(json.loads(req.data.decode("utf-8")))
        return _Reply(replies.pop(0))

    model = local_model.Model("chat-120b", "http://gateway.test:4000", "token", opener=urlopen)
    assert model.ask_json("q", max_tokens=800) == {"verdict": "matches"}
    assert [body["max_tokens"] for body in sent] == [800, 2400]
    assert model.last_stop == "end_turn"
    assert (model.calls, model.output_tokens, model.retries) == (2, 2487, 1)
