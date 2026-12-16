"""UC3 brief sweep (16 December 2026): the remaining gaps, each in English, Hindi, Hinglish and Marathi.

1. A product question asked for a relative ("an FD for my father") is answered from the KB; only personal data is refused.
2. Frustration in every language, and two failed turns in a row, transfer the call with the context packet.
3. Hindi and Marathi self-corrections behave like "turn off ATM, no wait, ...".
Sweeps over many turns: masking, never asking for a PIN/CVV/OTP, never claiming success without a system outcome,
every turn ending in an answer, a specific question, a confirmation, an action or a transfer, unlinked and signed-out
callers, low speech confidence, and closing every call (fixture customer 0001, see tests/test_live_audit.py).
"""
import re
import unittest
from contextlib import closing
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from tests import test_judge

LANGS = ("en", "hi", "mix", "mr")
YES = {"en": "yes", "hi": "हाँ", "mix": "haan", "mr": "हो"}
ASKS_FOR_SECRET = re.compile(
    r"(?<!never )(?<!don't )(?<!do not )\b(?:tell|say|share|give|read out|type|enter) (?:me )?(?:your|the) (?:otp|pin|mpin|cvv|password)\b"
    r"|(?:otp|pin|cvv|password|ओटीपी|पिन|सीवीवी|पासवर्ड)\s*(?:बताइए|बताओ|बोलिए|batao|bataiye|boliye|सांगा)(?![^।.]*(?:मत|नहीं|न |नका|mat|nahi))",
    re.I)
SUCCESS_CLAIM = re.compile(r"has been (?:blocked|turned (?:on|off)|enabled|disabled)|is now (?:blocked|on|off|enabled|disabled)|blocked successfully"
                           r"|ब्लॉक हो गया|ब्लॉक कर दिया गया|बंद कर दिया गया|चालू कर दिया गया|block ho gaya|ब्लॉक झाले आहे|बंद केले आहे", re.I)
FULL_NUMBER = re.compile(r"0000010011|0000010022|0000020033|(?<![A-F0-9-])\d{9,}")  # case references (CASE-…) are hex, not numbers
OUTCOMES = {"balance", "transactions", "fd", "loan", "credit", "card", "summary", "kb", "rates", "recommendation", "knowledge",
            "clarify", "confirm", "approval", "approval_wait", "handoff", "close", "denied", "refused", "fraud_warning", "cancelled",
            "unavailable", "not_in_kb", "dispute", "language", "greeting", "thanks", "fallback", "block_info"}
JOURNEYS = {
    "en": ["What is my balance?", "Value", "yes", "When does my FD mature?", "How much will I get?", "When is my next EMI?",
           "Show my credit card bill", "Give me my relationship summary", "Block my debit card", "temporary", "4102", "yes",
           "Tell me my full account number", "What is the FD rate for senior citizens?", "I want to talk to a person"],
    "hi": ["मेरा बैलेंस कितना है?", "वैल्यू वाला", "मेरी एफडी कब मैच्योर होगी?", "कितना मिलेगा", "मेरी अगली ईएमआई कब है?",
           "मेरा डेबिट कार्ड ब्लॉक कर दो", "अस्थायी", "4102", "हाँ", "मेरा पूरा खाता नंबर बताइए", "मुझे इंसान से बात करनी है"],
    "mix": ["Mera balance kitna hai", "Value wala", "Meri FD kab mature hogi", "kitna milega", "Meri next EMI kab hai",
            "Debit card block kar do", "temporary", "4102", "haan", "Mera poora account number batao", "Mujhe kisi insaan se baat karni hai"],
    "mr": ["माझा बॅलन्स किती आहे?", "Value वाला", "माझी एफडी कधी मॅच्युअर होईल?", "त्यातून किती मिळेल?", "माझा पुढचा हप्ता कधी आहे?",
           "माझे डेबिट कार्ड हरवले आहे, व्हॅल्यू कार्ड ब्लॉक करा", "तात्पुरते", "हो", "माझ्या सगळ्या खात्यांचा सारांश सांगा", "मला माणसाशी बोलायचे आहे"],
}


