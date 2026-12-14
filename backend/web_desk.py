"""Ephemeral voice sessions bound to a signed-in, live desk. The model can submit speech turns, never approvals."""
import hashlib
import os
import re
import secrets
import time
import requests
from flask import request, jsonify
import server
from backend import storage, chats, judge_bank


def enabled():
    return (not os.getenv("VERCEL") and judge_bank.mode() == "fixture"
            and os.getenv("SWAR_LOCAL_MODEL") and len(os.getenv("SWAR_LOCAL_MODEL_KEY","")) >= 32)


def authorized():
    return enabled() and secrets.compare_digest(request.headers.get("Authorization",""),
                                                "Bearer "+os.environ["SWAR_LOCAL_MODEL_KEY"])


def register(owner, cid):
    token = secrets.token_hex(24)
    with storage.request_transaction(server.DB) as db:
        db.execute("""CREATE TABLE IF NOT EXISTS web_desk(
            chat TEXT PRIMARY KEY, digest TEXT UNIQUE, expires DOUBLE PRECISION, seen INTEGER, answer TEXT, fingerprint TEXT)""")
        row=db.execute("""SELECT lang FROM calls JOIN chats USING(id)
            WHERE id=? AND owner=? AND live=1""",(cid,owner)).fetchone()
        if not row:
            raise ValueError("Inactive desk")
        db.execute("DELETE FROM web_desk WHERE chat=? OR expires<?",(cid,time.time()))
        db.execute("INSERT INTO web_desk VALUES(?,?,?,0,'','')",
                   (cid,hashlib.sha256(token.encode()).hexdigest(),time.time()+900))
        return {"swar_ref":token,"desk_language":row[0],
                "desk_greeting":server.LANGUAGES[row[0]].get("greeting") or "Namaste, how can I help?"}


def reply(messages):
    system=" ".join(str(x.get("content","")) for x in messages if x.get("role")=="system")
    match=re.search(r"SWAR_REF=([0-9a-f]{48})\b",system)
    turns=[x["content"] for x in messages if x.get("role")=="user" and isinstance(x.get("content"),str)]
    if not match or not turns:
        return "Please reconnect from the voice desk."
    digest=hashlib.sha256(match[1].encode()).hexdigest()
    with storage.request_transaction(server.DB) as db:
        row=db.execute("""SELECT w.chat,h.owner,c.lang,w.seen,w.answer,w.fingerprint FROM web_desk w
            JOIN chats h ON h.id=w.chat JOIN calls c ON c.id=w.chat
            WHERE w.digest=? AND w.expires>? AND c.live=1""",(digest,time.time())).fetchone()
        if not row:
            return "This voice session has ended."
        cid,owner,lang,seen,answer,last=row
        fingerprint=hashlib.sha256(turns[-1].encode()).hexdigest()
        # A barge-in can replace the final utterance without growing the transcript.
        if len(turns)<seen:
            return server.LANGUAGES[lang]["ui"]["again"]
        if len(turns)==seen and last==fingerprint:
            return answer
        result=chats.dispatch(db,"turn",dict(call=cid,lang=lang,text=turns[-1][:1200]),
                              owner,server.api,server.LANGUAGES)
        answer=re.sub(r"••••\s*(\d{4})",lambda m:" ".join(m[1]),result["text"])
        db.execute("UPDATE web_desk SET seen=?,answer=?,fingerprint=? WHERE chat=?",(len(turns),answer,fingerprint,cid))
        return answer

def production():
    return (os.getenv("VERCEL_ENV") == "production" and bool(os.getenv("VERCEL"))
            and os.getenv("VOICE_TRIAL_ENABLED") == "1" and bool(os.getenv("DATABASE_URL"))
            and len(os.getenv("BOLNA_BRIDGE_SECRET", "")) >= 32
            and len(os.getenv("SWARSETU_PHONE_KEY", "")) >= 32)


def configured():
    return bool((not os.getenv("VERCEL") or production()) and os.getenv("SWAR_WEB_VOICE") == "bolna" and os.getenv("BOLNA_API_KEY")
                and (os.getenv("BOLNA_WEB_AGENT_ID") or os.getenv("BOLNA_AGENT_ID")))


def session(user, within_limits):
    if not configured():
        return jsonify(error="Web calling unavailable"), 503
    if not within_limits(("web-call:"+user, 3, 600), ("web-call-total", 30, 86400)):
        return jsonify(error="Call limit reached"), 429
    payload={"agent_id": os.getenv("BOLNA_WEB_AGENT_ID") or os.environ["BOLNA_AGENT_ID"]}
    if enabled() or production():
        data=request.get_json(silent=True)
        if not isinstance(data,dict) or not isinstance(data.get("call"),str):
            return jsonify(error="Start a desk call first"),400
        try:
            payload["user_data"]=register(user,data["call"])
        except ValueError:
            return jsonify(error="Unknown desk"),404
    try:
        result = requests.post("https://api.bolna.ai/web-call/freeswitch-session",
            headers={"Authorization": "Bearer "+os.environ["BOLNA_API_KEY"]},
            json=payload, timeout=(3, 7),
            allow_redirects=False)
        if result.status_code == 200:
            data = result.json()
            fields = ("run_id","agent_id","sip_username","sip_password","sip_domain",
                      "wss_url","sip_register","expires_in","ice_servers")
            if isinstance(data, dict) and all(data.get(k) for k in ("sip_username","sip_password","wss_url","sip_domain")):
                return jsonify({k:data[k] for k in fields if k in data}), 200, {"Cache-Control":"no-store"}
    except (requests.RequestException, ValueError):
        pass
    return jsonify(error="Could not connect to Bolna"), 502
