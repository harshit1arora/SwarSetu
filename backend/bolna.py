"""Bolna inbound calls into the existing call desk.

A Bolna agent assigned to an inbound number calls these endpoints as custom functions.
The caller ID only decides which customer's MPIN to ask for; it never unlocks data by
itself. Before any personal data the caller verifies with a keypad MPIN (DTMF) or a
one-time SMS link to the registered mobile. A caller is never asked to speak a PIN or
OTP, and anything that looks like one is withheld from the transcript. Unknown or
unverified callers get general product help from the team KB only. Card changes still
go through the wallet approval with MPIN, exactly as on the website.

Setup steps are in judge/INBOUND.md. Nothing here runs unless BOLNA_WEBHOOK_SECRET is set.
"""
import os
import re
import secrets
import time
from contextlib import closing

import requests
from flask import Response, jsonify, request

import server
from backend import chats, judge_bank, kb, mobile_auth, registration, step_up, storage

TTL = 1800
LINK_TTL = 300
TEXT = {
    "welcome_known": {
        "en": "Welcome to SwarSetu. For your account, please enter your 6-digit MPIN on the keypad and press hash. Never say it aloud. You can also ask a general question.",
        "hi": "स्वरसेतु में आपका स्वागत है। खाते की जानकारी के लिए कीपैड पर अपना 6 अंकों का एम-पिन डालकर हैश दबाइए। इसे बोलकर न बताइए। आप कोई सामान्य सवाल भी पूछ सकते हैं।",
        "mix": "SwarSetu mein aapka swagat hai. Account ke liye keypad par apna 6-digit MPIN daal kar hash dabaiye. Ise bol kar mat bataiye. Aap general sawaal bhi pooch sakte hain.",
    },
    "welcome_unknown": {
        "en": "Welcome to SwarSetu. I can help with general questions about AU products. To discuss an account, please register on the SwarSetu website first.",
        "hi": "स्वरसेतु में आपका स्वागत है। मैं एयू के उत्पादों के सामान्य सवालों में मदद कर सकती हूँ। खाते की बात के लिए पहले स्वरसेतु वेबसाइट पर रजिस्टर कीजिए।",
        "mix": "SwarSetu mein aapka swagat hai. Main AU products ke general sawaalon mein madad kar sakti hoon. Account ke liye pehle SwarSetu website par register kijiye.",
    },
    "verified": {
        "en": "Thank you, you are verified. How can I help with your account?",
        "hi": "धन्यवाद, आपकी पहचान हो गई। खाते में मैं क्या मदद करूँ?",
        "mix": "Thank you, aap verified hain. Account mein main kya madad karoon?",
    },
    "wrong_mpin": {
        "en": "That MPIN did not match. Please enter it again on the keypad, or ask me to send a verification link by SMS.",
        "hi": "एम-पिन मेल नहीं खाया। कृपया कीपैड पर फिर से डालिए, या एसएमएस से सत्यापन लिंक मँगवाइए।",
        "mix": "MPIN match nahi hua. Keypad par phir se daaliye, ya SMS se verification link mangwaiye.",
    },
    "locked": {
        "en": "Too many wrong attempts. For your safety, account help is paused for 10 minutes. I can still answer general questions.",
        "hi": "बहुत सारे गलत प्रयास हुए। आपकी सुरक्षा के लिए खाते की मदद 10 मिनट के लिए रुकी है। सामान्य सवालों का जवाब मैं दे सकती हूँ।",
        "mix": "Bahut galat attempts hue. Aapki safety ke liye account help 10 minute ke liye ruki hai. General sawaalon mein madad kar sakti hoon.",
    },
    "verify_first": {
        "en": "To discuss your account, please first enter your MPIN on the keypad and press hash, or ask for an SMS verification link.",
        "hi": "खाते की बात के लिए पहले कीपैड पर एम-पिन डालकर हैश दबाइए, या एसएमएस सत्यापन लिंक मँगवाइए।",
        "mix": "Account ki baat ke liye pehle keypad par MPIN daal kar hash dabaiye, ya SMS verification link mangwaiye.",
    },
    "register_first": {
        "en": "I can only discuss accounts registered with SwarSetu. Please register on the website first. I can still answer general questions.",
        "hi": "मैं केवल स्वरसेतु पर रजिस्टर खातों की बात कर सकती हूँ। कृपया पहले वेबसाइट पर रजिस्टर कीजिए। सामान्य सवालों में मदद कर सकती हूँ।",
        "mix": "Main sirf SwarSetu par registered accounts ki baat kar sakti hoon. Pehle website par register kijiye. General sawaalon mein madad kar sakti hoon.",
    },
    "general_only": {
        "en": "I can help with general questions about AU accounts, deposits, loans and cards. What would you like to know?",
        "hi": "मैं एयू के खातों, जमा, लोन और कार्ड के सामान्य सवालों में मदद कर सकती हूँ। आप क्या जानना चाहेंगे?",
        "mix": "Main AU accounts, deposits, loans aur cards ke general sawaalon mein madad kar sakti hoon. Aap kya jaanna chahenge?",
    },
    "link_sent": {
        "en": "I have sent a one-time link to your registered mobile. Open it within 5 minutes and tap Confirm, then tell me when it's done.",
        "hi": "मैंने आपके रजिस्टर्ड मोबाइल पर एक बार चलने वाला लिंक भेजा है। 5 मिनट में खोलकर कन्फ़र्म दबाइए, फिर मुझे बताइए।",
        "mix": "Maine aapke registered mobile par one-time link bheja hai. 5 minute mein khol kar Confirm dabaiye, phir mujhe bataiye.",
    },
    "link_unavailable": {
        "en": "SMS links are not available right now. Please use your MPIN on the keypad.",
        "hi": "अभी एसएमएस लिंक उपलब्ध नहीं है। कृपया कीपैड पर एम-पिन डालिए।",
        "mix": "Abhi SMS link available nahi hai. Keypad par MPIN daaliye.",
    },
}
ACCOUNT_WORDS = re.compile(
    r"\b(?:my|mera|meri|mere|apna|apni)\b|मेरा|मेरी|मेरे|अपना|balance|बैलेंस|transaction|लेनदेन|statement|\bemi|किस्त"
    r"|card|कार्ड|block|ब्लॉक|\bfd\b|loan|लोन|account|खाता|खाते")


