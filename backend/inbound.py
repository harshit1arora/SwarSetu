"""Inbound Twilio calls paired with an authenticated browser chat."""
from datetime import date
import hashlib
from backend import judge_bank
import os
import re
import secrets
import time
from contextlib import closing
from xml.etree import ElementTree as ET

from flask import Response, abort, request
from twilio.request_validator import RequestValidator

from backend import chats
from backend import mobile_auth
from backend import phone_identity
import server
from backend import storage


def add(parent, tag, text=None, **attrs):
    node = ET.SubElement(parent, tag, attrs)
    node.text = text
    return node


def uncertain(value):
    if value is None or value == "":return False
    try:return not (0.55 <= float(value) <= 1)
    except ValueError:return True


def say(node, text, lang="en"):
    # Read the last four individually; bullets and a four-digit integer are display notation.
    text = re.sub(r"••••\s*([0-9]{4})(?![0-9])", lambda m: " ".join(m[1]), text)
    if lang in ("hi", "mix"):
        months = "जनवरी फरवरी मार्च अप्रैल मई जून जुलाई अगस्त सितंबर अक्टूबर नवंबर दिसंबर".split()

        def spoken_date(match):
            try:
                day = date.fromisoformat(match[0])
            except ValueError:
                return match[0]
            return f"{day.day} {months[day.month - 1]} {day.year}"

        text = re.sub(r"\b\d{4}-\d{2}-\d{2}\b", spoken_date, text)
    add(node, "Say", text, voice="Polly.Aditi", language="en-IN" if lang=="en" else "hi-IN")


