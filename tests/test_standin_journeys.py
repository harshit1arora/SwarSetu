"""Opt-in acceptance run with the privately supplied rehearsal workbook."""
import hashlib
import json
import os
import secrets
import unittest
from contextlib import closing
from pathlib import Path
from unittest.mock import patch
from xml.etree import ElementTree as ET

from flask import Flask
from openpyxl import load_workbook
from twilio.request_validator import RequestValidator

from backend import inbound
from backend import judge_bank
from backend import speak
import judge_demo
import server
from backend import storage
from tests import test_flow


@unittest.skipUnless(os.getenv("SWARSETU_STANDIN_XLSX"), "Private stand-in workbook required")
class StandinJourneys(unittest.TestCase):
    api = test_flow.Workflow.api

    def test_workbook_desk_and_signed_inbound(self):
        path = Path(os.environ["SWARSETU_STANDIN_XLSX"])
        with closing(load_workbook(path, read_only=True, data_only=True)) as book:
            rows = book["Customer_Master"].values
            source = dict(zip(next(rows), next(rows)))
            ledger = book["Last_5_Transactions"].values
            headings = next(ledger)
            own_rows = [(n, item) for n, values in enumerate(ledger, 2)
                        if (item := dict(zip(headings, values)))["Account_Number"] == source["SA1_Account_Number"]]
            latest_row, latest = max(own_rows, key=lambda pair: pair[1]["Txn_Date"])
        self.assertEqual(source["EMI_Due_Date"].date().isoformat(), "2027-01-15")
        self.assertEqual(source["EMIs_Left"], 150)
        snapshot = judge_demo.workbook(path, judge_demo.read_json(judge_demo.ROOT / "judge/standin_mapping.json"))
        snapshot["kind"] = "standin"
        pack_path = os.getenv("SWARSETU_REHEARSAL_KB")
        if pack_path:
            snapshot["articles"] = judge_demo.rehearsal_rate_articles(pack_path)
        digest = hashlib.sha256(json.dumps(snapshot, sort_keys=True).encode()).hexdigest()
        self.assertEqual(judge_demo.reconciliation(snapshot)["linked_transactions"], 1742)
        env = patch.dict(os.environ, SWARSETU_DATA_MODE="standin", DATABASE_URL="", TWILIO_VERIFY_SERVICE_SID="",
                         SMS_PROVIDER="", TWILIO_AUTH_TOKEN=secrets.token_hex(16), TWILIO_PHONE_NUMBER="+12025550100",
                         PUBLIC_ORIGIN="")
        env.start()
        self.addCleanup(env.stop)
        test_flow.Workflow.setUpClass.__func__(type(self))
        self.addCleanup(test_flow.Workflow.tearDownClass.__func__, type(self))
        with closing(storage.connect(server.DB)) as db, db:
            judge_bank.load(db, snapshot, digest)
            self.assertEqual(db.execute("SELECT count(*) FROM (SELECT customer FROM bank_account GROUP BY customer HAVING count(card)>1)").fetchone()[0], 0)
        unpaired = self.api("start", lang="hi")["call"]
        self.assertEqual(self.api("turn", call=unpaired, text="मेरी अगली किस्त कब है?")["intent"], "unavailable")
        with closing(storage.connect(server.DB)) as db, db:
            db.execute("INSERT INTO bank_pair VALUES(?,?)", ("sandbox-tester", source["CIF_ID"]))

        cid = self.api("start", lang="mix")["call"]
        checks = [
            ("Value balance", "balance", speak.rupees(source["SA1_Balance"]), "Customer_Master!2"),
            ("Value latest transaction", "transactions", speak.rupees(latest["Amount"]), f"Last_5_Transactions!{latest_row}"),
            ("FD maturity?", "fd", speak.day(source["FD_Maturity_Date"].date()), "Customer_Master!2"),
            ("credit card outstanding?", "credit", speak.rupees(source["CC_Outstanding"]), "Customer_Master!2"),
        ]
        for prompt, intent, fact, ref in checks:
            reply = self.api("turn", call=cid, text=prompt)
            self.assertEqual(reply["intent"], intent)
            self.assertIn(fact, reply["text"])
            self.assertIn(ref, reply["source"])
            if intent == "transactions":
                self.assertIn(latest["Description"].split("/")[-1], reply["text"])
                self.assertIn(speak.day(latest["Txn_Date"].date()), reply["text"])
        if pack_path:
            import pymupdf
            from zipfile import ZipFile
            with ZipFile(pack_path) as pack, pymupdf.open(stream=pack.read("KB4_Rates_at_a_Glance.pdf")) as doc:
                table = doc[1].get_text().split("Monthly payout fixed deposits below")[1]
                values = table.split("12 months 1 day to 15 months")[1].split()[:2]
                self.assertEqual(values, ["7.06%", "7.55%"])
            for language, prompt in (("hi","13 महीने की मासिक ब्याज वाली एफडी पर सामान्य दर क्या है?"),
                                     ("mix","Senior ke liye 13 month monthly payout FD pe kya rate hai?")):
                reply = self.api("turn", call=cid, lang=language, text=prompt)
                self.assertEqual(reply["intent"], "knowledge")
                for value in values:
                    self.assertIn(value[:-1], reply["text"])
                self.assertIn("2026-09-01", reply["source"])
                self.assertIn("p.2", reply["source"])
            self.assertEqual(self.api("turn", call=cid, text="24 month monthly payout FD rate?")["intent"], "clarify")

        noisy = self.api("turn", call=cid, text="FD maturity?", confidence=.2)
        self.assertEqual(noisy["intent"], "clarify")
        recovered = self.api("turn", call=cid, text="मेरी एफडी कब परिपक्व होगी?", lang="hi")
        self.assertIn(speak.day(source["FD_Maturity_Date"].date(), "hi"), recovered["text"])
        self.assertIn("Customer_Master!2", recovered["source"])
        self.assertEqual(self.api("turn", call=cid, text="कल सोने का भाव क्या होगा?")["intent"], "clarify")
        case = self.api("turn", call=cid, text="प्रतिनिधि से बात करनी है")["case"]
        with closing(storage.connect(server.DB)) as db:
            key = db.execute("SELECT key FROM operator_access").fetchone()[0]
        item = next(c for c in self.api("inbox", key=key)["cases"] if c["ref"] == case)
        self.assertEqual(item["language"], "hi")
        self.assertEqual(item["stage"], "Open")
        self.assertGreaterEqual(item["clarifications"], 2)
        self.assertTrue(any(e["event"]=="authentication" and e["detail"]=="verified session" for e in item["events"]))
        self.assertTrue(any(e["event"]=="bank lookup" and "Customer_Master!2" in e["detail"] for e in item["events"]))
        self.assertEqual(item["team"], "Deposits")  # the FD was the topic in hand
        self.assertIn("Deposits", item["issue"])
        app = Flask(__name__)
        inbound.install(app)
        client = app.test_client()
        origin = f"http://127.0.0.1:{self.http.server_port}"
        os.environ["PUBLIC_ORIGIN"] = origin
        token = os.environ["TWILIO_AUTH_TOKEN"]

        for lang, questions in (("hi", ["अगली किस्त कब है?", "और कितनी बाकी हैं?"]),
                                ("mix", ["Meri agli EMI kab hai, aur kitni kishten baaki hain?"])):
            sid = "CA" + secrets.token_hex(16)
            def dial(path, **fields):
                fields.update(CallSid=sid, To=os.environ["TWILIO_PHONE_NUMBER"])
                sig = RequestValidator(token).compute_signature(origin + path, fields)
                response = client.post(path, data=fields, headers={"X-Twilio-Signature": sig})
                self.assertEqual(response.status_code, 200)
                return ET.fromstring(response.data)

            def next_path(menu):
                return menu.find("Gather").get("action").removeprefix(origin)

            start = self.api("start", lang=lang)
            cid = start["call"]
            answer = self.api("turn", call=cid, text=questions[0])
            self.assertIn(speak.day("2027-01-15", lang), answer["text"])
            self.assertIn("150", answer["text"])
            menu = dial(next_path(dial("/phone/incoming")), Digits=start["phoneCode"])
            for question in questions:
                menu = dial(next_path(menu), SpeechResult=question, Confidence="0.97")
                spoken = " ".join(menu.itertext())
                self.assertIn("15 जनवरी 2027" if lang == "hi" else "15 January 2027", spoken)
                self.assertIn("150 किस्तें" if lang == "hi" else "150 EMIs", spoken)
            card = source["Debit_Card_Last4"]
            self.assertEqual(self.api("turn", call=cid, text="temporary block card " + card)["intent"], "confirm")
            offer = self.api("turn", call=cid, text="yes")
            self.assertEqual(offer["intent"], "approval")
            wallet = self.api("wallet-open", call=cid)["session"]
            old = self.api("wallet", session=wallet)["op"]
            self.assertEqual(self.api("turn", call=cid, text="Nahi, doosre account wala card. Pehla wala mat block karna.")["intent"], "unavailable")
            from urllib.error import HTTPError
            with self.assertRaises(HTTPError):
                self.api("approve", session=wallet, op=old, card=card)
            with closing(storage.connect(server.DB)) as db:
                self.assertEqual(db.execute("SELECT count(*) FROM audit").fetchone()[0], 0)
        self.api("turn", call=cid, text="temporary block card " + card)
        self.api("turn", call=cid, text="yes")
        op = self.api("wallet", session=wallet)["op"]
        receipt = self.api("approve", session=wallet, op=op, card=card)["receipt"]
        with closing(storage.connect(server.DB)) as db, db:
            judge_bank.load(db, snapshot, digest)
            self.assertEqual(db.execute("SELECT block FROM bank_card WHERE account=?", (source["SA1_Account_Number"],)).fetchone()[0], "temporary")
            self.assertEqual(db.execute("SELECT receipt FROM audit").fetchall()[0][0], receipt)