def say(key, lang):
    return TEXT[key].get(lang) or TEXT[key]["en"]


def enabled():
    return len(os.getenv("BOLNA_WEBHOOK_SECRET", "")) >= 32 and len(os.getenv("SWARSETU_PHONE_KEY", "")) >= 32


def authorised():
    sent = request.headers.get("Authorization", "")
    return secrets.compare_digest(sent.encode(), ("Bearer " + os.environ["BOLNA_WEBHOOK_SECRET"]).encode())


def language(value):
    value = str(value or "en").casefold()
    return {"hindi": "hi", "hi-in": "hi", "hinglish": "mix", "english": "en", "en-in": "en"}.get(value, value) \
        if value in server.LANGUAGES or value in ("hindi", "hi-in", "hinglish", "english", "en-in") else "en"


def call_row(db, call_id):
    return db.execute("SELECT * FROM bolna_calls WHERE call_hash=? AND expires>?",
                      (step_up.digest(str(call_id)), time.time())).fetchone()


def open_desk(db, row):
    """Verified: start an ordinary call-desk chat owned by the registered customer."""
    chat = chats.dispatch(db, "start", {"lang": row["lang"]}, row["candidate"], server.api, server.LANGUAGES)
    judge_bank.event(db, chat["call"], "authentication", "inbound phone · caller ID + second factor")
    db.execute("UPDATE bolna_calls SET verified=?,chat=?,link_hash=NULL WHERE call_hash=?",
               (time.time(), chat["call"], row["call_hash"]))
    return chat["call"]


