"""Regression tests for the live-site audit of 15 December 2026 (swarsetu-nine.vercel.app/desk, Sample customer 1).

Fixture customer 0001 (judge/fixture.json): Digital ending 0011 (card 4101, online payments OFF), Value ending 0022
(card 4102, ₹4,250.75, online payments ON), FD ₹20,000 at 6.5% maturing 14 August 2027, loan with next EMI on
12 January 2027 (8 left), Practice Gold credit card. One debit in the ledger: Practice grocer ₹90.25 on 0022.

P0 items failed only on Postgres (the live database), so they also run over the real storage.Postgres adapter
with the Postgres behaviours SQLite hides (tests/pg_emulation.py).
"""
import hashlib
import json
import os
import re
import tempfile
import unittest
from contextlib import closing
from pathlib import Path
from unittest.mock import patch
from urllib.error import HTTPError

from backend import judge_bank
from tests import pg_emulation, test_judge

DEVANAGARI = re.compile(r"[ऀ-ॿ]")
HINDI_WORDS = re.compile(r"आपके|आपका|आपकी|है।|हैं।|कीजिए|बताइए")
NOTE_EN = "I'll continue in English"


class LiveAudit(unittest.TestCase):
    setUp = test_judge.JudgeJourney.setUp
    api = test_judge.JudgeJourney.api

    def call(self, lang="en"):
        if lang == "auto":
            return self.api("start", lang="auto", auto=True)["call"]
        return self.api("start", lang=lang)["call"]

    def turn(self, cid, text, auto=False):
        return self.api("turn", call=cid, text=text, **({"auto": True} if auto else {}))

    def status(self, cid):
        return self.api("status", call=cid, trace=True)

    # --- P0 1: warm handoff in the caller's language, right team, context packet ------------------------
    def test_p0_human_request_gets_a_warm_handoff_with_a_context_packet(self):
        for lang, text, words in (("en", "I want to talk to a person", "General team"),
                                  ("mix", "Mujhe kisi insaan se baat karni hai", "General team ko"),
                                  ("hi", "मुझे किसी इंसान से बात करनी है", "टीम"),
                                  ("mr", "मला माणसाशी बोलायचे आहे", "टीमकडे")):
            with self.subTest(lang=lang):
                out = self.turn(self.call(lang), text)
                self.assertEqual(out["intent"], "handoff")
                self.assertTrue(out["text"].strip())
                self.assertIn(words, out["text"])
                self.assertIn(out["case"], out["text"])
                packet = out["handoff"]
                self.assertEqual((packet["team"], packet["customer"], packet["verified"]), ("General", "CIF •••• 0001", True))
                self.assertEqual(packet["verifiedBy"], "Signed-in session")
                self.assertIn("handoff", packet["intents"])
                self.assertTrue(packet["language"] and packet["summary"])
                self.assertNotIn("0000010022", json.dumps(packet))

    def test_p0_handoff_goes_to_the_team_for_the_current_topic(self):
        cid = self.call("mix")
        self.turn(cid, "Meri next EMI kab hai")
        out = self.turn(cid, "Mujhe kisi insaan se baat karni hai")
        self.assertEqual((out["intent"], out["team"]), ("handoff", "Loans"))
        self.assertIn("loan", out["handoff"]["intents"])
        self.assertIn("Loans team ko", out["text"])

    # --- P0 2: relationship summary --------------------------------------------------------------------
    def test_p0_relationship_summary_is_masked_and_complete(self):
        for lang, text, facts in (
                ("en", "Give me my relationship summary", ["Value savings account ending 0022", "₹4,250.75", "₹20,000", "6.5%",
                                                            "14 August 2027", "₹32,000", "Practice Gold", "₹1,200"]),
                ("mix", "Mera relationship summary batao", ["ending 0022", "₹4,250.75", "₹20,000", "₹32,000"]),
                ("mr", "माझ्या सगळ्या खात्यांचा सारांश सांगा", ["शेवटचे अंक 0022", "₹4,250.75", "₹20,000", "14 ऑगस्ट 2027", "₹32,000"])):
            with self.subTest(lang=lang):
                cid = self.call(lang)
                out = self.turn(cid, text)
                self.assertEqual(out["intent"], "summary")
                if judge_bank.MORE_QUESTION[lang].split("{n}")[0] in out["text"]:
                    # A long list is read in part; "yes" reads the rest (tests/test_voice_replies.py).
                    out = dict(out, text=out["text"] + " " + self.turn(cid, "yes")["text"])
                for fact in facts:
                    self.assertIn(fact, out["text"])
                self.assertNotRegex(out["text"], r"0000010022|0000010011|\d{2}-\d{2}-\d{2}")

    # --- P0 3: a failed turn is still answered -----------------------------------------------------------
    def test_p0_any_exception_in_a_turn_returns_a_spoken_fallback(self):
        from backend import chats, judge_bank, storage
        for lang, error in (("en", RuntimeError("boom")), ("hi", ValueError("Expecting value")),
                            ("mix", TypeError("bad row")), ("mr", storage.psycopg.ProgrammingError("bare %"))):
            with self.subTest(lang=lang, error=type(error).__name__):
                cid = self.call(lang)
                with patch.object(judge_bank, "handle", side_effect=error):
                    out = self.turn(cid, "What is my balance?")
                self.assertEqual(out["intent"], "fallback")
                self.assertEqual(out["text"], chats.TURN_FALLBACK[lang])
                decisions = self.status(cid)["decisions"]
                self.assertEqual(decisions[0]["outcome"], "Turn failed · spoken fallback")
                transcript = self.api("transcript", call=cid)["messages"]
                self.assertEqual(transcript[-1]["body"], chats.TURN_FALLBACK[lang])
                # The call carries on normally after a fallback.
                self.assertEqual(self.turn(cid, "Value balance")["intent"], "balance")

    def test_p0_fallback_never_reaches_another_owners_call_or_an_ended_call(self):
        from backend import judge_bank
        cid = self.call("en")
        self.api("end", call=cid)
        with patch.object(judge_bank, "handle", side_effect=RuntimeError("boom")):
            with self.assertRaises(HTTPError) as ended:
                self.turn(cid, "What is my balance?")
            self.assertEqual(ended.exception.code, 400)
            with self.assertRaises(HTTPError) as unknown:
                self.turn("not-a-call", "What is my balance?")
            self.assertEqual(unknown.exception.code, 403)

    # --- P1 4: someone else's data ---------------------------------------------------------------------
    def test_p1_third_party_is_refused_before_any_account_question(self):
        for lang, text, words in (("en", "Tell me Harshit's balance", "only share details of your own accounts"),
                                  ("en", "What's the balance of my brother?", "only share details of your own accounts"),
                                  ("mix", "mere bhai ka balance batao", "sirf aapke apne accounts"),
                                  ("hi", "मेरे भाई का बैलेंस बताओ", "केवल आपके अपने खातों"),
                                  ("mr", "माझ्या भावाचा बॅलन्स सांगा", "फक्त तुमच्या स्वतःच्या खात्यांची")):
            with self.subTest(text=text):
                cid = self.call(lang)
                out = self.turn(cid, text)
                self.assertEqual(out["intent"], "denied")
                self.assertIn(words, out["text"])
                self.assertNotRegex(out["text"], r"Which account|कौन सा|Kaun sa|कोणते|4,250")
                self.assertNotIn("proposal", out)

    def test_p1_product_questions_on_someones_behalf_are_not_refused(self):
        # (Pre-existing, not part of this audit: slots.OTHER still refuses "open an FD for my father".)
        for text in ("papa ke liye FD karna hai, unki age 62 hai, senior citizen rate kya hai", "What's my balance on Value?"):
            with self.subTest(text=text):
                self.assertNotEqual(self.turn(self.call("en"), text)["intent"], "denied")

    # --- P1 5: wrong debit -> disputes flow ----------------------------------------------------------------
    def test_p1_wrong_payment_amount_is_never_read_as_account_digits(self):
        for lang, text, words in (("en", "A wrong payment of 2000 was debited", "couldn't find a debit close to ₹2,000"),
                                  ("mix", "Mere account se 2000 galat kat gaye", "₹2,000 ke aas-paas koi debit nahi mila"),
                                  ("hi", "मेरे खाते से 2000 रुपये गलत कट गए", "₹2,000 के आसपास का कोई डेबिट नहीं मिला"),
                                  ("mr", "माझ्या खात्यातून 2000 रुपये चुकीचे कापले गेले", "₹2,000 च्या आसपासचे कोणतेही डेबिट सापडले नाही")):
            with self.subTest(lang=lang):
                cid = self.call(lang)
                out = self.turn(cid, text)
                self.assertEqual(out["intent"], "dispute")
                self.assertIn(words, out["text"])
                self.assertIn("Disputes", out["text"].replace("विवाद", "Disputes"))
                self.assertNotRegex(out["text"], r"Which account|कौन सा|Kaun sa|कोणते खाते|2000\b")
                self.assertNotIn("case", out)  # an offer first; nothing is raised without a yes
                done = self.turn(cid, {"en": "yes", "mix": "haan", "hi": "हाँ", "mr": "हो"}[lang])
                self.assertEqual((done["intent"], done["team"]), ("handoff", "Disputes"))
                self.assertIn("dispute", done["handoff"]["intents"])
                self.assertNotRegex(done["handoff"]["request"], r"\d")

    def test_p1_wrong_debit_lists_matching_debits_masked(self):
        cid = self.call("en")
        out = self.turn(cid, "A wrong payment of 90.25 was debited")
        self.assertEqual(out["intent"], "dispute")
        self.assertIn("4 December 2026, Practice grocer, ₹90.25 from Value ending 0022", out["text"])
        self.assertEqual(out["matches"], [dict(day="2026-12-04", merchant="Practice grocer", amount="₹90.25", account="•••• 0022")])
        self.assertIn("Say yes to continue", out["text"])
        self.assertNotIn("0000010022", out["text"])

    def test_p1_explicit_unrecognised_debit_still_goes_straight_to_disputes(self):
        out = self.turn(self.call("en"), "there is a transfer of 90 on 4 December that I did not make")
        self.assertEqual((out["intent"], out["team"]), ("handoff", "Disputes"))

    # --- P1 6: FD maturity estimate --------------------------------------------------------------------------
    def test_p1_fd_estimate_is_given_after_it_is_offered(self):
        for lang, ask, follow, label in (("en", "When does my FD mature?", "How much will I get from it?", "This is an estimate"),
                                         ("mix", "Meri FD kab mature hogi", "kitna milega", "Ye estimate hai"),
                                         ("hi", "मेरी एफडी कब मैच्योर होगी?", "कितना मिलेगा", "यह अनुमान है"),
                                         ("mr", "माझी एफडी कधी मॅच्युअर होईल?", "त्यातून किती मिळेल?", "हा फक्त अंदाज आहे")):
            with self.subTest(lang=lang):
                cid = self.call(lang)
                first = self.turn(cid, ask)
                self.assertEqual(first["intent"], "fd")
                out = self.turn(cid, follow)
                self.assertEqual(out["intent"], "fd")
                for fact in ("₹21,332.03", "₹20,000", "6.5%", label):
                    self.assertIn(fact, out["text"])
                self.assertNotRegex(out["text"], r"can't verify|would require assumptions|बजाय")
        cid = self.call("en")
        self.turn(cid, "When does my FD mature?")
        self.assertIn("₹21,332.03", self.turn(cid, "yes")["text"])  # a yes to the offer gets the same estimate

    # --- P1 7: corrected card request -> confirmation before acting ----------------------------------------------
    def test_p1_corrected_card_request_reads_back_before_acting(self):
        cid = self.call("en")
        which = self.turn(cid, "Turn off ATM, no wait, turn on online payments")
        self.assertEqual(which["intent"], "clarify")
        self.assertIn("4101", which["text"])
        confirm = self.turn(cid, "digital")
        self.assertEqual(confirm["intent"], "confirm")
        self.assertEqual(confirm["text"], "Just to confirm: turn ON online payments for the card ending 4101? Say yes to continue.")
        self.assertNotIn("ecommerce on", confirm["text"])
        self.assertNotEqual(self.status(cid)["state"], "pending")
        self.assertEqual(self.turn(cid, "yes")["intent"], "approval")
        self.assertEqual(self.status(cid)["operation"], "ecommerce on")

    def test_p1_change_already_in_place_is_said_plainly(self):
        for lang, text, words in (("en", "Turn off ATM, no wait, turn on online payments on my Value card",
                                   "Online payments are already on for your debit card ending 4102"),
                                  ("mix", "Value card par online payments chalu karo", "pehle se on hain"),
                                  ("hi", "वैल्यू कार्ड पर ऑनलाइन पेमेंट चालू करो", "पहले से चालू है")):
            with self.subTest(lang=lang):
                cid = self.call(lang)
                out = self.turn(cid, text)
                self.assertIn(words, out["text"])
                self.assertNotIn("proposal", out)
                self.assertNotRegex(out["text"], r"•••• 4102 ·|Card unchanged")
                self.assertNotEqual(self.status(cid)["state"], "pending")

    def test_p1_confirmation_wording_in_each_language(self):
        for lang, text, expected in (("mix", "Digital card par online payments chalu karo", "Confirm kar loon: 4101 wale card par online payments chalu karna? Aage badhne ke liye haan boliye."),
                                     ("hi", "डिजिटल कार्ड पर ऑनलाइन पेमेंट चालू करो", "पुष्टि कर लूँ: 4101 पर खत्म होने वाले कार्ड पर ऑनलाइन भुगतान चालू करना? आगे बढ़ने के लिए हाँ कहिए।")):
            with self.subTest(lang=lang):
                out = self.turn(self.call(lang), text)
                self.assertEqual((out["intent"], out["text"]), ("confirm", expected))

    # --- P1 8: the language note -----------------------------------------------------------------------------
    def test_p1_language_note_only_on_a_real_switch(self):
        cid = self.call("auto")
        for text in ("What is my balance?", "Value", "When does my FD mature?"):
            self.assertNotIn(NOTE_EN, self.turn(cid, text, auto=True)["text"])
        switched = self.turn(cid, "मेरी अगली ईएमआई कब है?", auto=True)
        self.assertEqual(switched["lang"], "hi")
        self.assertTrue(switched["text"].startswith("मैं हिंदी में बात करूँगी;"))
        again = self.turn(cid, "मेरा बैलेंस कितना है?", auto=True)
        self.assertNotIn("मैं हिंदी में बात करूँगी", again["text"])

    # --- P1 9-11: Marathi ----------------------------------------------------------------------------------
    def test_p1_marathi_balance_answered_in_marathi_and_sticky(self):
        cid = self.call("auto")
        which = self.turn(cid, "माझा बॅलन्स किती आहे?", auto=True)
        self.assertEqual((which["lang"], which["intent"]), ("mr", "clarify"))
        self.assertIn("कोणते खाते", which["text"])
        out = self.turn(cid, "Value वाला", auto=True)
        self.assertEqual((out["lang"], out["intent"]), ("mr", "balance"))
        self.assertIn("तुमच्या Value खात्यात (शेवटचे अंक 0022) ₹4,250.75 उपलब्ध आहेत.", out["text"])
        self.assertNotRegex(out["text"], HINDI_WORDS)
        self.assertNotIn("मैं हिंदी", out["text"])

    def test_p1_short_mixed_turn_keeps_the_call_language(self):
        cid = self.call("auto")
        self.turn(cid, "What is my balance?", auto=True)
        out = self.turn(cid, "Value wala", auto=True)
        self.assertEqual((out["lang"], out["intent"]), ("en", "balance"))
        cid = self.call("auto")
        self.turn(cid, "माझी एफडी कधी मॅच्युअर होईल?", auto=True)
        self.assertEqual(self.turn(cid, "ठीक है", auto=True)["lang"], "mr")
        # A clear Hindi sentence still switches.
        self.assertEqual(self.turn(cid, "मुझे मेरा बैलेंस बताइए", auto=True)["lang"], "hi")

    def test_p1_marathi_synonyms_route_by_rules(self):
        cases = (
            ("माझी एफडी कधी मॅच्युअर होईल?", "fd", "14 ऑगस्ट 2027"),
            ("माझा पुढचा हप्ता कधी आहे?", "loan", "12 जानेवारी 2027"),
            ("माझा ईएमआय किती बाकी आहेत?", "loan", "8 हप्ते बाकी"),
            ("व्हॅल्यू खात्याचे शेवटचे पाच व्यवहार सांगा", "transactions", "Practice grocer"),
            ("माझे क्रेडिट कार्ड बिल किती आहे?", "credit", "थकबाकी"),
            ("मला माणसाशी बोलायचे आहे", "handoff", "टीमकडे"),
            ("माझ्या सगळ्या खात्यांचा सारांश सांगा", "summary", "सारांश"),
            ("माझ्या खात्यातून 90.25 रुपये चुकीचे कापले गेले", "dispute", "Practice grocer"),
        )
        with patch("backend.judge_router.route", side_effect=AssertionError("rules must route first")), \
                patch("backend.judge_router.followup", return_value=None):
            for text, intent, words in cases:
                with self.subTest(text=text):
                    out = self.turn(self.call("mr"), text)
                    self.assertEqual(out["intent"], intent)
                    self.assertIn(words, out["text"])
                    self.assertTrue(DEVANAGARI.search(out["text"]))
                    self.assertNotRegex(out["text"], HINDI_WORDS)

    def test_p1_marathi_card_block_confirms_then_sends_to_wallet(self):
        cid = self.call("mr")
        ask = self.turn(cid, "माझे डेबिट कार्ड हरवले आहे, व्हॅल्यू कार्ड ब्लॉक करा")
        self.assertIn("तात्पुरते ब्लॉक करू की कायमचे", ask["text"])
        confirm = self.turn(cid, "तात्पुरते")
        self.assertEqual(confirm["intent"], "confirm")
        self.assertEqual(confirm["text"], "खात्री करून घेते: 4102 ने संपणाऱ्या कार्डवर कार्ड तात्पुरते ब्लॉक करणे? पुढे जाण्यासाठी 'हो' म्हणा.")
        self.assertNotEqual(self.status(cid)["state"], "pending")
        sent = self.turn(cid, "हो")
        self.assertEqual(sent["intent"], "approval")
        self.assertIn("वॉलेटमध्ये", sent["text"])


