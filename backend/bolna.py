"""Inbound phone calls through a Bolna agent: the one bridge from Bolna into the call desk.

Bolna runs the phone line, speech-to-text and the voice. For every caller turn it calls this server as
its "custom LLM" (an OpenAI-compatible chat-completions endpoint). The reply is decided here, never by a
language model inside Bolna, so the agent cannot invent rates, skip verification or read out digits.

Identity on a call
- The agent prompt carries Bolna's system variables: SWAR_CALL={call_sid} SWAR_FROM={from_number}.
  For inbound calls from_number is the caller. The bearer secret proves the request came from Bolna.
- Caller ID is hashed and matched to a *registered* mobile. It only decides whose MPIN to ask for;
  it never unlocks data on its own.
- Before any personal data the caller types the 6-digit MPIN on the keypad and presses #. Bolna
  delivers the digits as a "dtmf_number: <digits>" turn. They are checked, never repeated or stored.
  Five wrong MPINs lock account help for 10 minutes. A one-time SMS link to the registered mobile is
  an optional second route (MSG91 Flow template, only when configured).
- Unknown or unverified callers get general product help from the team KB only.
- Card changes need a spoken "yes" and then wallet approval with the MPIN, exactly as on the website.

Setup steps are in judge/INBOUND.md. Nothing here runs unless BOLNA_BRIDGE_SECRET is set.
"""
import json
import os
import re
import secrets
import time
from contextlib import closing

import requests
from flask import Response, jsonify, request

import server
from backend import web_desk, chats, judge_bank, kb, language, mobile_auth, registration, step_up, storage

