"""One-time customer registration and password reset, modelled on bank NetBanking.

Registration starts with either Customer ID + debit card last 4, or the mobile number
in Customer_Master + debit card last 4. Both must match one customer in the loaded
dataset. The person proves the mobile with the existing MSG91 OTP, then chooses a
username, password and 6-digit MPIN. The login is paired to that customer, the phone is
bound and the MPIN hash is saved in one transaction. Dataset mobile numbers are
synthetic and never receive an SMS: a Customer_Master number is only accepted for SMS
when the team linked it as a tester number (judge_demo.py tester-phone).
"""
import os
import re
import secrets
import time
from contextlib import closing

from flask import jsonify, request

import server
from backend import judge_bank, mobile_auth, step_up, storage

NO_MATCH = "Details do not match our records."
TAKEN = "This customer is already registered. Log in or reset your password."
PHONE_TAKEN = "This mobile number is already registered to another customer."
EXPIRED = "Your session expired. Start again."
SYNTHETIC = "That number is from the synthetic dataset, so no SMS is sent to it. Register with your Customer ID instead."
MPIN_RULE = "Choose a 6-digit MPIN that is not a repeated or sequential number."
MPIN_FAILED = "Mobile number or MPIN is incorrect."
WINDOW = 600


def widget():
    return all(os.getenv(k) for k in ("MSG91_WIDGET_ID", "MSG91_WIDGET_TOKEN", "MSG91_AUTH_KEY"))


def otp_ready():
    return (os.getenv("SMS_PROVIDER") == "msg91" and len(os.getenv("SWARSETU_PHONE_KEY", "")) >= 32
            and (widget() or mobile_auth.configured()))


def enabled():
    return judge_bank.mode() in judge_bank.DATA_MODES


def client_ip():
    return (request.headers.get("X-Vercel-Forwarded-For") if os.getenv("VERCEL") else None) \
        or request.remote_addr or "unknown"


def phone_number(data):
    phone = re.sub(r"[ ()-]", "", str(data.get("phone", "")))
    phone = re.sub(r"^(?:\+?91)?([6-9][0-9]{9})$", r"+91\1", phone)
    if not re.fullmatch(r"\+91[6-9][0-9]{9}", phone):
        raise ValueError("Enter a valid Indian mobile number.")
    return phone


def mpin_value(data, key="mpin"):
    mpin = str(data.get(key, ""))
    if (not re.fullmatch(r"[0-9]{6}", mpin) or len(set(mpin)) == 1
            or mpin in "0123456789" or mpin in "9876543210"):
        raise ValueError(MPIN_RULE)
    return mpin


def save_mpin(db, owner, mpin):
    salt = secrets.token_bytes(16)
    db.execute("""INSERT INTO mpins VALUES(?,?,?) ON CONFLICT(owner) DO UPDATE
        SET salt=excluded.salt,digest=excluded.digest""", (owner, salt, mobile_auth.pin_hash(mpin, salt)))


def mpin_matches(db, owner, mpin):
    """Constant-time check of a keypad or wallet MPIN. The digits are never stored or logged."""
    row = db.execute("SELECT salt,digest FROM mpins WHERE owner=?", (owner,)).fetchone()
    if not re.fullmatch(r"[0-9]{6}", str(mpin or "")):
        return False
    digest = mobile_auth.pin_hash(str(mpin), row[0] if row else secrets.token_bytes(16))
    return bool(row) and secrets.compare_digest(digest, row[1])


class MpinFailed(ValueError):
    """Wrong MPIN inside a request transaction. The failure is counted after the rollback."""
    def __init__(self, owner):
        super().__init__("MPIN is incorrect.")
        self.owner = owner

    def record(self):
        record_mpin_failure(self.owner)


def mpin_locked(db, owner):
    row = db.execute("SELECT locked_until FROM login_failures WHERE name=?", ("mpin:" + owner,)).fetchone()
    return bool(row and row[0] and row[0] > time.time())


def record_mpin_failure(owner):
    name = "mpin:" + owner
    with closing(storage.connect(server.DB)) as db, db:
        storage.begin_write(db)
        row = db.execute("SELECT failures FROM login_failures WHERE name=?", (name,)).fetchone()
        failures = (row[0] if row else 0) + 1
        locked = time.time() + 600 if failures >= 5 else None
        db.execute("""INSERT INTO login_failures VALUES(?,?,?) ON CONFLICT(name) DO UPDATE
            SET failures=excluded.failures,locked_until=excluded.locked_until""", (name, 0 if locked else failures, locked))