def install(app):
    @app.post("/phone/<action>")
    def inbound(action):
        token = os.getenv("TWILIO_AUTH_TOKEN")
        number = os.getenv("TWILIO_PHONE_NUMBER")
        origin = os.getenv("PUBLIC_ORIGIN", "").rstrip("/")
        if server.customers.enabled() and (not origin.startswith("https://") or not re.fullmatch(r"\+[1-9]\d{7,14}",number or "")):
            abort(503)
        direct=os.getenv("SWARSETU_PHONE_AUTH")=="otp"
        if direct and not mobile_auth.configured():abort(503)
        standalone=mobile_auth.configured() and (direct or not server.customers.enabled())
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
        if not standalone and action in ("review","confirm"):abort(403)
        if action=="confirm" and not mobile_auth.limit("approve:"+request.form.get("From",""),5,600):
            abort(429)
        if standalone and action in ("incoming","language","otp","mpin"):
            try:
                phone_identity.handle(action,sid,root,origin,add,say)
            except ValueError:
                say(root,"Verification unavailable. Please check your enrollment and try again later.")
                add(root,"Hangup")
        elif action=="incoming":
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
                        chats.dispatch(db,"end",{"call":row["chat"]},row["owner"],server.api,server.LANGUAGES)
                elif action in ("pair","turn","review","confirm"):
                    step=request.args.get("step","initial")
                    if row["expires"]<time.time():abort(403)
                    if step==row["last_step"] and row["response"]:
                        return Response(row["response"],mimetype="text/xml")
                    if action=="pair" and not row["next_step"]:
                        db.execute("UPDATE phone_pairs SET expires=? WHERE sid=?",(time.time()+900,sid))
                    if (action!="pair" and step!=row["next_step"]) or (action=="pair" and row["next_step"]):
                        abort(409)
                    cid,lang=row["chat"],row["lang"]
                    status=chats.dispatch(db,"status",{"call":cid},row["owner"],server.api,server.LANGUAGES)
                    spoken=request.form.get("SpeechResult","").strip()
                    if action=="turn" and request.form.get("Digits")=="2" and status["state"]=="pending" and standalone:
                        next_step=secrets.token_hex(12)
                        menu=add(root,"Gather",input="dtmf",numDigits="4",action=origin+"/phone/review?step="+next_step,method="POST")
                        say(menu,"Enter the last four digits of the debit card for this request." if lang=="en" else "इस अनुरोध वाले कार्ड के अंतिम चार अंक डालें।",lang)
                        add(root,"Hangup")
                        db.execute("UPDATE phone_pairs SET next_step=?,last_step=?,response=? WHERE chat=?",(next_step,step,ET.tostring(root,encoding="unicode"),cid))
                        return Response(ET.tostring(root,encoding="unicode"),mimetype="text/xml")
                    if action=="review":
                        card=request.form.get("Digits","")
                        if status["state"]!="pending" or (card!=status["target"] if status.get("target") else not db.execute("SELECT 1 FROM cards WHERE owner=? AND last4=? AND blocked=0",(cid,card)).fetchone()):abort(400)
                        next_step=secrets.token_hex(12)
                        menu=add(root,"Gather",input="dtmf",numDigits="6",action=origin+"/phone/confirm?step="+next_step+"&card="+card+"&op="+status["op"],method="POST")
                        label=status.get("operationLabel") or ("block" if lang=="en" else "ब्लॉक")
                        review=("To approve "+label+" for card ending "+" ".join(card)+", enter your MPIN. Hang up to cancel." if lang=="en" else "कार्ड "+" ".join(card)+" के लिए "+label+" की पुष्टि हेतु एम पिन डालें। रद्द करने के लिए कॉल समाप्त करें।")
                        say(menu,review,lang)
                        add(root,"Hangup")
                        db.execute("UPDATE phone_pairs SET next_step=?,last_step=?,response=? WHERE chat=?",(next_step,step,ET.tostring(root,encoding="unicode"),cid))
                        return Response(ET.tostring(root,encoding="unicode"),mimetype="text/xml")
                    if action=="confirm":
                        try:
                            owner=phone_identity.verify_owner(db,request.form.get("From",""),request.form.get("Digits",""))
                            if owner!=row["owner"]:abort(403)
                            wallet=chats.dispatch(db,"wallet-open",{"call":cid},owner,server.api,server.LANGUAGES)
                            chats.dispatch(db,"approve",dict(session=wallet["session"],card=request.args.get("card"),op=request.args.get("op"),mpin=request.form.get("Digits")),owner,server.api,server.LANGUAGES)
                        except ValueError:abort(403)
                        status=chats.dispatch(db,"status",{"call":cid},row["owner"],server.api,server.LANGUAGES)
                    if action=="pair":
                        msg="How may I help you?" if lang=="en" else "बताइए, मैं आपकी क्या मदद कर सकती हूँ?"
                    elif (spoken and uncertain(request.form.get("Confidence"))) or (action=="turn" and not spoken and not request.form.get("Digits")):
                        msg=("Please repeat just the banking task you need help with." if lang=="en" else "कृपया एक बार फिर बताइए, आपको कौन सा बैंकिंग काम करना है?")
                        db.execute("UPDATE calls SET misses=misses+1 WHERE id=?",(cid,))
                        failures=db.execute("SELECT misses FROM calls WHERE id=?",(cid,)).fetchone()[0]
                        if failures>=2:msg+=(" You can say human representative to create a support case." if lang=="en" else " सहायता केस के लिए प्रतिनिधि कह सकते हैं।")
                        judge_bank.event(db,cid,"clarify","low speech confidence" if spoken else "no final speech")
                    elif spoken:
                        payload={"call":cid,"text":spoken}
                        if request.form.get("Confidence"):
                            payload["confidence"]=float(request.form["Confidence"])
                        reply=chats.dispatch(db,"turn",payload,row["owner"],server.api,server.LANGUAGES)
                        msg=reply["text"]
                        lang=reply.get("lang",lang)
                        if reply.get("end") or reply.get("reauth"):
                            say(root,msg,lang)
                            add(root,"Hangup")
                            chats.dispatch(db,"end",{"call":cid},row["owner"],server.api,server.LANGUAGES)
                            return Response(ET.tostring(root,encoding="unicode"),mimetype="text/xml")
                    elif status["state"]=="succeeded" and status.get("operation"):
                        digits = " ".join(status["last4"])
                        label = status["operationLabel"]
                        receipt = status["receipt"]
                        msg = (f"The change is complete for card ending {digits}: {label}. Your receipt is {receipt}."
                               if lang == "en" else f"{digits} वाले कार्ड पर बदलाव पूरा हुआ। {label}। आपकी रसीद है {receipt}।")
                    elif status["state"]=="succeeded":
                        card=" ".join(status["last4"])
                        receipt=" ".join(status["receipt"])
                        msg=(f"Card ending {card} is blocked. Your receipt is {receipt}. " if lang=="en" else f"{card} वाला कार्ड ब्लॉक हो गया है। आपकी रसीद है {receipt}। ")+server.answer("replacement",lang)["text"]
                    else:
                        msg="Please speak, or press one after approving in the app." if lang=="en" else "कृपया बोलिए, या ऐप में मंज़ूरी देने के बाद एक दबाइए।"
                    next_step=secrets.token_hex(12)
                    menu=add(root,"Gather",input="dtmf speech",numDigits="1",language=server.LANGUAGES[lang]["locale"],speechTimeout="auto",actionOnEmptyResult="true" if spoken or action=="pair" else "false",timeout="15",method="POST",action=origin+"/phone/turn?step="+next_step)
                    if lang in ("hi", "mix"):
                        menu.set("hints", "ईएमआई,किस्त,डेबिट कार्ड,अस्थायी,स्थायी,डिजिटल,वैल्यू,ब्लॉक,एटीएम,एफडी")
                    say(menu,msg,lang)
                    if server.api(db,"status",{"call":cid})["state"]=="pending":
                        if standalone:say(menu,"Press two to review the card request." if lang=="en" else "कार्ड अनुरोध की समीक्षा के लिए दो दबाएँ।",lang)
                        say(menu,"After approving in the app, press one." if lang=="en" else "ऐप में मंज़ूरी देने के बाद एक दबाइए।",lang)
                    add(root,"Hangup")
                    db.execute("UPDATE phone_pairs SET next_step=?,last_step=?,response=? WHERE chat=?",(next_step,step,ET.tostring(root,encoding="unicode"),cid))
                else:
                    abort(404)
        return Response(ET.tostring(root,encoding="unicode"),mimetype="text/xml")
