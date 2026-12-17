"""'Try a sample customer': three stand-in customers, no SMS, sandbox only, rate-limited."""
import hashlib
import json
import os
import tempfile
import unittest
from contextlib import closing
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
WORKBOOK = os.getenv("SWARSETU_STANDIN_XLSX")
BASE = dict(base_url="http://127.0.0.1:5000", headers={"Origin": "http://127.0.0.1:5000"})


class SampleCustomers(unittest.TestCase):
    def boot(self, mode, load=True):
        env = patch.dict(os.environ, dict(DATABASE_URL="", PUBLIC_ORIGIN="", VERCEL="", SWARSETU_DATA_MODE=mode,
                                          SWARSETU_PHONE_KEY="sample-test-" + "x" * 32, SMS_PROVIDER="", GROQ_API_KEY=""))
        env.start()
        self.addCleanup(env.stop)
        import server
        from backend import judge_bank, storage
        db = patch.object(server, "DB", Path(tempfile.mkdtemp()) / "sample.db")
        db.start()
        self.addCleanup(db.stop)
        from app import app
        server.init()
        if load and mode == "standin":
            import judge_demo
            snap = judge_demo.workbook(Path(WORKBOOK), judge_demo.read_json(ROOT / "judge/standin_mapping.json"))
            snap["kind"] = "standin"
            with closing(storage.connect(server.DB)) as conn, conn:
                storage.begin_write(conn)
                judge_bank.load(conn, snap, hashlib.sha256(json.dumps(snap, sort_keys=True, default=str).encode()).hexdigest())
        self.server, self.storage = server, storage
        return app.test_client()

    def test_sample_history_is_private_to_each_login(self):
        client = self.boot("standin",load=False)
        from app import app
        from backend import judge_bank
        with closing(self.storage.connect(self.server.DB)) as db, db:
            snap = json.loads((ROOT/"judge/fixture.json").read_text(encoding="utf8"))
            snap["kind"]="standin"
            judge_bank.load(db,snap,"sample-isolation")
        with patch("backend.sample.SAMPLES",("0001","0002","0003")):
            other=app.test_client()
            def post(c,action,**data):
                return c.post("/api/"+action,json=data,**BASE)
            self.assertEqual(post(client,"sample/login",slot=1).status_code,200)
            cid=post(client,"start",lang="en").json["call"]
            self.assertEqual(post(other,"sample/login",slot=1).status_code,200)
            self.assertEqual(post(other,"history").json["chats"],[])
            self.assertEqual(post(client,"history").json["chats"][0]["id"],cid)
            for action in ("transcript","statement","wallet-open","status"):
                self.assertEqual(post(other,action,call=cid).status_code,403)
            self.assertNotIn("resumed",post(other,"start",lang="en",resume=cid).json)

    def test_not_offered_outside_standin(self):
        client = self.boot("fixture")
        self.assertEqual(client.post("/api/sample/list", json={}, **BASE).get_json()["samples"], [])
        self.assertEqual(client.post("/api/sample/login", json=dict(slot=1), **BASE).status_code, 404)

    @unittest.skipUnless(WORKBOOK, "Private stand-in workbook required")
    def test_sample_login_desk_wallet_and_reset(self):
        client = self.boot("standin")
        listed = client.post("/api/sample/list", json={}, **BASE).get_json()
        self.assertEqual([s["slot"] for s in listed["samples"]], [1, 2, 3])
        self.assertIn("Sandbox only", listed["notice"])
        login = client.post("/api/sample/login", json=dict(slot=1), **BASE)
        self.assertEqual(login.status_code, 200, login.get_json())
        mpin = login.get_json()["mpin"]
        call = client.post("/api/start", json=dict(lang="en"), **BASE).get_json()["call"]
        reply = client.post("/api/turn", json=dict(call=call, text="What is my Value account balance?"), **BASE).get_json()
        self.assertIn("₹1,07,559.07", reply["text"])
        client.post("/api/turn", json=dict(call=call, text="turn off ATM on debit card 8045"), **BASE)
        self.assertEqual(client.post("/api/turn", json=dict(call=call, text="yes"), **BASE).get_json()["intent"], "approval")
        session = client.post("/api/wallet-open", json=dict(call=call), **BASE).get_json()["session"]
        wallet = client.post("/api/wallet", json=dict(session=session), **BASE).get_json()
        approved = client.post("/api/approve", json=dict(session=session, op=wallet["op"], card="8045", mpin=mpin), **BASE)
        self.assertEqual(approved.status_code, 200, approved.get_json())
        atm = lambda: self.storage.connect(self.server.DB).execute(
            "SELECT atm FROM bank_card c JOIN bank_account a ON a.id=c.account WHERE a.card='8045'").fetchone()[0]
        self.assertEqual(atm(), 0)
        # The next sample login puts the card back to the imported settings.
        self.assertEqual(client.post("/api/sample/login", json=dict(slot=1), **BASE).status_code, 200)
        self.assertEqual(atm(), 1)

    @unittest.skipUnless(WORKBOOK, "Private stand-in workbook required")
    def test_no_sms_even_when_otp_is_required(self):
        client = self.boot("standin")
        otp = patch.dict(os.environ, SWARSETU_REQUIRE_OTP="1")
        otp.start()
        self.addCleanup(otp.stop)
        mpin = client.post("/api/sample/login", json=dict(slot=3), **BASE).get_json()["mpin"]
        call = client.post("/api/start", json=dict(lang="en"), **BASE).get_json()["call"]
        client.post("/api/turn", json=dict(call=call, text="I lost my debit card ending 5370, please block it"), **BASE)
        again = client.post("/api/turn", json=dict(call=call, text="yes"), **BASE).get_json()
        self.assertIn("temporary or permanent", again["text"])  # a bare yes re-asks the specific question
        client.post("/api/turn", json=dict(call=call, text="permanent"), **BASE)
        reply = client.post("/api/turn", json=dict(call=call, text="yes"), **BASE).get_json()
        self.assertEqual(reply["intent"], "approval", reply)
        self.assertFalse(reply.get("otpPolicy"))
        session = client.post("/api/wallet-open", json=dict(call=call), **BASE).get_json()["session"]
        op = client.post("/api/wallet", json=dict(session=session), **BASE).get_json()["op"]
        wrong = client.post("/api/approve", json=dict(session=session, op=op, card="5370", mpin="135792"), **BASE)
        self.assertEqual(wrong.status_code, 400)
        right = client.post("/api/approve", json=dict(session=session, op=op, card="5370", mpin=mpin), **BASE)
        self.assertEqual(right.status_code, 200, right.get_json())

    @unittest.skipUnless(WORKBOOK, "Private stand-in workbook required")
    def test_rate_limited_and_refuses_a_customer_registered_to_a_tester(self):
        client = self.boot("standin")
        with closing(self.storage.connect(self.server.DB)) as db, db:
            self.storage.begin_write(db)
            db.execute("INSERT INTO bank_pair VALUES('real-tester','CIF26376341')")
        self.assertEqual(client.post("/api/sample/login", json=dict(slot=2), **BASE).status_code, 409)
        codes = [client.post("/api/sample/login", json=dict(slot=3), **BASE).status_code for _ in range(12)]
        self.assertIn(429, codes)
        self.assertEqual(client.post("/api/sample/login", json=dict(slot=4), **BASE).status_code, 400)
