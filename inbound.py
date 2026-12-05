"""Inbound Twilio calls paired with an authenticated browser chat."""
import hashlib
import os
import re
import secrets
import time
from contextlib import closing
from xml.etree import ElementTree as ET

from flask import Response, abort, request
from twilio.request_validator import RequestValidator

import chats
import server
import storage


def add(parent, tag, text=None, **attrs):
    node = ET.SubElement(parent, tag, attrs)
    node.text = text
    return node


def say(node, text, lang="en"):
    add(node, "Say", text, voice="Polly.Aditi", language="en-IN" if lang=="en" else "hi-IN")


def install(app):
    @app.post("/phone/<action>")
    def inbound(action):
        token = os.getenv("TWILIO_AUTH_TOKEN")
        number = os.getenv("TWILIO_PHONE_NUMBER")
        origin = os.getenv("PUBLIC_ORIGIN", "").rstrip("/")
        if not token or not number or not origin:
            abort(503)
        url = origin + request.path
        if request.query_string:
            url += "?" + request.query_string.decode("ascii")
        if not RequestValidator(token).validate(url,request.form,request.headers.get("X-Twilio-Signature","")):
            abort(403)
        sid = request.form.get("CallSid","")
        if request.form.get("To") != number or not re.fullmatch(r"CA[0-9a-fA-F]{32}",sid):
            abort(403)
        root=ET.Element("Response")
        if action=="incoming":
            menu=add(root,"Gather",input="dtmf",numDigits="10",timeout="15",action=origin+"/phone/pair",method="POST")
            say(menu,"Welcome to SwarSetu. Enter the ten digit phone code shown in your signed in demo chat.")
            add(root,"Hangup")
        else:
            with closing(storage.connect(server.DB)) as db, db:
                storage.begin_write(db)
                row=db.execute("SELECT p.*, c.lang,c.live,h.owner FROM phone_pairs p JOIN calls c ON c.id=p.chat JOIN chats h ON h.id=p.chat WHERE p.sid=?",(sid,)).fetchone()
                if action=="pair" and not row:
                    digest=hashlib.sha256(request.form.get("Digits","").encode()).hexdigest()
                    db.execute("UPDATE phone_pairs SET sid=? WHERE digest=? AND sid IS NULL AND expires>? AND chat IN (SELECT id FROM calls WHERE live=1)",(sid,digest,time.time()))
                    row=db.execute("SELECT p.*, c.lang,c.live,h.owner FROM phone_pairs p JOIN calls c ON c.id=p.chat JOIN chats h ON h.id=p.chat WHERE p.sid=?",(sid,)).fetchone()
                if not row or not row["live"]:
                    say(root,"This phone session is unavailable. Please start a fresh demo chat.")
                    add(root,"Hangup")
                elif action=="status":
                    if request.form.get("CallStatus") in ("completed","failed","busy","no-answer","canceled"):
                        server.api(db,"end",{"call":row["chat"]})
                elif action in ("pair","turn"):
                    step=request.args.get("step","initial")
                    if step==row["last_step"] and row["response"]:
                        return Response(row["response"],mimetype="text/xml")
                    if (action=="turn" and step!=row["next_step"]) or (action=="pair" and row["next_step"]):
                        abort(409)
                    cid,lang=row["chat"],row["lang"]
                    status=server.api(db,"status",{"call":cid})
                    spoken=request.form.get("SpeechResult","").strip()
                    if action=="pair":
                        msg="How may I help you?" if lang=="en" else "बताइए, मैं आपकी क्या मदद कर सकती हूँ?"
                    elif spoken:
                        msg=chats.dispatch(db,"turn",{"call":cid,"text":spoken},row["owner"],server.api,server.LANGUAGES)["text"]
                    elif status["state"]=="succeeded":
                        card=" ".join(status["last4"])
                        receipt=" ".join(status["receipt"])
                        msg=(f"Card ending {card} is blocked. Your receipt is {receipt}. " if lang=="en" else f"{card} वाला कार्ड ब्लॉक हो गया है। आपकी रसीद है {receipt}। ")+server.answer("replacement",lang)["text"]
                    else:
                        msg="Please speak, or press one after approving in the app." if lang=="en" else "कृपया बोलिए, या ऐप में मंज़ूरी देने के बाद एक दबाइए।"
                    next_step=secrets.token_hex(12)
                    menu=add(root,"Gather",input="dtmf speech",numDigits="1",language=server.LANGUAGES[lang]["locale"],speechTimeout="auto",timeout="30",method="POST",action=origin+"/phone/turn?step="+next_step)
                    say(menu,msg,lang)
                    if server.api(db,"status",{"call":cid})["state"]=="pending":
                        say(menu,"After approving in the app, press one." if lang=="en" else "ऐप में मंज़ूरी देने के बाद एक दबाइए।",lang)
                    add(root,"Hangup")
                    db.execute("UPDATE phone_pairs SET next_step=?,last_step=?,response=? WHERE chat=?",(next_step,step,ET.tostring(root,encoding="unicode"),cid))
                else:
                    abort(404)
        return Response(ET.tostring(root,encoding="unicode"),mimetype="text/xml")
