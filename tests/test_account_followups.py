"""Exercise contextual replies through authenticated localhost requests."""
import unittest
from pathlib import Path

import server
from tests import test_flow


def read_rows(filename):
    path = (Path(__file__).resolve().parents[1] / "evaluation") / filename
    return [line.split("|") for line in path.read_text(encoding="utf-8-sig").splitlines()]


class AccountFollowups(unittest.TestCase):
    setUpClass = classmethod(test_flow.Workflow.setUpClass.__func__)
    tearDownClass = classmethod(test_flow.Workflow.tearDownClass.__func__)
    api = test_flow.Workflow.api

    def test_four_details_and_missing_context(self):
        topics, *questions = read_rows("account_followups.psv")
        labels, *examples = read_rows("phrases.psv")
        openers = {row[0]: row for row in examples}
        self.assertEqual({r[0] for r in questions}, set(server.LANGUAGES))
        for lang, *prompts in questions:
            for topic, prompt in zip(topics[1:], prompts):
                with self.subTest(lang=lang, topic=topic):
                    call = self.api("start", lang=lang)["call"]
                    def turn(text):
                        return self.api("turn", call=call, text=text)
                    self.assertEqual(turn(prompt)["text"], server.LANGUAGES[lang]["agentHelp"])
                    first = turn(openers[lang][labels.index(topic)])
                    self.assertEqual(first.get("intent"), topic)
                    result = turn(prompt)
                    self.assertEqual(result.get("intent"), topic)
                    if topic == "last_transactions":
                        self.assertEqual(result["text"].count("₹"), 1)
                        self.assertIn(result["text"][:-1], first["text"])
                    elif topic == "card_status":
                        self.assertIn("8751", result["text"])
                        self.assertNotIn("4242", result["text"])
                        self.assertEqual(turn(prompt.replace("8751", "1234"))["intent"], "clarify")
                    else:
                        self.assertEqual(result["text"], first["text"])
                    self.assertEqual(self.api("status", call=call)["state"], "idle")

    def test_repeat_preserves_selected_detail(self):
        call = self.api("start", lang="en")["call"]
        def turn(text):
            return self.api("turn", call=call, text=text)
        turn("List my recent transactions")
        latest = turn("Which was the latest one?")
        self.assertEqual(latest["text"].count("₹"), 1)
        self.assertEqual(turn("Could you repeat that?")["text"], latest["text"])
        turn("Is my card active?")
        single = turn("What about 8,751?")
        self.assertIn("8751", single["text"])
        self.assertNotIn("4242", single["text"])
        self.assertEqual(turn("Say that again please")["text"], single["text"])
