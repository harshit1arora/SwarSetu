import hashlib
import json
import os
import secrets
import statistics
import time
import unittest
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from pathlib import Path
from unittest.mock import patch
from urllib.error import HTTPError
from urllib.request import Request, urlopen

from backend import speak
from backend import judge_bank
import server
from backend import storage
from tests import test_flow

FIXTURE = (Path(__file__).resolve().parents[1] / "judge") / "fixture.json"


class JudgeJourney(unittest.TestCase):
    def setUp(self):
        self.env = patch.dict(
            os.environ,
            {"SWARSETU_DATA_MODE": "fixture", "DATABASE_URL": "", "GROQ_API_KEY": ""},
        )
        self.env.start()
        self.addCleanup(self.env.stop)
        test_flow.Workflow.setUpClass.__func__(type(self))
        self.addCleanup(test_flow.Workflow.tearDownClass.__func__, type(self))
        self.fixture = json.loads(FIXTURE.read_text(encoding="utf8"))
        with closing(storage.connect(server.DB)) as db, db:
            storage.begin_write(db)
            for _ in range(2):
                judge_bank.load(
                    db, self.fixture, hashlib.sha256(FIXTURE.read_bytes()).hexdigest()
                )
            db.execute("INSERT INTO bank_pair VALUES('sandbox-tester','0001')")
            self.key = db.execute("SELECT key FROM operator_access").fetchone()[0]

    api = test_flow.Workflow.api

    def test_web_call_corrections(self):
        cid=self.api("start",lang="hi")["call"]
        def speak(q):
            return self.api("turn",call=cid,lang="hi",text=q)["text"]
        self.assertIn("1412",speak("मेरा क्रेडिट कार्ड ब्लॉक कर दो"))
        speak("कुछ समय के लिए")
        speak("हाँ")
        first=self.api("status",call=cid)
        self.assertEqual(first["target"],"1412")
        speak("डेबिट कार्ड")
        self.assertEqual(self.api("status",call=cid)["state"],"cancelled")
        speak("4102")
        speak("हाँ")
        second=self.api("status",call=cid)
        self.assertEqual(second["target"],"4102")
        self.assertNotEqual(first["op"],second["op"])
        session=self.api("wallet-open",call=cid)["session"]
        with self.assertRaises(HTTPError):
            self.api("approve",session=session,op=first["op"],card="1412")
        speak("नहीं 9999")
        self.assertEqual(self.api("status",call=cid)["state"],"cancelled")
        self.api("end",call=cid)
        with self.assertRaises(HTTPError):
            speak("balance")

    def test_card_dialog_languages(self):
        cases=['en|Please block my credit card|No, debit card 4102 instead|temporary','hi|मेरा क्रेडिट कार्ड ब्लॉक कर दीजिए|नहीं डेबिट कार्ड ४१०२|अस्थायी','mix|Credit card block kar do|Nahi debit card 4102 wala|temporary','gu|મારું ક્રેડિટ કાર્ડ બ્લોક કરો|ડેબિટ કાર્ડ 4102|કામચલાઉ','mr|माझे क्रेडिट कार्ड ब्लॉक करा|डेबिट कार्ड 4102|तात्पुरते','ta|கிரெடிட் கார்டை பிளாக் செய்யவும்|டெபிட் கார்டு 4102|தற்காலிகம்','te|క్రెడిట్ కార్డు బ్లాక్ చేయండి|డెబిట్ కార్డు 4102|తాత్కాలికం','kn|ಕ್ರೆಡಿಟ್ ಕಾರ್ಡ್ ಬ್ಲಾಕ್ ಮಾಡಿ|ಡೆಬಿಟ್ ಕಾರ್ಡ್ 4102|ತಾತ್ಕಾಲಿಕ','ml|ക്രെഡിറ്റ് കാർഡ് ബ്ലോക്ക് ചെയ്യൂ|ഡെബിറ്റ് കാർഡ് 4102|താൽക്കാലികം','bn|ক্রেডিট কার্ড ব্লক করুন|ডেবিট কার্ড 4102|সাময়িক','pa|ਕ੍ਰੈਡਿਟ ਕਾਰਡ ਬਲੌਕ ਕਰੋ|ਡੈਬਿਟ ਕਾਰਡ 4102|ਆਰਜ਼ੀ','as|ক্ৰেডিট কাৰ্ড ব্লক কৰক|ডেবিট কাৰ্ড 4102|অস্থায়ী','or|କ୍ରେଡିଟ୍ କାର୍ଡ ବ୍ଲକ କରନ୍ତୁ|ଡେବିଟ୍ କାର୍ଡ 4102|ଅସ୍ଥାୟୀ']
        for group in cases:
            lang,*questions=group.split("|")
            with self.subTest(lang=lang):
                cid=self.api("start",lang=lang)["call"]
                replies=[self.api("turn",lang=lang,call=cid,text=q) for q in questions]
                self.assertIn("1412",replies[0]["text"])
                self.assertEqual(replies[-1]["intent"],"confirm")
                self.assertEqual(self.api("turn",lang=lang,call=cid,text="yes")["intent"],"approval")
                status=self.api("status",call=cid)
                self.assertEqual((status["target"],status["state"]),("4102","pending"))
                self.api("end",call=cid)
    def confirmed(self, cid, text):
        """A caller turn; when the agent asks for a spoken yes before a card change, say yes."""
        out = self.api("turn", call=cid, text=text)
        if out.get("intent") == "confirm":
            out = self.api("turn", call=cid, text="yes")
        return out

    def test_language_and_recap(self):
        from backend.conversation import COPY
        cid=self.api("start",lang="en")["call"]
        self.api("turn",call=cid,text="next EMI date")
        for code,fields in COPY.items():
            command="Switch to "+fields[0].split("|")[0]
            self.assertEqual(self.api("turn",call=cid,text=command)["lang"],code)
            risk=self.api("turn",call=cid,text="someone asked me to share my OTP")
            self.assertTrue(risk["text"].startswith(fields[1]))
            if risk.get("reauth"):
                # A repeated fraud report revokes this session. Reauthenticate the fixture.
                with closing(storage.connect(server.DB)) as db,db:
                    storage.begin_write(db)
                    self.cookie=server.issue_session(db,"sandbox-tester","")[1].split(";")[0]
            self.assertEqual(self.api("status",call=cid)["state"], "idle")
        self.api("turn",call=cid,text="Hindi mein bolo")
        result=self.api("end",call=cid,trace=True)
        self.assertIn(COPY["hi"][5], result["recap"]["topics"])
        history=self.api("transcript",call=cid,lang="hi")
        self.assertEqual(history["recap"],result["recap"])

    def test_four_journeys(self):
        for lang, question in [
            ("mix", "Meri next EMI kab hai, aur kitni baaki hain?"),
            ("hi", "अगली किस्त कब है और कितनी बाकी हैं?"),
            ("en", "When is my next loan instalment due?"),
        ]:
            cid = self.api("start", lang=lang)["call"]

            def turn(q):
                return self.confirmed(cid, q)

            loan = self.fixture["customers"][0]["loan"]
            for q in (question, "aur kitni baaki hain?"):
                out = turn(q)
                self.assertIn(speak.day(loan["due"], lang), out["text"])
                self.assertIn(str(loan["remaining"]), out["text"])
            self.assertIn(
                speak.day(self.fixture["customers"][0]["fd"]["maturity"], lang),
                turn("FD maturity?")["text"],
            )
            self.assertEqual(turn("recent transactions")["intent"], "clarify")
            turn("Value")
            self.assertIn("₹60", turn("just the latest one")["text"])
            out = turn("fixture deposit")
            self.assertTrue(out["text"].startswith(self.fixture["articles"][0][lang]))
            self.assertIn("section 1", out["source"])
            self.assertTrue(
                turn("practice eligibility")["text"].startswith(self.fixture["articles"][1][lang])
            )
            self.assertEqual(turn("tomorrow's gold price?")["intent"], "clarify")
            turn("my password is secret-test-phrase")
            self.assertNotIn(
                "secret-test-phrase", str(self.api("transcript", call=cid))
            )
            case = turn("human representative")["case"]
            queue = self.api("inbox", key=self.key)["cases"]
            item = next(x for x in queue if x["ref"] == case)
            events = [x["event"] for x in item["events"]]
            for event in (
                "start",
                "loan",
                "fd",
                "transactions",
                "knowledge",
                "clarify",
                "handoff",
            ):
                self.assertIn(event, events)

    def test_other_card_correction_during_the_read_back(self):
        # Fixture customer 0001 has two debit cards: Digital 4101 and 4102. Correcting to "the other one" before saying
        # yes re-reads the same change for 4102; nothing reaches the wallet until the yes.
        for lang, first, correction, yes in (
                ("en", "temporarily block my Digital card", "Sorry, the other card", "yes"),
                ("mix", "temporary block Digital", "Sorry, doosre account ka", "haan"),
                ("hi", "डिजिटल कार्ड अस्थायी रूप से ब्लॉक करो", "नहीं, दूसरे खाते वाला कार्ड", "हाँ"),
                ("mr", "डिजिटल कार्ड तात्पुरते ब्लॉक करा", "नाही, दुसऱ्या खात्याचे कार्ड", "हो")):
            with self.subTest(lang=lang):
                cid = self.api("start", lang=lang)["call"]
                read_back = self.api("turn", call=cid, text=first)
                self.assertEqual(read_back["intent"], "confirm", read_back["text"])
                self.assertIn("4101", read_back["text"])
                corrected = self.api("turn", call=cid, text=correction)
                self.assertEqual(corrected["intent"], "confirm", corrected["text"])
                self.assertIn("4102", corrected["text"])
                self.assertNotIn("4101", corrected["text"])
                self.assertEqual(self.api("status", call=cid)["state"], "idle")  # nothing sent to the wallet yet
                sent = self.api("turn", call=cid, text=yes)
                self.assertEqual(sent["intent"], "approval", sent["text"])
                wallet = self.api("wallet", session=self.api("wallet-open", call=cid)["session"])
                self.assertEqual(wallet["target"], "4102")
                self.api("end", call=cid)

    def test_control_corrections_and_concurrency(self):
        a = self.api("start", lang="mix")["call"]
        b = self.api("start", lang="en")["call"]

        def turn(cid, q):
            return self.confirmed(cid, q)

        self.assertEqual(turn(a, "temporary block my card")["intent"], "clarify")
        turn(a, "Digital")
        sa = self.api("wallet-open", call=a)["session"]
        initial = self.api("wallet", session=sa)
        self.assertEqual(initial["target"], "4101")
        turn(a, "Sorry, doosre account ka")
        with self.assertRaises(HTTPError):
            self.api("approve", session=sa, op=initial["op"], card="4101")
        wa = self.api("wallet", session=sa)
        self.assertEqual(wa["target"], "4102")
        with self.assertRaises(HTTPError):
            self.api("approve", session=sa, op=wa["op"], card="4101")
        turn(b, "permanent block Value")
        sb = self.api("wallet-open", call=b)["session"]
        wb = self.api("wallet", session=sb)

        def approve(pair):
            session, w = pair
            try:
                return self.api("approve", session=session, op=w["op"], card="4102")[
                    "receipt"
                ]
            except HTTPError:
                return None

        with ThreadPoolExecutor(2) as pool:
            receipts = list(pool.map(approve, [(sa, wa), (sb, wb)]))
        self.assertEqual(sum(bool(r) for r in receipts), 1)
        winner = (sa, wa) if receipts[0] else (sb, wb)
        self.assertIn(approve(winner), receipts)
        with closing(storage.connect(server.DB)) as db:
            self.assertEqual(db.execute("SELECT COUNT(*) FROM audit").fetchone()[0], 1)
        self.assertIn("block", winner[1]["operation"])
        turn(b, "disable ATM Digital")
        w = self.api("wallet", session=sb)
        self.assertEqual(w["operation"], "atm off")
        self.api("approve", session=sb, op=w["op"], card="4101")
        self.assertIn("ATM withdrawals off", turn(b, "Digital card status")["text"])

    def test_correct_then_cancel_or_approve(self):
        for lang, cancel in (("hi", True), ("mix", False)):
            cid = self.api("start", lang=lang)["call"]
            def turn(q):
                return self.confirmed(cid, q)
            self.assertEqual(turn("temporary block my debit card")["intent"], "clarify")
            turn("Digital")
            session = self.api("wallet-open", call=cid)["session"]
            first = self.api("wallet", session=session)
            corrected = turn("Nahi, doosre account wala card. Pehla wala mat block karna.")
            self.assertIn("4102", corrected["text"])
            final = self.api("wallet", session=session)
            self.assertEqual(final["operation"], "temporary block")
            with self.assertRaises(HTTPError):
                self.api("approve", session=session, op=first["op"], card="4101")
            if cancel:
                self.api("decline", session=session, op=final["op"])
            else:
                self.api("approve", session=session, op=final["op"], card="4102")
            with closing(storage.connect(server.DB)) as db:
                states = dict(db.execute("SELECT a.card,c.block FROM bank_account a JOIN bank_card c ON a.id=c.account WHERE a.customer='0001'"))
                self.assertEqual(states, {"1412":"active", "4101":"active", "4102":"active" if cancel else "temporary"})
                self.assertEqual(db.execute("SELECT count(*) FROM audit").fetchone()[0], int(not cancel))

    def test_each_card_channel_changes_only_the_selected_account(self):
        cid = self.api("start", lang="mix")["call"]
        session = self.api("wallet-open", call=cid)["session"]
        for command, field, value in (("enable ecommerce", "ecommerce", 1),
                                      ("disable POS", "pos", 0), ("disable ATM", "atm", 0)):
            self.confirmed(cid, command + " Digital")
            pending = self.api("wallet", session=session)
            self.api("approve", session=session, op=pending["op"], card="4101")
            with closing(storage.connect(server.DB)) as db:
                self.assertEqual(db.execute(f"SELECT {field} FROM bank_card WHERE account=?", ("0000010011",)).fetchone()[0], value)
                self.assertEqual(db.execute("SELECT revision FROM bank_card WHERE account=?", ("0000010022",)).fetchone()[0], 0)

    def test_unresolved_acoustic_card_trials_remain_safe(self):
        for lang, transcript, confidence in (("hi", "मेरा रास्ता रूप से थी", .80), ("mix", "मेरा वैल्यू था", .44)):
            cid = self.api("start", lang=lang)["call"]
            response = self.api("turn", call=cid, text=transcript, confidence=confidence)
            self.assertEqual(response["intent"], "clarify")
            self.assertEqual(self.api("status", call=cid)["state"], "idle")

    def test_unpaired_and_cross_owner(self):
        origin = f"http://127.0.0.1:{self.http.server_port}/api/"

        def post(path, data, cookie=""):
            with urlopen(
                Request(
                    origin + path,
                    json.dumps(data).encode(),
                    {"Content-Type": "application/json", "Cookie": cookie},
                )
            ) as res:
                return json.load(res), res.headers.get("Set-Cookie", "").split(";")[0]

        a = self.api("start", lang="en")["call"]
        with self.assertRaises(HTTPError):
            post("account/signup", dict(name="other-user", password=secrets.token_urlsafe(15)))
        with closing(storage.connect(server.DB)) as db, db:
            storage.begin_write(db)
            server.create_user(db, "other-user", secrets.token_urlsafe(15))
            cookie = server.issue_session(db, "other-user", "")[1].split(";")[0]
        with self.assertRaises(HTTPError):
            post("turn", dict(call=a, text="loan"), cookie)
        with self.assertRaises(HTTPError):
            post("start", dict(lang="en"))
        other = post("start", dict(lang="en"), cookie)[0]["call"]
        r = post("turn", dict(call=other, text="balance", customer="0001"), cookie)[0]
        self.assertEqual(r["intent"], "unavailable")
        with self.assertRaises(HTTPError):
            post("inbox", dict(key="incorrect"), cookie)

    def test_concurrent_reads(self):
        def session(customer):
            start = time.perf_counter()
            cid = self.api("start", lang="en")["call"]
            output = self.api("turn", call=cid, text="Digital balance")
            self.assertIn("₹0", output["text"])
            return (time.perf_counter() - start) * 1000

        with ThreadPoolExecutor(4) as pool:
            times = list(pool.map(session, range(12)))
        print(
            f"Concurrent HTTP start+turn (12 sessions, 4 workers, one owner) median {statistics.median(times):.1f}ms, nearest-rank p95 {max(times):.1f}ms"
        )

    def test_signed_phone_fixture_and_replay(self):
        from flask import Flask
        from xml.etree import ElementTree as ET
        from twilio.request_validator import RequestValidator
        from backend import inbound

        origin = f"http://127.0.0.1:{self.http.server_port}"
        token = "fixture-signing-secret"
        with patch.dict(
            os.environ,
            dict(
                TWILIO_AUTH_TOKEN=token,
                TWILIO_PHONE_NUMBER="+12025550123",
                PUBLIC_ORIGIN=origin,
                TWILIO_VERIFY_SERVICE_SID="",
                SMS_PROVIDER="",
            ),
        ):
            app = Flask(__name__)
            inbound.install(app)
            client = app.test_client()
            sid = "CA" + "e" * 32

            def dial(path, **fields):
                fields.update(CallSid=sid, To="+12025550123")
                signature = RequestValidator(token).compute_signature(
                    origin + path, fields
                )
                r = client.post(
                    path, data=fields, headers={"X-Twilio-Signature": signature}
                )
                self.assertEqual(r.status_code, 200)
                return ET.fromstring(r.data)

            def dest(xml):
                return xml.find("Gather").get("action").removeprefix(origin)

            start = self.api("start", lang="mix")
            menu = dial("/phone/incoming")
            paired = dial(dest(menu), Digits=start["phoneCode"])
            low = dial(
                dest(paired), SpeechResult="permanent block Digital", Confidence="0.20"
            )
            self.assertEqual(self.api("status", call=start["call"])["state"], "idle")
            path = dest(low)
            exact = dict(
                SpeechResult="Meri next EMI kab hai, aur kitni baaki hain?",
                Confidence="0.96",
            )
            ans = dial(path, **exact)
            self.assertIn(
                "12 January 2027", "".join(ans.itertext())  # Hinglish replies use Roman script
            )
            self.assertEqual(ET.tostring(ans), ET.tostring(dial(path, **exact)))
            self.assertIn("8 EMIs", "".join(ans.itertext()))
            asked = dial(dest(ans), SpeechResult="temporarily block my Digital card")
            self.assertEqual(self.api("status", call=start["call"])["state"], "idle")  # waits for a spoken yes
            offer = dial(dest(asked), SpeechResult="haan")
            first = self.api("status", call=start["call"])
            self.assertEqual(first["target"], "4101")
            review = dial(dest(offer), SpeechResult="Digital nahi, Value wala")
            spoken_review = "".join(review.itertext())
            self.assertIn("temporarily block", spoken_review)
            self.assertIn("4102", spoken_review)
            self.assertNotIn("4101", spoken_review)
            corrected = dial(dest(review), SpeechResult="haan")
            second = self.api("status", call=start["call"])
            self.assertEqual(second["target"], "4102")
            self.assertNotEqual(first["op"], second["op"])
            wallet = self.api("wallet-open", call=start["call"])
            self.api("approve", session=wallet["session"], card="4102", op=second["op"])
            with closing(storage.connect(server.DB)) as db:
                rows = db.execute("SELECT a.card,c.block FROM bank_card c JOIN bank_account a ON a.id=c.account WHERE a.customer='0001' ORDER BY a.card").fetchall()
                self.assertEqual(dict(rows), {"1412":"active","4101":"active","4102":"temporary"})
            nxt = dial(dest(corrected), SpeechResult="human representative")
            self.assertIn("CASE-", "".join(nxt.itertext()))
            self.assertEqual(len(self.api("inbox", key=self.key)["cases"]), 1)

    def test_stale_expired_canceled_and_storage_error(self):
        cid = self.api("start", lang="en")["call"]
        session = self.api("wallet-open", call=cid)["session"]

        def pending(q):
            self.confirmed(cid, q)
            return self.api("wallet", session=session)["op"]

        op = pending("disable POS Digital")
        self.api("decline", session=session, op=op)
        with self.assertRaises(HTTPError):
            self.api("approve", session=session, op=op, card="4101")
        self.api("retry", call=cid, op=op)
        w = self.api("wallet", session=session)
        self.assertEqual((w["operation"], w["target"]), ("pos off", "4101"))
        with closing(storage.connect(server.DB)) as db, db:
            db.execute("UPDATE calls SET until=0 WHERE id=?", (cid,))
        with self.assertRaises(HTTPError):
            self.api("approve", session=session, op=w["op"], card="4101")
        self.assertEqual(self.api("status", call=cid)["state"], "expired")
        op = pending("disable POS Digital")
        with closing(storage.connect(server.DB)) as db, db:
            db.execute(
                "CREATE TRIGGER fail_receipt BEFORE INSERT ON audit BEGIN SELECT RAISE(ABORT,'fixture error'); END"
            )
        with self.assertRaises(HTTPError):
            self.api("approve", session=session, op=op, card="4101")
        with closing(storage.connect(server.DB)) as db:
            self.assertEqual(
                db.execute(
                    "SELECT pos FROM bank_card WHERE account='0000010011'"
                ).fetchone()[0],
                1,
            )
            self.assertEqual(db.execute("SELECT COUNT(*) FROM audit").fetchone()[0], 0)

    def test_uncertain_speech_cannot_open_confirmation(self):
        cid = self.api("start", lang="en")["call"]
        for attrs, intent in [
            ({"confidence": 0.12}, "clarify"),
            ({"final": False}, "interim"),
        ]:
            result = self.api("turn", call=cid, text="permanent block Value", **attrs)
            self.assertEqual(result["intent"], intent)
            self.assertEqual(self.api("status", call=cid)["state"], "idle")
        self.assertNotIn("permanent block Value", str(self.api("transcript", call=cid)))

    def test_standalone_ivr_fixture_approval(self):
        from flask import Flask
        from xml.etree import ElementTree as ET
        from twilio.request_validator import RequestValidator
        from backend import inbound
        from backend import mobile_auth

        origin = "https://standalone.example"
        tok = "local-only-test"
        number = "+12025550121"
        caller = "+12025550122"
        with (
            patch.dict(
                os.environ,
                dict(
                    TWILIO_AUTH_TOKEN=tok,
                    TWILIO_ACCOUNT_SID="ACfixture",
                    SWARSETU_LEGACY_MOBILE="1",TWILIO_VERIFY_SERVICE_SID="VAfixture",
                    TWILIO_PHONE_NUMBER=number,
                    PUBLIC_ORIGIN=origin,
                    SMS_PROVIDER="",
                ),
            ),
            patch.object(
                mobile_auth,
                "verify",
                side_effect=lambda phone, code=None: (
                    None
                    if phone == caller and code in (None, "123456")
                    else self.fail("Unexpected OTP")
                ),
            ),
        ):
            app = Flask(__name__)
            mobile_auth.install(app)
            inbound.install(app)
            client = app.test_client()
            self.assertEqual(
                client.post(
                    "/api/mobile/register",
                    json=dict(phone=caller, otp="123456", mpin="483927"),
                ).status_code,
                200,
            )
            with closing(storage.connect(server.DB)) as db, db:
                owner = db.execute(
                    "SELECT owner FROM mobile_users WHERE phone=?", (caller,)
                ).fetchone()[0]
                db.execute("INSERT INTO bank_pair VALUES(?,?)", (owner, "0002"))

            def voice(path, **fields):
                fields.update(CallSid="CA" + "f" * 32, From=caller, To=number)
                sig = RequestValidator(tok).compute_signature(origin + path, fields)
                res = client.post(
                    path, data=fields, headers={"X-Twilio-Signature": sig}
                )
                self.assertEqual(res.status_code, 200)
                return ET.fromstring(res.data)

            def dest(xml):
                gather = xml.find("Gather")
                return (
                    gather.get("action")
                    if gather is not None
                    else xml.findtext("Redirect")
                ).removeprefix(origin)

            first = voice("/phone/incoming")
            otp = voice(dest(first), SpeechResult="Hinglish")
            mpin = voice(dest(otp), Digits="123456")
            redirect = voice(dest(mpin), Digits="483927")
            hello = voice(dest(redirect))
            asked = voice(dest(hello), SpeechResult="disable ATM Digital")
            self.assertNotIn("Press two", "".join(asked.itertext()))   # no wallet request before the spoken yes
            offer = voice(dest(asked), SpeechResult="haan")
            menu = voice(dest(offer), Digits="2")
            review = voice(dest(menu), Digits="4201")
            self.assertIn("एटीएम उपयोग बंद", "".join(review.itertext()))
            done = voice(dest(review), Digits="483927")
            self.assertEqual(
                ET.tostring(done), ET.tostring(voice(dest(review), Digits="483927"))
            )
            with closing(storage.connect(server.DB)) as db:
                self.assertEqual(
                    db.execute(
                        "SELECT atm FROM bank_card WHERE account='0000020033'"
                    ).fetchone()[0],
                    0,
                )
                self.assertEqual(
                    db.execute("SELECT count(*) FROM audit").fetchone()[0], 1
                )
                logs = str(db.execute("SELECT body FROM messages").fetchall()) + str(
                    db.execute("SELECT detail FROM bank_event").fetchall()
                )
                self.assertNotIn("483927", logs)
                self.assertNotIn("123456", logs)