TTL = 1800
LINK_TTL = 300
MODEL_ID = "swarsetu-vercel" if os.getenv("VERCEL") else "swarsetu"
TEXT = {
    "welcome": {
        "en": "Namaste, this is SwarSetu. How can I help you today?",
        "hi": "नमस्ते, मैं स्वरसेतु हूँ। बताइए, मैं आपकी क्या मदद करूँ?",
        "mix": "Namaste, main SwarSetu hoon. Bataiye, main aapki kya madad karoon?",
    },
    "verify_first": {
        "en": "To discuss your account, please type your 6-digit MPIN on the keypad and press hash. Never say it aloud. You can also ask me to send a verification link by SMS.",
        "hi": "खाते की बात के लिए कीपैड पर अपना 6 अंकों का एम-पिन डालकर हैश दबाइए। इसे बोलकर न बताइए। आप एसएमएस से सत्यापन लिंक भी मँगवा सकते हैं।",
        "mix": "Account ki baat ke liye keypad par apna 6-digit MPIN daal kar hash dabaiye. Ise bol kar mat bataiye. Aap SMS se verification link bhi mangwa sakte hain.",
    },
    "verified": {
        "en": "Thank you, you are verified.",
        "hi": "धन्यवाद, आपकी पहचान हो गई।",
        "mix": "Thank you, aap verified hain.",
    },
    "ask_again": {
        "en": "Please ask your account question again.",
        "hi": "कृपया खाते से जुड़ा अपना सवाल फिर से पूछिए।",
        "mix": "Please apna account wala sawaal phir se poochiye.",
    },
    "wrong_mpin": {
        "en": "That MPIN did not match. Please type it again on the keypad and press hash, or ask me to send a verification link by SMS.",
        "hi": "एम-पिन मेल नहीं खाया। कृपया कीपैड पर फिर से डालकर हैश दबाइए, या एसएमएस से सत्यापन लिंक मँगवाइए।",
        "mix": "MPIN match nahi hua. Keypad par phir se daal kar hash dabaiye, ya SMS se verification link mangwaiye.",
    },
    "locked": {
        "en": "Too many wrong attempts. For your safety, account help is paused for 10 minutes. I can still answer general questions.",
        "hi": "बहुत सारे गलत प्रयास हुए। आपकी सुरक्षा के लिए खाते की मदद 10 मिनट के लिए रुकी है। सामान्य सवालों का जवाब मैं दे सकती हूँ।",
        "mix": "Bahut galat attempts hue. Aapki safety ke liye account help 10 minute ke liye ruki hai. General sawaalon mein madad kar sakti hoon.",
    },
    "register_first": {
        "en": "I can only discuss accounts registered with SwarSetu, and this number isn't registered. Please register on the SwarSetu website first. I can still answer general questions.",
        "hi": "मैं केवल स्वरसेतु पर रजिस्टर खातों की बात कर सकती हूँ, और यह नंबर रजिस्टर नहीं है। कृपया पहले स्वरसेतु वेबसाइट पर रजिस्टर कीजिए। सामान्य सवालों में मदद कर सकती हूँ।",
        "mix": "Main sirf SwarSetu par registered accounts ki baat kar sakti hoon, aur ye number registered nahi hai. Pehle SwarSetu website par register kijiye. General sawaalon mein madad kar sakti hoon.",
    },
    "general_only": {
        "en": "I can help with general questions about AU savings accounts, deposits, loans and cards. What would you like to know?",
        "hi": "मैं एयू के बचत खातों, जमा, लोन और कार्ड के सामान्य सवालों में मदद कर सकती हूँ। आप क्या जानना चाहेंगे?",
        "mix": "Main AU savings accounts, deposits, loans aur cards ke general sawaalon mein madad kar sakti hoon. Aap kya jaanna chahenge?",
    },
    "link_sent": {
        "en": "I have sent a one-time link to your registered mobile. Open it within 5 minutes and tap Confirm, then ask your question again.",
        "hi": "मैंने आपके रजिस्टर्ड मोबाइल पर एक बार चलने वाला लिंक भेजा है। 5 मिनट में खोलकर कन्फ़र्म दबाइए, फिर अपना सवाल दोबारा पूछिए।",
        "mix": "Maine aapke registered mobile par one-time link bheja hai. 5 minute mein khol kar Confirm dabaiye, phir apna sawaal dobara poochiye.",
    },
    "link_unavailable": {
        "en": "SMS links are not available right now. Please use your MPIN on the keypad.",
        "hi": "अभी एसएमएस लिंक उपलब्ध नहीं है। कृपया कीपैड पर एम-पिन डालिए।",
        "mix": "Abhi SMS link available nahi hai. Keypad par MPIN daaliye.",
    },
    "goodbye": {
        "en": "Thank you for calling SwarSetu. Goodbye.",
        "hi": "स्वरसेतु को कॉल करने के लिए धन्यवाद। नमस्ते।",
        "mix": "SwarSetu ko call karne ke liye dhanyavaad. Namaste.",
    },
    "restart": {
        "en": "Sorry, I lost track of this call. Please call again.",
        "hi": "माफ़ कीजिए, यह कॉल आगे नहीं बढ़ पा रही। कृपया दोबारा कॉल कीजिए।",
        "mix": "Sorry, ye call aage nahi badh pa rahi. Please dobara call kijiye.",
    },
}
ACCOUNT_WORDS = re.compile(
    r"\b(?:my|mera|meri|mere|apna|apni)\b|मेरा|मेरी|मेरे|अपना|balance|बैलेंस|transaction|लेनदेन|statement|\bemi|किस्त"
    r"|card|कार्ड|block|ब्लॉक|\bfd\b|loan|लोन|account|खाता|खाते")
LOST = re.compile(r"(?:lost|stolen|misplaced|kho gaya|kho gayi|gum ho|खो गया|खो गई|गुम|चोरी).{0,30}(?:card|कार्ड)"
                  r"|(?:card|कार्ड).{0,30}(?:lost|stolen|kho gaya|kho gayi|gum|खो|गुम|चोरी)")
DTMF = re.compile(r"^\s*dtmf_number\s*:\s*([0-9*#]*)\s*$", re.I)
LINK_REQUEST = re.compile(r"(?:sms|text|message|link|लिंक|एसएमएस).{0,30}(?:send|bhej|भेज)|(?:send|bhej|भेज).{0,30}(?:sms|link|लिंक)", re.I)
CLOSING = re.compile(r"(?:(?:ok(?:ay)?|theek hai|ठीक है|bas|बस|no|nahi|नहीं)[,. ]*)?(?:thanks|thank you|धन्यवाद|शुक्रिया|shukriya"
                     r"|dhanyavaad|that'?s all|that is all|nothing else|bas itna hi|bas itna|बस इतना ही|aur kuch nahi|और कुछ नहीं)[.! ।]*", re.I)