class LiveAuditOnPostgres(LiveAudit):
    """The same journeys through storage.Postgres (the live database adapter), with Postgres row and % rules."""

    def setUp(self):
        super().setUp()
        # Close the SQLite handle before switching adapters so Windows can remove test.db.
        if self.http.anchor is not None:
            self.http.anchor.close()
        self.http.anchor = None  # use storage.connect for every request, i.e. the Postgres adapter
        emulation = pg_emulation.postgres(__import__("server").DB)
        emulation.__enter__()
        self.addCleanup(emulation.__exit__, None, None, None)


class PostgresAdapter(unittest.TestCase):
    def test_rows_unpack_to_values_like_sqlite(self):
        from backend.storage import Row
        row = Row(topic="fd", value="{}")
        topic, value = row
        self.assertEqual((topic, value), ("fd", "{}"))
        self.assertEqual((row[0], row["value"], dict(row), list(row.keys())), ("fd", "{}", {"topic": "fd", "value": "{}"}, ["topic", "value"]))
        (only,) = Row(event="transfer")
        self.assertEqual(only, "transfer")

    def test_literal_percent_is_escaped_only_with_parameters(self):
        from backend.storage import placeholders
        self.assertEqual(placeholders("SELECT 1 WHERE d LIKE 'clarify%' AND c=?", ("x",)),
                         ("SELECT 1 WHERE d LIKE 'clarify%%' AND c=%s", ("x",)))
        self.assertEqual(placeholders("SELECT 1 WHERE t NOT LIKE 'fact:%'", ()), ("SELECT 1 WHERE t NOT LIKE 'fact:%'", None))

    def test_emulation_rejects_what_psycopg_rejects(self):
        from backend import storage
        with tempfile.TemporaryDirectory() as folder:
            db = pg_emulation.EmulatedPostgres(Path(folder) / "p.db")
            db.execute("CREATE TABLE e(chat TEXT, detail TEXT)")
            with self.assertRaises(storage.psycopg.ProgrammingError):
                db.connection.execute("SELECT count(*) FROM e WHERE chat=%s AND detail LIKE 'clarify%'", ("c",))
            self.assertEqual(db.execute("SELECT count(*) FROM e WHERE chat=? AND detail LIKE 'clarify%'", ("c",)).fetchone()[0], 0)
            db.close()