LOCKED_MPIN = "Too many failed attempts. Try again in 10 minutes."


def verify_in(db, owner, mpin):
    """MPIN check inside an open transaction (wallet approval). Raises; never stores the digits."""
    if mpin_locked(db, owner):
        raise ValueError(LOCKED_MPIN)
    if not mpin_matches(db, owner, mpin):
        raise MpinFailed(owner)
    db.execute("DELETE FROM login_failures WHERE name=?", ("mpin:" + owner,))


def check_mpin(owner, mpin):
    """Standalone MPIN check (login, phone keypad) with the 5-failure, 10-minute lock."""
    with closing(storage.connect(server.DB)) as db:
        if mpin_locked(db, owner):
            raise PermissionError(LOCKED_MPIN)
        ok = mpin_matches(db, owner, mpin)
    if not ok:
        record_mpin_failure(owner)
        return False
    with closing(storage.connect(server.DB)) as db, db:
        storage.begin_write(db)
        db.execute("DELETE FROM login_failures WHERE name=?", ("mpin:" + owner,))
    return True


def phone_owner(db, phone):
    row = db.execute("SELECT owner FROM registered_phones WHERE number_hash=?",
                     (step_up.phone_id("registered", phone),)).fetchone()
    return row[0] if row else None


def send_code(phone):
    """Start the existing MSG91 flow: the browser widget when configured, else server OTP."""
    if widget():
        if not mobile_auth.limit("widget:" + phone, 1, 60):
            raise PermissionError("Wait one minute before requesting another code.")
        return dict(widgetId=os.environ["MSG91_WIDGET_ID"], tokenAuth=os.environ["MSG91_WIDGET_TOKEN"])
    mobile_auth.verify(phone)
    return dict(ok=True)


def check_code(db, phone, started, data):
    if widget():
        proof = data.get("proof")
        mobile_auth.widget_verify(phone, proof)
        step_up.verify_freshness(started, proof)
        step_up.remember(db, proof)
    else:
        mobile_auth.verify(phone, str(data.get("otp", "")))


def cookie_flags(origin):
    return dict(httponly=True, samesite="Strict",
                secure=bool(request.is_secure or origin.startswith("https://") or os.getenv("VERCEL")))


