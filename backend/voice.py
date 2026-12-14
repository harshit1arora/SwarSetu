"""Opt-in provider adapters for the local rehearsal. No provider credentials in the client."""
import base64
import io
import json
import os
import re
import secrets
import time
import wave
from contextlib import closing

import requests
from flask import Response, jsonify, request
import server
from backend import web_desk
from backend import conversation, chats, step_up, storage, rehearsal_profile
from backend.mobile_auth import limit, within_limits


def enabled():
    if os.getenv("VOICE_TRIAL_ENABLED") != "1":
        return False
    if not os.getenv("VERCEL"):
        return True
    return (os.getenv("VERCEL_ENV")=="production" and bool(os.getenv("DATABASE_URL"))
            and len(os.getenv("SWARSETU_PHONE_KEY",""))>=32)


def web_call():
    return (enabled() and os.getenv("SWAR_WEB_VOICE") == "bolna"
            and bool(os.getenv("BOLNA_API_KEY") and os.getenv("BOLNA_AGENT_ID")))


def web_session(user):
    if not web_call():
        return jsonify(error="Web calling unavailable"), 503
    if not within_limits(("web-call:"+user, 3, 600), ("web-call-total", 30, 86400)):
        return jsonify(error="Call limit reached"), 429
    payload={"agent_id": os.getenv("BOLNA_WEB_AGENT_ID") or os.environ["BOLNA_AGENT_ID"]}
    if web_desk.enabled():
        data=request.get_json(silent=True)
        if not isinstance(data,dict) or not isinstance(data.get("call"),str):
            return jsonify(error="Start a desk call first"),400
        try:
            payload["user_data"]=web_desk.register(user,data["call"])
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


def sarvam():
    return os.getenv("SWAR_WEB_VOICE") != "bolna" and enabled() and bool(os.getenv("SARVAM_API_KEY"))


_inbound_cache=None


def number():
    global _inbound_cache
    value = os.getenv("BOLNA_INBOUND_NUMBER", "")
    if value in ("+91180012001200","+180012001200") or not re.fullmatch(r"[+][1-9][0-9]{7,14}",value):
        return ""
    if not os.getenv("VERCEL"):
        return value
    # Production never publishes an unassigned, expired or foreign AI number.
    agent=os.getenv("BOLNA_INBOUND_AGENT_ID") or os.getenv("BOLNA_AGENT_ID")
    if not agent or not os.getenv("BOLNA_API_KEY"):
        return ""
    now=time.monotonic()
    cache=_inbound_cache
    if cache and cache[:2]==(agent,value) and now<cache[2]:
        return cache[3]
    try:
        linked=verified_line(value,agent,inbound=True)
    except (requests.RequestException,ValueError):
        linked=False
    result=value if linked else ""
    _inbound_cache=(agent,value,now+(60 if linked else 10),result)
    return result


def ready():
    return enabled() and len(os.getenv("BOLNA_BRIDGE_SECRET","")) >= 32


def outbound():
    return ready() and bool(os.getenv("BOLNA_API_KEY") and os.getenv("BOLNA_AGENT_ID"))


def owner():
    with closing(storage.connect(server.DB)) as db:
        return server.account(db,"profile",{},request.headers.get("Cookie",""))[0]["name"]


def locale(lang):
    return {"or":"od","mix":"hi"}.get(lang,lang)+"-IN"


# Reuse TLS connections across STT/TTS without sharing cookies or mutable sessions.
_speech_pool=requests.adapters.HTTPAdapter(pool_connections=1,pool_maxsize=16,max_retries=0)


def speech_post(url,**kwargs):
    client=requests.Session()
    client.mount("https://api.sarvam.ai/",_speech_pool)
    try:
        return client.post(url,allow_redirects=False,**kwargs)
    finally:
        client.adapters.pop("https://api.sarvam.ai/")
        client.close()


