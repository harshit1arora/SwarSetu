"""Phone enrollment, Verify OTP, MPIN validation and persistent request budgets."""
import hashlib
import os
import re
import secrets
import time
import requests
from contextlib import closing

from flask import jsonify,request
from twilio.http.http_client import TwilioHttpClient
from twilio.rest import Client
from twilio.base.exceptions import TwilioException
import server
from backend import storage, step_up, policy

def limit(key,maximum,seconds):
    return within_limits((key,maximum,seconds))


def within_limits(*budgets):
    """Reserve per-user and shared quotas in one transaction and one upsert."""
    now=time.time()
    caps={}
    params=[]
    for key,maximum,seconds in budgets:
        digest=hashlib.sha256(key.encode()).hexdigest()
        caps[digest]=maximum
        params.extend((digest,now+seconds))
    values=",".join(["(?,1,?)"]*len(budgets))
    # One atomic upsert reserves every quota (one database round trip on Postgres, see storage.one_statement).
    rows=storage.one_statement(server.DB,f"""INSERT INTO limits(bucket,hits,expires) VALUES {values}
            ON CONFLICT(bucket) DO UPDATE SET
              hits=CASE WHEN limits.expires<=? THEN 1 ELSE limits.hits+1 END,
              expires=CASE WHEN limits.expires<=? THEN excluded.expires ELSE limits.expires END
            RETURNING bucket,hits""",(*params,now,now))
    if any(row[1]==1 for row in rows):
        storage.one_statement(server.DB,"DELETE FROM limits WHERE expires<=?",(now,))  # occasional housekeeping
    if any(row[1]>caps[row[0]] for row in rows):
        # Refused requests should not consume another caller's shared quota.
        if len(rows)>1:
            for row in rows:
                if row[1]<=caps[row[0]]:
                    storage.one_statement(server.DB,"UPDATE limits SET hits=hits-1 WHERE bucket=?",(row[0],))
        return False
    return True

def configured():
    if os.getenv("SMS_PROVIDER") == "msg91":
        return bool(os.getenv("MSG91_AUTH_KEY") and os.getenv("MSG91_TEMPLATE_ID"))
    return all(os.getenv(k) for k in ("TWILIO_ACCOUNT_SID","TWILIO_AUTH_TOKEN","TWILIO_VERIFY_SERVICE_SID"))

def msg91_verify(phone, code):
    url = "https://control.msg91.com/api/v5/otp"
    params = {"mobile": phone[1:]}
    if code is None:
        params.update(template_id=os.environ["MSG91_TEMPLATE_ID"], otp_length=6, otp_expiry=5)
    else:
        if not re.fullmatch(r"[0-9]{6}", code):
            raise ValueError("Enter the six-digit SMS code.")
        url += "/verify"
        params["otp"] = code
    try:
        response = requests.request("POST" if code is None else "GET", url, params=params,
                                    headers={"authkey": os.environ["MSG91_AUTH_KEY"]},
                                    timeout=6, allow_redirects=False)
        result = response.json()
    except (requests.RequestException, ValueError):
        raise ValueError("SMS verification is temporarily unavailable.") from None
    if response.status_code != 200 or not isinstance(result, dict) or result.get("type") != "success":
        raise ValueError("Unable to send the SMS." if code is None else "SMS verification failed or expired.")

def verify(phone,code=None):
    if not configured(): raise ValueError("SMS verification is not configured.")
    if not re.fullmatch(r"\+[1-9]\d{7,14}",phone):raise ValueError("Enter a mobile number with country code.")
    if not limit(("send:" if code is None else "verify:")+phone,3 if code is None else 6,600):
        raise ValueError("Too many attempts. Try again in ten minutes.")
    if os.getenv("SMS_PROVIDER") == "msg91":
        return msg91_verify(phone, code)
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

