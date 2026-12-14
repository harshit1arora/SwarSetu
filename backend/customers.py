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
    CREATE TABLE IF NOT EXISTS customer_google(subject TEXT PRIMARY KEY, owner TEXT UNIQUE);
    CREATE TABLE IF NOT EXISTS google_links(ticket TEXT PRIMARY KEY, browser TEXT, subject TEXT, expiry REAL);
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


def google(db,subject,browser,session_hash,issue):
    linked=db.execute("SELECT owner FROM customer_google WHERE subject=?",(subject,)).fetchone()
    if linked:
        return issue(db,linked[0],session_hash)
    ticket=secrets.token_urlsafe(32)
    db.execute("DELETE FROM google_links WHERE expiry<=? OR browser=?",(time.time(),browser))
    db.execute("INSERT INTO google_links VALUES(?,?,?,?)",
               (step_up.digest(ticket),browser,subject,time.time()+300))
    return {"linkTicket":ticket},None


def finish(db,owner,data,browser,session_hash,issue):
    ticket=data.get("linkTicket")
    if ticket:
        link=db.execute("""DELETE FROM google_links WHERE ticket=? AND browser=? AND expiry>?
                RETURNING subject""",(step_up.digest(ticket),browser,time.time())).fetchone()
        if not link:
            raise ValueError("Google linking expired. Select Continue with Google again.")
        if db.execute("SELECT 1 FROM customer_google WHERE subject=? OR owner=?",(link[0],owner)).fetchone():
            raise ValueError("Google is already connected. Sign in without linking.")
        db.execute("INSERT INTO customer_google VALUES(?,?)",(link[0],owner))
    return issue(db,owner,session_hash)


def lookup(db,number):
    # An operator-approved SMS destination for the existing synthetic row only.
    alias=os.getenv("SWAR_SMS_ALIAS")
    if alias and number==alias:
        row=db.execute("""SELECT d.customer,d.display FROM customer_directory d
            JOIN bank_customer_source s ON s.customer=d.customer WHERE s.location=?""",
            ("Customer_Master!7",)).fetchone()
    else:
        row=db.execute("SELECT customer,display FROM customer_directory WHERE phone=?",(mobile(number),)).fetchone()
    if not row:
        raise ValueError("not a registered customer")
    return row[0],row[1],number==alias


def initial_alias_pin(number):
    # Optional provisioning for the operator-approved synthetic row only.
    # The bundle is scoped to the phone and cannot authenticate a session.
    value=os.getenv("SWAR_ALIAS_PIN_SETUP","").strip()
    if not value or number!=os.getenv("SWAR_SMS_ALIAS"):
        return None
    try:
        destination,salt,digest=value.split(".")
        if not secrets.compare_digest(destination,hashlib.sha256(number.encode()).hexdigest()):
            return None
        salt,digest=bytes.fromhex(salt),bytes.fromhex(digest)
        if len(salt)==16 and len(digest)==64:
            return salt,digest
    except (ValueError,TypeError):
        pass
    return None


