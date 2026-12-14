"""Ephemeral, local fixture only. The model can submit speech turns, never approvals."""
import hashlib
import os
import re
import secrets
import time
from flask import request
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
            chat TEXT PRIMARY KEY, digest TEXT UNIQUE, expires REAL, seen INTEGER, answer TEXT, fingerprint TEXT)""")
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
