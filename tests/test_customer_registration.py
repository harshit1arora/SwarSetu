"""Customer registration (Customer ID + card + mobile OTP), password login, lockout and reset.

Fixture mode, the Flask app's own test client, and a mocked MSG91 widget verification.
"""
import base64
import hashlib
import json
import os
import secrets
import tempfile
import time
import unittest
from contextlib import closing
from pathlib import Path
from unittest.mock import patch

import server
from backend import judge_bank, mobile_auth, storage

FIXTURE = Path(__file__).resolve().parents[1] / "judge" / "fixture.json"
ALICE = "+919000000001"
BOB = "+918000000001"
PASSWORD = "correct-horse-battery"
MPIN = "274916"


class RegistrationBase(unittest.TestCase):
    """Fixture-mode app with MSG91 mocked. Shared by the registration and call-journey tests."""
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        env = dict(DATABASE_URL="", PUBLIC_ORIGIN="", VERCEL="", SWARSETU_DATA_MODE="fixture",
                   SMS_PROVIDER="msg91", MSG91_AUTH_KEY="fixture", MSG91_WIDGET_ID="widget",
                   MSG91_WIDGET_TOKEN="client", SWARSETU_PHONE_KEY="k" * 48,
                   GROQ_API_KEY="", OPENAI_API_KEY="")
        for context in (patch.object(server, "DB", Path(tmp.name) / "fixture-test.db"),
                        patch.dict(os.environ, env)):
            context.start()
            self.addCleanup(context.stop)
        self.msg91 = patch.object(mobile_auth.requests, "post").start()
        self.addCleanup(patch.stopall)
        self.msg91_answers(ALICE)
        from app import app
        server.init()
        with closing(storage.connect(server.DB)) as db, db:
            storage.begin_write(db)
            judge_bank.load(db, json.loads(FIXTURE.read_text(encoding="utf8")),
                            hashlib.sha256(FIXTURE.read_bytes()).hexdigest())
        self.app = app
        self.client = app.test_client()

    # MSG91 widget verification succeeds for this phone only.
    def msg91_answers(self, phone, ok=True):
        self.msg91.return_value.status_code = 200
        self.msg91.return_value.json.return_value = (
            {"type": "success", "message": phone[1:]} if ok else {"type": "error", "message": "invalid otp"})

    @staticmethod
    def proof():
        claims = base64.urlsafe_b64encode(json.dumps({"iat": int(time.time()) + 1, "jti": secrets.token_hex(8)}).encode()).decode()
        return "header." + claims + ".signature"

    def post(self, path, client=None, **data):
        return (client or self.client).post(path, json=data, base_url="http://127.0.0.1:5000",
                                            headers={"Origin": "http://127.0.0.1:5000"})

    def register(self, customer, card, phone, name, client=None):
        client = client or self.app.test_client()
        self.msg91_answers(phone)
        steps = [("start", dict(customer=customer, card=card)), ("send", dict(phone=phone)),
                 ("verify", dict(phone=phone)), ("finish", dict(name=name, password=PASSWORD, mpin=MPIN))]
        for action, data in steps:
            # Mint the simulated proof after the challenge has actually started.
            if action == "verify":
                data["proof"] = self.proof()
            result = self.post("/api/mobile/register/" + action, client, **data)
            if result.status_code != 200:
                return result
        return result

    def login(self, name, password=PASSWORD):
        client = self.app.test_client()
        return client, self.post("/api/account/signin", client, name=name, password=password)

    def ask(self, client, text, **extra):
        started = self.post("/api/start", client, lang="mix")
        self.assertEqual(started.status_code, 200, started.json)
        call = started.json["call"]
        return call, self.post("/api/turn", client, call=call, text=text, **extra).json

    def db(self):
        return closing(storage.connect(server.DB))