def install(app):
    def guard():
        origin = os.getenv("PUBLIC_ORIGIN") or request.host_url.rstrip("/")
        if request.headers.get("Origin") not in (None, origin):
            return origin, (jsonify(error="Invalid origin"), 403)
        data = request.get_json(silent=True)
        if not isinstance(data, dict):
            return origin, (jsonify(error="Invalid request."), 400)
        return origin, data

    @app.post("/api/mobile/register/<action>")
    def register(action):
        origin, data = guard()
        if isinstance(data, tuple):
            return data
        if action == "status":
            return jsonify(enabled=enabled(), otp=otp_ready(), widget=widget())
        if not enabled():
            return jsonify(error="Registration is not available."), 404
        if not otp_ready():
            return jsonify(error="SMS verification is not configured."), 503
        path = "/api/mobile/register"
        token = request.cookies.get("sw_reg", "")
        key = step_up.digest(token)
        now = time.time()
        try:
            if action == "start":
                customer = str(data.get("customer", "")).strip().upper()
                card = str(data.get("card", "")).strip()
                mobile = judge_bank.indian_mobile(data.get("phone")) if data.get("phone") else None
                attempt = customer or ("phone:" + step_up.digest(mobile or str(data.get("phone"))))
                if not (mobile_auth.limit("register-ip:" + client_ip(), 5, WINDOW)
                        and mobile_auth.limit("register-cif:" + attempt, 5, WINDOW)):
                    return jsonify(error="Too many attempts. Try again in 10 minutes."), 429
                if not re.fullmatch(r"[0-9]{4}", card) or not (
                        mobile or re.fullmatch(r"[A-Z0-9]{3,32}", customer)):
                    raise ValueError(NO_MATCH)
                token = secrets.token_urlsafe(32)
                with closing(storage.connect(server.DB)) as db, db:
                    storage.begin_write(db)
                    source = None
                    if mobile:
                        # Customer_Master mobile + card: the number itself is only ever compared as a hash.
                        customer, source = judge_bank.customer_for_phone(db, mobile)
                        customer = customer or ""
                    if not db.execute("""SELECT 1 FROM bank_account WHERE customer=? AND card=?""",
                                      (customer, card)).fetchone():
                        raise ValueError(NO_MATCH)
                    if db.execute("SELECT 1 FROM bank_pair WHERE customer=?", (customer,)).fetchone():
                        raise ValueError(TAKEN)
                    if mobile and source != "tester":
                        raise ValueError(SYNTHETIC)
                    db.execute("DELETE FROM registrations WHERE expires<=?", (now,))
                    db.execute("INSERT INTO registrations VALUES(?,?,?,NULL,NULL,?,?)",
                               (step_up.digest(token), customer, mobile, now + WINDOW,
                                "mobile" if mobile else "customer"))
                response = jsonify(ok=True)
                response.set_cookie("sw_reg", token, max_age=WINDOW, path=path, **cookie_flags(origin))
                return response
            with closing(storage.connect(server.DB)) as db:
                row = db.execute("""SELECT customer,phone,started,verified,via FROM registrations
                    WHERE token=? AND expires>?""", (key, now)).fetchone()
            if not row:
                raise ValueError(EXPIRED)
            customer, pending, started, verified, via = (row[i] for i in range(5))
            if action == "send":
                phone = phone_number(data)
                if via == "mobile" and phone != pending:
                    # Started from the Customer_Master number: the code goes to that number only.
                    raise ValueError(NO_MATCH)
                with closing(storage.connect(server.DB)) as db:
                    if phone_owner(db, phone):
                        raise ValueError(PHONE_TAKEN)
                if not (mobile_auth.limit("register-send:" + key, 3, WINDOW)
                        and mobile_auth.limit("sms-hour:" + step_up.phone_id("sms-login", phone), 5, 3600)):
                    return jsonify(error="Please wait before requesting another code."), 429
                started = now
                result = send_code(phone)
                with closing(storage.connect(server.DB)) as db, db:
                    storage.begin_write(db)
                    db.execute("UPDATE registrations SET phone=?,started=?,verified=NULL WHERE token=?",
                               (phone, started, key))
                return jsonify(result)
            if action == "verify":
                phone = phone_number(data)
                if not pending or phone != pending:
                    raise ValueError("Request a new code.")
                if not mobile_auth.limit("register-check:" + key, 5, WINDOW):
                    return jsonify(error="Too many attempts. Try again in 10 minutes."), 429
                with closing(storage.connect(server.DB)) as db, db:
                    storage.begin_write(db)
                    check_code(db, phone, started, data)
                    db.execute("UPDATE registrations SET verified=? WHERE token=? AND phone=?", (now, key, phone))
                return jsonify(ok=True, suffix=phone[-4:])
            if action == "finish":
                if not verified or not pending:
                    raise ValueError("Verify your mobile number first.")
                name, password = server.credentials(data)
                mpin = mpin_value(data)
                with closing(storage.connect(server.DB)) as db, db:
                    storage.begin_write(db)
                    # One transaction: login, customer pairing and phone binding succeed together.
                    if db.execute("SELECT 1 FROM bank_pair WHERE customer=?", (customer,)).fetchone():
                        raise ValueError(TAKEN)
                    if phone_owner(db, pending):
                        raise ValueError(PHONE_TAKEN)
                    server.create_user(db, name, password)
                    db.execute("INSERT INTO bank_pair VALUES(?,?)", (name, customer))
                    db.execute("INSERT INTO registered_phones VALUES(?,?)",
                               (step_up.phone_id("registered", pending), name))
                    step_up.bind_number(db, name, pending)
                    save_mpin(db, name, mpin)
                    db.execute("""INSERT INTO phone_checks(owner,suffix,verified) VALUES(?,?,?)
                        ON CONFLICT(owner) DO UPDATE SET suffix=excluded.suffix,verified=excluded.verified,
                        challenge=NULL,expires=NULL""", (name, pending[-4:], now))
                    db.execute("DELETE FROM registrations WHERE token=?", (key,))
                    _, cookie = server.issue_session(db, name, "")
                response = jsonify(name=name)
                response.headers["Set-Cookie"] = cookie + ("; Secure" if cookie_flags(origin)["secure"] else "")
                response.delete_cookie("sw_reg", path=path)
                return response
            return jsonify(error="Invalid request."), 400
        except PermissionError as exc:
            return jsonify(error=str(exc)), 429
        except ValueError as exc:
            return jsonify(error=str(exc)), 400

    @app.post("/api/mobile/mpin/login")
    def mpin_login():
        origin, data = guard()
        if isinstance(data, tuple):
            return data
        if not enabled() or len(os.getenv("SWARSETU_PHONE_KEY", "")) < 32:
            return jsonify(error="MPIN login is not available."), 404
        try:
            phone = phone_number(data)
            if not (mobile_auth.limit("mpin-ip:" + client_ip(), 10, WINDOW)):
                return jsonify(error="Too many attempts. Try again in 10 minutes."), 429
            with closing(storage.connect(server.DB)) as db:
                owner = phone_owner(db, phone)
                # An unknown number costs the same scrypt work and gets the same answer.
                if not owner:
                    mpin_matches(db, "", data.get("mpin"))
                    raise ValueError(MPIN_FAILED)
            if not check_mpin(owner, data.get("mpin")):
                raise ValueError(MPIN_FAILED)
            with closing(storage.connect(server.DB)) as db, db:
                storage.begin_write(db)
                _, cookie = server.issue_session(db, owner, step_up.digest(request.cookies.get("sw_session", "")))
            response = jsonify(name=owner)
            response.headers["Set-Cookie"] = cookie + ("; Secure" if cookie_flags(origin)["secure"] else "")
            return response
        except PermissionError as exc:
            return jsonify(error=str(exc)), 429
        except ValueError as exc:
            return jsonify(error=str(exc)), 400

    @app.post("/api/mobile/reset/<action>")
    def reset(action):
        origin, data = guard()
        if isinstance(data, tuple):
            return data
        if not otp_ready():
            return jsonify(error="SMS verification is not configured."), 503
        path = "/api/mobile/reset"
        now = time.time()
        try:
            if action == "send":
                # Username plus the registered mobile, like bank "Forgot password".
                name = str(data.get("name", "")).strip().lower()
                phone = phone_number(data)
                if not (mobile_auth.limit("reset-ip:" + client_ip(), 5, WINDOW)
                        and mobile_auth.limit("reset-name:" + name, 3, WINDOW)):
                    return jsonify(error="Too many attempts. Try again in 10 minutes."), 429
                with closing(storage.connect(server.DB)) as db:
                    bound = step_up.registered(db, name)
                    if not (db.execute("SELECT 1 FROM users WHERE name=?", (name,)).fetchone() and bound
                            and secrets.compare_digest(bound, step_up.phone_id(name, phone))):
                        raise ValueError(NO_MATCH)
                result = send_code(phone)
                token = secrets.token_urlsafe(32)
                with closing(storage.connect(server.DB)) as db, db:
                    storage.begin_write(db)
                    db.execute("DELETE FROM password_resets WHERE expires<=? OR owner=?", (now, name))
                    db.execute("INSERT INTO password_resets VALUES(?,?,?,?,?)",
                               (step_up.digest(token), name, phone, now, now + WINDOW))
                response = jsonify(result)
                response.set_cookie("sw_reset", token, max_age=WINDOW, path=path, **cookie_flags(origin))
                return response
            if action == "verify":
                key = step_up.digest(request.cookies.get("sw_reset", ""))
                with closing(storage.connect(server.DB)) as db:
                    row = db.execute("SELECT owner,phone,started FROM password_resets WHERE token=? AND expires>?",
                                     (key, now)).fetchone()
                if not row:
                    raise ValueError(EXPIRED)
                name, phone, started = (row[i] for i in range(3))
                if not mobile_auth.limit("reset-check:" + key, 5, WINDOW):
                    return jsonify(error="Too many attempts. Try again in 10 minutes."), 429
                password = server.credentials(dict(name=name, password=data.get("password", "")))[1]
                with closing(storage.connect(server.DB)) as db, db:
                    storage.begin_write(db)
                    check_code(db, phone, started, data)
                    if not db.execute("DELETE FROM password_resets WHERE token=? RETURNING owner", (key,)).fetchone():
                        raise ValueError(EXPIRED)
                    db.execute("UPDATE users SET salt=?,digest=? WHERE name=?", (*server.password_digest(password), name))
                    db.execute("DELETE FROM user_sessions WHERE name=?", (name,))
                    db.execute("DELETE FROM login_failures WHERE name=?", (name,))
                response = jsonify(ok=True)
                response.delete_cookie("sw_reset", path=path)
                return response
            return jsonify(error="Invalid request."), 400
        except PermissionError as exc:
            return jsonify(error=str(exc)), 429
        except ValueError as exc:
            return jsonify(error=str(exc)), 400
