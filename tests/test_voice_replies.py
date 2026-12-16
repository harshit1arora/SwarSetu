"""Voice replies: at most two short sentences, then a short follow-up question; long lists read in part ("more?")."""
import ast
import os
import re
import unittest
from pathlib import Path

from backend import speak
from tests import test_judge

ROOT = Path(__file__).resolve().parents[1]


def journeys():
    """tools/journey_bench.JOURNEYS without importing the tool (it sets process-wide environment variables)."""
    tree = ast.parse((ROOT / "tools/journey_bench.py").read_text(encoding="utf8"))
    node = next(n for n in tree.body if isinstance(n, ast.Assign) and getattr(n.targets[0], "id", "") == "JOURNEYS")
    return ast.literal_eval(node.value)


class VoiceReplies(unittest.TestCase):
    setUp = test_judge.JudgeJourney.setUp
    api = test_judge.JudgeJourney.api

    def test_every_journey_reply_is_two_short_sentences_at_most(self):
        long = []
        for journey, langs in journeys().items():
            for lang, steps in langs.items():
                cid = self.api("start", lang=lang)["call"]
                for question, _, _ in steps:
                    text = self.api("turn", call=cid, text=question)["text"]
                    body, _ = speak.reply_shape(text)
                    if len(body) > 2:
                        long.append(f"{journey}/{lang}: {text}")
        self.assertEqual(long, [], "\n".join(long))

    def test_shape_rule(self):
        self.assertEqual(len(speak.reply_shape("A b c d. E f g h. Anything else I can help with?")[0]), 2)
        self.assertTrue(speak.reply_shape("Just to confirm: block it? Say yes to continue.")[1])
        self.assertEqual(speak.reply_shape("You're welcome. Here is the summary. Thank you for calling us. Goodbye.")[0],
                         ["Here is the summary.", "Thank you for calling us."])


@unittest.skipUnless(os.getenv("SWARSETU_STANDIN_XLSX"), "needs the private stand-in workbook")
class LongLists(unittest.TestCase):
    """Five transactions and a five-product summary are read in part, with the rest on "yes" or "more"."""

    @classmethod
    def setUpClass(cls):
        import sys
        sys.path.insert(0, str(ROOT / "tools"))
        import recording_scripts
        cls.rec = recording_scripts
        cls.client, cls.record, _ = recording_scripts.setup()

    def ask(self, cid, text):
        return self.client.post("/api/turn", json=dict(call=cid, text=text), **self.rec.BASE).get_json()

    def test_transactions_and_summary_read_top_items_then_more(self):
        cases = {
            "en": ("Last 5 transactions on my Platinum account", "Give me a summary of all my accounts", "yes", "Shall I read the other"),
            "hi": ("मेरे प्लैटिनम खाते के पिछले 5 लेनदेन", "मेरे सभी खातों का सारांश बताइए", "बाकी भी बताओ", "बाकी"),
            "mix": ("Platinum account ke last 5 transactions dikhao", "Mere saare accounts ka summary batao", "haan", "Baaki"),
            "mr": ("माझ्या प्लॅटिनम खात्यातील शेवटचे 5 व्यवहार", "माझ्या सगळ्या खात्यांचा सारांश सांगा", "हो", "उरलेले"),
        }
        for lang, (transactions, summary, more, offer) in cases.items():
            for question, intent in ((transactions, "transactions"), (summary, "summary")):
                with self.subTest(lang=lang, question=question):
                    cid = self.client.post("/api/start", json=dict(lang=lang), **self.rec.BASE).get_json()["call"]
                    first = self.ask(cid, question)
                    self.assertEqual(first["intent"], intent, first["text"])
                    self.assertIn(offer, first["text"])
                    body, asked = speak.reply_shape(first["text"])
                    self.assertTrue(asked)
                    self.assertLessEqual(len(body), 2, first["text"])
                    rest = self.ask(cid, more)
                    self.assertEqual(rest["intent"], "more", rest["text"])
                    amounts = re.findall(r"₹[\d,]+(?:\.\d+)?", first["text"] + rest["text"])
                    if intent == "transactions":
                        self.assertEqual(len(amounts), 5)              # every one of the five, none twice
                        self.assertEqual(len(set(re.findall(r"₹[\d,]+(?:\.\d+)?", rest["text"]))
                                             & set(re.findall(r"₹[\d,]+(?:\.\d+)?", first["text"]))), 0)

    def test_anything_else_after_a_partial_list_is_a_new_turn(self):
        cid = self.client.post("/api/start", json=dict(lang="en"), **self.rec.BASE).get_json()["call"]
        self.ask(cid, "Last 5 transactions on my Platinum account")
        nxt = self.ask(cid, "When is my next EMI?")
        self.assertEqual(nxt["intent"], "loan")                    # the unread rest is dropped, not read out
        self.assertEqual(self.ask(cid, "yes")["intent"] in ("more",), False)


if __name__ == "__main__":
    unittest.main()