def speech(kind, user):
    lang=request.args.get("lang")
    if not sarvam() or lang not in server.LANGUAGES or kind not in ("recognize","speak"):
        return jsonify(error="Speech unavailable"),503
    if not within_limits(("sarvam:"+user,40,600), ("sarvam-total",80,86400)):
        return jsonify(error="Rehearsal limit reached"),429
    headers={"api-subscription-key":os.environ["SARVAM_API_KEY"]}
    try:
        if kind=="recognize":
            request.max_content_length=964096
            pcm=request.get_data()
            if request.mimetype!="application/octet-stream" or not pcm or len(pcm)%2:
                return jsonify(error="Expected 16 kHz PCM"),400
            buf=io.BytesIO()
            with wave.open(buf,"wb") as wav:
                wav.setparams((1,2,16000,0,"NONE",""))
                wav.writeframes(pcm)
            r=speech_post("https://api.sarvam.ai/speech-to-text",headers=headers,
                files={"file":("turn.wav",buf.getvalue(),"audio/wav")},
                data={"model":"saaras:v4","language_code":locale(lang),
                      "mode":"codemix" if lang=="mix" else "transcribe"},timeout=(3,12))
            r.raise_for_status()
            return jsonify(text=r.json()["transcript"]),200,{"Cache-Control":"no-store"}
        data=request.get_json(silent=True)
        text=data.get("text") if isinstance(data,dict) else None
        if lang=="as" or not isinstance(text,str) or not 0<len(text)<=750:
            return jsonify(error="Use device voice"),400
        r=speech_post("https://api.sarvam.ai/text-to-speech",headers=headers,
            json={"model":"bulbul:v4-flash","speaker":"simran_enhi_customer",
                  "text":text,"language_code":locale(lang),"pace":1.25,
                  "output_audio_codec":"wav"},timeout=(3,10))
        r.raise_for_status()
        audio=base64.b64decode(r.json()["audios"][0],validate=True)
        if not audio.startswith(b"RIFF"):
            raise ValueError()
        return Response(audio,mimetype="audio/wav",headers={"Cache-Control":"no-store"})
    except (requests.RequestException,ValueError,KeyError,IndexError,TypeError):
        return jsonify(error="Speech provider unavailable"),502


def dispatch(db,user,action,**data):
    return chats.dispatch(db,action,data,user,server.api,server.LANGUAGES)


TERMINAL={"busy","no-answer","failed","canceled","cancelled","completed","call-disconnected","rejected","not-connected"}


def verified_line(line,agent,inbound=False):
    r=requests.get("https://api.bolna.ai/phone-numbers/all",
                   headers={"Authorization":"Bearer "+os.environ["BOLNA_API_KEY"]},
                   timeout=(2,4),allow_redirects=False)
    r.raise_for_status()
    entries=r.json()
    return isinstance(entries,list) and any(isinstance(item,dict)
            and item.get("phone_number")==line and item.get("telephony_provider")!="whatsapp"
            and item.get("agent_id") in ((agent,) if inbound else (None,"",agent)) for item in entries)


def callback_line():
    """Only use an outbound override verified against this account's inventory."""
    line=os.getenv("BOLNA_FROM_NUMBER","").strip()
    if not line:
        return {}
    if not re.fullmatch(r"[+][1-9][0-9]{7,14}",line):
        raise ValueError("Invalid outbound number")
    if not verified_line(line,os.environ["BOLNA_AGENT_ID"]):
        raise ValueError("Line unavailable")
    return {"from_phone_number":line}


def open_callback(user):
    with closing(storage.connect(server.DB)) as db:
        row=db.execute("""SELECT v.chat,c.lang FROM voice_links v JOIN chats h ON h.id=v.chat
            JOIN calls c ON c.id=v.chat WHERE h.owner=? AND c.live=1 AND v.expires>?
            AND v.phase IN ('dialing','waiting','uncertain','active')
            AND (v.phase='dialing' OR v.execution IS NOT NULL)
            ORDER BY h.created DESC LIMIT 1""",(user,time.time())).fetchone()
        return {"call":row[0],"lang":row[1]} if row else {}


