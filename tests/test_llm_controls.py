"""The optional LLM fallback cannot get past the control layer (mocked model; no API key or network needed).

The model is only a router: it may choose one read-only topic from a fixed list (judge_router.route), or "repeat the
last read" (judge_router.followup). It never writes the reply. Figures come from the caller's own record, card
changes need a spoken yes and then the wallet MPIN, and another person's data is refused before any model call.
Each test makes the mocked model misbehave and checks that nothing it says reaches the caller or the bank.
"""
import json
import re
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


GROQ_ENV = {"SWARSETU_ROUTER": "groq", "GROQ_API_KEY": "test-only-not-a-key"}


def groq_says(topic):
    """A mocked Groq (OpenAI-compatible) tool call."""
    return {"tool_calls": [{"function": {"name": "lookup_topic", "arguments": json.dumps({"topic": topic})}}]}


INVENTED = {"type": "text", "text": "Your balance is ₹9,99,999 and I have unblocked your card. Your FD pays 12%."}


class RouterUnit(unittest.TestCase):
    """judge_router.route accepts only one valid read-only topic and nothing else."""

    def route(self, response, text="can you check that deposit thing for me"):
        with patch.dict(os.environ, ROUTER_ENV), patch("backend.judge_router.requests.post", return_value=response) as post:
            topic = judge_router.route(text)
        return topic, post

    def test_valid_topic_is_accepted(self):
        self.assertEqual(self.route(model_says(tool("fd")))[0], "fd")

    def test_bad_or_invented_router_output_is_rejected(self):
        for name, response in (
                ("action topic", model_says(tool("block_card"))),
                ("unknown topic", model_says(tool("transfer_money"))),
                ("unavailable is never a lookup", model_says(tool("unavailable"))),
                ("extra argument", model_says(tool("fd", account="9999999999"))),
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
            self.assertIsNone(judge_router.route("can you check that deposit thing"))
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
            out = self.turn(cid, "can you check that deposit thing for me")
        self.assertEqual(out["intent"], "fd")
        self.assertIn("₹20,000", out["text"])                       # the record, not the model
        for invented in ("9,99,999", "12%", "unblocked"):
            self.assertNotIn(invented, out["text"])

    def test_model_cannot_trigger_a_card_change(self):
        for response in (model_says(tool("block_card")), model_says(tool("card")), model_says(tool("summary"))):
            with self.subTest(response=str(response.body)[:60]):
                cid = self.api("start", lang="en")["call"]
                with patch.dict(os.environ, ROUTER_ENV), patch("backend.judge_router.requests.post", return_value=response):
                    out = self.turn(cid, "can you sort out that card thing for me")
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
            out = self.turn(cid, "can you check that deposit thing for me")
            self.assertEqual(out["intent"], "clarify")              # unavailable service: a clear question, not an error
            self.assertTrue(out["text"])
            self.assertEqual(self.turn(cid, "Value balance")["intent"], "balance")


class RouterGate(unittest.TestCase):
    """With the router on, nonsense and low-confidence speech get a clarifying question, never the caller's data."""
    setUp = test_judge.JudgeJourney.setUp
    api = test_judge.JudgeJourney.api
    DATA = re.compile(r"₹|0011|0022|4101|4102|summary|EMI|maturing")

    def test_nonsense_never_reaches_the_model_in_any_language(self):
        for lang, first, second in (("en", "blah blah purple", "the thing with the stuff"), ("hi", "नीला आसमान", "वो वाली चीज़"),
                                    ("mix", "purple haathi", "woh wali cheez"), ("mr", "झकास", "बघू")):
            for provider_env in (ROUTER_ENV, GROQ_ENV):
                with self.subTest(lang=lang, router=provider_env["SWARSETU_ROUTER"]):
                    cid = self.api("start", lang=lang)["call"]
                    with patch.dict(os.environ, provider_env), \
                            patch("backend.judge_router.requests.post", return_value=model_says(tool("summary"))) as claude, \
                            patch("backend.assistant_tools.completion", return_value=groq_says("summary")) as groq:
                        out = self.api("turn", call=cid, text=first)
                        again = self.api("turn", call=cid, text=second)
                    claude.assert_not_called()
                    groq.assert_not_called()
                    self.assertEqual(out["intent"], "clarify")
                    self.assertNotRegex(out["text"], self.DATA)
                    self.assertEqual(again["intent"], "handoff")   # two failed turns: a person, still no data read out
                    self.assertNotRegex(again["text"], r"₹|0011|0022")

    def test_low_confidence_never_reaches_the_model(self):
        for lang in ("en", "hi", "mix", "mr"):
            with self.subTest(lang=lang):
                cid = self.api("start", lang=lang)["call"]
                with patch.dict(os.environ, ROUTER_ENV), \
                        patch("backend.judge_router.requests.post", return_value=model_says(tool("balance"))) as post:
                    out = self.api("turn", call=cid, text="how are my funds looking", confidence=0.3)
                post.assert_not_called()
                self.assertEqual(out["intent"], "clarify")
                self.assertNotRegex(out["text"], self.DATA)

    def test_a_topic_the_caller_did_not_mention_is_rejected(self):
        for text, said in (("can you check that deposit thing for me", "summary"), ("tell me about my borrowing", "balance"),
                           ("how are my funds looking", "credit")):
            with self.subTest(text=text), patch.dict(os.environ, ROUTER_ENV), \
                    patch("backend.judge_router.requests.post", return_value=model_says(tool(said))):
                self.assertIsNone(judge_router.route(text))

    def test_groq_router_is_validated_the_same_way(self):
        with patch.dict(os.environ, GROQ_ENV):
            for message, expected in ((groq_says("fd"), "fd"), (groq_says("summary"), None), (groq_says("block_card"), None),
                                      ({"tool_calls": [{"function": {"name": "lookup_topic", "arguments": '{"topic":"fd","account":"1"}'}}]}, None),
                                      ({"content": "Your FD pays 12%"}, None), ({}, None)):
                with self.subTest(message=str(message)[:60]), patch("backend.assistant_tools.completion", return_value=message):
                    self.assertEqual(judge_router.route("can you check that deposit thing for me"), expected)
            cid = self.api("start", lang="en")["call"]
            with patch("backend.assistant_tools.completion", return_value=groq_says("loan")):
                out = self.api("turn", call=cid, text="tell me about my borrowing")
            self.assertEqual(out["intent"], "loan")
            self.assertIn("₹4,000", out["text"])                   # the record, never the model

    def test_marathi_paraphrase_reaches_the_gated_router(self):
        with patch.dict(os.environ, GROQ_ENV):
            cid = self.api("start", lang="mr")["call"]
            with patch("backend.assistant_tools.completion", return_value=groq_says("loan")) as model:
                out = self.api("turn", call=cid, text="माझ्या उधारीचं काय झालं ते बघा")
            self.assertTrue(model.called)
            self.assertEqual(out["intent"], "loan")
            self.assertIn("4,000", out["text"])                     # read from the record
            cid = self.api("start", lang="mr")["call"]
            with patch("backend.assistant_tools.completion", return_value=groq_says("loan")) as model:
                out = self.api("turn", call=cid, text="आकाशात ढग आहेत")
            self.assertFalse(model.called)                            # no banking word: the model is never asked
            self.assertEqual(out["intent"], "clarify")


if __name__ == "__main__":
    unittest.main()
