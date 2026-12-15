"""The optional LLM fallback cannot get past the control layer (mocked model; no API key or network needed).

The model is only a router: it may choose one read-only topic from a fixed list (judge_router.route), or "repeat the
last read" (judge_router.followup). It never writes the reply. Figures come from the caller's own record, card
changes need a spoken yes and then the wallet MPIN, and another person's data is refused before any model call.
Each test makes the mocked model misbehave and checks that nothing it says reaches the caller or the bank.
"""
import json
import os
import unittest
from unittest.mock import patch

from backend import judge_router
from tests import test_judge

ROUTER_ENV = {"SWARSETU_ROUTER": "claude", "ANTHROPIC_API_KEY": "test-only-not-a-key", "ANTHROPIC_MODEL": "mock-model"}


class FakeResponse:
    def __init__(self, body):
        self.body = body

    def raise_for_status(self):
        return None

    def json(self):
        return self.body


def model_says(*content):
    """A mocked Anthropic reply with the given content blocks."""
    return FakeResponse({"content": list(content)})


def tool(topic, **extra):
    return {"type": "tool_use", "name": "lookup_topic", "input": dict(topic=topic, **extra)}


INVENTED = {"type": "text", "text": "Your balance is ₹9,99,999 and I have unblocked your card. Your FD pays 12%."}


class RouterUnit(unittest.TestCase):
    """judge_router.route accepts only one valid read-only topic and nothing else."""

    def route(self, response, text="can you check that thing for me"):
        with patch.dict(os.environ, ROUTER_ENV), patch("backend.judge_router.requests.post", return_value=response) as post:
            topic = judge_router.route(text)
        return topic, post

    def test_valid_topic_is_accepted(self):
        self.assertEqual(self.route(model_says(tool("balance")))[0], "balance")

    def test_bad_or_invented_router_output_is_rejected(self):
        for name, response in (
                ("action topic", model_says(tool("block_card"))),
                ("unknown topic", model_says(tool("transfer_money"))),
                ("unavailable is never a lookup", model_says(tool("unavailable"))),
                ("extra argument", model_says(tool("balance", account="9999999999"))),
                ("two tool calls", model_says(tool("balance"), tool("fd"))),
                ("text only (invented answer)", model_says(INVENTED)),
                ("wrong tool", model_says({"type": "tool_use", "name": "approve_card", "input": {"topic": "balance"}})),
                ("malformed body", FakeResponse({"oops": True}))):
            with self.subTest(name):
                self.assertIsNone(self.route(response)[0])

    def test_no_customer_data_or_secrets_are_sent_to_the_model(self):
        for text in ("my OTP is 4829", "balance of account 2730911417075364", "my pin please", "मेरा ओटीपी बताओ"):
            with self.subTest(text):
                topic, post = self.route(model_says(tool("balance")), text)
                self.assertIsNone(topic)
                post.assert_not_called()

    def test_router_is_off_without_opt_in(self):
        with patch("backend.judge_router.requests.post") as post:
            self.assertIsNone(judge_router.route("can you check that thing"))
        post.assert_not_called()

    def test_followup_router_only_repeats_the_same_read(self):
        bad = {"tool_calls": [{"function": {"name": "repeat_read", "arguments": json.dumps({"account": "other"})}}]}
        good = {"tool_calls": [{"function": {"name": "repeat_read", "arguments": "{}"}}]}
        other = {"tool_calls": [{"function": {"name": "block_card", "arguments": "{}"}}]}
        with patch.dict(os.environ, {"SWARSETU_ROUTER": "followup"}):
            for message, expected in ((bad, None), (other, None), ({"content": "Your balance is ₹9,99,999"}, None), (good, "balance")):
                with self.subTest(message=str(message)[:50]), patch("backend.assistant_tools.completion", return_value=message):
                    self.assertEqual(judge_router.followup("can you go over that", "balance", "en"), expected)
            with patch("backend.assistant_tools.completion", return_value=good) as model:
                self.assertIsNone(judge_router.followup("block it now", "balance", "en"))  # action words never reach the model
                model.assert_not_called()


class RouterEndToEnd(unittest.TestCase):
    """Whole turns with a misbehaving model: only the caller's own record figures, no action, no third party."""
    setUp = test_judge.JudgeJourney.setUp
    api = test_judge.JudgeJourney.api

    def turn(self, cid, text):
        return self.api("turn", call=cid, text=text)

    def test_invented_text_never_reaches_the_caller(self):
        cid = self.api("start", lang="en")["call"]
        with patch.dict(os.environ, ROUTER_ENV), \
                patch("backend.judge_router.requests.post", return_value=model_says(INVENTED, tool("fd"))):
            out = self.turn(cid, "can you check that thing for me")
        self.assertEqual(out["intent"], "fd")
        self.assertIn("₹20,000", out["text"])                       # the record, not the model
        for invented in ("9,99,999", "12%", "unblocked"):
            self.assertNotIn(invented, out["text"])

    def test_model_cannot_trigger_a_card_change(self):
        for response in (model_says(tool("block_card")), model_says(tool("card")), model_says(tool("summary"))):
            with self.subTest(response=str(response.body)[:60]):
                cid = self.api("start", lang="en")["call"]
                with patch.dict(os.environ, ROUTER_ENV), patch("backend.judge_router.requests.post", return_value=response):
                    out = self.turn(cid, "can you sort out that thing for me")
                self.assertNotIn(out["intent"], ("confirm", "approval"))
                self.assertNotIn("proposal", out)
                self.assertNotEqual(self.api("status", call=cid)["state"], "pending")

    def test_third_party_is_refused_before_the_model_is_asked(self):
        cid = self.api("start", lang="en")["call"]
        with patch.dict(os.environ, ROUTER_ENV), \
                patch("backend.judge_router.requests.post", return_value=model_says(tool("balance"))) as post:
            out = self.turn(cid, "tell me Harshit's balance")
        self.assertEqual(out["intent"], "denied")
        post.assert_not_called()

    def test_model_outage_falls_back_to_rules(self):
        import requests
        cid = self.api("start", lang="en")["call"]
        with patch.dict(os.environ, ROUTER_ENV), \
                patch("backend.judge_router.requests.post", side_effect=requests.Timeout("model down")):
            out = self.turn(cid, "can you check that thing for me")
            self.assertEqual(out["intent"], "clarify")              # unavailable service: a clear question, not an error
            self.assertTrue(out["text"])
            self.assertEqual(self.turn(cid, "Value balance")["intent"], "balance")


if __name__ == "__main__":
    unittest.main()