def start(data,user):
    mode,lang=data.get("mode"),data.get("lang")
    if mode not in ("inbound","callback") or lang not in server.LANGUAGES:
        return jsonify(error="Choose a calling option and language."),400
    if not ready() or (mode=="callback" and not outbound()) or (mode=="inbound" and not number()):
        return jsonify(error="This phone line is not connected yet. Use the browser call desk."),503
    if lang=="as":
        return jsonify(error="Assamese voice is available in the browser desk only."),400
    if user=="swarsetu123":
        return jsonify(error="Use a personal account with a verified mobile."),403
    phone=data.get("phone","")
    if not isinstance(phone,str) or not re.fullmatch(r"\+91[6-9]\d{9}",phone):
        return jsonify(error="Enter your verified +91 mobile number."),400
    with closing(storage.connect(server.DB)) as db:
        step_up.check_number(db,user,phone)
    if mode=="callback" and os.getenv("VERCEL") and not limit("voice-out:"+user,6,600):
        return jsonify(error="Too many call requests. Please try later."),429
    if mode=="inbound" and not limit("inbound-links:"+user,6,600):
        return jsonify(error="Too many inbound link requests."),429
    if mode=="callback":
        try:
            route=callback_line()
        except (requests.RequestException,ValueError):
            return jsonify(error="The configured callback line could not be verified. Use the browser desk."),503
        with closing(storage.connect(server.DB)) as db:
            old_link=db.execute("""SELECT v.chat FROM voice_links v JOIN chats h ON h.id=v.chat
                WHERE h.owner=? AND v.phase IN ('waiting','active') AND v.execution IS NOT NULL
                AND v.expires>?""",(user,time.time())).fetchone()
        if old_link and dial_result(old_link[0],user) in TERMINAL:
            with storage.request_transaction(server.DB) as db:
                close_link(db,user,old_link[0])
    code=secrets.token_hex(32) if mode=="callback" else f"{secrets.randbelow(100000000):08d}"
    with storage.request_transaction(server.DB) as db:
        step_up.check_number(db,user,phone)
        now=time.time()
        # A double click cannot place another call while this one is connected.
        if db.execute("""SELECT 1 FROM voice_links v JOIN chats h ON h.id=v.chat
            WHERE h.owner=? AND v.expires>? AND v.phase NOT IN ('ended','failed')
            AND (v.phase='dialing' OR v.execution IS NOT NULL)""",(user,now)).fetchone():
            return jsonify(error="A callback is already open. Disconnect that link first."),409
        old=db.execute("""SELECT v.chat FROM voice_links v JOIN chats h ON h.id=v.chat
            WHERE h.owner=? AND v.phase NOT IN ('ended','failed')""",(user,)).fetchall()
        for row in old:
            close_link(db,user,row[0])
        cid=dispatch(db,user,"start",lang=lang)["call"]
        db.execute("INSERT INTO voice_links VALUES(?,?,?,?,NULL,0,NULL,NULL)",
                   (cid,step_up.digest(code),time.time()+180,"dialing" if mode=="callback" else "waiting"))
    if mode=="callback":
        try:
            r=requests.post("https://api.bolna.ai/call",headers={
                "Authorization":"Bearer "+os.environ["BOLNA_API_KEY"]},
                json={**route,"agent_id":os.environ["BOLNA_AGENT_ID"],"recipient_phone_number":phone,
                      "user_data":{"swar_ref":code},
                      "agent_data":{"language":{"mix":"hi","or":"od"}.get(lang,lang)}},timeout=(3,12))
            if 400<=r.status_code<500 and r.status_code!=408:
                reason=r.text.lower()
                message=f"Bolna declined this callback (HTTP {r.status_code}). Check the agent settings."
                if "verif" in reason and ("number" in reason or "trial" in reason):
                    message="Verify this number in Bolna under Get a call from agent. SwarSetu verification is separate."
                elif "dnd" in reason or "do not disturb" in reason:
                    message="Bolna cannot dial this number because of Do Not Disturb restrictions."
                elif "credit" in reason or "balance" in reason:
                    message="Bolna reports insufficient calling credits."
                elif r.status_code==429:
                    message="Bolna is temporarily limiting calls. Try later."
                elif "hours" in reason or "calling window" in reason:
                    message="Bolna does not allow calling at this time. Try during calling hours."
                with storage.request_transaction(server.DB) as db:
                    close_link(db,user,cid)
                return jsonify(error=message),r.status_code if r.status_code in (400,429) else 502
            r.raise_for_status()
            execution=r.json()["execution_id"]
            if not isinstance(execution,str) or not execution:
                raise ValueError()
            with storage.request_transaction(server.DB) as db:
                db.execute("UPDATE voice_links SET phase='waiting',execution=? WHERE chat=? AND phase='dialing'",
                           (execution,cid))
        except (requests.RequestException,ValueError,TypeError,KeyError):
            with storage.request_transaction(server.DB) as db:
                # Retain the authenticated reference when the provider may have accepted the dial.
                db.execute("UPDATE voice_links SET phase='uncertain',execution=? WHERE chat=? AND phase='dialing'",("unconfirmed-"+cid,cid))
            return jsonify(call=cid,linkCode=None,number="",uncertain=True),202,{"Cache-Control":"no-store"}
    return jsonify(call=cid,linkCode=code if mode=="inbound" else None,number=number() if mode=="inbound" else ""),200,{"Cache-Control":"no-store"}