def say(key, lang):
    return TEXT[key].get(lang) or TEXT[key]["en"]


def enabled():
    if len(os.getenv("BOLNA_BRIDGE_SECRET", "")) < 32 or len(os.getenv("SWARSETU_PHONE_KEY", "")) < 32:
        return False
    # On Vercel the bridge needs shared storage; a per-instance SQLite file would lose call state.
    return not os.getenv("VERCEL") or bool(os.getenv("DATABASE_URL"))


def authorised():
    sent = request.headers.get("Authorization", "")
    return secrets.compare_digest(sent.encode(), ("Bearer " + os.environ["BOLNA_BRIDGE_SECRET"]).encode())


def variable(system, name):
    """A Bolna system variable from the agent prompt, ignoring unfilled {placeholders}."""
    found = re.search(r"\b" + name + r"=([^\s{}]+)", system)
    return found[1][:128] if found else None


def call_row(db, call_hash):
    return db.execute("SELECT * FROM bolna_calls WHERE call_hash=? AND expires>?", (call_hash, time.time())).fetchone()


def open_desk(db, row):
    """Verified: start an ordinary call-desk chat owned by the registered customer."""
    key = "bolna:" + row["call_hash"]
    lang = (language.state(db, key) or {"lang": row["lang"]})["lang"]
    chat = chats.dispatch(db, "start", {"lang": lang, "auto": True}, row["candidate"], server.api, server.LANGUAGES)
    previous = language.state(db, key)
    if previous:
        db.execute("UPDATE lang_state SET lang=?,fixed=?,confirmed=? WHERE key=?",
                   (previous["lang"], previous["fixed"], previous["confirmed"], chat["call"]))
    judge_bank.event(db, chat["call"], "authentication", "inbound phone · caller ID + keypad MPIN")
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


NEXT_STEP = re.compile(
    r"(?:what now|what next|what (?:do|should|can) i do(?: now| next)?|how do i block it|"
    r"अब क्या(?: करूँ| करूं| करना है)?|आगे क्या|ab kya(?: karu| karun| karoon)?|phir kya)[?!.। ]*", re.I)


def public_turn(turns, lang, known):
    # Carry only a public lost-card topic across adjacent turns, never a card ID or an approval.
    if len(turns) > 1 and NEXT_STEP.fullmatch(turns[-1].strip()) and LOST.search(turns[-2].casefold()):
        return general_reply("lost card", lang, known)
    return general_reply(turns[-1], lang, known)


def general_reply(text, lang, known):
    """What an unverified caller may hear: KB answers, a safety warning, or a prompt to verify."""
    if re.search(r"(?<!\d)(?:\d[ -]?){4,}|otp|mpin|\bpin\b|password|cvv|ओटीपी|पिन|पासवर्ड", text, re.I):
        return dict(intent="clarify", text=chats.SECRET_WARNING.get(lang, chats.SECRET_WARNING["en"]))
    answer = kb.route(text, lang)
    if answer:
        return dict(intent=answer["intent"], text=answer["text"], source=answer["source"])
    if LOST.search(text.casefold()):
        # A lost card is urgent: give AU's published ways to block it, then explain what SwarSetu needs.
        guide = server.answer("block_info", lang)
        follow = say("verify_first" if known else "register_first", lang)
        return dict(intent="block_info", text=guide["text"] + " " + follow, source=guide.get("source"))
    if ACCOUNT_WORDS.search(text.casefold()):
        return dict(intent="verify", text=say("verify_first" if known else "register_first", lang))
    return dict(intent="general", text=say("general_only", lang))


def phone_lang(lang):
    """The phone line speaks English, Hindi and Hinglish; other detected languages answer in English."""
    return lang if lang in ("en", "hi", "mix") else "en"