def widget_verify(phone, proof):
    if not isinstance(proof,str) or not 20 <= len(proof) <= 5000:
        raise ValueError("Invalid verification proof.")
    try:
        response=requests.post("https://api.msg91.com/api/v5/widget/verifyAccessToken",
            headers={"authkey":os.environ["MSG91_AUTH_KEY"]},
            json={"access-token":proof},timeout=8,allow_redirects=False)
        result=response.json()
    except (requests.RequestException,ValueError):
        raise ValueError("Verification unavailable. Please retry.") from None
    if (response.status_code!=200 or not isinstance(result,dict) or result.get("type")!="success"
            or str(result.get("message","")).removeprefix("+")!=phone[1:]):
        raise ValueError("Verification failed. Request a new code.")


def install(app):
    @app.before_request
    def budget():
        if server.customers.enabled() and request.path.startswith(("/api/mobile/login/","/phone/","/api/mobile/register","/api/mobile/send","/api/mobile/verify","/api/mobile/signin")):
            return jsonify(error="Use your registered mobile and MPIN."),403
        # These exact public static handlers never authenticate or call banking tools.
        if request.method == "GET" and request.path in {
            "/style.css", "/css/landing.css", "/nav.js", "/app.js", "/languages.js",
            "/home.js", "/home-locales.js", "/swarsetu.svg", "/au-bank.png",
            "/cloud-voice.js", "/speech-sdk.js", "/home-scene.js", "/three.module.min.js"
        }:
            return
        ip=(request.headers.get("X-Vercel-Forwarded-For") if os.getenv("VERCEL") else None) or request.remote_addr or "unknown"
        auth=request.path.startswith(("/api/account/","/api/mobile/","/phone/"))
        if not limit(("auth:" if auth else "web:")+ip,35 if auth else 360,60):
            return jsonify(error="Too many requests. Please wait a minute."),429

    @app.post("/api/mobile/login/<action>")
    def sms_login(action):
        origin=os.getenv("PUBLIC_ORIGIN") or request.host_url.rstrip("/")
        if request.headers.get("Origin") != origin:
            return jsonify(error="Invalid origin"),403
        enabled=(os.getenv("SMS_PROVIDER")=="msg91" and len(os.getenv("SWARSETU_PHONE_KEY",""))>=32
                 and all(os.getenv(k) for k in ("MSG91_WIDGET_ID","MSG91_WIDGET_TOKEN","MSG91_AUTH_KEY")))
        if action=="status":
            return jsonify(enabled=enabled)
        if not enabled:
            return jsonify(error="SMS sign-in unavailable."),503
        data=request.get_json(silent=True)
        if not isinstance(data,dict) or action not in ("send","verify"):
            return jsonify(error="Invalid request."),400
        phone=str(data.get("phone","")).strip()
        if not re.fullmatch(r"\+91[6-9][0-9]{9}",phone):
            return jsonify(error="Enter a valid Indian mobile number."),400
        number=step_up.phone_id("sms-login",phone)
        secure=bool(request.is_secure or origin.startswith("https://") or os.getenv("VERCEL"))
        if action=="send":
            if not limit("sms-login:"+number,1,60) or not limit("sms-hour:"+number,5,3600):
                return jsonify(error="Please wait before requesting another code."),429
            nonce=secrets.token_urlsafe(32)
            with closing(storage.connect(server.DB)) as db,db:
                storage.begin_write(db)
                db.execute("DELETE FROM sms_logins WHERE started<=?",(time.time()-180,))
                db.execute("INSERT INTO sms_logins VALUES(?,?,?)",(step_up.digest(nonce),number,time.time()))
            response=jsonify(widgetId=os.environ["MSG91_WIDGET_ID"],tokenAuth=os.environ["MSG91_WIDGET_TOKEN"])
            response.set_cookie("sw_otp",nonce,max_age=180,httponly=True,secure=secure,samesite="Strict",path="/api/mobile/login")
            return response
        challenge=step_up.digest(request.cookies.get("sw_otp",""))
        with closing(storage.connect(server.DB)) as db:
            row=db.execute("SELECT started FROM sms_logins WHERE challenge=? AND number_hash=? AND started>?",
                           (challenge,number,time.time()-180)).fetchone()
        if not row or not limit("sms-check:"+challenge,4,180):
            return jsonify(error="Request a new code."),400
        proof=data.get("proof")
        try:
            widget_verify(phone,proof)
            step_up.verify_freshness(row[0],proof)
            with closing(storage.connect(server.DB)) as db,db:
                storage.begin_write(db)
                if not db.execute("""DELETE FROM sms_logins WHERE challenge=? AND number_hash=?
                    AND started>? RETURNING challenge""",(challenge,number,time.time()-180)).fetchone():
                    raise ValueError("Request a new code.")
                step_up.remember(db,proof)
                # The suffix only narrows the search. Require one full keyed match.
                rows=db.execute("""SELECT p.owner,b.fingerprint FROM phone_checks p
                    JOIN phone_bindings b ON b.owner=p.owner WHERE p.suffix=? AND p.verified IS NOT NULL""",
                    (phone[-4:],))
                matches=[r[0] for r in rows if secrets.compare_digest(r[1],step_up.phone_id(r[0],phone))]
                if len(matches)!=1 or matches[0].lower()=="swarsetu123":
                    return jsonify(error="Sign in with Google or password and verify your mobile in Profile."),400
                _,cookie=server.issue_session(db,matches[0],step_up.digest(request.cookies.get("sw_session","")))
            response=jsonify(ok=True)
            response.headers["Set-Cookie"]=cookie+("; Secure" if secure else "")
            response.delete_cookie("sw_otp",path="/api/mobile/login")
            return response
        except ValueError as exc:
            return jsonify(error=str(exc)),400

    @app.post("/api/mobile/wallet/<action>")
    def wallet_phone(action):
        if request.headers.get("Origin") not in (None,os.getenv("PUBLIC_ORIGIN") or request.host_url.rstrip("/")):
            return jsonify(error="Invalid origin"),403
        data=request.get_json(silent=True)
        if not isinstance(data,dict) or action not in ("send","verify"):
            return jsonify(error="Invalid request"),400
        if not all(os.getenv(k) for k in ("MSG91_WIDGET_ID","MSG91_WIDGET_TOKEN","MSG91_AUTH_KEY")):
            return jsonify(error="Verification unavailable."),503
        cookie=request.headers.get("Cookie","")
        login=server.session_cookie(cookie)
        phone=str(data.get("phone","")).strip()
        try:
            with closing(storage.connect(server.DB)) as db:
                owner=server.account(db,"profile",{},cookie)[0]["name"]
                if not owner or owner.lower()=="swarsetu123":
                    return jsonify(error="Sign into a personal account."),403
                key,until=step_up.pending(db,owner,login,data,phone)
                if action=="verify":
                    started=step_up.challenge(db,owner,key)
            if not limit("wallet-"+action+":"+owner,3 if action=="send" else 6,600):
                return jsonify(error="Too many attempts."),429
            if action=="verify":
                widget_verify(phone,data.get("proof"))
            with closing(storage.connect(server.DB)) as db,db:
                storage.begin_write(db)
                if server.account(db,"profile",{},cookie)[0]["name"]!=owner:
                    return jsonify(error="Session expired."),403
                key,until=step_up.pending(db,owner,login,data,phone)
                if action=="send":
                    step_up.begin(db,owner,key,until)
                    cid=db.execute("SELECT id FROM calls WHERE session=?",(data["session"],)).fetchone()[0]
                    policy.log(db,cid,"otp","Protected","Challenge started")
                    return jsonify(widgetId=os.environ["MSG91_WIDGET_ID"],tokenAuth=os.environ["MSG91_WIDGET_TOKEN"])
                grant=step_up.finish(db,owner,key,started,data["proof"])
                cid=db.execute("SELECT id FROM calls WHERE session=?",(data["session"],)).fetchone()[0]
                policy.log(db,cid,"otp","Protected","OTP verified")
                return jsonify(grant=grant)
        except ValueError as exc:
            return jsonify(error=str(exc)),400

    @app.post("/api/mobile/profile/<action>")
    def profile_phone(action):
        if request.headers.get("Origin") not in (None,os.getenv("PUBLIC_ORIGIN") or request.host_url.rstrip("/")):
            return jsonify(error="Invalid origin"),403
        widget=all(os.getenv(k) for k in ("MSG91_WIDGET_ID","MSG91_WIDGET_TOKEN","MSG91_AUTH_KEY"))
        if os.getenv("SMS_PROVIDER") != "msg91" or not (widget or configured()):
            return jsonify(enabled=False),404
        cookie=request.headers.get("Cookie","")
        with closing(storage.connect(server.DB)) as db:
            owner=server.account(db,"profile",{},cookie)[0]["name"]
            if not owner or owner.lower()=="swarsetu123":
                return jsonify(enabled=False),403
            row=db.execute("SELECT challenge,expires,suffix FROM phone_checks WHERE owner=?",(owner,)).fetchone()
            bound=bool(step_up.registered(db,owner))
        if action=="status":
            return jsonify(enabled=True,widget=widget,bound=bound,suffix=row[2] if row else None)
        data=request.get_json(silent=True)
        if not isinstance(data,dict) or action not in ("send","verify"):
            return jsonify(error="Invalid request"),400
        phone=str(data.get("phone","")).strip()
        if not re.fullmatch(r"\+91[6-9][0-9]{9}",phone):
            return jsonify(error="Enter a valid Indian mobile number with +91."),400
        challenge=hashlib.sha256((request.cookies.get("sw_session","")+":"+phone).encode()).hexdigest()
        try:
            if step_up.required():
                with closing(storage.connect(server.DB)) as db:
                    step_up.check_number(db,owner,phone,enrollment=True)
            if action=="send":
                if not limit("profile-send:"+owner,3,600):
                    return jsonify(error="Try again in ten minutes."),429
                if widget:
                    if not limit("widget:"+phone,1,60):
                        return jsonify(error="Wait one minute before requesting another code."),429
                else:
                    verify(phone)
                with closing(storage.connect(server.DB)) as db,db:
                    storage.begin_write(db)
                    db.execute("""INSERT INTO phone_checks(owner,challenge,expires) VALUES(?,?,?)
                        ON CONFLICT(owner) DO UPDATE SET challenge=excluded.challenge,expires=excluded.expires""",
                        (owner,challenge,time.time()+300))
                if widget:
                    return jsonify(widgetId=os.environ["MSG91_WIDGET_ID"],tokenAuth=os.environ["MSG91_WIDGET_TOKEN"])
                return jsonify(ok=True)
            if not row or row[0]!=challenge or row[1]<=time.time():
                return jsonify(error="Request a new code."),400
            if widget:
                if not limit("widget-check:"+owner,6,600):
                    return jsonify(error="Too many attempts."),429
                widget_verify(phone,data.get("proof"))
            else:
                verify(phone,str(data.get("otp","")))
            with closing(storage.connect(server.DB)) as db,db:
                storage.begin_write(db)
                if step_up.required():
                    step_up.bind_number(db,owner,phone)
                    if widget:
                        step_up.remember(db,data["proof"])
                if not db.execute("""UPDATE phone_checks SET challenge=NULL,expires=NULL,suffix=?,verified=?
                    WHERE owner=? AND challenge=? AND expires>? RETURNING owner""",
                    (phone[-4:],time.time(),owner,challenge,time.time())).fetchone():
                    return jsonify(error="Request a new code."),400
            return jsonify(suffix=phone[-4:])
        except ValueError as exc:
            return jsonify(error=str(exc)),400

    # Legacy telephone rehearsal only. Never expose mobile login by default.
    if os.getenv("SWARSETU_LEGACY_MOBILE")!="1":
        return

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