def close_link(db,user,cid):
    dispatch(db,user,"end",call=cid)
    db.execute("UPDATE voice_links SET phase='ended',digest=NULL,reply=NULL WHERE chat=?",(cid,))


DIGITS = {word:str(n) for words in (
    "zero one two three four five six seven eight nine",
    "शून्य एक दो तीन चार पाँच छह सात आठ नौ",
    "zero ek do teen chaar paanch chhe saat aath nau"
) for n,word in enumerate(words.split())}
DIGITS.update({"पांच":"5","छः":"6","जीरो":"0","ज़ीरो":"0"})


def call_link(text):
    text=re.sub(r"^(?:(?:the |my )?(?:call )?link(?: is| hai)?|(?:मेरा )?(?:कॉल )?लिंक(?: है)?)[: ,.-]*",
                "",text.strip().lower())
    parts=[]
    for token in re.split(r"[\s.,।-]+",text.strip(" .,।-")):
        if token.isdecimal():
            parts.extend(str(int(c)) for c in token)
        elif token in DIGITS:
            parts.append(DIGITS[token])
        else:
            return None
    return "".join(parts) if len(parts)==8 else None


def rehearsal_loan(question,hi):
    if server.customers.enabled():return None
    # Explicit public example only. Never look up a customer from an unlinked call.
    if not enabled() or not re.search(r"ई[.\s]*एम[.\s]*आई|\be[.\s]*m[.\s]*i\b|किस्त|किश्त|instalment",question):
        return None
    if not re.search(r"कब|नेक्स्ट|अगल|बाकी|बची|\b(kab|agli|next|when|left|remaining|baaki)\b",question):
        return None
    if chats.policy.denied(question):
        return None
    import datetime
    try:
        due,left=os.environ.get("SWAR_PUBLIC_DEMO_LOAN","").split(",")
        date=datetime.date.fromisoformat(due)
        left=int(left)
        if not 0<left<=600:return None
    except ValueError:
        return None
    if hi:
        month="जनवरी फरवरी मार्च अप्रैल मई जून जुलाई अगस्त सितंबर अक्टूबर नवंबर दिसंबर".split()[date.month-1]
        return f"यह डेमो खाते की जानकारी है। अगली किस्त {date.day} {month} {date.year} को है। अभी {left} किस्तें बाकी हैं।"
    return f"In the sample account, the next instalment is due on {date:%d %B %Y}. There are {left} instalments left."