def turn(db, row, turns, system):
    """One caller turn on a known call. Returns (reply text, end of call?)."""
    key = "bolna:" + row["call_hash"]
    text = turns[-1] if turns else ""
    dtmf = DTMF.match(text)
    if row["verified"] and row["chat"]:
        if dtmf:
            return say("ask_again", phone_lang(language.state(db, row["chat"])["lang"])), False
        result = chats.dispatch(db, "turn", {"call": row["chat"], "text": text[:1200], "auto": True},
                                row["candidate"], server.api, server.LANGUAGES)
        if result.get("end"):
            chats.dispatch(db, "end", {"call": row["chat"]}, row["candidate"], server.api, server.LANGUAGES)
        return result.get("text", ""), bool(result.get("end") or result.get("team"))
    if dtmf:
        lang = phone_lang(language.state(db, key)["lang"])
        if not row["candidate"]:
            return say("register_first", lang), False
        db.commit()  # check_mpin records failures in its own transaction
        try:
            ok = registration.check_mpin(row["candidate"], dtmf[1].strip("#*"))
        except PermissionError:
            storage.begin_write(db)
            return say("locked", lang), False
        storage.begin_write(db)
        if not ok:
            return say("wrong_mpin", lang), False
        open_desk(db, call_row(db, row["call_hash"]))
        return say("verified", lang) + " " + say("ask_again", lang), False
    lang, note = language.resolve(db, key, text, row["lang"], server.LANGUAGES)
    lang = phone_lang(lang)
    prefix = (note + " ") if note else ""
    if CLOSING.fullmatch(text.strip().casefold()):
        return say("goodbye", lang), True
    if row["candidate"] and LINK_REQUEST.search(text):
        return prefix + link(db, row, variable(system, "SWAR_FROM"), lang), False
    return prefix + public_turn(turns, lang, bool(row["candidate"]))["text"], False


def link(db, row, from_number, lang):
    if not mobile_auth.limit("bolna-link:" + row["call_hash"], 2, 600):
        return say("link_unavailable", lang)
    phone = judge_bank.indian_mobile(from_number)
    if not phone or registration.phone_owner(db, phone) != row["candidate"]:
        return say("link_unavailable", lang)
    token = secrets.token_urlsafe(32)
    origin = os.getenv("PUBLIC_ORIGIN", "").rstrip("/")
    if not origin or not send_link(phone, origin + "/verify-call#" + token):
        return say("link_unavailable", lang)
    db.execute("UPDATE bolna_calls SET link_hash=?,link_expires=? WHERE call_hash=?",
               (step_up.digest(token), time.time() + LINK_TTL, row["call_hash"]))
    return say("link_sent", lang)


