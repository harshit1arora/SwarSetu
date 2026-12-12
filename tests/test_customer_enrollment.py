"""Regression checks using invented rows. Never require the private workbook."""
import os
import sqlite3
import unittest
from unittest.mock import patch
import server
from backend import customers, policy


class CustomerEnrollment(unittest.TestCase):
    def setUp(self):
        env=patch.dict(os.environ,SWAR_CUSTOMER_MODE="1",SWARSETU_PHONE_KEY="x"*40)
        env.start()
        self.addCleanup(env.stop)
        self.db=sqlite3.connect(":memory:")
        self.addCleanup(self.db.close)
        self.db.row_factory=sqlite3.Row
        server.chats.create_tables(self.db)
        self.db.executescript("""
        CREATE TABLE customer_directory(phone TEXT PRIMARY KEY,customer TEXT UNIQUE,display TEXT);
        CREATE TABLE customer_otp(phone TEXT PRIMARY KEY,challenge TEXT,proof TEXT,expiry REAL);
        CREATE TABLE customer_pins(owner TEXT PRIMARY KEY,salt BLOB,digest BLOB);
        CREATE TABLE limits(bucket TEXT PRIMARY KEY,hits INTEGER,expires REAL);
        CREATE TABLE profile_names(owner TEXT PRIMARY KEY,display_name TEXT);
        CREATE TABLE user_sessions(id TEXT PRIMARY KEY,name TEXT,expiry REAL);
        """)
        self.phone="9000000001"
        self.db.execute("INSERT INTO customer_directory VALUES(?,?,?)",(customers.mobile(self.phone),"CIFA","Test Customer"))
        self.db.execute("INSERT INTO bank_account VALUES('a','CIFA','Digital','100','0012')")
        self.db.execute("INSERT INTO bank_account VALUES('b','CIFB','Digital','300','8912')")

    def call(self,action,**data):
        return server.account(self.db,action,data,"")[0]

    def test_enroll(self):
        for action in ("signup","signin","google"):
            self.assertIn("error",self.call(action))
        self.assertEqual(self.call("customer-otp",phone="0000000000")["error"],"not a registered customer")
        otp=self.call("customer-otp",phone=self.phone)
        args=dict(phone="+91"+self.phone,challenge=otp["challenge"],otp=otp["simulatedOtp"],proof="0012",mpin="0412")
        for change in (dict(proof="8912"),dict(proof="CIFB"),dict(mpin="123"),dict(otp="bad")):
            self.assertIn("error",self.call("customer-enroll",**{**args,**change}))
        owner=self.call("customer-enroll",**args)["name"]
        self.assertEqual(self.db.execute("SELECT customer FROM bank_pair WHERE owner=?",(owner,)).fetchone()[0],"CIFA")
        self.assertIn("error",self.call("customer-enroll",**args))
        self.assertIn("error",self.call("customer-login",phone=self.phone,mpin="5555"))
        self.assertEqual(self.call("customer-login",phone=self.phone,mpin="0412")["name"],owner)
        self.assertFalse(policy.needs_otp(self.db,"test"))
        self.assertIsNone(server.chats.step_up.registered(self.db,owner))

    def test_postgres_row(self):
        from backend.storage import Row
        self.db.row_factory=lambda cur,values: Row(zip((c[0] for c in cur.description),values))
        self.test_enroll()

    def test_cif_and_expiry(self):
        otp=self.call("customer-otp",phone=self.phone)
        args=dict(phone=self.phone,challenge=otp["challenge"],otp=otp["simulatedOtp"],proof="CIFA",mpin="100100")
        self.db.execute("UPDATE customer_otp SET expiry=0")
        self.assertIn("error",self.call("customer-enroll",**args))
        otp=self.call("customer-otp",phone=self.phone)
        self.assertIn("name",self.call("customer-enroll",**{**args,"challenge":otp["challenge"],"otp":otp["simulatedOtp"]}))
