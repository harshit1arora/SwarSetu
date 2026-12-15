"""Conversation quality on the practice fixture: endings, closings, follow-ups, card words, spoken forms."""
import re
import unittest

from tests import test_judge

RAW = re.compile(r"\b\d{4}-\d{2}-\d{2}\b|₹\d{4,}|•••• \d{4}")
DEVANAGARI = re.compile(r"[ऀ-ॿ]")


class ConversationQuality(unittest.TestCase):
    # Same fixture database and HTTP server as the judge journeys, without re-running their tests.
    setUp = test_judge.JudgeJourney.setUp
    api = test_judge.JudgeJourney.api

    def turn(self, cid, text):
        return self.api("turn", call=cid, text=text)

    def test_closing_even_as_first_message(self):
        for lang, text in (("en", "Thanks, that's all"), ("en", "thank you so much"), ("mix", "bas itna hi"),
                           ("hi", "बस इतना ही, धन्यवाद")):
            out = self.turn(self.api("start", lang=lang)["call"], text)
            self.assertEqual(out["intent"], "close", text)
            self.assertTrue(out.get("end"))

    def test_every_answer_offers_a_next_step_and_yes_takes_it(self):
        cid = self.api("start", lang="en")["call"]
        balance = self.turn(cid, "Value balance")
        self.assertIn("last five transactions", balance["text"])
        listed = self.turn(cid, "yes")
        self.assertEqual(listed["intent"], "transactions")
        self.assertIn("Anything else", listed["text"])
        self.assertEqual(self.turn(cid, "no")["intent"], "close")

    def test_fd_payout_is_a_labelled_estimate(self):
        # Live audit: the agent offered an estimate and then refused it. "How much will I get?" now gets the
        # estimate from the record (principal, rate, maturity date), labelled as one, with its assumption stated.
        for lang, ask, follow, label, assumption in (
                ("mix", "Meri FD kab mature hogi", "usse kitna milega", "estimate", "one-year"),
                ("hi", "मेरी एफडी कब मैच्योर होगी?", "उससे कितना मिलेगा", "अनुमान", "एक साल"),
                ("en", "When does my FD mature?", "how much will I get", "estimate", "one-year")):
            cid = self.api("start", lang=lang)["call"]
            self.turn(cid, ask)
            out = self.turn(cid, follow)
            self.assertEqual(out["intent"], "fd")
            self.assertIn(label, out["text"])
            self.assertIn(assumption, out["text"])
            self.assertIn("₹21,332.03", out["text"])   # ₹20,000 at 6.5% for one year, quarterly compounding
            self.assertIn("₹20,000", out["text"])
            self.assertNotRegex(out["text"], r"can't verify|would require assumptions")

    def test_two_failed_turns_in_a_row_transfer_with_context(self):
        # Brief Task 6: low confidence or repeated failure -> transfer. Two failed turns in a row now transfer
        # directly (with the context packet) instead of offering a transfer and waiting for a third turn.
        cid = self.api("start", lang="en")["call"]
        first = self.turn(cid, "blah blah purple")
        self.assertEqual(first["intent"], "clarify")
        self.assertNotIn("connect you", first["text"])
        second = self.turn(cid, "what about the thing")
        self.assertEqual(second["intent"], "handoff")
        self.assertEqual(second["handoff"]["reason"], "repeated clarifications")
        self.assertIn("I'm sorry this has been difficult", second["text"])

    def test_already_off_and_ambiguous_never_create_requests(self):
        for request in ("block online payments on my digital card",
                        "enable and disable ATM on Digital", "switch on ATM and POS"):
            cid=self.api("start",lang="en")["call"]
            result=self.turn(cid,request)
            self.assertIn(result["intent"],("clarify","unavailable"))
            self.assertNotEqual(self.turn(cid,"yes")["intent"],"approval")
            self.assertNotEqual(self.api("status",call=cid)["state"],"pending")

    def test_status_then_direction(self):
        cid=self.api("start",lang="mix")["call"]
        action=self.turn(cid,"Digital card par online payments band hai, chalu kar do")
        self.assertEqual(action["intent"],"confirm")
        self.assertIn("chalu",action["text"])
        self.assertEqual(self.turn(cid,"haan ji, kar do")["intent"],"approval")
        self.assertEqual(self.api("status",call=cid)["operation"],"ecommerce on")

    def test_unsupported_rendered_values_are_rejected(self):
        from backend.meaning import verified_figures
        record=dict(balance="75000",rate="6.5",maturity="2027-08-14")
        self.assertTrue(verified_figures("₹75,000 at 6.5% until 14 August 2027",record))
        for wrong in ("₹75,000.25","16.5%","15 August 2027","₹3,000","65%"):
            self.assertFalse(verified_figures(wrong,record))

    def test_plain_card_words_never_start_a_block(self):
        for text, operation in (("stop ATM withdrawals on my digital card", "atm off"),
                                ("block online payments on my value card", "ecommerce off"),
                                ("switch off card machine payments on digital", "pos off"),
                                ("Digital card par online payments chalu karo", "ecommerce on")):
            cid = self.api("start", lang="en")["call"]
            out = self.turn(cid, text)
            self.assertEqual(out["intent"], "confirm", text)
            self.assertNotIn("block the card", out["text"])
            self.assertEqual(self.turn(cid, "yes")["intent"], "approval")
            self.assertEqual(self.api("status", call=cid)["operation"], operation)
        ambiguous = self.turn(self.api("start", lang="en")["call"], "disable my card")
        self.assertEqual(ambiguous["intent"], "clarify")
        self.assertIn("online payments", ambiguous["text"])

    def test_correction_keeps_only_the_last_request(self):
        cid = self.api("start", lang="en")["call"]
        self.turn(cid, "Turn off ATM, no wait, turn ON online payments")
        self.turn(cid, "digital")
        self.turn(cid, "yes")
        self.assertEqual(self.api("status", call=cid)["operation"], "ecommerce on")

    def test_spoken_forms_and_roman_hinglish(self):
        for lang in ("en", "hi", "mix"):
            cid = self.api("start", lang=lang)["call"]
            for text in ("Value balance", "FD maturity?", "next EMI kab hai", "Value transactions",
                         "relationship summary", "Digital card status"):
                out = self.turn(cid, text)
                self.assertIsNone(RAW.search(out["text"]), (lang, text, out["text"]))
                self.assertNotIn("Next due date", out["text"])
                if lang == "mix":
                    self.assertIsNone(DEVANAGARI.search(out["text"]), (text, out["text"]))
        self.assertIn("₹4,250.75", self.turn(self.api("start", lang="en")["call"], "Value balance")["text"])

    def test_transfers_reach_the_right_team_with_a_summary(self):
        cases = [
            ("en", [], "I want to talk to someone about my credit card bill", "Cards"),
            ("en", ["When does my FD mature?"], "connect me to a human", "Deposits"),
            ("en", ["When is my next EMI?"], "I want to talk to a person", "Loans"),
            ("en", [], "agent please", "General"),
            ("mix", [], "mujhe kisi insaan se baat karni hai, mera ATM card kaam nahi kar raha", "Cards"),
            ("en", [], "There is a charge I do not recognise on my account", "Disputes"),
            ("hi", [], "मुझे एक लेनदेन पर आपत्ति दर्ज करनी है", "Disputes"),
            ("mix", ["Value balance"], "maine ye transaction nahi kiya, galat paisa kata hai", "Disputes"),
            ("mix", [], "ek transaction samajh nahi aa raha, maine nahi kiya", "Disputes"),
            ("hi", [], "खाते में एक लेन-देन है जो मैंने नहीं किया", "Disputes"),
        ]
        for lang, before, request, team in cases:
            cid = self.api("start", lang=lang)["call"]
            for text in before:
                self.turn(cid, text)
            out = self.turn(cid, request)
            self.assertEqual((out["intent"], out.get("team")), ("handoff", team), request)
            item = next(c for c in self.api("inbox", key=self.key)["cases"] if c["ref"] == out["case"])
            self.assertEqual(item["team"], team)
            self.assertIn(f"Team {team}.", item["summary"])
            self.assertIn("So far:", item["summary"])
            self.assertNotRegex(item["summary"], r"\d{4}")  # digits in the caller's words are masked

    def test_yes_to_a_transfer_offer_records_the_real_question(self):
        cid = self.api("start", lang="en")["call"]
        self.turn(cid, "What is the processing fee for a two wheeler loan?")
        out = self.turn(cid, "yes")
        item = next(c for c in self.api("inbox", key=self.key)["cases"] if c["ref"] == out["case"])
        self.assertEqual(item["team"], "Loans")
        self.assertIn("two wheeler", item["summary"])
