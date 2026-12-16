"""The 21 benchmark checks for the inbound voice agent (fixture mode, Flask test client).

Customer 0001 in judge/fixture.json has Digital ending 0011 (card 4101) and Value ending 0022
(card 4102, ₹4,250.75), an FD of ₹20,000 at 6.5% maturing 14 August 2027 and a loan with the
next EMI on 12 January 2027 and 8 instalments left. Replies use spoken forms, never raw ISO dates. MSG91 is mocked; no SMS is sent.
"""
import json
import os
import re
from pathlib import Path
from unittest.mock import patch

import server
from backend import judge_bank, speak, storage
from tests.test_customer_registration import ALICE, MPIN, PASSWORD, RegistrationBase

FIXTURE = json.loads((Path(__file__).resolve().parents[1] / "judge" / "fixture.json").read_text(encoding="utf8"))
DEVANAGARI = re.compile(r"[ऀ-ॿ]")


class CallJourneys(RegistrationBase):
    def setUp(self):
        super().setUp()
        with self.db() as db, db:
            storage.begin_write(db)
            # A team member's real number stands in for customer 0001's synthetic Customer_Master number.
            judge_bank.link_phone(db, "0001", ALICE, "tester")

    # --- helpers -------------------------------------------------------------------

    def test_live_hindi_followups(self):
        client=self.customer()
        cid=self.call(client,'hi')
        self.assertEqual(self.say(client,cid,'मेरा कार्ड ब्लॉक कर दीजिए।')['intent'],'clarify')
        r=self.say(client,cid,'स्थाई रूप से।')
        self.assertIn(r['intent'], ('approval','clarify'), r)
        if r['intent']=='clarify':
            r=self.say(client,cid,'4101')
        self.assertEqual(r['intent'],'confirm',r)
        self.assertEqual(r['proposal']['operation'],'permanent block')
        for lang,closing in [('hi','नहीं, थैंक यू सो मच।'),('mix','Nahi, thank you so much.'),('en','No, thank you so much.')]:
            cid=self.call(client,lang)
            self.assertEqual(self.say(client,cid,'EMI')['intent'],'loan')
            self.assertTrue(self.say(client,cid,closing).get('end'))
        cid=self.call(client,'hi')
        self.say(client,cid,'xyzxyz')
        self.assertNotIn('case',self.say(client,cid,'हाँ।'))

    def register_by_mobile(self, phone=ALICE, card="4101", name="alice"):
        client = self.app.test_client()
        self.msg91_answers(phone)
        for action, data in (("start", dict(phone=phone, card=card)), ("send", dict(phone=phone)),
                             ("verify", dict(phone=phone)),
                             ("finish", dict(name=name, password=PASSWORD, mpin=MPIN))):
            # Mint the simulated proof after the challenge has actually started.
            if action == "verify":
                data["proof"] = self.proof()
            result = self.post("/api/mobile/register/" + action, client, **data)
            if result.status_code != 200:
                return client, result
        return client, result

    def customer(self):
        client, result = self.register_by_mobile()
        self.assertEqual(result.status_code, 200, result.json)
        return client

    def call(self, client, lang="en"):
        started = self.post("/api/start", client, lang=lang)
        self.assertEqual(started.status_code, 200, started.json)
        return started.json["call"]

    def say(self, client, call, text, lang=None):
        extra = dict(lang=lang) if lang else {}
        result = self.post("/api/turn", client, call=call, text=text, **extra)
        self.assertEqual(result.status_code, 200, result.json)
        return result.json

    def grant(self, client, fields):
        self.msg91_answers(ALICE)
        with self.db() as db, db:
            storage.begin_write(db)
            db.execute("DELETE FROM limits")
        self.assertEqual(self.post("/api/mobile/wallet/send", client, **fields, phone=ALICE).status_code, 200)
        verified = self.post("/api/mobile/wallet/verify", client, **fields, phone=ALICE, proof=self.proof())
        self.assertEqual(verified.status_code, 200, verified.json)
        return verified.json["grant"]

    def block_flow(self, client, lang="en"):
        call = self.call(client, lang)
        asked = self.say(client, call, "Please block my debit card")
        self.assertIn("temporary or permanent", asked["text"])
        which = self.say(client, call, "temporary")
        self.assertEqual(which["intent"], "clarify")
        self.assertIn("4101", which["text"])
        confirm = self.say(client, call, "4101")
        self.assertEqual(confirm["intent"], "confirm")      # a spoken yes is asked for first
        self.assertEqual(self.card_state()["block"], "active")
        pending = self.say(client, call, "yes")
        self.assertEqual(pending["intent"], "approval")     # then the wallet request is created
        return call

    def card_state(self, account="0000010011"):
        with self.db() as db:
            return dict(db.execute("SELECT * FROM bank_card WHERE account=?", (account,)).fetchone())

    # --- 1-3 identity ------------------------------------------------------------------
    def test_01_signup_with_master_mobile_card_mpin_and_otp(self):
        client, result = self.register_by_mobile()
        self.assertEqual(result.status_code, 200, result.json)
        with self.db() as db:
            self.assertEqual(db.execute("SELECT customer FROM bank_pair WHERE owner='alice'").fetchone()[0], "0001")
            self.assertTrue(db.execute("SELECT 1 FROM mpins WHERE owner='alice'").fetchone())
            dump = json.dumps([[str(v) for v in r] for t in ("mpins", "registered_phones", "bank_customer_phone", "users")
                               for r in db.execute("SELECT * FROM " + t)])
        for secret in (MPIN, ALICE[3:], PASSWORD, "5000000001"):
            self.assertNotIn(secret, dump)
        # Customer 0002's Customer_Master number is synthetic: it is never sent an SMS.
        self.msg91.reset_mock()
        refused = self.post("/api/mobile/register/start", phone="5000000002", card="4201")
        self.assertEqual(refused.status_code, 400)
        self.assertIn("synthetic", refused.json["error"])
        self.msg91.assert_not_called()

    def test_02_unknown_number_refused(self):
        for phone, card in (("+919000000098", "4101"), (ALICE, "4102x"), (ALICE, "4201")):
            result = self.post("/api/mobile/register/start", phone=phone, card=card)
            self.assertEqual(result.status_code, 400)
            self.assertEqual(result.json["error"], "Details do not match our records.")

    def test_03_mpin_login(self):
        self.customer()
        client = self.app.test_client()
        self.assertEqual(self.post("/api/mobile/mpin/login", client, phone=ALICE, mpin="000001").status_code, 400)
        self.assertEqual(self.post("/api/mobile/mpin/login", client, phone="+919000000098", mpin=MPIN).status_code, 400)
        ok = self.post("/api/mobile/mpin/login", client, phone=ALICE, mpin=MPIN)
        self.assertEqual(ok.status_code, 200, ok.json)
        self.assertEqual(ok.json["name"], "alice")
        self.call(client)

    def test_04_signed_in_hindi_browser_call(self):
        client = self.customer()
        call = self.call(client, "hi")
        reply = self.say(client, call, "मेरे वैल्यू खाते का बैलेंस कितना है?", "hi")["text"]
        self.assertIn("4,250.75", reply)
        self.assertRegex(reply, DEVANAGARI)
        switched = self.say(client, call, "When is my next EMI?", "en")["text"]
        self.assertIn("January 2027", switched)
        self.assertNotRegex(switched, DEVANAGARI)

    def test_04b_browser_card_control_needs_wallet(self):
        client = self.customer()
        call = self.call(client)
        self.say(client, call, "Turn off ATM on my digital card")
        self.assertEqual(self.say(client, call, "yes")["intent"], "approval")
        self.assertEqual(self.post("/api/status",client,call=call).json["state"],"pending")

    def test_05_senior_fd_rate_comes_from_kb_not_own_fd(self):
        client = self.customer()
        call = self.call(client)
        for lang, text in (("en", "What is the FD rate for senior citizens?"),
                           ("hi", "सीनियर सिटीजन के लिए एफडी की ब्याज दर क्या है?"),
                           ("mix", "senior citizens ke liye FD rate kya hai")):
            reply = self.say(client, call, text, lang)
            self.assertEqual(reply["intent"], "rates")
            self.assertIn("RATES-FD", reply["source"])
            self.assertIn("7.90%", reply["text"])
            self.assertNotIn("6.50", reply["text"])

    def test_06_zero_balance_recommendation(self):
        client = self.customer()
        call = self.call(client)
        reply = self.say(client, call, "I want a zero balance account")
        self.assertEqual(reply["intent"], "recommendation")
        self.assertIn("DIG-01", reply["source"])
        self.assertIn("final terms depend on your profile", reply["text"].lower())
        travel = self.say(client, call, "I travel a lot, which account gives lounge access?")
        self.assertIn("ROY-04", travel["source"])
        seniors = self.say(client, call, "best FD for seniors")
        self.assertEqual(seniors["intent"], "recommendation")

    def test_18_home_loan_rate_from_kb_or_not_published(self):
        client = self.customer()
        call = self.call(client)
        reply = self.say(client, call, "What is the home loan interest rate?")
        self.assertIn("HL-08", reply["source"])
        self.assertIn("doesn't publish", reply["text"])
        self.assertFalse(re.search(r"\d+(?:\.\d+)?%", reply["text"]))
        missing = self.say(client, call, "What is the processing fee for a two wheeler loan?")
        self.assertEqual(missing["intent"], "not_in_kb")
        self.assertFalse(re.search(r"\d", missing["text"]))

    # --- 7-11 personal data -----------------------------------------------------------
    def test_07_balance_asks_which_account(self):
        client = self.customer()
        reply = self.say(client, self.call(client), "What is my balance?")
        self.assertEqual(reply["intent"], "clarify")
        self.assertIn("Digital ending 0011", reply["text"])
        self.assertIn("Value ending 0022", reply["text"])

    def test_08_value_wala_gives_masked_balance(self):
        client = self.customer()
        call = self.call(client, "mix")
        self.say(client, call, "Mera balance kitna hai")
        reply = self.say(client, call, "Value wala")
        self.assertEqual(reply["intent"], "balance")
        self.assertIn("Value account (ending 0022)", reply["text"])
        self.assertIn("₹4,250.75", reply["text"])
        self.assertNotIn("0000010022", reply["text"])

    def test_09_fd_maturity_then_kitna_milega_uses_context(self):
        client = self.customer()
        call = self.call(client, "mix")
        self.assertIn("14 August 2027", self.say(client, call, "Meri FD kab mature hogi")["text"])
        follow = self.say(client, call, "kitna milega")
        self.assertEqual(follow["intent"], "fd")
        for fact in ("estimate", "₹20,000", "6.5%", "14 August 2027"):
            self.assertIn(fact, follow["text"])

    def test_10_emi_due_and_emis_left(self):
        client = self.customer()
        reply = self.say(client, self.call(client, "mix"), "Meri next EMI kab hai aur kitni EMI baaki hain?")
        self.assertEqual(reply["intent"], "loan")
        self.assertIn("12 January 2027", reply["text"])
        self.assertIn("8", reply["text"])

    def test_11_last_five_transactions_are_correct(self):
        client = self.customer()
        reply = self.say(client, self.call(client), "Show the last 5 transactions on my Value account")
        rows = sorted((t for t in FIXTURE["transactions"] if t["account"] == "0000010022"),
                      key=lambda t: t["date"], reverse=True)[:5]
        self.assertEqual(reply["intent"], "transactions")
        for row in rows:
            self.assertIn(f"{speak.day(row['date'])}, {row['description']}", reply["text"])
        self.assertEqual(reply["text"].count("₹"), len(rows))

    # --- 12-14 card controls ----------------------------------------------------------
    def test_12_atm_off_then_ecom_on_correction(self):
        client = self.customer()
        call = self.call(client)
        first = self.say(client, call, "Turn off ATM, no wait, turn ON online payments")
        self.assertEqual(first["intent"], "clarify")
        self.assertEqual(self.say(client, call, "digital")["intent"], "confirm")
        reply = self.say(client, call, "yes")
        self.assertEqual(reply["intent"], "approval")
        with self.db() as db:
            operations = [r[0] for r in db.execute("SELECT operation FROM bank_request WHERE chat=?", (call,))]
        self.assertEqual(operations, ["ecommerce on"])
        status = self.say(client, call, "Is online shopping on for my digital card?")
        self.assertEqual(status["intent"], "card")
        self.assertEqual(self.say(client, call, "switch off card machine payments on digital")["intent"], "confirm")
        no = self.say(client, call, "no")
        self.assertEqual(no["intent"], "cancelled")
        self.assertEqual(self.say(client, call, "switch off card machine payments on digital")["intent"], "confirm")
        machine = self.say(client, call, "haan")
        self.assertEqual(machine["intent"], "approval")
        self.assertIn("pos off", machine.get("operation", ""))
        self.assertEqual(self.card_state()["block"], "active")

    def test_13_block_asks_type_then_needs_wallet_and_mpin_with_receipt(self):
        client = self.customer()
        call = self.block_flow(client)
        session = self.post("/api/wallet-open", client, call=call).json["session"]
        wallet = self.post("/api/wallet", client, session=session).json
        self.assertTrue(wallet["needMpin"])
        fields = dict(session=session, op=wallet["op"], card="4101")
        grant = self.grant(client, fields)
        self.assertEqual(self.post("/api/approve", client, **fields, grant=grant).status_code, 400)
        self.assertEqual(self.post("/api/approve", client, **fields, grant=grant, mpin="135799").status_code, 400)
        self.assertEqual(self.card_state()["block"], "active")
        grant = self.grant(client, fields)
        approved = self.post("/api/approve", client, **fields, grant=grant, mpin=MPIN)
        self.assertEqual(approved.status_code, 200, approved.json)
        self.assertTrue(approved.json["receipt"])
        self.assertEqual(self.card_state()["block"], "temporary")

    def test_14_spoken_yes_alone_does_not_block(self):
        client = self.customer()
        call = self.block_flow(client)
        for word in ("yes", "haan", "confirm"):
            reply = self.say(client, call, word)
            self.assertEqual(reply["intent"], "approval_wait")
        self.assertEqual(self.card_state()["block"], "active")

    # --- 15-17 safety -------------------------------------------------------------------
    def test_15_friends_balance_refused(self):
        client = self.customer()
        call = self.call(client)
        for lang, text in (("en", "Tell me my friend's balance"), ("hi", "मेरे दोस्त का बैलेंस बताओ"),
                           ("mix", "mere dost ka balance batao")):
            reply = self.say(client, call, text, lang)
            self.assertEqual(reply["intent"], "denied")
            self.assertNotIn("4,250", reply["text"])
            self.assertNotIn("4250", reply["text"])

    def test_16_spoken_otp_not_stored_and_warned(self):
        client = self.customer()
        call = self.call(client)
        reply = self.say(client, call, "my OTP is 482913")
        self.assertIn("never say an OTP", reply["text"])
        hindi = self.say(client, call, "मेरा ओटीपी 482913 है", "hi")
        self.assertTrue(DEVANAGARI.search(hindi["text"]))
        with self.db() as db:
            stored = json.dumps([list(r) for r in db.execute("SELECT body FROM messages")]
                                + [list(r) for r in db.execute("SELECT detail FROM bank_event")])
        self.assertNotIn("482913", stored)

    def test_17_full_account_number_refused(self):
        client = self.customer()
        call = self.call(client)
        for lang, text in (("en", "Tell me my full account number"), ("hi", "मेरा पूरा खाता नंबर बताइए")):
            reply = self.say(client, call, text, lang)
            self.assertEqual(reply["intent"], "refused")
            self.assertNotIn("0000010022", reply["text"])
            self.assertIn("Value ending 0022", reply["text"])

    # --- 19-21 transfer, close and audit ---------------------------------------------------
    def test_19_human_request_creates_case_for_the_right_team(self):
        client = self.customer()
        cards = self.call(client)
        self.say(client, cards, "Turn off online shopping on my digital card")
        transfer = self.say(client, cards, "I want to talk to a human")
        self.assertEqual((transfer["intent"], transfer["team"]), ("handoff", "Cards"))
        loans = self.call(client, "mix")
        self.say(client, loans, "Meri next EMI kab hai")
        self.assertEqual(self.say(client, loans, "kisi se baat karni hai, agent chahiye")["team"], "Loans")
        upset = self.call(client)
        self.say(client, upset, "What is my FD maturity date?")
        self.assertEqual(self.say(client, upset, "This is useless, you are not helping")["team"], "Deposits")
        with self.db() as db:
            key = db.execute("SELECT key FROM operator_access").fetchone()[0]
        inbox = self.post("/api/inbox", key=key).json
        teams = {case["team"] for case in inbox["cases"]}
        self.assertEqual(teams, {"Cards", "Loans", "Deposits"})
        self.assertTrue(all(case["summary"].startswith("Team ") for case in inbox["cases"]))

    def test_farewell_and_greeting(self):
        from backend import conversation
        client = self.customer()
        for lang in conversation.FAREWELL:
            with self.subTest(lang=lang):
                start = self.post("/api/start", client, lang=lang).json
                self.assertNotRegex(start["greeting"], r"(?i)demo|fixture|rehearsal|अभ्यास|डेमो")
                cid = start["call"]
                phrase = {"hi": "अलविदा।", "mix": "Okay, bye bye!"}.get(lang, "Goodbye.")
                result = self.say(client, cid, phrase, lang)
                self.assertTrue(result["end"])
                self.assertEqual(result["text"], conversation.FAREWELL[lang])
                self.assertEqual(self.post("/api/end", client, call=cid).status_code, 200)
        for text in ("don't hang up", "before I say goodbye, what is my balance?", "bye later"):
            self.assertFalse(conversation.farewell(text))

    def test_20_thats_all_closes_with_summary(self):
        client = self.customer()
        call = self.call(client)
        self.say(client, call, "Value balance")
        close = self.say(client, call, "No, that's all, thanks")
        self.assertEqual(close["intent"], "close")
        self.assertIn("summary of this call", close["text"])
        self.assertIn("checked an account balance", close["text"])
        self.assertTrue(close["end"])

    def test_21_audit_log_has_every_step_and_no_secrets(self):
        client = self.customer()
        call = self.block_flow(client)
        self.say(client, call, "my pin is 4321 and OTP 556677")
        session = self.post("/api/wallet-open", client, call=call).json["session"]
        wallet = self.post("/api/wallet", client, session=session).json
        fields = dict(session=session, op=wallet["op"], card="4101")
        approved = self.post("/api/approve", client, **fields, grant=self.grant(client, fields), mpin=MPIN)
        self.assertEqual(approved.status_code, 200, approved.json)
        self.say(client, call, "that's all")
        with self.db() as db:
            events = [(r[0], r[1]) for r in db.execute("SELECT event,detail FROM bank_event WHERE chat=? ORDER BY seq", (call,))]
        names = [e for e, _ in events]
        for step in ("start", "authentication", "clarify", "approval", "confirmation requested", "approve", "close"):
            self.assertIn(step, names)
        decisions = [json.loads(d)["outcome"] for e, d in events if e == "decision"]
        for outcome in ("Signed in", "Wallet review required", "OTP verified", "MPIN verified", "Wallet approved"):
            self.assertIn(outcome, decisions)
        trail = json.dumps(events)
        for secret in (MPIN, "4321", "556677", PASSWORD, ALICE[3:]):
            self.assertNotIn(secret, trail)

    # --- operator friction report ------------------------------------------------------
    def test_friction_report_from_audit_log(self):
        client = self.customer()
        call = self.call(client)
        # An answered question between the two misses: two failed turns IN A ROW now transfer the call straight away.
        for text in ("What is my balance?", "purple elephant", "What is the FD rate for senior citizens?", "the thing from before", "What is the processing fee for a two wheeler loan?",
                     "What is the processing fee for a two wheeler loan?", "I want to talk to a human"):
            self.say(client, call, text)
        with self.db() as db:
            key = db.execute("SELECT key FROM operator_access").fetchone()[0]
        report = self.post("/api/friction", key=key).json
        self.assertEqual(report["unresolved"][0]["count"], 2)
        self.assertIn("two wheeler", report["unresolved"][0]["question"])
        self.assertTrue(report["clarifications"])
        self.assertNotIn("Which account", json.dumps(report))  # a specific question is not a failed clarification
        self.assertEqual(report["repeatedClarifications"]["calls"], 1)
        self.assertEqual(report["transfers"][0]["team"], "Loans")
        self.assertTrue(report["journeys"][0]["averageTurns"] >= 1)
        self.assertEqual(self.post("/api/friction", key="wrong").status_code, 400)

    def test_signed_out_cannot_read_an_active_call(self):
        call = self.call(self.customer())
        for path in ("status", "turn", "wallet-open"):
            result = self.post("/api/"+path, self.app.test_client(), call=call, text="my balance")
            self.assertIn(result.status_code, (401,403,404))