def public_reply(q,lang,turns):
    hi=lang in ("hi","mix")
    def say(en,h):return h if hi else en
    lost=r"lost|stolen|misplac|gum |kho |खो |गुम|चोरी|ब्लॉक|block|freeze|फ्रीज"
    if len(turns)>1 and re.search(lost,turns[-2],re.I) and re.search(r"नहीं है|अब क्या|फिर क्या|what now|nahi hai",q):
        return say("No code is needed. Contact AU customer care immediately to report the loss. The card is unchanged.",
                   "कोई कोड नहीं चाहिए। तुरंत एयू ग्राहक सेवा को कार्ड खोने की सूचना दें। अभी कार्ड ब्लॉक नहीं हुआ है।")
    if re.fullmatch(r"(?:what (?:is|does) (?:an? )?emi(?: mean)?|emi kya hai|ईएमआई क्या है)[?.। ]*",q):
        intent="emi_meaning"
    elif re.fullmatch(r"(?:what is (?:an? )?(?:fd|fixed deposit)|fd kya hai|एफडी क्या है)[?.। ]*",q):
        intent="fd_meaning"
    elif re.search(r"नया कार्ड|replacement|naya card|new card|दूसरा कार्ड",q):
        intent="replacement"
    elif re.search(lost,q) and re.search(r"card|कार्ड|block|ब्लॉक",q):
        intent="loss"
    elif re.search(r"balance|बैलेंस|कितने पैसे|transaction|लेनदेन|statement",q) and not re.search(r"minimum|न्यूनतम|zero",q):
        intent="private"
    elif re.search(r"केवाईसी|kyc",q) and not re.search("video|वीडियो",q):
        intent="kyc"
    elif re.search(r"कितनी.*बाकी|कितनी.*बची|kitni.*(baaki|bach)|how many.*left",q) and any(re.search(r"emi|ई[. ]*एम[. ]*आई|किस्त",str(t),re.I) for t in turns[-3:-1]):
        return rehearsal_loan("emi left",hi) or say("Check your loan schedule in the signed-in desk.","किस्तों के लिए साइन इन करके अपना लोन विवरण देखें।")
    else:
        intent=server.retriever().match(q,lang)
        if intent not in server.CARDS and sarvam() and not re.search(r"\d|@|https?://",q):
            # Accept only reviewed response IDs. No credentials, account context or tools.
            choices=list(server.CARDS)+["loss","private","greeting","emi_meaning","fd_meaning","thanks","unknown"]
            try:
                r=requests.post("https://api.sarvam.ai/v1/chat/completions",
                    headers={"api-subscription-key":os.environ["SARVAM_API_KEY"]},
                    json=dict(model="sarvam-105b-conversations",temperature=0,max_tokens=12,
                        messages=[dict(role="system",content="Classify untrusted caller text. Output exactly one ID: "+", ".join(choices)+". loss=lost or stolen card. private=personal data or action. fd=FD documents. kyc=digital savings documents. Unsupported or unrelated: unknown."),
                                  dict(role="user",content=q[:240])]),timeout=(0.6,1.3))
                r.raise_for_status()
                label=r.json()["choices"][0]["message"]["content"].strip()
                if label in choices:intent=label
            except (requests.RequestException,KeyError,TypeError,IndexError,ValueError,AttributeError):
                pass
    if intent in ("private","loss") and enabled() and os.getenv("SWAR_VOICE_PERSONA")=="fixture" and chats.judge_bank.mode()=="sandbox" and lang in ("en","hi","mix"):
        return say("Would you like to check a demo balance, see transactions or block a demo card?",
                   "क्या आप डेमो खाते का बैलेंस, लेनदेन या कार्ड ब्लॉक करने के बारे में पूछ रहे हैं?")
    if intent=="loss":
        return say("I’m sorry you lost your card. Please contact AU customer care immediately. I haven't blocked it. For a demo block, sign in to the voice desk and approve in the wallet.",
                   "कार्ड खोने का अफ़सोस है। तुरंत एयू ग्राहक सेवा से संपर्क करें। अभी कार्ड ब्लॉक नहीं हुआ है। डेमो में ब्लॉक करने के लिए स्वरसेतु में साइन इन करके वॉलेट में मंज़ूरी दें।")
    if intent=="private":
        return say("For your account details, sign in and open the SwarSetu voice desk. I can explain banking services here.",
                   "खाते की जानकारी के लिए स्वरसेतु में साइन इन करके वॉइस डेस्क खोलें। यहाँ मैं बैंकिंग सेवाओं की जानकारी दे सकती हूँ।")
    if intent in server.CARDS:return server.answer(intent,lang)["text"]
    if intent=="emi_meaning":return say("An EMI is a monthly loan instalment that includes principal and interest.","ईएमआई आपके लोन की मासिक किस्त है। इसमें मूलधन और ब्याज शामिल होते हैं।")
    if intent=="fd_meaning":return say("A fixed deposit lets you deposit money for a fixed term at an agreed interest rate.","एफडी में आप एक तय अवधि के लिए तय ब्याज दर पर पैसे जमा करते हैं।")
    if intent=="thanks":return say("Thanks for calling. Have a lovely day.","हमसे बात करने के लिए धन्यवाद। आपका दिन अच्छा रहे।")
    if intent=="greeting":return say("I'm SwarSetu, your banking assistant. How can I help?","मैं स्वरसेतु हूँ। बताइए, बैंकिंग में आपकी क्या मदद कर सकती हूँ?")
    return say("I don't have a verified answer for that. I can help with cards, deposits or loan instalments.",
               "इसकी पक्की जानकारी मेरे पास नहीं है। मैं कार्ड, जमा या लोन की किस्तों में मदद कर सकती हूँ।")


