"""Ephemeral SDP exchange for a claimed, authenticated audio handoff. No audio is stored."""
import base64, hashlib, hmac, os
import re
import secrets
import time
from backend import judge_bank


def schema(db):
    db.executescript("""
        CREATE TABLE IF NOT EXISTS live_relay(
            chat TEXT PRIMARY KEY, token TEXT NOT NULL, offer TEXT NOT NULL,
            answer TEXT, expires REAL NOT NULL);
        CREATE INDEX IF NOT EXISTS relay_expiry ON live_relay(expires);
    """)


def signal(db, cid, data, operator):
    now = time.time()
    db.execute("DELETE FROM live_relay WHERE expires<=?", (now,))
    case = db.execute("""SELECT stage FROM cases JOIN calls ON calls.id=cases.call_id
                         WHERE call_id=? AND live=1""",(cid,)).fetchone()
    if not case:
        raise ValueError("Call ended")
    action = data.get("signal")
    row = db.execute("SELECT token,offer,answer FROM live_relay WHERE chat=?", (cid,)).fetchone()
    if action == "poll":
        if not row or case[0] != "Claimed":
            return {"stage":case[0]}
        return dict(stage=case[0], token=row[0], sdp=row[2] if operator else row[1])
    if case[0] != "Claimed":
        raise ValueError("Claim the case first.")
    if action=="ice":
        secret=os.environ.get("COTURN_SECRET","")
        urls=[u.strip() for u in os.environ.get("TURN_URLS","").split(",") if re.fullmatch(
            r"turns?:[a-zA-Z0-9.-]+(?::[0-9]{1,5})?(?:[?]transport=(?:tcp|udp))?",u.strip())]
        if not urls or len(secret)<32:
            return {"iceServers":[]}
        username=f"{int(now)+900}:{secrets.token_hex(10)}"
        mac=hmac.new(secret.encode(),username.encode(),hashlib.sha1).digest()
        return {"iceServers":[dict(urls=urls,username=username,credential=base64.b64encode(mac).decode())]}
    token = data.get("token")
    if action == "leave" and row and token == row[0]:
        db.execute("DELETE FROM live_relay WHERE chat=? AND token=?", (cid,token))
        judge_bank.event(db,cid,"handoff","Audio disconnected")
        return {}
    sdp = data.get("sdp")
    if not isinstance(sdp,str) or len(sdp)>16000 or re.findall(r"^m=(\w+)",sdp,re.M)!=["audio"]:
        raise ValueError("Only one audio stream is permitted.")
    if operator and action=="offer" and not row:
        token=secrets.token_urlsafe(18)
        db.execute("INSERT INTO live_relay VALUES(?,?,?,NULL,?)",(cid,token,sdp,now+75))
        judge_bank.event(db,cid,"handoff","Operator invited caller")
        return dict(token=token)
    if not operator and action=="answer" and row and token==row[0] and not row[2]:
        if db.execute("""UPDATE live_relay SET answer=?,offer='',expires=?
                         WHERE chat=? AND token=? AND answer IS NULL""",(sdp,now+600,cid,token)).rowcount:
            judge_bank.event(db,cid,"handoff","Caller accepted audio")
            return {}
    raise ValueError("Call invitation expired or already answered.")