def send_link(phone, url):
    """MSG91 Flow SMS with the link as a template variable. Returns False when not configured."""
    template = os.getenv("MSG91_LINK_TEMPLATE_ID")
    if not (template and os.getenv("MSG91_AUTH_KEY")):
        return False
    try:
        response = requests.post("https://control.msg91.com/api/v5/flow",
                                 headers={"authkey": os.environ["MSG91_AUTH_KEY"]},
                                 json={"template_id": template, "short_url": "0",
                                       "recipients": [{"mobiles": phone[1:], "link": url}]},
                                 timeout=6, allow_redirects=False)
        return response.status_code == 200 and response.json().get("type") == "success"
    except (requests.RequestException, ValueError):
        return False


def general_reply(text, lang, known):
    """What an unverified caller may hear: KB answers, a safety warning, or a prompt to verify."""
    if re.search(r"(?<!\d)(?:\d[ -]?){4,}|otp|mpin|\bpin\b|password|cvv|ओटीपी|पिन|पासवर्ड", text, re.I):
        return dict(intent="clarify", text=chats.SECRET_WARNING.get(lang, chats.SECRET_WARNING["en"]))
    answer = kb.route(text, lang)
    if answer:
        return dict(intent=answer["intent"], text=answer["text"], source=answer["source"])
    if ACCOUNT_WORDS.search(text.casefold()):
        return dict(intent="verify", text=say("verify_first" if known else "register_first", lang))
    return dict(intent="general", text=say("general_only", lang))


