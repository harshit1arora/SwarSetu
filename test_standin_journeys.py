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

import inbound
import judge_bank
import judge_demo
import server
import storage
import test_flow


@unittest.skipUnless(os.getenv("SWARSETU_STANDIN_XLSX"), "Private stand-in workbook required")
class StandinJourneys(unittest.TestCase):
    api = test_flow.Workflow.api

    def test_workbook_desk_and_signed_inbound(self):
        path = Path(os.environ["SWARSETU_STANDIN_XLSX"])
        with closing(load_workbook(path, read_only=True, data_only=True)) as book:
            rows = book["Customer_Master"].values
            source = dict(zip(next(rows), next(rows)))
        self.assertEqual(source["EMI_Due_Date"].date().isoformat(), "2027-01-15")
        self.assertEqual(source["EMIs_Left"], 150)
        snapshot = judge_demo.workbook(path, judge_demo.read_json(judge_demo.ROOT / "judge/standin_mapping.json"))
        snapshot["kind"] = "standin"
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
            self.assertIn("2027-01-15", answer["text"])
            self.assertIn("150", answer["text"])
            menu = dial(next_path(dial("/phone/incoming")), Digits=start["phoneCode"])
            for question in questions:
                menu = dial(next_path(menu), SpeechResult=question, Confidence="0.97")
                spoken = " ".join(menu.itertext())
                self.assertIn("15 जनवरी 2027", spoken)
                self.assertIn("150 किस्तें", spoken)
            card = source["Debit_Card_Last4"]
            offer = self.api("turn", call=cid, text="temporary block card " + card)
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
        op = self.api("wallet", session=wallet)["op"]
        receipt = self.api("approve", session=wallet, op=op, card=card)["receipt"]
        with closing(storage.connect(server.DB)) as db, db:
            judge_bank.load(db, snapshot, digest)
            self.assertEqual(db.execute("SELECT block FROM bank_card WHERE account=?", (source["SA1_Account_Number"],)).fetchone()[0], "temporary")
            self.assertEqual(db.execute("SELECT receipt FROM audit").fetchall()[0][0], receipt)
