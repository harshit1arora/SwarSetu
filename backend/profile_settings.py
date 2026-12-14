"""Session-owned preferences. Never write display names into bank records."""
import os
import re
import secrets
import time
import unicodedata
from backend import customers, step_up


def number(value):
    digits = re.sub(r"[\s()-]", "", str(value))
    match = re.fullmatch(r"(?:\+?91)?([6-9][0-9]{9})", digits)
    if not match:
        raise ValueError("Enter a valid Indian mobile number.")
    return "+91" + match[1]


def edit(db, owner, session, action, data, issue):
    row = db.execute("""SELECT p.display_name, c.suffix, c.verified
        FROM user_sessions s LEFT JOIN profile_names p ON p.owner=s.name
        LEFT JOIN phone_checks c ON c.owner=s.name WHERE s.id=? AND s.name=? AND s.expiry>?""",
        (session, owner, time.time())).fetchone()
    if not row:
        raise PermissionError("Sign in first.")
    pair = db.execute("SELECT customer FROM bank_pair WHERE owner=?", (owner,)).fetchone() if customers.enabled() else None
    if action == "profile-details":
        return dict(displayName=row[0] or "", suffix=row[1] if row[2] else None,
                    customer="•••• " + pair[0][-4:] if pair else "Unlinked",
                    canChange=bool(pair and row[2] and step_up.registered(db, owner))), None

    name = unicodedata.normalize("NFC", " ".join(str(data.get("displayName") or "").split()))
    if not 1 <= len(name) <= 60 or not name[0].isalpha() or any(
            unicodedata.category(c)[0] not in "LM" and c not in " .-'’" for c in name):
        raise ValueError("Enter a name of up to 60 letters.")

    def save():
        db.execute("""INSERT INTO profile_names VALUES(?,?) ON CONFLICT(owner)
            DO UPDATE SET display_name=excluded.display_name""", (owner, name))

    if action == "profile-save":
        if set(data) != {"displayName"}:
            raise ValueError("Only the display name can be saved here.")
        save()
        return {"displayName": name}, None

    if not pair or not row[2] or not step_up.registered(db, owner):
        raise ValueError("A verified customer account is required.")
    if os.getenv("SMS_PROVIDER") != "msg91" or not all(os.getenv(k) for k in
            ("MSG91_WIDGET_ID", "MSG91_WIDGET_TOKEN", "MSG91_AUTH_KEY")):
        raise ValueError("SMS verification is unavailable.")
    current, new = number(data.get("current")), number(data.get("phone"))
    step_up.check_number(db, owner, current)
    target = customers.mobile(new)
    reserved = new == os.getenv("SWAR_SMS_ALIAS") and not db.execute(
        "SELECT 1 FROM bank_customer_source WHERE customer=? AND location=?",
        (pair[0], "Customer_Master!7")).fetchone()
    if current == new or reserved or db.execute(
            "SELECT 1 FROM customer_directory WHERE phone=?", (target,)).fetchone():
        raise ValueError("Choose a different mobile number that is not already registered.")
    key = step_up.digest("profile:" + session)
    binding = step_up.digest(current + new + name)

    def challenge(stage):
        nonce = secrets.token_urlsafe(32)
        db.execute("DELETE FROM customer_otp WHERE phone=? OR expiry<=?", (key,time.time()))
        db.execute("INSERT INTO customer_otp VALUES(?,?,?,?)",
                   (key, step_up.digest(nonce), stage + binding, time.time()+180))
        return dict(challenge=nonce, widgetId=os.environ["MSG91_WIDGET_ID"],
                    tokenAuth=os.environ["MSG91_WIDGET_TOKEN"]), None

    if action == "profile-phone":
        if not customers.budget(db, "profile-pin:"+owner, 5) or not customers.check_pin(db, owner, data.get("mpin")):
            return {"error":"Incorrect MPIN or too many attempts."}, None
        return challenge("old")
    proof = db.execute("""SELECT proof,expiry FROM customer_otp
        WHERE phone=? AND challenge=? AND expiry>?""",
        (key, step_up.digest(str(data.get("challenge",""))), time.time())).fetchone()
    if not proof or proof[0] not in ("old"+binding, "new"+binding):
        raise ValueError("Verification changed or expired. Start again.")
    old = proof[0] == "old"+binding
    token = data.get("accessToken")
    from backend.mobile_auth import widget_verify
    widget_verify(current if old else new, token)
    step_up.verify_account_time(proof[1]-180, token)
    if time.time() >= proof[1]:
        raise ValueError("Verification expired. Start again.")
    step_up.remember(db, token)
    if old:
        return challenge("new")

    db.execute("UPDATE customer_directory SET phone=? WHERE customer=?", (target,pair[0]))
    db.execute("UPDATE phone_bindings SET fingerprint=? WHERE owner=?", (step_up.phone_id(owner,new),owner))
    db.execute("UPDATE phone_checks SET suffix=?,verified=?,challenge=NULL,expires=NULL WHERE owner=?",
               (new[-4:],time.time(),owner))
    db.execute("DELETE FROM customer_otp WHERE phone IN (?,?,?)",(key,customers.mobile(current),target))
    db.execute("DELETE FROM wallet_checks WHERE owner=?", (owner,))
    db.execute("DELETE FROM user_sessions WHERE name=?", (owner,))
    save()
    _, cookie = issue(db,owner,session)
    return dict(displayName=name, suffix=new[-4:]), cookie
