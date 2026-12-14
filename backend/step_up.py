"""Transaction-specific OTP checks. Only the final wallet approval spends a grant."""
import base64
import hashlib
import hmac
import json
import os
import secrets
import time


def required():
    return bool(os.getenv("VERCEL") or os.getenv("SWARSETU_REQUIRE_OTP") == "1"
                or os.getenv("MSG91_WIDGET_ID"))


def schema(db):
    db.executescript("""
        CREATE TABLE IF NOT EXISTS phone_bindings(owner TEXT PRIMARY KEY, fingerprint TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS sms_logins(
            challenge TEXT PRIMARY KEY, number_hash TEXT NOT NULL, started REAL NOT NULL);
        CREATE INDEX IF NOT EXISTS sms_login_age ON sms_logins(started);
        CREATE TABLE IF NOT EXISTS wallet_checks(
            owner TEXT PRIMARY KEY, binding TEXT NOT NULL, started REAL NOT NULL,
            expires REAL NOT NULL, grant_hash TEXT);
        CREATE TABLE IF NOT EXISTS used_sms_proofs(digest TEXT PRIMARY KEY, expires REAL NOT NULL);
    """)


def digest(value):
    return hashlib.sha256(value.encode()).hexdigest()


def phone_id(owner, phone):
    key = os.getenv("SWARSETU_PHONE_KEY", "")
    if len(key) < 32:
        raise ValueError("Phone verification unavailable.")
    return hmac.new(key.encode(), (owner + ":" + phone).encode(), hashlib.sha256).hexdigest()


def registered(db, owner):
    row = db.execute("SELECT fingerprint FROM phone_bindings WHERE owner=?", (owner,)).fetchone()
    return row[0] if row else None


def check_number(db, owner, phone, enrollment=False):
    fingerprint = phone_id(owner, phone)
    current = registered(db, owner)
    if current and secrets.compare_digest(current, fingerprint):
        return fingerprint
    if enrollment and not current:
        old = db.execute("SELECT suffix FROM phone_checks WHERE owner=?", (owner,)).fetchone()
        if not old or not old[0] or old[0] == phone[-4:]:
            return fingerprint
    raise ValueError("Use your verified mobile number.")


def bind_number(db, owner, phone):
    fingerprint = check_number(db, owner, phone, enrollment=True)
    db.execute("INSERT INTO phone_bindings VALUES(?,?) ON CONFLICT(owner) DO NOTHING",
               (owner, fingerprint))
    if registered(db, owner) != fingerprint:
        raise ValueError("Mobile binding changed.")


def binding(owner, login, data):
    values = [owner, login, data.get("session"), data.get("op"), data.get("card")]
    if not all(isinstance(v, str) and v for v in values):
        raise ValueError("Review the wallet request.")
    return digest(json.dumps(values))


def pending(db, owner, login, data, phone):
    check_number(db, owner, phone)
    key = binding(owner, login, data)
    now = time.time()
    row = db.execute("""SELECT c.id,c.until FROM calls c JOIN chats h ON h.id=c.id
        WHERE h.owner=? AND c.session=? AND c.op=? AND c.live=1 AND c.state='pending'
        AND c.expiry>? AND c.until>?""", (owner,data["session"],data["op"],now,now)).fetchone()
    if not row:
        raise ValueError("Request expired or changed.")
    from backend import judge_bank
    if judge_bank.mode() in judge_bank.DATA_MODES:
        req = judge_bank.request_row(db,row[0],data["op"])
        valid = req and req["card"] == data["card"]
    else:
        valid = db.execute("SELECT 1 FROM cards WHERE owner=? AND last4=? AND blocked=0",
                           (row[0],data["card"])).fetchone()
    if not valid:
        raise ValueError("Review the selected card.")
    return key, row[1]


def begin(db, owner, key, until):
    now = time.time()
    db.execute("""INSERT INTO wallet_checks VALUES(?,?,?,?,NULL)
        ON CONFLICT(owner) DO UPDATE SET binding=excluded.binding,started=excluded.started,
        expires=excluded.expires,grant_hash=NULL""", (owner,key,now,min(until,now+180)))


def challenge(db,owner,key):
    row = db.execute("""SELECT started FROM wallet_checks WHERE owner=? AND binding=?
        AND expires>? AND grant_hash IS NULL""",(owner,key,time.time())).fetchone()
    if not row:
        raise ValueError("Request a new code.")
    return row[0]


def remember(db,proof):
    now=time.time()
    db.execute("DELETE FROM used_sms_proofs WHERE expires<=?",(now,))
    if not db.execute("""INSERT INTO used_sms_proofs VALUES(?,?)
        ON CONFLICT(digest) DO NOTHING RETURNING digest""",(digest(proof),now+86400)).fetchone():
        raise ValueError("Code already used.")


def verify_account_time(started, proof):
    """Only after MSG91 has redeemed the one-use JWT for the exact phone."""
    try:
        header, payload, signature = proof.split(".")
        claims = json.loads(base64.urlsafe_b64decode(payload + "==="))
        if not header or not signature or not isinstance(claims, dict):
            raise ValueError
        now = time.time()
        # MSG91 verifies validity and reuse. Its API does not guarantee iat.
        for key in ("iat", "exp"):
            if key not in claims:
                continue
            stamp = float(claims[key])
            if stamp >= 1e12:
                stamp /= 1000
            if key == "iat" and not int(started) - 15 <= stamp <= now + 15:
                raise ValueError
            if key == "exp" and not stamp > now:
                raise ValueError
    except (ValueError, TypeError, OverflowError):
        raise ValueError("Request a fresh verification code.") from None


def verify_freshness(started,proof):
    # Only parse claims after MSG91 has validated this exact token and phone.
    try:
        payload=proof.split('.')[1]
        issued=json.loads(base64.urlsafe_b64decode(payload+'===')).get('iat')
        if type(issued) not in (int,float) or not int(started)<=issued<=time.time()+30:
            raise ValueError
    except (ValueError,IndexError,AttributeError,TypeError):
        raise ValueError("Request a fresh verification code.") from None


def finish(db,owner,key,started,proof):
    verify_freshness(started,proof)
    remember(db,proof)
    grant=secrets.token_urlsafe(32)
    if not db.execute("""UPDATE wallet_checks SET grant_hash=? WHERE owner=? AND binding=?
        AND started=? AND expires>? AND grant_hash IS NULL RETURNING owner""",
        (digest(grant),owner,key,started,time.time())).fetchone():
        raise ValueError("Request changed. Verify again.")
    return grant


def consume(db,owner,login,data):
    grant=data.get("grant")
    if not isinstance(grant,str) or not grant or not db.execute("""DELETE FROM wallet_checks
        WHERE owner=? AND binding=? AND grant_hash=? AND expires>? RETURNING owner""",
        (owner,binding(owner,login,data),digest(grant),time.time())).fetchone():
        raise ValueError("Verify this card request with a fresh SMS code.")