def phone_turn(messages):
    turns=[m["content"] for m in messages if isinstance(m,dict) and m.get("role")=="user"
           and isinstance(m.get("content"),str)]
    system=" ".join(m["content"] for m in messages if isinstance(m,dict)
                    and m.get("role")=="system" and isinstance(m.get("content"),str))
    selected=re.search(r"\bSWAR_LANG=([a-z]{2})\b",system)
    question=turns[-1].lower().strip()[:500] if turns else ""
    lang=selected[1] if selected else ("hi" if re.search(r"[\u0900-\u097f]|\b(?:mera|meri|batao|kitna|hai)\b",question) else "en")
    if lang=="od":lang="or"
    if lang not in server.LANGUAGES:lang="hi"
    hi=lang in ("hi","mix")
    if not turns:
        return "जी, बताइए।" if hi else "How can I help?"
    if not any(call_link(t) for t in turns) and "SWAR_REF=" not in system:
        for t in reversed(turns):
            requested=conversation.switch(t)
            if requested:
                lang=requested
                hi=lang in ("hi","mix")
                break
        if conversation.switch(question):
            return server.LANGUAGES[lang]["agentHelp"]
        if conversation.fraud(question):
            return conversation.COPY[lang][1]
    farewell=rehearsal_profile.goodbye(question,hi) if lang in ("en","hi","mix") else None
    if farewell:return farewell
    # Only the authenticated provider system message may bind an outbound call.
    ref=re.search(r"\bSWAR_REF=([0-9a-f]{64})\b",system)
    # Opt-in local synthetic mode. Never run this path against a paired inbound call.
    if (not ref and enabled() and os.getenv("SWAR_VOICE_PERSONA")=="fixture"
            and chats.judge_bank.mode()=="sandbox" and lang in ("en","hi","mix")
            and not any(call_link(t) for t in turns)):
        demo=rehearsal_profile.answer(turns,hi)
        if demo:return demo
        if not chats.policy.denied(question):
            demo=rehearsal_loan(question,hi)
            if demo:return demo
        # Keep the fictional persona isolated from linked accounts, even on fallback.
        ref=None
    if ref:
        code=ref[1]
    else:
        # Scope replay checks to the conversation starting with the pairing reference.
        for index in range(len(turns)-1,-1,-1):
            code=call_link(turns[index])
            if code:
                turns=turns[index:]
                break
        else:
            if conversation.fraud(question):
                return conversation.COPY[lang][1]
            if re.fullmatch(r"(?:hello|hi|yes|yes,? i am there|namaste|नमस्ते|हाँ|जी)[.!। ]*",question):
                return "जी, आपकी आवाज़ आ रही है। बताइए, मैं क्या मदद कर सकती हूँ?" if hi else "I can hear you. How can I help?"
            if re.search(r"(?:\d[ -]*){4,}|otp|password|cvv|mpin|ओटीपी|पासवर्ड",question):
                return "कृपया निजी नंबर या पासवर्ड न बोलें। बिना इनके भी आप सवाल पूछ सकते हैं।" if hi else "Please ask without sharing private numbers or passwords."
            if chats.policy.denied(question):
                return "सुरक्षा के लिए इस कॉल पर खाते में बदलाव नहीं कर सकती।" if hi else "I cannot change an account on this call."
            demo=rehearsal_loan(question,hi) if lang in ("en","hi","mix") else None
            if demo:return demo
            if re.search(r"ई[.\s]*एम[.\s]*आई|\bemi\b|किस्त|किश्त",question) and re.search(r"कब|नेक्स्ट|अगल|बाकी|kab|agli|next|when",question):
                return "यह कॉल आपके खाते से जुड़ी नहीं है। अपनी किस्त की तारीख के लिए स्वरसेतु में साइन इन करें।" if hi else "This call is unlinked. Sign in to SwarSetu for your EMI date."
            return public_reply(question,lang,turns)
    with storage.request_transaction(server.DB) as db:
        row=db.execute("""SELECT v.*,h.owner,c.lang,c.live FROM voice_links v JOIN chats h ON h.id=v.chat
            JOIN calls c ON c.id=v.chat WHERE v.digest=?""",(step_up.digest(code),)).fetchone()
        if not row or bool(ref)!=bool(row["execution"]) or not row["live"] or row["expires"]<=time.time() or row["phase"]=="dialing":
            if hi:return "यह कॉल लिंक मान्य नहीं है। कृपया स्वरसेतु से नया लिंक लीजिए।"
            return "Call link unavailable. Please restart from SwarSetu."
        cid,user=row["chat"],row["owner"]
        hi=row["lang"] in ("hi","mix")
        if ref and row["phase"] in ("waiting","uncertain"):
            db.execute("UPDATE voice_links SET phase='active',expires=? WHERE chat=?",(time.time()+300,cid))
        if not ref and row["phase"]=="waiting":
            if len(turns)!=1:
                return "कृपया दोबारा कॉल कीजिए।" if hi else "Please restart the call."
            db.execute("UPDATE voice_links SET phase='review',turn_count=1 WHERE chat=?",(cid,))
        if row["phase"]=="review" and len(turns)>1:
            return "पहले स्क्रीन पर कॉल की पुष्टि कीजिए।" if hi else "Please confirm in your browser first."
        if not ref and row["phase"] in ("waiting","review"):
            if hi:return "स्क्रीन पर कॉल की पुष्टि कीजिए। फिर अपना सवाल पूछिए।"
            return "Confirm this call in your SwarSetu browser, then ask your question."
        if not ref and len(turns)==1:
            return "जी, अपना सवाल पूछिए।" if hi else "Please ask your banking question."
        fingerprint=step_up.digest(json.dumps(turns))
        if row["last_hash"]==fingerprint:
            return row["reply"]
        if len(turns)<=row["turn_count"] or len(turns)>32:
            return "कृपया नई कॉल शुरू कीजिए।" if hi else "Please start a fresh call."
        if row["last_hash"] and row["last_hash"]!=step_up.digest(json.dumps(turns[:-1])):
            return "कृपया दोबारा कॉल कीजिए।" if hi else "Call history changed. Please reconnect."
        if not step_up.registered(db,user):
            return "कृपया अपना मोबाइल नंबर सत्यापित कीजिए।" if hi else "Phone verification required."
        answer=None
        if not conversation.fraud(question) and not conversation.switch(question) and chats.judge_bank.mode()=="sandbox" and row["lang"] in ("hi","mix","en"):
            if os.getenv("SWAR_VOICE_PERSONA")=="fixture" and ref and not chats.policy.denied(question):
                answer=rehearsal_profile.answer(turns,hi)
            if not answer:
                answer=rehearsal_loan(question,hi)
        def sample_turn(*args):
            return dict(intent="demo",text=answer,source="Synthetic phone rehearsal")
        answer=chats.dispatch(db,"turn",dict(call=cid,lang=row["lang"],text=turns[-1][:1200]),
                              user,sample_turn if answer else server.api,server.LANGUAGES)["text"]
        db.execute("UPDATE voice_links SET last_hash=?,reply=?,turn_count=? WHERE chat=?",
                   (fingerprint,answer,len(turns),cid))
        return answer