class CustomerRegistration(RegistrationBase):
    def test_wrong_customer_or_card_refused_and_rate_limited(self):
        for customer, card in (("0001", "4201"), ("9999", "4101"), ("0001", "41a1"), ("0002", "4101")):
            result = self.post("/api/mobile/register/start", customer=customer, card=card)
            self.assertEqual(result.status_code, 400)
            self.assertEqual(result.json["error"], "Details do not match our records.")
        self.post("/api/mobile/register/start", customer="0001", card="9999")
        self.assertEqual(self.post("/api/mobile/register/start", customer="0001", card="4101").status_code, 429)
        self.msg91.assert_not_called()

    def test_wrong_otp_refused_then_correct_code_registers(self):
        self.assertEqual(self.post("/api/mobile/register/start", customer="0001", card="4102").status_code, 200)
        self.assertEqual(self.post("/api/mobile/register/send", phone=ALICE).status_code, 200)
        self.assertEqual(self.post("/api/mobile/register/finish", name="alice", password=PASSWORD).status_code, 400)
        self.msg91_answers(ALICE, ok=False)
        self.assertEqual(self.post("/api/mobile/register/verify", phone=ALICE, proof=self.proof()).status_code, 400)
        self.msg91_answers(BOB)  # MSG91 verified a different number
        self.assertEqual(self.post("/api/mobile/register/verify", phone=ALICE, proof=self.proof()).status_code, 400)
        self.msg91_answers(ALICE)
        self.assertEqual(self.post("/api/mobile/register/verify", phone=ALICE, proof=self.proof()).status_code, 200)
        self.assertEqual(self.post("/api/mobile/register/finish", name="Alice", password=PASSWORD, mpin="123456").status_code, 400)
        finished = self.post("/api/mobile/register/finish", name="Alice", password=PASSWORD, mpin=MPIN)
        self.assertEqual(finished.status_code, 200, finished.json)
        with self.db() as db:
            self.assertEqual(db.execute("SELECT customer FROM bank_pair WHERE owner='alice'").fetchone()[0], "0001")
            self.assertTrue(db.execute("SELECT 1 FROM phone_bindings WHERE owner='alice'").fetchone())
            self.assertFalse(db.execute("SELECT 1 FROM registrations").fetchone())
            stored = str([tuple(r) for r in db.execute("SELECT * FROM registered_phones")])
            self.assertNotIn(ALICE[3:], stored)

    def test_same_customer_cannot_register_twice(self):
        self.assertEqual(self.register("0001", "4101", ALICE, "alice").status_code, 200)
        again = self.register("0001", "4102", BOB, "mallory")
        self.assertEqual(again.status_code, 400)
        self.assertEqual(again.json["error"], "This customer is already registered. Log in or reset your password.")
        with self.db() as db:
            self.assertFalse(db.execute("SELECT 1 FROM users WHERE name='mallory'").fetchone())

    def test_one_phone_cannot_bind_two_customers(self):
        self.assertEqual(self.register("0001", "4101", ALICE, "alice").status_code, 200)
        second = self.register("0002", "4201", ALICE, "bob")
        self.assertEqual(second.status_code, 400)
        self.assertIn("already registered", second.json["error"])
        with self.db() as db:
            self.assertFalse(db.execute("SELECT 1 FROM bank_pair WHERE customer='0002'").fetchone())

    def test_free_signup_is_off_in_dataset_modes(self):
        result = self.post("/api/account/signup", name="drifter", password=PASSWORD)
        self.assertEqual(result.status_code, 400)
        with self.db() as db:
            self.assertFalse(db.execute("SELECT 1 FROM users WHERE name='drifter'").fetchone())

    def test_login_answers_only_with_the_registered_customer(self):
        self.register("0001", "4101", ALICE, "alice")
        self.register("0002", "4201", BOB, "bob")
        alice, result = self.login("alice")
        self.assertEqual(result.status_code, 200)
        _, reply = self.ask(alice, "Value balance")
        self.assertIn("4,250.75", reply["text"])
        bob, _ = self.login("bob")
        _, reply = self.ask(bob, "Digital balance", customer="0001")
        self.assertIn("120", reply["text"])
        self.assertNotIn("4,250.75", reply["text"])
        _, reply = self.ask(bob, "Value balance")
        self.assertNotIn("4,250.75", reply["text"])

    def test_five_wrong_passwords_lock_for_ten_minutes(self):
        self.register("0001", "4101", ALICE, "alice")
        for _ in range(5):
            self.assertEqual(self.login("alice", "wrong-password-123")[1].status_code, 400)
        locked = self.login("alice")[1]
        self.assertEqual(locked.status_code, 400)
        self.assertIn("Too many failed attempts", locked.json["error"])
        with self.db() as db, db:
            storage.begin_write(db)
            self.assertGreater(db.execute("SELECT locked_until FROM login_failures").fetchone()[0], time.time() + 590)
            db.execute("UPDATE login_failures SET locked_until=0")
        self.assertEqual(self.login("alice")[1].status_code, 200)
        with self.db() as db:
            self.assertFalse(db.execute("SELECT 1 FROM login_failures").fetchone())

    def test_forgot_password_with_registered_mobile(self):
        self.register("0001", "4101", ALICE, "alice")
        with self.db() as db, db:
            storage.begin_write(db)
            db.execute("DELETE FROM limits")  # the widget allows one SMS a minute per number
        self.assertEqual(self.post("/api/mobile/reset/send", name="alice", phone=BOB).status_code, 400)
        self.assertEqual(self.post("/api/mobile/reset/send", name="nobody", phone=ALICE).status_code, 400)
        self.assertEqual(self.post("/api/mobile/reset/send", name="alice", phone=ALICE).status_code, 200)
        self.msg91_answers(ALICE, ok=False)
        self.assertEqual(self.post("/api/mobile/reset/verify", proof=self.proof(), password="new-password-456").status_code, 400)
        self.msg91_answers(ALICE)
        done = self.post("/api/mobile/reset/verify", proof=self.proof(), password="new-password-456")
        self.assertEqual(done.status_code, 200, done.json)
        self.assertEqual(self.login("alice")[1].status_code, 400)
        self.assertEqual(self.login("alice", "new-password-456")[1].status_code, 200)

    def test_card_block_needs_fresh_otp_and_wallet_approval(self):
        self.register("0001", "4101", ALICE, "alice")
        alice, _ = self.login("alice")
        call, reply = self.ask(alice, "permanent block Value")
        self.assertEqual(reply["intent"], "confirm")
        reply = self.post("/api/turn", alice, call=call, text="haan").json
        self.assertEqual(reply["intent"], "approval")
        session = self.post("/api/wallet-open", alice, call=call).json["session"]
        wallet = self.post("/api/wallet", alice, session=session).json
        fields = dict(session=session, op=wallet["op"], card="4102")

        def blocked():
            with self.db() as db:
                return db.execute("SELECT block FROM bank_card WHERE account='0000010022'").fetchone()[0] != "active"

        for grant in ("", "forged"):
            self.assertEqual(self.post("/api/approve", alice, **fields, grant=grant).status_code, 400)
        self.assertFalse(blocked())
        self.msg91_answers(BOB)
        self.post("/api/mobile/wallet/send", alice, **fields, phone=BOB)
        self.assertEqual(self.post("/api/mobile/wallet/verify", alice, **fields, phone=BOB, proof=self.proof()).status_code, 400)
        self.msg91_answers(ALICE)
        self.assertEqual(self.post("/api/mobile/wallet/send", alice, **fields, phone=ALICE).status_code, 200)
        verified = self.post("/api/mobile/wallet/verify", alice, **fields, phone=ALICE, proof=self.proof())
        self.assertEqual(verified.status_code, 200, verified.json)
        grant = verified.json["grant"]
        self.assertFalse(blocked())
        approved = self.post("/api/approve", alice, **fields, grant=grant, mpin=MPIN)
        self.assertEqual(approved.status_code, 200, approved.json)
        self.assertTrue(blocked())


if __name__ == "__main__":
    unittest.main()
