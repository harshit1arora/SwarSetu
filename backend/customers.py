"""Customer_Master identity boundary for the synthetic hackathon deployment."""
import base64
import hashlib
import json
import lzma
import os
import re
import secrets
import sqlite3
import time
from contextlib import closing

from backend import judge_bank, step_up


def enabled():
    return os.getenv("SWAR_CUSTOMER_MODE") == "1"


def mobile(value):
    digits = re.sub(r"[\s()-]", "", str(value))
    digits = re.sub(r"^\+?91(?=[0-9]{10}$)", "", digits)
    if not re.fullmatch("[0-9]{10}", digits):
        raise ValueError("not a registered customer")
    return step_up.phone_id("Customer_Master", "+91" + digits)


def seed(db):
    if not enabled():
        return
    db.executescript("""
    CREATE TABLE IF NOT EXISTS customer_directory(phone TEXT PRIMARY KEY, customer TEXT UNIQUE, display TEXT);
    CREATE TABLE IF NOT EXISTS customer_pins(owner TEXT PRIMARY KEY, salt BLOB, digest BLOB);
    CREATE TABLE IF NOT EXISTS customer_otp(phone TEXT PRIMARY KEY, challenge TEXT, proof TEXT, expiry REAL);
    """)
    if db.execute("SELECT count(*) FROM customer_directory").fetchone()[0]:
        return
    payload = "".join(os.getenv(f"SWAR_ROWS_{i}", "") for i in range(12))
    if not payload:
        raise ValueError("Missing private stand-in configuration")
    data = json.loads(lzma.decompress(base64.b64decode(payload, validate=True)))
    people = [(mobile(c.pop("mobile")), c["id"], c.pop("name")) for c in data["customers"]]
    if len(people)!=100 or len(data["transactions"])!=1742 or data["kind"]!="standin":
        raise ValueError("Invalid stand-in configuration")
    for t in data["transactions"]:
        t["id"] = step_up.digest(json.dumps({k:v for k,v in t.items() if k!="source_row"},sort_keys=True))
    # Validate once in memory. Batch inserts avoid thousands of Neon round trips.
    with closing(sqlite3.connect(":memory:")) as stage:
        judge_bank.schema(stage)
        judge_bank.load(stage,data,step_up.digest(payload))
        for table in ("bank_dataset","bank_customer","bank_customer_source","bank_account",
                      "bank_detail","bank_card","bank_tx","bank_tx_source","bank_article"):
            rows=stage.execute("SELECT * FROM "+table).fetchall()
            if rows:
                db.executemany("INSERT INTO "+table+" VALUES("+",".join("?"*len(rows[0]))+")",rows)
    db.executemany("INSERT INTO customer_directory VALUES(?,?,?)",people)


def budget(db,key,max_hits):
    now=time.time()
    bucket=step_up.digest("customer:"+key)
    db.execute("DELETE FROM limits WHERE bucket=? AND expires<=?",(bucket,now))
    db.execute("""INSERT INTO limits VALUES(?,1,?) ON CONFLICT(bucket)
                  DO UPDATE SET hits=limits.hits+1""",(bucket,now+300))
    return db.execute("SELECT hits FROM limits WHERE bucket=?",(bucket,)).fetchone()[0]<=max_hits


def derive(pin,salt):
    return hashlib.scrypt(pin.encode(),salt=salt,n=16384,r=8,p=1)


def check_pin(db,owner,pin):
    row=db.execute("SELECT salt,digest FROM customer_pins WHERE owner=?",(owner,)).fetchone()
    return bool(row and isinstance(pin,str) and re.fullmatch("[0-9]{4,6}",pin)
                and secrets.compare_digest(derive(pin,row[0]),row[1]))


def account(db,action,data,session_hash,issue):
    def fail(message):
        return {"error":message},None
    if action=="google-config":
        return {"enabled":False},None
    if action not in ("customer-otp","customer-enroll","customer-login"):
        return fail("Use your registered mobile and MPIN.")
    phone=mobile(data.get("phone",""))
    row=db.execute("SELECT customer,display FROM customer_directory WHERE phone=?",(phone,)).fetchone()
    if not row:
        return fail("not a registered customer")
    cif,name=row[0],row[1]
    paired=db.execute("SELECT owner FROM bank_pair WHERE customer=?",(cif,)).fetchone()
    pin=data.get("mpin")
    if action=="customer-login":
        if not budget(db,"login:"+phone,8):
            return fail("Too many attempts. Try again in five minutes.")
        if not paired or not check_pin(db,paired[0],pin):
            return fail("Incorrect MPIN or enrollment incomplete.")
        db.execute("DELETE FROM limits WHERE bucket=?",(step_up.digest("customer:login:"+phone),))
        return issue(db,paired[0],session_hash)
    if paired:
        return fail("Already enrolled. Sign in with your MPIN.")
    if action=="customer-otp":
        if not budget(db,"send:"+phone,5):
            return fail("Too many requests. Try again in five minutes.")
        code=f"{secrets.randbelow(1000000):06d}"
        challenge=secrets.token_urlsafe(24)
        db.execute("DELETE FROM customer_otp WHERE phone=? OR expiry<=?",(phone,time.time()))
        db.execute("INSERT INTO customer_otp VALUES(?,?,?,?)",
                   (phone,challenge,step_up.digest(challenge+code),time.time()+180))
        return {"challenge":challenge,"simulatedOtp":code},None
    if not budget(db,"verify:"+phone,6):
        return fail("Too many attempts. Try again in five minutes.")
    challenge=db.execute("SELECT challenge,proof FROM customer_otp WHERE phone=? AND expiry>?",
                         (phone,time.time())).fetchone()
    if not challenge or data.get("challenge")!=challenge[0] or not secrets.compare_digest(
            challenge[1],step_up.digest(challenge[0]+str(data.get("otp","")))):
        return fail("Incorrect or expired demo OTP.")
    proof=str(data.get("proof","")).strip()
    if proof!=cif and not (re.fullmatch("[0-9]{4}",proof) and db.execute(
            "SELECT 1 FROM bank_account WHERE customer=? AND card=?",(cif,proof)).fetchone()):
        return fail("Check your debit card ending or CIF ID.")
    if not isinstance(pin,str) or not re.fullmatch("[0-9]{4,6}",pin):
        return fail("Use a 4–6 digit MPIN.")
    owner="customer:"+secrets.token_hex(16)
    salt=secrets.token_bytes(16)
    db.execute("INSERT INTO customer_pins VALUES(?,?,?)",(owner,salt,derive(pin,salt)))
    db.execute("INSERT INTO bank_pair VALUES(?,?)",(owner,cif))
    db.execute("INSERT INTO profile_names VALUES(?,?)",(owner,name.split()[0]))
    db.execute("DELETE FROM customer_otp WHERE phone=?",(phone,))
    return issue(db,owner,session_hash)