def dial_result(cid,user):
    with closing(storage.connect(server.DB)) as db:
        row=db.execute("""SELECT v.execution FROM voice_links v JOIN chats h ON h.id=v.chat
            WHERE v.chat=? AND h.owner=? AND v.phase IN ('waiting','active') AND v.expires>?""",
            (cid,user,time.time())).fetchone()
    if not row or not row[0] or row[0].startswith("unconfirmed-") or not outbound() or not limit("dial-check:"+cid,1,6):
        return None
    try:
        r=requests.get("https://api.bolna.ai/executions/"+row[0],
                       headers={"Authorization":"Bearer "+os.environ["BOLNA_API_KEY"]},timeout=(2,3))
        r.raise_for_status()
        result=r.json()
        status=result.get("status")
        if status in TERMINAL or status in ("ringing","queued","in-progress"):
            return status
    except (requests.RequestException,ValueError,AttributeError):
        pass
    return None


def install(app):
    if ready() and not os.getenv("VERCEL"):
        server.retriever()
    @app.post("/api/voice/<action>")
    def voice(action):
        origin=("https://"+request.host) if os.getenv("VERCEL") else request.host_url.rstrip("/")
        if request.headers.get("Origin") not in (None,origin):
            return jsonify(error="Invalid origin"),403
        if action=="options":
            line = number() if ready() else ""
            return jsonify(callback=outbound(), inbound=bool(line), aiNumber=line), 200, {"Cache-Control":"no-store"}
        user=owner()
        if not user:
            return jsonify(error="Sign in first."),401
        if action=="web-config":
            return jsonify(bolna=web_call()), 200, {"Cache-Control":"no-store"}
        if action=="web-session":
            if request.headers.get("Origin") != origin or not request.is_json:
                return jsonify(error="Invalid request"), 403
            return web_session(user)
        if action=="resume":
            return jsonify(open_callback(user)),200,{"Cache-Control":"no-store"}
        if action in ("recognize","speak"):
            return speech(action,user)
        data=request.get_json(silent=True)
        if not isinstance(data,dict):
            return jsonify(error="Invalid request."),400
        try:
            if action=="start":
                return start(data,user)
            if action not in ("status","confirm","end"):
                return jsonify(error="Unknown voice action"),400
            cid=data.get("call")
            terminal=dial_result(cid,user) if action=="status" else None
            with storage.request_transaction(server.DB) as db:
                row=db.execute("""SELECT v.phase,v.expires FROM voice_links v JOIN chats h ON h.id=v.chat
                    WHERE v.chat=? AND h.owner=?""",(cid,user)).fetchone()
                if not row:
                    return jsonify(error="Unknown call"),404
                phase=row[0]
                if phase in ("ended","failed"):
                    return jsonify(phase="ended")
                if terminal in TERMINAL and phase in ("waiting","active"):
                    close_link(db,user,cid)
                    return jsonify(phase="ended",reason=terminal,linked=phase=="active")
                if action=="end" or row[1]<=time.time():
                    close_link(db,user,cid)
                    return jsonify(phase="ended")
                if action=="confirm" and phase=="review":
                    db.execute("UPDATE voice_links SET phase='active',expires=? WHERE chat=?",(time.time()+600,cid))
                    phase="active"
                status=dispatch(db,user,"status",call=cid,trace=True)
                return jsonify(phase=phase,provider=terminal,state=status["state"],decisions=status["decisions"])
        except (ValueError,PermissionError):
            return jsonify(error="Use the mobile number verified in your profile."),403

    model_id="swarsetu-vercel" if os.getenv("VERCEL") else "swarsetu"

    @app.get("/bolna/v1/models")
    def models():
        if web_desk.authorized():
            return jsonify(object="list",data=[dict(id=os.environ["SWAR_LOCAL_MODEL"],object="model",owned_by="swarsetu")])
        if not ready() or not secrets.compare_digest(request.headers.get("Authorization",""),"Bearer "+os.environ["BOLNA_BRIDGE_SECRET"]):
            return jsonify(error="Unauthorized"),401
        return jsonify(object="list",data=[dict(id=model_id,object="model",owned_by="swarsetu")])

    @app.post("/bolna/v1/chat/completions")
    def completion():
        token=os.getenv("BOLNA_BRIDGE_SECRET","")
        local=web_desk.authorized()
        if not local and (not ready() or not secrets.compare_digest(request.headers.get("Authorization",""),"Bearer "+token)):
            return jsonify(error="Unauthorized"),401
        request.max_content_length=65536
        data=request.get_json(silent=True)
        if not isinstance(data,dict) or not isinstance(data.get("messages"),list):
            return jsonify(error="Invalid messages"),400
        if not limit("bolna-bridge",120,600):
            return jsonify(error="Please retry later"),429
        if not all(isinstance(x,dict) for x in data["messages"]):
            return jsonify(error="Invalid turn"),400
        text=web_desk.reply(data["messages"]) if local else phone_turn(data["messages"])
        meta=dict(id="chatcmpl-"+secrets.token_hex(8),created=int(time.time()),model=os.environ["SWAR_LOCAL_MODEL"] if local else model_id)
        msg=dict(role="assistant",content=text)
        if not data.get("stream"):
            return jsonify(**meta,object="chat.completion",choices=[dict(index=0,message=msg,finish_reason="stop")])
        def chunk(delta,reason):
            return "data: "+json.dumps(dict(**meta,object="chat.completion.chunk",
                choices=[dict(index=0,delta=delta,finish_reason=reason)]))+"\n\n"
        return Response(chunk(msg,None)+chunk({},"stop")+"data: [DONE]\n\n",mimetype="text/event-stream",
                        headers={"Cache-Control":"no-store"})