def account(db,action,data,session_hash,issue,browser=""):
    def fail(message):
        return {"error":message},None
    if action not in ("customer-otp","customer-enroll","customer-login","customer-sms"):
        return fail("Use your registered mobile and MPIN.")
    digits=re.sub(r"[\s()-]","",str(data.get("phone","")))
    number=re.sub(r"^(?:\+?91)?([0-9]{10})$",r"+91\1",digits)
    phone=mobile(number)
    otp_login = action in ("customer-otp","customer-sms") and not data.get("signup")
    if not re.fullmatch(r"\+91[6-9][0-9]{9}", number):
        return fail("not a registered customer")
    try:
        cif,name,alias=lookup(db,number)
    except ValueError:
        if not otp_login:
            raise
        cif,name,alias=None,None,False
    paired=db.execute("SELECT owner FROM bank_pair WHERE customer=?",(cif,)).fetchone()
    owner=paired[0] if paired else None
    pin=data.get("mpin")
    bound=step_up.registered(db,owner) if owner else None
    if action=="customer-login":
        if data.get("linkTicket"):
            return fail("Please verify by SMS to link Google.")
        if not budget(db,"login:"+phone,8):
            return fail("Too many attempts. Try again in five minutes.")
        if alias and not bound:
            return fail("Choose Log in with OTP to verify this phone first.")
        if bound:
            step_up.check_number(db,owner,number)
        if not owner or not check_pin(db,owner,pin):
            return fail("Incorrect MPIN or enrollment incomplete.")
        db.execute("DELETE FROM limits WHERE bucket=?",(step_up.digest("customer:login:"+phone),))
        return finish(db,owner,data,browser,session_hash,issue)
    enrolling=action=="customer-enroll" or (action=="customer-otp" and data.get("signup") is True)
    if enrolling and (owner or alias):
        return fail("Already enrolled. Select Sign in and Log in with OTP.")
    setup=initial_alias_pin(number) if alias and owner and not bound and not enrolling else None
    # A phone can access a bank row only through its existing verified binding
    # or the explicitly provisioned first-link alias. Others get isolated FAQ access.
    visitor = otp_login and not setup and (not bound or bound != step_up.phone_id(owner,number))
    if visitor:
        owner = "visitor:" + step_up.phone_id("visitor",number)
    elif bound:
        step_up.check_number(db,owner,number)
    purpose = ("signup" if enrolling else "visitor" if visitor else
               "bootstrap:"+step_up.digest(setup[1].hex()) if setup else "login")
    if action=="customer-otp":
        if os.getenv("SMS_PROVIDER")!="msg91" or not all(os.getenv(k) for k in
                ("MSG91_AUTH_KEY","MSG91_WIDGET_ID","MSG91_WIDGET_TOKEN")):
            return fail("SMS verification is unavailable. Please try later.")
        if not budget(db,"send:"+phone,4):
            return fail("Too many requests. Try again in five minutes.")
        challenge=secrets.token_urlsafe(32)
        db.execute("DELETE FROM customer_otp WHERE phone=? OR expiry<=?",(phone,time.time()))
        db.execute("INSERT INTO customer_otp VALUES(?,?,?,?)",
                   (phone,step_up.digest(challenge),purpose,time.time()+180))
        return dict(challenge=challenge,widgetId=os.environ["MSG91_WIDGET_ID"],
                    tokenAuth=os.environ["MSG91_WIDGET_TOKEN"]),None
    challenge=db.execute("""SELECT expiry FROM customer_otp WHERE phone=? AND challenge=?
        AND proof=? AND expiry>?""",(phone,step_up.digest(str(data.get("challenge",""))),
        purpose,time.time())).fetchone()
    if not challenge or not budget(db,"verify:"+phone,6):
        return fail("Request a new SMS code.")
    if enrolling:
        proof=str(data.get("proof","")).strip()
        if proof!=cif and not (re.fullmatch("[0-9]{4}",proof) and db.execute(
                "SELECT 1 FROM bank_account WHERE customer=? AND card=?",(cif,proof)).fetchone()):
            return fail("Check your debit card ending or CIF ID.")
        if not isinstance(pin,str) or not re.fullmatch("[0-9]{4,6}",pin):
            return fail("Use a 4–6 digit MPIN.")
    from backend.mobile_auth import widget_verify
    token=data.get("accessToken")
    widget_verify(number,token)
    step_up.verify_account_time(challenge[0]-180,token)
    step_up.remember(db,token)
    if not db.execute("""DELETE FROM customer_otp WHERE phone=? AND challenge=?
            AND proof=? AND expiry>? RETURNING phone""",
            (phone,step_up.digest(str(data["challenge"])),purpose,time.time())).fetchone():
        return fail("Request a new SMS code.")
    if enrolling:
        owner="customer:"+secrets.token_hex(16)
        salt=secrets.token_bytes(16)
        db.execute("INSERT INTO customer_pins VALUES(?,?,?)",(owner,salt,derive(pin,salt)))
        db.execute("INSERT INTO bank_pair VALUES(?,?)",(owner,cif))
        db.execute("INSERT INTO profile_names VALUES(?,?)",(owner,name.split()[0]))
    if visitor and data.get("linkTicket"):
        raise ValueError("Google linking needs an enrolled customer. Reload to use OTP only.")
    step_up.bind_number(db,owner,number)
    if setup:
        # Only after a fresh, single-use MSG91 proof for this exact alias.
        db.execute("UPDATE customer_pins SET salt=?,digest=? WHERE owner=?",(*setup,owner))
        db.execute("DELETE FROM user_sessions WHERE name=?",(owner,))
        db.execute("DELETE FROM limits WHERE bucket=?",(step_up.digest("customer:login:"+phone),))
    db.execute("""INSERT INTO phone_checks(owner,suffix,verified) VALUES(?,?,?)
        ON CONFLICT(owner) DO UPDATE SET suffix=excluded.suffix,verified=excluded.verified,
        challenge=NULL,expires=NULL""",(owner,number[-4:],time.time()))
    return finish(db,owner,data,browser,session_hash,issue)