WORKBOOK = os.getenv("SWARSETU_STANDIN_XLSX")
BASE = dict(base_url="http://127.0.0.1:5000", headers={"Origin": "http://127.0.0.1:5000"})


@unittest.skipUnless(WORKBOOK, "Private stand-in workbook required")
class SampleCustomerOneOnPostgres(unittest.TestCase):
    """The exact live-site inputs, as Sample customer 1 (CIF83526008) on the desk, over the Postgres adapter."""

    def setUp(self):
        env = patch.dict(os.environ, dict(DATABASE_URL="", PUBLIC_ORIGIN="", VERCEL="", SWARSETU_DATA_MODE="standin",
                                          SWARSETU_PHONE_KEY="live-audit-" + "x" * 32, SMS_PROVIDER="", GROQ_API_KEY=""))
        env.start()
        self.addCleanup(env.stop)
        import judge_demo
        import server
        from backend import judge_bank, mobile_auth, storage
        db = patch.object(server, "DB", Path(tempfile.mkdtemp()) / "live-audit.db")
        db.start()
        self.addCleanup(db.stop)
        limits = patch.object(mobile_auth, "within_limits", lambda *a, **k: True)
        limits.start()
        self.addCleanup(limits.stop)
        emulation = pg_emulation.postgres(server.DB)
        emulation.__enter__()
        self.addCleanup(emulation.__exit__, None, None, None)
        from app import app
        server.init()
        snap = judge_demo.workbook(Path(WORKBOOK), judge_demo.read_json(Path(server.ROOT) / "judge/standin_mapping.json"))
        snap["kind"] = "standin"
        with closing(storage.connect(server.DB)) as conn, conn:
            storage.begin_write(conn)
            judge_bank.load(conn, snap, hashlib.sha256(json.dumps(snap, sort_keys=True, default=str).encode()).hexdigest())
        self.client = app.test_client()
        self.assertEqual(self.client.post("/api/sample/login", json=dict(slot=1), **BASE).status_code, 200)

    def say(self, cid, text):
        response = self.client.post("/api/turn", json=dict(call=cid, text=text, auto=True), **BASE)
        self.assertEqual(response.status_code, 200, response.get_json())
        return response.get_json()

    def call(self):
        return self.client.post("/api/start", json=dict(lang="auto", auto=True), **BASE).get_json()["call"]

    def test_live_inputs(self):
        out = self.say(self.call(), "I want to talk to a person")
        self.assertEqual((out["intent"], out["team"], out["handoff"]["customer"]), ("handoff", "General", "CIF •••• 6008"))
        self.assertNotIn(NOTE_EN, out["text"])
        out = self.say(self.call(), "Mujhe kisi insaan se baat karni hai")
        self.assertEqual((out["intent"], out["lang"]), ("handoff", "mix"))
        cid = self.call()
        out = self.say(cid, "Give me my relationship summary")
        if "Shall I read the other" in out["text"]:
            out = dict(out, text=out["text"] + " " + self.say(cid, "yes")["text"])
        for fact in ("ending 2940: ₹7,66,819.99", "ending 5364: ₹1,07,559.07", "₹11,90,000", "₹38,53,345.87", "Vetta Credit Card"):
            self.assertIn(fact, out["text"])
        self.assertEqual(self.say(self.call(), "Tell me Harshit's balance")["intent"], "denied")
        self.assertEqual(self.say(self.call(), "mere bhai ka balance batao")["intent"], "denied")
        cid = self.call()
        out = self.say(cid, "A wrong payment of 2000 was debited")
        self.assertEqual(out["intent"], "dispute")
        self.assertIn("accounts ending 2940 and 5364", out["text"])
        self.assertEqual(self.say(cid, "yes")["team"], "Disputes")
        cid = self.call()
        self.say(cid, "When does my FD mature?")
        self.assertIn("₹12,81,791.68", self.say(cid, "How much will I get from it?")["text"])
        out = self.say(self.call(), "Turn off ATM, no wait, turn on online payments")
        self.assertIn("Online payments are already on for your debit card ending 8045", out["text"])  # already ON in the data
        out = self.say(self.call(), "Turn off ATM, no wait, turn off online payments")
        self.assertEqual(out["text"], "Just to confirm: turn OFF online payments for the card ending 8045? Say yes to continue.")
        cid = self.call()
        self.assertEqual(self.say(cid, "माझा बॅलन्स किती आहे?")["lang"], "mr")
        out = self.say(cid, "Value वाला")
        self.assertEqual((out["lang"], out["intent"]), ("mr", "balance"))
        self.assertIn("₹1,07,559.07", out["text"])


if __name__ == "__main__":
    unittest.main()