def phone_turn(messages):
    """Answer one Bolna request. Returns (reply text, end of call?)."""
    turns = [m["content"] for m in messages if isinstance(m, dict) and m.get("role") == "user"
             and isinstance(m.get("content"), str)]
    system = " ".join(m["content"] for m in messages if isinstance(m, dict) and m.get("role") == "system"
                      and isinstance(m.get("content"), str))
    call_id = variable(system, "SWAR_CALL")
    start_lang = phone_lang(language.detect(turns[0]) if turns else None) if turns else "en"
    if not call_id:
        # Without Bolna's call ID there is no per-call state: general KB help only, never account data.
        if not turns:
            return say("welcome", "en"), False
        lang = phone_lang(language.detect(turns[-1]) or "en")
        if DTMF.match(turns[-1]):
            return say("general_only", lang), False
        return public_turn(turns, lang, False)["text"], False
    call_hash = step_up.digest("bolna:" + call_id)
    with closing(storage.connect(server.DB)) as db, db:
        storage.begin_write(db)
        row = call_row(db, call_hash)
        if not row:
            phone = judge_bank.indian_mobile(variable(system, "SWAR_FROM"))
            # Caller ID only selects whose MPIN to ask for. It never grants access on its own.
            owner = registration.phone_owner(db, phone) if phone else None
            if owner and not db.execute("SELECT 1 FROM mpins WHERE owner=?", (owner,)).fetchone():
                owner = None
            db.execute("""INSERT INTO bolna_calls(call_hash,candidate,lang,expires) VALUES(?,?,?,?)
                ON CONFLICT(call_hash) DO NOTHING""", (call_hash, owner, "en", time.time() + TTL))
            db.execute("INSERT INTO bolna_turns(call_hash,turns) VALUES(?,0) ON CONFLICT(call_hash) DO NOTHING",
                       (call_hash,))
            language.remember(db, "bolna:" + call_hash, "en", fixed=False)
            row = call_row(db, call_hash)
            judge_bank.event(db, "bolna:" + call_hash[:16], "inbound call",
                             "registered caller" if owner else "unknown caller")
        if not turns:
            return say("welcome", start_lang), False
        seen = db.execute("SELECT * FROM bolna_turns WHERE call_hash=?", (call_hash,)).fetchone()
        fingerprint = step_up.digest(json.dumps(turns))
        if seen and seen["last_hash"] == fingerprint:
            # Bolna retried the same request: answer the same way, act only once.
            return seen["reply"], bool(seen["ended"])
        if len(turns) > 64:
            return say("restart", "en"), True
        text, end = turn(db, row, turns, system)
        db.execute("""UPDATE bolna_turns SET turns=?,last_hash=?,reply=?,ended=? WHERE call_hash=?""",
                   (len(turns), fingerprint, text, 1 if end else 0, call_hash))
        if end:
            db.execute("UPDATE bolna_calls SET expires=? WHERE call_hash=?", (time.time() + 60, call_hash))
        return text, end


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

    @app.get("/bolna/v1/models")
    def models():
        if web_desk.authorized():
            return jsonify(object="list", data=[dict(id=os.environ["SWAR_LOCAL_MODEL"], object="model", owned_by="swarsetu")])
        if not enabled() or not authorised():
            return jsonify(error="Unauthorized"), 401
        return jsonify(object="list", data=[dict(id=MODEL_ID, object="model", owned_by="swarsetu")])

    @app.post("/bolna/v1/chat/completions")
    def completion():
        local = web_desk.authorized()
        if not local and (not enabled() or not authorised()):
            return jsonify(error="Unauthorized"), 401
        request.max_content_length = 65536
        data = request.get_json(silent=True)
        if not isinstance(data, dict) or not isinstance(data.get("messages"), list):
            return jsonify(error="Invalid messages"), 400
        if not mobile_auth.limit("bolna-bridge", 600, 600):
            return jsonify(error="Please retry later"), 429
        if not all(isinstance(item, dict) for item in data["messages"]):
            return jsonify(error="Invalid turn"), 400
        messages = data["messages"]
        # Only a trusted system field can select a browser session. Never fall back
        # to caller ID if an interpolation failed or the desk expired.
        browser = web_desk.production() and web_desk.configured() and any(
            m.get("role") == "system" and "SWAR_REF=" in str(m.get("content", "")) for m in messages)
        text, end = (web_desk.reply(messages), False) if local or browser else phone_turn(messages)
        meta = dict(id="chatcmpl-" + secrets.token_hex(8), created=int(time.time()), model=os.environ["SWAR_LOCAL_MODEL"] if local else MODEL_ID)
        msg = dict(role="assistant", content=text)
        if not data.get("stream"):
            return jsonify(**meta, object="chat.completion",
                           choices=[dict(index=0, message=msg, finish_reason="stop")])

        def chunk(delta, reason):
            return "data: " + json.dumps(dict(**meta, object="chat.completion.chunk",
                                              choices=[dict(index=0, delta=delta, finish_reason=reason)])) + "\n\n"
        return Response(chunk(msg, None) + chunk({}, "stop") + "data: [DONE]\n\n", mimetype="text/event-stream",
                        headers={"Cache-Control": "no-store"})


def inbound_number():
    """SwarSetu's own Bolna number, or "" when unset. Never AU Bank's real helpline."""
    value = os.getenv("BOLNA_INBOUND_NUMBER", "").strip()
    if not re.fullmatch(r"\+[1-9][0-9]{7,14}", value) or re.fullmatch(r"\+(?:91)?0?1800[0-9]*", value):
        return ""
    return value
