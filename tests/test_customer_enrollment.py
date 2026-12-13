"""Regression checks using invented rows. Never require the private workbook."""
import os
import sqlite3
import unittest
from unittest.mock import patch
import server
from backend import customers, policy


class AccountTime(unittest.TestCase):
    def test_provider_claims(self):
        import base64, json, time
        from backend.step_up import verify_account_time, verify_freshness
        now = int(time.time())
        def jwt(claims):
            return "header." + base64.urlsafe_b64encode(json.dumps(claims).encode()).decode() + ".signature"
        for claims in ({}, {"iat":str(now)}, {"iat":now*1000}, {"iat":now-5,"exp":now+60}):
            verify_account_time(now,jwt(claims))
        for claims in ({"iat":now-100}, {"exp":now-1}, {"iat":None}, {"iat":now+100}):
            with self.assertRaises(ValueError):
                verify_account_time(now,jwt(claims))
        with self.assertRaises(ValueError):
            verify_freshness(now,jwt({}))


class CustomerEnrollment(unittest.TestCase):
    def setUp(self):
        env=patch.dict(os.environ,SWAR_CUSTOMER_MODE="1",SMS_PROVIDER="msg91",MSG91_WIDGET_ID="id",MSG91_WIDGET_TOKEN="widget",MSG91_AUTH_KEY="auth",SWARSETU_PHONE_KEY="x"*40)
        env.start()
        self.addCleanup(env.stop)
        self.db=sqlite3.connect(":memory:")
        self.addCleanup(self.db.close)
        self.db.row_factory=sqlite3.Row
        server.chats.create_tables(self.db)
        self.db.executescript("""
        CREATE TABLE phone_checks(owner TEXT PRIMARY KEY,challenge TEXT,expires REAL,suffix TEXT,verified REAL);
        CREATE TABLE customer_google(subject TEXT PRIMARY KEY,owner TEXT UNIQUE);
        CREATE TABLE google_links(ticket TEXT PRIMARY KEY,browser TEXT,subject TEXT,expiry REAL);
        CREATE TABLE customer_directory(phone TEXT PRIMARY KEY,customer TEXT UNIQUE,display TEXT);
        CREATE TABLE customer_otp(phone TEXT PRIMARY KEY,challenge TEXT,proof TEXT,expiry REAL);
        CREATE TABLE customer_pins(owner TEXT PRIMARY KEY,salt BLOB,digest BLOB);
        CREATE TABLE limits(bucket TEXT PRIMARY KEY,hits INTEGER,expires REAL);
        CREATE TABLE profile_names(owner TEXT PRIMARY KEY,display_name TEXT);
        CREATE TABLE user_sessions(id TEXT PRIMARY KEY,name TEXT,expiry REAL);
        """)
        for target in ("backend.mobile_auth.widget_verify","backend.step_up.verify_account_time"):
            mock=patch(target)
            mock.start()
            self.addCleanup(mock.stop)
        self.phone="9000000001"
        self.db.execute("INSERT INTO customer_directory VALUES(?,?,?)",(customers.mobile(self.phone),"CIFA","Test Customer"))
        self.db.execute("INSERT INTO bank_account VALUES('a','CIFA','Digital','100','0012')")
        self.db.execute("INSERT INTO bank_account VALUES('b','CIFB','Digital','300','8912')")

    def call(self,action,**data):
        try:
            return server.account(self.db,action,data,"")[0]
        except ValueError as e:
            return {"error":str(e)}

    def test_enroll(self):
        for action in ("signup","signin"):
            self.assertIn("error",self.call(action))
        self.assertEqual(self.call("customer-otp",phone="0000000000")["error"],"not a registered customer")
        otp=self.call("customer-otp",phone=self.phone,signup=True)
        args=dict(phone="+91"+self.phone,challenge=otp["challenge"],accessToken="mock-proof",proof="0012",mpin="0412")
        for change in (dict(proof="8912"),dict(proof="CIFB"),dict(mpin="123"),dict(challenge="bad")):
            self.assertIn("error",self.call("customer-enroll",**{**args,**change}))
        owner=self.call("customer-enroll",**args)["name"]
        self.assertEqual(self.db.execute("SELECT customer FROM bank_pair WHERE owner=?",(owner,)).fetchone()[0],"CIFA")
        self.assertIn("error",self.call("customer-enroll",**args))
        self.assertIn("error",self.call("customer-login",phone=self.phone,mpin="5555"))
        self.assertEqual(self.call("customer-login",phone=self.phone,mpin="0412")["name"],owner)
        self.assertFalse(policy.needs_otp(self.db,"test"))
        self.assertIsNotNone(server.chats.step_up.registered(self.db,owner))

    def test_postgres_row(self):
        from backend.storage import Row
        self.db.row_factory=lambda cur,values: Row(zip((c[0] for c in cur.description),values))
        self.test_enroll()

    def test_cif_and_expiry(self):
        otp=self.call("customer-otp",phone=self.phone,signup=True)
        args=dict(phone=self.phone,challenge=otp["challenge"],accessToken="mock-proof",proof="CIFA",mpin="100100")
        self.db.execute("UPDATE customer_otp SET expiry=0")
        self.assertIn("error",self.call("customer-enroll",**args))
        otp=self.call("customer-otp",phone=self.phone,signup=True)
        self.assertIn("name",self.call("customer-enroll",**{**args,"challenge":otp["challenge"]}))

    def test_google_and_sms(self):
        self.test_enroll()
        self.db.execute("DELETE FROM limits")
        browser=server.step_browser({})
        ticket=customers.google(self.db,"google-id",browser,"",server.issue_session)[0]["linkTicket"]
        cfg=self.call("customer-otp",phone=self.phone)
        with self.assertRaises(ValueError):
            customers.finish(self.db, "wrong", {"linkTicket":ticket}, "other-browser", "", server.issue_session)
        self.assertNotIn("simulatedOtp",cfg)
        self.assertNotIn("auth",cfg.values())
        data=dict(phone=self.phone,challenge=cfg["challenge"],linkTicket=ticket)
        self.assertIn("error",self.call("customer-sms",**data,accessToken="mock-proof"))
        with patch("backend.mobile_auth.widget_verify",side_effect=ValueError("invalid proof")):
            self.assertIn("error",self.call("customer-sms",**data,accessToken="bad"))
        result=self.call("customer-sms",**data,accessToken="second")
        self.assertEqual(customers.google(self.db,"google-id",browser,"",server.issue_session)[0]["name"],result["name"])
        self.assertIn("error",self.call("customer-sms",**data,accessToken="third"))

    @patch.dict(os.environ,SWAR_SMS_ALIAS="+919000000009")
    def test_alias(self):
        self.test_enroll()
        self.db.execute("INSERT INTO bank_customer_source VALUES('CIFA','Customer_Master!7')")
        self.db.execute("DELETE FROM phone_bindings")
        self.db.execute("DELETE FROM phone_checks")
        alias=os.environ["SWAR_SMS_ALIAS"]
        self.assertTrue(self.call("customer-otp",phone=alias)["needMpin"])
        self.assertIn("error",self.call("customer-otp",phone=alias,mpin="1234"))
        cfg=self.call("customer-otp",phone=alias,mpin="0412")
        self.assertIn("error",self.call("customer-sms",phone=self.phone,challenge=cfg["challenge"],accessToken="alias-proof"))
        result=self.call("customer-sms",phone=alias,challenge=cfg["challenge"],accessToken="alias-proof")
        self.assertEqual(self.call("customer-login",phone=alias,mpin="0412")["name"],result["name"])

    @patch.dict(os.environ,SWAR_SMS_ALIAS="+919000000009")
    def test_alias_setup_requires_sms_once(self):
        self.test_enroll()
        self.db.execute("INSERT INTO bank_customer_source VALUES('CIFA','Customer_Master!7')")
        self.db.execute("DELETE FROM phone_bindings")
        self.db.execute("DELETE FROM phone_checks")
        alias=os.environ["SWAR_SMS_ALIAS"]
        salt=os.urandom(16)
        digest=customers.derive("9127",salt)
        scope=customers.hashlib.sha256(alias.encode()).hexdigest()
        os.environ["SWAR_ALIAS_PIN_SETUP"]=".".join((scope,salt.hex(),digest.hex()))
        self.assertIsNone(customers.initial_alias_pin("+919000000007"))
        self.assertIn("error",self.call("customer-login",phone=alias,mpin="9127"))
        cfg=self.call("customer-otp",phone=alias)
        data=dict(phone=alias,challenge=cfg["challenge"],accessToken="alias-setup-proof")
        with patch("backend.mobile_auth.widget_verify",side_effect=ValueError("invalid proof")):
            self.assertIn("error",self.call("customer-sms",**data))
        self.assertIn("error",self.call("customer-login",phone=alias,mpin="9127"))
        owner=self.call("customer-sms",**data)["name"]
        self.assertIn("error",self.call("customer-sms",**data))
        self.assertEqual(self.call("customer-login",phone=alias,mpin="9127")["name"],owner)
        self.assertIn("error",self.call("customer-login",phone=alias,mpin="0412"))
        self.assertIn("challenge",self.call("customer-otp",phone=alias))