def install(app):
    @app.get("/verify-call")
    def verify_page():
        # The token stays in the URL fragment, so it never reaches server logs or referrers.
        page = """<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Confirm your call · SwarSetu</title><link rel="stylesheet" href="/style.css"><body class="workspace"><main class="narrow">
<h1>Confirm it's you on the call</h1><p>Only continue if you are on a call with SwarSetu right now.</p>
<button id="go">Confirm</button><p id="out" role="status"></p></main><script>
document.getElementById('go').onclick=async()=>{const r=await fetch('/bolna/link-confirm',{method:'POST',
headers:{'Content-Type':'application/json'},body:JSON.stringify({token:location.hash.slice(1)})});
document.getElementById('out').textContent=r.ok?'Confirmed. You can continue on the call.':'This link has expired. Ask the agent for a new one.';
document.getElementById('go').disabled=true;history.replaceState(null,'',location.pathname);};</script></html>"""
        return Response(page, mimetype="text/html")

    @app.post("/bolna/link-confirm")
    def link_confirm():
        data = request.get_json(silent=True) or {}
        token = str(data.get("token", ""))
        if not enabled() or not token:
            return jsonify(error="Link unavailable."), 400
        with closing(storage.connect(server.DB)) as db, db:
            storage.begin_write(db)
            row = db.execute("SELECT * FROM bolna_calls WHERE link_hash=? AND link_expires>? AND verified IS NULL",
                             (step_up.digest(token), time.time())).fetchone()
            if not row:
                return jsonify(error="Link expired."), 400
            open_desk(db, row)
        return jsonify(ok=True)

    @app.post("/bolna/<action>")
    def bolna(action):
        if not enabled():
            return jsonify(error="Inbound calling is not configured."), 503
        if not authorised():
            return jsonify(error="Unauthorised."), 401
        data = request.get_json(silent=True)
        if not isinstance(data, dict) or not str(data.get("call_id", "")).strip():
            return jsonify(error="Invalid request."), 400
        call_id = str(data["call_id"])[:128]
        with closing(storage.connect(server.DB)) as db, db:
            storage.begin_write(db)
            if action == "session":
                lang = language(data.get("language"))
                phone = judge_bank.indian_mobile(data.get("from_number"))
                # Caller ID only selects whose MPIN to ask for. It never grants access on its own.
                owner = registration.phone_owner(db, phone) if phone else None
                if owner and not db.execute("SELECT 1 FROM mpins WHERE owner=?", (owner,)).fetchone():
                    owner = None
                db.execute("""INSERT INTO bolna_calls(call_hash,candidate,lang,expires) VALUES(?,?,?,?)
                    ON CONFLICT(call_hash) DO NOTHING""", (step_up.digest(call_id), owner, lang, time.time() + TTL))
                return jsonify(verification="mpin" if owner else "none",
                               text=say("welcome_known" if owner else "welcome_unknown", lang))
            row = call_row(db, call_id)
            if not row:
                return jsonify(error="Unknown or expired call."), 404
            lang = language(data.get("language") or row["lang"])
            if action == "mpin":
                if row["verified"]:
                    return jsonify(verified=True, text=say("verified", lang))
                digits = re.sub(r"\D", "", str(data.get("digits", "")))
                if not row["candidate"]:
                    return jsonify(verified=False, text=say("register_first", lang))
                db.commit()  # check_mpin records failures in its own transaction
                try:
                    ok = registration.check_mpin(row["candidate"], digits)
                except PermissionError:
                    return jsonify(verified=False, locked=True, text=say("locked", lang))
                if not ok:
                    return jsonify(verified=False, text=say("wrong_mpin", lang))
                storage.begin_write(db)
                open_desk(db, call_row(db, call_id))
                return jsonify(verified=True, text=say("verified", lang))
            if action == "sms-link":
                if not row["candidate"] or row["verified"]:
                    return jsonify(sent=False, text=say("register_first" if not row["candidate"] else "verified", lang))
                if not mobile_auth.limit("bolna-link:" + row["call_hash"], 2, 600):
                    return jsonify(sent=False, text=say("link_unavailable", lang))
                phone = judge_bank.indian_mobile(data.get("from_number"))
                if not phone or registration.phone_owner(db, phone) != row["candidate"]:
                    return jsonify(sent=False, text=say("link_unavailable", lang))
                token = secrets.token_urlsafe(32)
                origin = os.getenv("PUBLIC_ORIGIN", "").rstrip("/")
                if not origin or not send_link(phone, origin + "/verify-call#" + token):
                    return jsonify(sent=False, text=say("link_unavailable", lang))
                db.execute("UPDATE bolna_calls SET link_hash=?,link_expires=? WHERE call_hash=?",
                           (step_up.digest(token), time.time() + LINK_TTL, row["call_hash"]))
                return jsonify(sent=True, text=say("link_sent", lang))
            if action == "turn":
                text = str(data.get("text", ""))[:1200]
                if not row["verified"]:
                    return jsonify(verified=False, **general_reply(text, lang, bool(row["candidate"])))
                result = chats.dispatch(db, "turn", {"call": row["chat"], "text": text, "lang": lang},
                                        row["candidate"], server.api, server.LANGUAGES)
                out = dict(verified=True, intent=result.get("intent"), text=result.get("text", ""),
                           end=bool(result.get("end")), transfer=result.get("team"))
                if result.get("source"):
                    out["source"] = result["source"]
                return jsonify(out)
            if action == "end":
                if row["chat"]:
                    chats.dispatch(db, "end", {"call": row["chat"]}, row["candidate"], server.api, server.LANGUAGES)
                db.execute("UPDATE bolna_calls SET expires=0 WHERE call_hash=?", (row["call_hash"],))
                return jsonify(ok=True)
        return jsonify(error="Unknown action."), 404

    @app.get("/call-config.json")
    def call_config():
        # Only SwarSetu's own Bolna number. Never AU Bank's real helpline.
        number = os.getenv("BOLNA_INBOUND_NUMBER", "").strip()
        return jsonify(inboundNumber=number if re.fullmatch(r"\+[1-9][0-9]{7,14}", number) else None)
