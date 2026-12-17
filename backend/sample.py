"""'Try a sample customer': three stand-in customers for judges, without registration or SMS.

Sandbox only: available when the server runs on the team's synthetic stand-in data (never on organiser
data), and can be switched off with SWARSETU_SAMPLE_CUSTOMERS=0. Each sample login is a normal signed-in
session for a fixed sample user paired to one stand-in customer. The sample MPIN is shown on screen
because it only unlocks synthetic data. Each sample login resets that customer's debit-card settings to
the imported values, so one judge's card changes do not carry over to the next. Rate-limited per address.
"""
import os
import secrets
import time
from contextlib import closing

from flask import jsonify, request

import server
from backend import customers, judge_bank, mobile_auth, storage

SAMPLES = ("CIF83526008", "CIF26376341", "CIF46042350")
SAMPLE_MPIN = "246813"


def enabled():
    return judge_bank.mode() == "standin" and os.getenv("SWARSETU_SAMPLE_CUSTOMERS", "1") != "0"


def owner_for(slot):
    return f"sample-{slot}"


def describe(db, cif):
    """What a judge can try with this customer, from the imported records only."""
    accounts = [r[0] for r in db.execute("SELECT kind FROM bank_account WHERE customer=? ORDER BY id", (cif,))]
    products = {r[0] for r in db.execute("SELECT topic FROM bank_detail WHERE customer=?", (cif,))}
    parts = [" + ".join(accounts) + " savings"] + [name for key, name in (("fd", "FD"), ("loan", "loan"),
                                                                          ("credit", "credit card")) if key in products]
    return ", ".join(parts)


def schema(db):
    db.executescript("""CREATE TABLE IF NOT EXISTS sample_baseline(account TEXT PRIMARY KEY, block TEXT,
        ecommerce INTEGER, pos INTEGER, atm INTEGER)""")


def reset_cards(db, cif):
    """Put the sample customer's debit cards back to the imported settings and drop any open request."""
    accounts = [r[0] for r in db.execute("SELECT id FROM bank_account WHERE customer=?", (cif,))]
    for account in accounts:
        if not db.execute("SELECT 1 FROM sample_baseline WHERE account=?", (account,)).fetchone():
            db.execute("""INSERT INTO sample_baseline SELECT account,block,ecommerce,pos,atm FROM bank_card
                WHERE account=?""", (account,))
        db.execute("""UPDATE bank_card SET revision=revision+1, (block,ecommerce,pos,atm)=(SELECT block,ecommerce,pos,atm FROM sample_baseline b
            WHERE b.account=bank_card.account) WHERE account=? AND EXISTS (SELECT 1 FROM sample_baseline WHERE account=?)""",
                   (account, account))


def install(app):
    def origin_ok():
        origin = os.getenv("PUBLIC_ORIGIN") or request.host_url.rstrip("/")
        return request.headers.get("Origin") in (None, origin), origin

    @app.post("/api/sample/list")
    def sample_list():
        if not enabled():
            return jsonify(samples=[])
        with closing(storage.connect(server.DB)) as db:
            out = [dict(slot=i + 1, label=f"Sample customer {i + 1}", detail=describe(db, cif))
                   for i, cif in enumerate(SAMPLES)
                   if db.execute("SELECT 1 FROM bank_customer WHERE id=?", (cif,)).fetchone()]
        return jsonify(samples=out, notice="Sandbox only: synthetic stand-in data, no SMS. Card changes reset at the next sample login.")

    @app.post("/api/sample/login")
    def sample_login():
        ok, origin = origin_ok()
        if not ok:
            return jsonify(error="Invalid origin"), 403
        if not enabled():
            return jsonify(error="Sample customers are not available on this server."), 404
        data = request.get_json(silent=True) or {}
        slot = data.get("slot")
        if slot not in (1, 2, 3):
            return jsonify(error="Choose sample customer 1, 2 or 3."), 400
        ip = (request.headers.get("X-Vercel-Forwarded-For") if os.getenv("VERCEL") else None) or request.remote_addr or "unknown"
        if not mobile_auth.within_limits(("sample:" + ip, 10, 600), ("sample-total", 300, 86400)):
            return jsonify(error="Too many sample logins. Please wait a few minutes."), 429
        cif, owner = SAMPLES[slot - 1], owner_for(slot)
        with closing(storage.connect(server.DB)) as db, db:
            # Schema first: on SQLite executescript commits, which would drop the write lock taken by begin_write and
            # let two simultaneous logins of the same sample both create its user (UNIQUE constraint failed).
            schema(db)
            storage.begin_write(db)
            if not db.execute("SELECT 1 FROM bank_customer WHERE id=?", (cif,)).fetchone():
                return jsonify(error="This sample customer is not in the loaded data."), 404
            paired = db.execute("SELECT owner FROM bank_pair WHERE customer=?", (cif,)).fetchone()
            if paired and paired[0] != owner:
                return jsonify(error="This sample customer is registered to a team tester. Try another sample."), 409
            if not db.execute("SELECT 1 FROM users WHERE name=?", (owner,)).fetchone():
                server.create_user(db, owner, secrets.token_urlsafe(24))  # no usable password: sample login only
            db.execute("INSERT INTO bank_pair VALUES(?,?) ON CONFLICT(owner) DO UPDATE SET customer=excluded.customer", (owner, cif))
            from backend import registration
            registration.save_mpin(db, owner, SAMPLE_MPIN)
            if customers.enabled():
                salt = secrets.token_bytes(16)
                db.execute("""INSERT INTO customer_pins VALUES(?,?,?) ON CONFLICT(owner) DO UPDATE
                    SET salt=excluded.salt,digest=excluded.digest""", (owner, salt, customers.derive(SAMPLE_MPIN, salt)))
            reset_cards(db, cif)
            db.execute("DELETE FROM login_failures WHERE name=?", ("mpin:" + owner,))
            judge_bank.event(db, "sample:" + owner, "sample login", f"{cif} · {time.strftime('%Y-%m-%d')}")
            _, cookie = server.issue_session(db, owner, "")
            detail = describe(db, cif)
        secure = origin.startswith("https://") or os.getenv("VERCEL")
        response = jsonify(name=owner, label=f"Sample customer {slot}", detail=detail, mpin=SAMPLE_MPIN,
                           notice="Sandbox only. The sample MPIN works for wallet approvals with this sample customer only.")
        response.headers["Set-Cookie"] = cookie + ("; Secure" if secure else "")
        return response
