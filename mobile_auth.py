"""Phone enrollment, Verify OTP, MPIN validation and persistent request budgets."""
import hashlib
import os
import re
import secrets
import time
from contextlib import closing

from flask import jsonify,request
from twilio.http.http_client import TwilioHttpClient
from twilio.rest import Client
from twilio.base.exceptions import TwilioException
import server
import storage

def limit(key,maximum,seconds):
    digest=hashlib.sha256(key.encode()).hexdigest()
    now=time.time()
    with closing(storage.connect(server.DB)) as db,db:
        storage.begin_write(db)
        db.execute("DELETE FROM limits WHERE expires<=?",(now,))
        db.execute("INSERT INTO limits(bucket,hits,expires) VALUES(?,1,?) ON CONFLICT(bucket) DO UPDATE SET hits=limits.hits+1",(digest,now+seconds))
        return db.execute("SELECT hits FROM limits WHERE bucket=?",(digest,)).fetchone()[0]<=maximum

def configured():
    return all(os.getenv(k) for k in ("TWILIO_ACCOUNT_SID","TWILIO_AUTH_TOKEN","TWILIO_VERIFY_SERVICE_SID"))

def verify(phone,code=None):
    if not configured(): raise ValueError("SMS verification is not configured.")
    if not re.fullmatch(r"\+[1-9]\d{7,14}",phone):raise ValueError("Enter a mobile number with country code.")
    if not limit(("send:" if code is None else "verify:")+phone,3 if code is None else 6,600):
        raise ValueError("Too many attempts. Try again in ten minutes.")
    service=Client(os.environ["TWILIO_ACCOUNT_SID"],os.environ["TWILIO_AUTH_TOKEN"],
                   http_client=TwilioHttpClient(timeout=6)).verify.v2.services(os.environ["TWILIO_VERIFY_SERVICE_SID"])
    try:
        if code is None:
            service.verifications.create(to=phone,channel="sms")
        elif not re.fullmatch(r"\d{6}",code) or service.verification_checks.create(to=phone,code=code).status!="approved":
            raise ValueError("Verification failed.")
    except TwilioException as exc:
        raise ValueError("Verification unavailable or expired.") from exc

def pin_hash(pin,salt):
    if not re.fullmatch(r"\d{6}",pin):raise ValueError("Enter a six-digit MPIN.")
    return hashlib.scrypt(pin.encode(),salt=salt,n=16384,r=8,p=1)

def verify_pin(db,phone,pin):
    row=db.execute("SELECT owner,salt,digest FROM mobile_users WHERE phone=?",(phone,)).fetchone()
    if not row or not secrets.compare_digest(pin_hash(pin,row[1]),row[2]):raise ValueError("Authentication failed.")
    return row[0]

def install(app):
    @app.before_request
    def budget():
        ip=(request.headers.get("X-Vercel-Forwarded-For") if os.getenv("VERCEL") else None) or request.remote_addr or "unknown"
        auth=request.path.startswith(("/api/account/","/api/mobile/","/phone/"))
        if not limit(("auth:" if auth else "web:")+ip,35 if auth else 360,60):
            return jsonify(error="Too many requests. Please wait a minute."),429

    @app.post("/api/mobile/<action>")
    def mobile(action):
        if request.headers.get("Origin") not in (None,os.getenv("PUBLIC_ORIGIN") or request.host_url.rstrip("/")):
            return jsonify(error="Invalid origin"),403
        data=request.get_json(silent=True) or {}
        phone=str(data.get("phone","")).strip()
        try:
            if action=="send":
                verify(phone)
                return jsonify(ok=True)
            if action not in ("register","signin"):raise ValueError("Unknown verification action.")
            verify(phone,str(data.get("otp","")))
            with closing(storage.connect(server.DB)) as db,db:
                storage.begin_write(db)
                pin=str(data.get("mpin",""))
                if action=="register":
                    if db.execute("SELECT 1 FROM mobile_users WHERE phone=?",(phone,)).fetchone():
                        raise ValueError("Mobile already registered. Sign in instead.")
                    owner=server.account(db,"profile",{},request.headers.get("Cookie",""))[0]["name"] or "mobile:"+secrets.token_hex(12)
                    if db.execute("SELECT 1 FROM mobile_users WHERE owner=?",(owner,)).fetchone():
                        raise ValueError("This account already has a registered mobile.")
                    salt=secrets.token_bytes(16)
                    db.execute("INSERT INTO mobile_users VALUES(?,?,?,?)",(phone,owner,salt,pin_hash(pin,salt)))
                    db.execute("DELETE FROM user_sessions WHERE name=?",(owner,))
                else: owner=verify_pin(db,phone,pin)
                _,cookie=server.issue_session(db,owner,"")
            response=jsonify(ok=True)
            response.headers["Set-Cookie"]=cookie+("; Secure" if request.is_secure or os.getenv("PUBLIC_ORIGIN","").startswith("https://") else "")
            return response
        except ValueError as exc:
            return jsonify(error=str(exc)),400