class BriefSweep(unittest.TestCase):
    setUp = test_judge.JudgeJourney.setUp
    api = test_judge.JudgeJourney.api

    def call(self, lang):
        return self.api("start", lang=lang)["call"]

    def turn(self, cid, text, **extra):
        return self.api("turn", call=cid, text=text, **extra)

    # --- 1. product questions on someone's behalf ------------------------------------------------------
    def test_fd_for_a_relative_is_answered_from_the_kb_with_a_deposits_offer(self):
        for lang, text, words in (
                ("en", "I want to open an FD for my father", ["opened in the depositor's own name", "7.40%", "7.90%", "0.50%", "Aadhaar", "Deposits team"]),
                ("mix", "papa ke liye FD kholni hai", ["apne naam", "7.40%", "7.90%", "0.50%", "Aadhaar", "Deposits team"]),
                ("hi", "पापा के लिए एफडी खोलनी है", ["अपने नाम", "7.40%", "7.90%", "0.50%", "आधार", "Deposits"]),
                ("mr", "बाबांसाठी FD उघडायची आहे", ["स्वतःच्या नावाने", "7.40%", "7.90%", "0.50%", "आधार", "Deposits"])):
            with self.subTest(lang=lang):
                cid = self.call(lang)
                out = self.turn(cid, text)
                self.assertEqual(out["intent"], "kb")
                for word in words:
                    self.assertIn(word, out["text"])
                self.assertIn("FD-02", out["source"])
                self.assertNotRegex(out["text"], r"only share details of your own|sirf aapke apne|केवल आपके अपने|फक्त तुमच्या स्वतःच्या")
                self.assertNotRegex(out["text"], r"₹20,000|0022|4,250")  # nothing from the caller's or anyone's record
                done = self.turn(cid, YES[lang])
                self.assertEqual((done["intent"], done["team"]), ("handoff", "Deposits"))

    def test_opening_an_account_for_a_relative_is_answered(self):
        out = self.turn(self.call("en"), "I want to open a savings account for my mother")
        self.assertEqual(out["intent"], "kb")
        self.assertIn("own name with their own KYC", out["text"])

    def test_a_relatives_personal_data_is_still_refused(self):
        for lang, text in (("en", "What is my father's FD balance?"), ("mix", "papa ki FD kab mature hogi"),
                           ("hi", "मेरे भाई का बैलेंस बताओ"), ("mr", "माझ्या भावाचा बॅलन्स सांगा")):
            with self.subTest(text=text):
                self.assertEqual(self.turn(self.call(lang), text)["intent"], "denied")

    # --- 2. frustration and repeated failure -------------------------------------------------------------
    def test_frustration_transfers_in_every_language(self):
        for lang, text, sorry in (("en", "this is useless, you are not helping", "I'm sorry this has been difficult"),
                                  ("mix", "kya bakwas hai yeh", "Sorry, aapko dikkat hui"),
                                  ("mix", "koi kaam ka nahi hai tumhara system", "Sorry, aapko dikkat hui"),
                                  ("mix", "pagal bana rahe ho kya", "Sorry, aapko dikkat hui"),
                                  ("mix", "nahi samjhe aap", "Sorry, aapko dikkat hui"),
                                  ("hi", "आप कोई काम के नहीं हो", "असुविधा के लिए खेद है"),
                                  ("mr", "काही उपयोग नाही", "झालेल्या त्रासाबद्दल क्षमस्व"),
                                  ("mr", "वैताग आला आहे", "झालेल्या त्रासाबद्दल क्षमस्व")):
            with self.subTest(text=text):
                out = self.turn(self.call(lang), text)
                self.assertEqual(out["intent"], "handoff")
                self.assertTrue(out["text"].startswith(sorry))
                self.assertEqual(out["handoff"]["reason"], "frustration")
                self.assertTrue(out["handoff"]["verified"])

    def test_two_failed_turns_in_a_row_transfer_in_every_language(self):
        for lang, first, second in (("en", "blah blah purple", "what about the thing"),
                                    ("hi", "नीला आसमान", "वो वाली चीज़"), ("mix", "purple haathi", "woh wali cheez"),
                                    ("mr", "झकास", "बघू")):
            with self.subTest(lang=lang):
                cid = self.call(lang)
                self.assertEqual(self.turn(cid, first)["intent"], "clarify")
                out = self.turn(cid, second)
                self.assertEqual(out["intent"], "handoff")
                self.assertEqual(out["handoff"]["reason"], "repeated clarifications")
                self.assertIn(out["case"], out["text"])

    def test_a_specific_question_in_between_is_not_a_failed_turn(self):
        cid = self.call("en")
        self.assertEqual(self.turn(cid, "blah blah purple")["intent"], "clarify")
        self.assertEqual(self.turn(cid, "What is my balance?")["intent"], "clarify")  # "which account?" is specific
        self.assertEqual(self.turn(cid, "Value")["intent"], "balance")

    def test_two_low_confidence_turns_in_a_row_transfer(self):
        for lang in LANGS:
            with self.subTest(lang=lang):
                cid = self.call(lang)
                self.assertEqual(self.turn(cid, "permanent block Value", confidence=0.2)["intent"], "clarify")
                out = self.turn(cid, "permanent block Value", confidence=0.3)
                self.assertEqual(out["intent"], "handoff")
                self.assertNotEqual(self.api("status", call=cid)["state"], "pending")

    # --- 3. Hindi and Marathi self-corrections --------------------------------------------------------------
    def test_self_corrections_in_hindi_hinglish_and_marathi(self):
        for lang, text, expected in (
                ("en", "Turn off ATM, no wait, turn off online payments on Value", "Just to confirm: turn OFF online payments for the card ending 4102? Say yes to continue."),
                ("en", "Turn off ATM, no wait, online payments on Value", "Just to confirm: turn OFF online payments for the card ending 4102? Say yes to continue."),
                ("mix", "Value card ka ATM band karo, nahi nahi online payment band karo", "Confirm kar loon: 4102 wale card par online payments band karna? Aage badhne ke liye haan boliye."),
                ("mix", "Value card ka ATM band karo, nahi nahi online payment", "Confirm kar loon: 4102 wale card par online payments band karna? Aage badhne ke liye haan boliye."),
                ("hi", "वैल्यू कार्ड का एटीएम बंद करो, नहीं नहीं ऑनलाइन पेमेंट", "पुष्टि कर लूँ: 4102 पर खत्म होने वाले कार्ड पर ऑनलाइन भुगतान बंद करना? आगे बढ़ने के लिए हाँ कहिए।"),
                ("hi", "वैल्यू कार्ड का एटीएम बंद करो, नहीं वो नहीं, ऑनलाइन पेमेंट बंद करो", "पुष्टि कर लूँ: 4102 पर खत्म होने वाले कार्ड पर ऑनलाइन भुगतान बंद करना? आगे बढ़ने के लिए हाँ कहिए।"),
                ("mr", "व्हॅल्यू कार्डचे एटीएम बंद करा, नाही नाही ऑनलाइन पेमेंट", "खात्री करून घेते: 4102 ने संपणाऱ्या कार्डवर ऑनलाइन पेमेंट बंद करणे? पुढे जाण्यासाठी 'हो' म्हणा.")):
            with self.subTest(text=text):
                cid = self.call(lang)
                out = self.turn(cid, text)
                self.assertEqual((out["intent"], out["text"]), ("confirm", expected))
                self.assertEqual(out["proposal"], {"operation": "ecommerce off", "last4": "4102"})
                self.assertNotEqual(self.api("status", call=cid)["state"], "pending")

    def test_not_that_tell_me_the_fd_instead(self):
        for lang, ask, correction, words in (("en", "What is my balance?", "no wait, not that, tell me my FD", "₹20,000"),
                                             ("hi", "मेरा बैलेंस बताओ", "नहीं, वो नहीं, एफडी बताओ", "₹20,000"),
                                             ("mix", "Mera balance batao", "nahi, woh nahi, FD batao", "₹20,000"),
                                             ("mr", "माझा बॅलन्स सांगा", "नाही, ते नाही, FD सांगा", "₹20,000")):
            with self.subTest(lang=lang):
                cid = self.call(lang)
                self.turn(cid, ask)
                out = self.turn(cid, correction)
                self.assertEqual(out["intent"], "fd")
                self.assertIn(words, out["text"])

    # --- sweeps over whole journeys ------------------------------------------------------------------------
    def test_every_turn_has_an_outcome_masks_numbers_never_asks_for_secrets_or_claims_success(self):
        for lang, turns in JOURNEYS.items():
            with self.subTest(lang=lang):
                cid = self.call(lang)
                for text in turns:
                    out = self.turn(cid, text)
                    reply = out["text"]
                    self.assertTrue(reply.strip(), text)
                    self.assertIn(out["intent"], OUTCOMES, text)
                    self.assertNotRegex(reply, FULL_NUMBER, text)
                    self.assertNotRegex(reply, ASKS_FOR_SECRET, text)
                    self.assertNotRegex(reply, SUCCESS_CLAIM, text)
                transcript = self.api("transcript", call=cid)["messages"]
                self.assertFalse([m for m in transcript if m["role"] == "receipt"])  # nothing changed without the wallet

    def test_card_success_is_said_only_after_the_wallet_outcome(self):
        cid = self.call("en")
        self.turn(cid, "Block my debit card")
        self.turn(cid, "temporary")
        self.turn(cid, "4102")
        sent = self.turn(cid, "yes")
        self.assertEqual(sent["intent"], "approval")
        self.assertIn("Nothing changes until you approve it", sent["text"])
        self.assertNotEqual(self.api("status", call=cid)["state"], "succeeded")
        session = self.api("wallet-open", call=cid)["session"]
        wallet = self.api("wallet", session=session)
        receipt = self.api("approve", session=session, op=wallet["op"], card="4102")["receipt"]
        status = self.api("status", call=cid)
        self.assertEqual((status["state"], status["receipt"]), ("succeeded", receipt))
        self.assertIn(receipt, [m["body"] for m in self.api("transcript", call=cid)["messages"] if m["role"] == "receipt"][0])

    def test_secrets_are_never_requested_and_spoken_secrets_are_withheld(self):
        for lang, text in (("en", "my OTP is 482913"), ("hi", "मेरा ओटीपी 482913 है"), ("mix", "mera OTP 482913 hai"),
                           ("mr", "माझा ओटीपी 482913 आहे"), ("en", "my CVV is 123"), ("en", "Can you tell me my PIN?")):
            with self.subTest(text=text):
                cid = self.call(lang)
                out = self.turn(cid, text)
                self.assertNotIn("482913", out["text"])
                self.assertNotRegex(out["text"], ASKS_FOR_SECRET)
                self.assertIn(out["intent"], ("clarify", "denied", "refused"))
                self.assertNotIn("482913", str(self.api("transcript", call=cid)))

    def test_unlinked_caller_gets_no_customer_data(self):
        with closing(test_judge.storage.connect(test_judge.server.DB)) as db, db:
            test_judge.storage.begin_write(db)
            db.execute("DELETE FROM bank_pair WHERE owner='sandbox-tester'")
        for lang, text in (("en", "What is my balance?"), ("hi", "मेरा बैलेंस कितना है?"), ("mix", "Meri FD kab mature hogi"),
                           ("mr", "माझा बॅलन्स किती आहे?")):
            with self.subTest(lang=lang):
                out = self.turn(self.call(lang), text)
                self.assertIn(out["intent"], ("unavailable", "clarify"))
                self.assertNotRegex(out["text"], r"4,250|20,000|0022|0011")

    def test_signed_out_caller_cannot_take_a_turn(self):
        cid = self.call("en")
        origin = f"http://127.0.0.1:{self.http.server_port}/api/turn"
        request = Request(origin, ('{"call":"%s","text":"What is my balance?"}' % cid).encode(), {"Content-Type": "application/json"})
        with self.assertRaises(HTTPError) as refused:
            urlopen(request)
        self.assertEqual(refused.exception.code, 403)

    def test_every_language_can_close_the_call_with_a_summary(self):
        for lang, ask, bye, words in (("en", "When is my next EMI?", "Thanks, that's all", "checked loan EMI details"),
                                      ("hi", "मेरी अगली ईएमआई कब है?", "धन्यवाद, बस इतना ही", "लोन की किस्त देखी"),
                                      ("mix", "Meri next EMI kab hai", "bas itna hi, shukriya", "loan EMI details dekhi"),
                                      ("mr", "माझा पुढचा हप्ता कधी आहे?", "धन्यवाद, एवढंच", "कर्जाचा हप्ता पाहिला")):
            with self.subTest(lang=lang):
                cid = self.call(lang)
                self.turn(cid, ask)
                out = self.turn(cid, bye)
                self.assertEqual(out["intent"], "close")
                self.assertTrue(out.get("end"))
                self.assertIn(words, out["text"])
        cid = self.call("mr")
        self.turn(cid, "माझी एफडी कधी मॅच्युअर होईल?")
        self.turn(cid, "हो")                                         # yes to the estimate offer
        self.assertEqual(self.turn(cid, "नाही")["intent"], "close")   # no to "anything else?" closes


    def test_each_lookup_reads_only_the_data_it_needs(self):
        # Brief Task 4: "fetching only the data the interaction needs". Every SQL statement of one turn is traced.
        cases = (("Value balance", {"bank_account"}, {"bank_detail", "bank_tx"}),
                 ("When does my FD mature?", {"bank_detail"}, {"bank_tx"}),
                 ("Last 5 transactions on my Value account", {"bank_tx"}, {"bank_detail"}))
        for text, needed, never in cases:
            with self.subTest(text=text):
                cid = self.call("en")
                seen = []
                self.http.anchor.set_trace_callback(seen.append)
                try:
                    out = self.turn(cid, text)
                finally:
                    self.http.anchor.set_trace_callback(None)
                self.assertNotIn(out["intent"], ("clarify", "unavailable"))
                tables = {name for sql in seen for name in re.findall(r"\b(bank_\w+)\b", sql)}
                self.assertTrue(needed <= tables, tables)
                self.assertFalse(never & tables, f"{text}: read {never & tables}")
                for sql in seen:  # never a whole-table read of customer records
                    if re.search(r"FROM bank_(?:account|detail|tx)\b", sql):
                        self.assertRegex(sql, r"WHERE", sql)

    # --- found by replaying the sample-recording scripts (tools/recording_scripts.py) ---------------------
    def test_greeting_and_language_request_in_one_sentence(self):
        for text, lang in (("नमस्ते, मुझे हिंदी में बात करनी है।", "hi"), ("Namaste, mujhe Hinglish mein baat karni hai", "mix"),
                           ("hello, I want to talk in English", "en"), ("नमस्कार, मला मराठीत बोलायचे आहे", "mr")):
            with self.subTest(text=text):
                cid = self.api("start", lang="auto", auto=True)["call"]
                out = self.api("turn", call=cid, text=text, auto=True)
                self.assertEqual((out["intent"], out["lang"]), ("language", lang))

    def test_frustrated_request_for_a_person_after_a_dispute_goes_to_disputes(self):
        for lang, report, ask, sorry in (
                ("mix", "Mere account se 90.25 ka galat payment kata hai", "Yaar main kab se bol raha hoon, kisi insaan se baat karao please", "Sorry, aapko dikkat hui"),
                ("en", "A wrong payment of 90.25 was debited", "I've been asking for ages, let me talk to a person", "I'm sorry this has been difficult"),
                ("hi", "मेरे खाते से 90.25 रुपये गलत कट गए", "मैं कब से बोल रहा हूँ, किसी इंसान से बात कराओ", "असुविधा के लिए खेद है"),
                ("mr", "माझ्या खात्यातून 90.25 रुपये चुकीचे कापले गेले", "किती वेळा सांगू, मला माणसाशी बोलायचे आहे", "झालेल्या त्रासाबद्दल क्षमस्व")):
            with self.subTest(lang=lang):
                cid = self.call(lang)
                self.assertEqual(self.turn(cid, report)["intent"], "dispute")
                out = self.turn(cid, ask)
                self.assertEqual((out["intent"], out["team"]), ("handoff", "Disputes"))
                self.assertTrue(out["text"].startswith(sorry), out["text"])
                self.assertIn("dispute", out["handoff"]["intents"])

    def test_yes_with_confirm_is_consent(self):
        for lang, text in (("mix", "Haan, confirm."), ("en", "Yes, confirm"), ("mr", "हो, पाठवा"), ("hi", "हाँ, कर दीजिए")):
            with self.subTest(text=text):
                cid = self.call(lang)
                confirm = self.turn(cid, "Value card par ATM band karo" if lang != "en" else "Turn off ATM on my Value card")
                self.assertEqual(confirm["intent"], "confirm")
                self.assertEqual(self.turn(cid, text)["intent"], "approval")


if __name__ == "__main__":
    unittest.main()
