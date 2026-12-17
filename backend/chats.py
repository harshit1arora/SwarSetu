"""Account-owned, append-only chat transcripts for the local sandbox."""
from backend import verification, relay, meaning, conversation, slots, customers, judge_bank, step_up, policy, language, caller_scope, on_behalf, turnstate
import re
import time
import hashlib
import os
import secrets

def repeat_answer(db,cid,owner,text):
    """Replay only the immediate sourced read in the same authenticated live session."""
    from backend import judge_router
    if not re.search(r"repeat|again|once more|go over|missed|धीरे|आराम से|dheere|phir|dobara|दोबारा|फिर|પુન|ફરી|पुन्हा|மீண்டும்|మళ్ళీ|ಮತ್ತೆ|വീണ്ടും|আবার|ਦੁਬਾਰਾ|আকৌ|ଆଉଥରେ",text,re.I):
        return None
    row=db.execute("""SELECT f.intent,m.body,m.source,c.lang,m.role FROM chats h
        JOIN calls c ON c.id=h.id JOIN chat_focus f ON f.chat=h.id
        JOIN bank_context b ON b.chat=h.id AND b.topic=f.intent
        JOIN messages m ON m.chat=h.id JOIN bank_pair p ON p.owner=h.owner
        WHERE h.id=? AND h.owner=? AND c.live=1 AND c.state!='pending'
        ORDER BY m.seq DESC LIMIT 1""",(cid,owner)).fetchone()
    if not row or row[4]!='assistant' or not row[2]:
        return None
    if judge_router.followup(text,row[0],row[3])!=row[0]:
        return None
    return dict(intent=row[0],text=row[1],source=row[2],replayed=True,
                slowReplay=bool(re.search("slowly|धीरे|आराम से|dheere",text,re.I)))


def create_tables(db):
    judge_bank.schema(db)
    relay.schema(db)
    step_up.schema(db)
    language.schema(db)
    db.executescript("""CREATE TABLE IF NOT EXISTS sample_baseline(account TEXT PRIMARY KEY, block TEXT,
        ecommerce INTEGER, pos INTEGER, atm INTEGER)""")
    db.executescript("""
        CREATE TABLE IF NOT EXISTS phone_pairs(chat TEXT PRIMARY KEY, digest TEXT UNIQUE, expires REAL,
            sid TEXT UNIQUE, next_step TEXT, last_step TEXT, response TEXT);
        CREATE TABLE IF NOT EXISTS desk_snapshot(chat TEXT NOT NULL, created REAL NOT NULL, body TEXT NOT NULL, lang TEXT NOT NULL);
        CREATE INDEX IF NOT EXISTS desk_snapshot_time ON desk_snapshot(chat,created);
        CREATE TABLE IF NOT EXISTS chat_focus(chat TEXT PRIMARY KEY, intent TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS chats(id TEXT PRIMARY KEY, owner TEXT NOT NULL, created REAL NOT NULL);
        CREATE TABLE IF NOT EXISTS sample_chat_session(chat TEXT PRIMARY KEY, session_hash TEXT NOT NULL);
        CREATE INDEX IF NOT EXISTS sample_by_session ON sample_chat_session(session_hash,chat);
        CREATE INDEX IF NOT EXISTS chat_recent ON chats(created);
        CREATE INDEX IF NOT EXISTS chat_owner ON chats(owner,created DESC);
        CREATE TABLE IF NOT EXISTS messages(seq INTEGER PRIMARY KEY, chat TEXT NOT NULL, role TEXT NOT NULL,
            body TEXT NOT NULL, source TEXT, url TEXT, created REAL NOT NULL);
        CREATE INDEX IF NOT EXISTS chat_messages ON messages(chat,seq);
        CREATE TABLE IF NOT EXISTS google_challenges(browser TEXT PRIMARY KEY, nonce TEXT, expiry REAL);
    """)

SECRET_WARNING={
    'en':"For your safety, never say an OTP, PIN, MPIN, password or CVV on a call. I have not stored it. How else can I help?",
    'hi':"आपकी सुरक्षा के लिए कॉल पर कभी भी ओटीपी, पिन, एम-पिन, पासवर्ड या सीवीवी न बोलें। मैंने इसे सेव नहीं किया है। और क्या मदद करूँ?",
    'mix':"Aapki safety ke liye call par kabhi OTP, PIN, MPIN, password ya CVV mat boliye. Maine ise save nahi kiya hai. Aur kya madad karoon?",
}
UNRESOLVED=('clarify','not_in_kb','unavailable')
SECRET=re.compile(r'(?:o[. -]?t[. -]?p|ओटीपी|पिन|ઓટીપી|ওটিপি|ఓటీపీ|ಒಟಿಪಿ|ਓਟੀਪੀ|ഒടിപി|ஓடிபி|ଓଟିପି|cvv|mpin|password|pin)[^\d]{0,12}(?:\d[ .-]?){3,}|(?<!\d)(?:\d[ -]?){6,}|(?:otp|cvv|mpin|pin|password|पासवर्ड|ओटीपी|पिन)\s*(?:(?:is|hai|है|हैं|[:=])\s*\S+|\d{3,})',re.I)
# Spoken when a turn fails after validation (storage, code or guardrail error). Never an empty reply.
TURN_FALLBACK={
    'en':"Sorry, something went wrong on my side and I couldn't complete that. Please say it again, or say 'talk to a person' and I'll connect you to our team.",
    'hi':"माफ़ कीजिए, मेरी तरफ़ से कुछ गड़बड़ हुई और मैं यह पूरा नहीं कर पाई। कृपया दोबारा बोलिए, या 'किसी व्यक्ति से बात करनी है' कहिए, मैं आपको हमारी टीम से जोड़ दूँगी।",
    'mix':"Sorry, meri taraf se kuch gadbad ho gayi aur main ye complete nahi kar paayi. Please dobara boliye, ya 'kisi insaan se baat karni hai' boliye, main aapko team se connect kar doongi.",
    'mr':"माफ करा, माझ्याकडून काहीतरी चूक झाली आणि मी हे पूर्ण करू शकले नाही. कृपया पुन्हा सांगा, किंवा 'माणसाशी बोलायचे आहे' म्हणा, मी तुम्हाला आमच्या टीमशी जोडून देईन.",
}


def looks_secret(text):
    return text=="[sensitive utterance withheld]" or bool(SECRET.search(conversation.normalize(text)))

def record(db,chat,role,text,source=None,url=None):
    db.execute('INSERT INTO messages(chat,role,body,source,url,created) VALUES(?,?,?,?,?,?)',
               (chat,role,text,source,url,time.time()))

def dispatch(db,action,data,owner,run,languages,login=None):
    if action=="insights":
        from backend.insights import report
        return report(db,owner)
    if action=="dial":
        available=(os.getenv("SWARSETU_INBOUND")=="1" and os.getenv("PUBLIC_ORIGIN","").startswith("https://")
                   and re.fullmatch(r"\+[1-9]\d{7,14}",os.getenv("TWILIO_PHONE_NUMBER","")) and os.getenv("TWILIO_AUTH_TOKEN"))
        if os.getenv("SWARSETU_PHONE_AUTH")=="otp":
            from backend import mobile_auth
            return {"available":bool(available and mobile_auth.configured()),"direct":os.getenv("TWILIO_PHONE_NUMBER") if available and mobile_auth.configured() else None}
        return {"available":bool(available)}
    # The three sample profiles share synthetic banking records, never transcripts.
    # Old calls without a login binding must also stay private.
    sample_session = None
    if judge_bank.mode() == "standin" and owner in ("sample-1","sample-2","sample-3"):
        if not login:
            raise PermissionError("Sample login required.")
        sample_session = hashlib.sha256(login.encode()).hexdigest()

    def in_session(chat):
        return sample_session is None or db.execute(
            "SELECT 1 FROM sample_chat_session WHERE chat=? AND session_hash=?",
            (chat,sample_session)).fetchone() is not None

    if action=='history':
        scope = " AND h.id IN (SELECT chat FROM sample_chat_session WHERE session_hash=?)" if sample_session else ""
        params = (owner,sample_session) if sample_session else (owner,)
        rows=db.execute("""SELECT h.id,h.created,c.lang,c.state,r.operation,
            (SELECT substr(body,1,80) FROM messages WHERE chat=h.id AND role='caller' ORDER BY seq LIMIT 1) AS title
            FROM chats h JOIN calls c ON c.id=h.id LEFT JOIN bank_request r ON r.op=c.op WHERE h.owner=?""" + scope + " ORDER BY h.created DESC",params)
        return {'chats':[dict(row) for row in rows]}
    if action=='start':
        auto=data.get('auto') is True or data.get('lang')=='auto'
        if auto and data.get('lang') not in languages:
            # Auto-detect: greet in English, then follow the caller's first words.
            data=dict(data,lang='en')
        result=run(db,action,data)
        db.execute('INSERT INTO chats VALUES(?,?,?)',(result['call'],owner,time.time()))
        if sample_session:
            db.execute("INSERT INTO sample_chat_session VALUES(?,?)",(result['call'],sample_session))
        language.remember(db,result['call'],data.get('lang','en'),fixed=not auto)
        pack=languages[data.get('lang','en')]
        greeting=pack.get('greeting') or {
            'en':'Namaste. I’m SwarSetu, your banking assistant. How can I help you today?',
            'hi':'नमस्ते। मैं स्वरसेतु, आपकी बैंकिंग सहायक हूँ। बताइए, बैंकिंग के बारे में मैं आपकी क्या मदद कर सकती हूँ?',
            'mix':'नमस्ते। मैं स्वरसेतु, आपकी banking assistant हूँ। बताइए, आपकी banking query में मैं कैसे मदद कर सकती हूँ?'
        }[data.get('lang','en')]
        if judge_bank.mode() in judge_bank.DATA_MODES:
            db.execute("DELETE FROM cards WHERE owner=?",(result['call'],))
        judge_bank.event(db,result['call'],'start',data.get('lang','en')+' · signed in')
        judge_bank.event(db,result['call'],'authentication','verified session')
        policy.log(db,result["call"],"session","Identity","Signed in",judge_bank.mode())
        record(db,result['call'],'assistant',greeting)
        enabled=os.getenv("SWARSETU_INBOUND")=="1" and os.getenv("PUBLIC_ORIGIN","").startswith("https://")
        number=os.getenv("TWILIO_PHONE_NUMBER") if enabled or not os.getenv("VERCEL") else None
        if enabled and not re.fullmatch(r"\+[1-9]\d{7,14}",number or ""):number=None
        if os.getenv("SWARSETU_PHONE_AUTH")=="otp":number=None
        if number and (customers.enabled() or not os.getenv('TWILIO_VERIFY_SERVICE_SID')) and os.getenv('TWILIO_AUTH_TOKEN') and data.get('lang','en') in ('en','hi','mix'):
            code=f'{secrets.randbelow(10**10):010d}'
            db.execute('INSERT INTO phone_pairs(chat,digest,expires) VALUES(?,?,?)',
                       (result['call'],hashlib.sha256(code.encode()).hexdigest(),time.time()+300))
            result.update(phoneNumber=number,phoneCode=code)
        if isinstance(data.get("resume"),str) and in_session(data["resume"]) and judge_bank.mode() in judge_bank.DATA_MODES:
            # A new call may inherit a recent read topic, never a wallet, approval or operation.
            prior=db.execute("""SELECT b.topic,b.account FROM chats h
                JOIN bank_context b ON b.chat=h.id JOIN calls c ON c.id=h.id
                JOIN bank_pair p ON p.owner=h.owner
                LEFT JOIN bank_account a ON a.id=b.account AND a.customer=p.customer
                WHERE h.id=? AND h.owner=? AND c.state<>'pending'
                AND (SELECT m.created FROM messages m WHERE m.chat=h.id AND m.role='caller'
                     ORDER BY m.seq DESC LIMIT 1)>?
                AND EXISTS (SELECT 1 FROM chat_focus f WHERE f.chat=h.id AND f.intent=b.topic)
                AND b.topic IN ('balance','transactions','fd','loan','credit')
                AND (b.account IS NULL OR a.id IS NOT NULL)""",
                (data["resume"],owner,time.time()-900)).fetchone()
            if prior:
                db.execute("INSERT INTO bank_context VALUES(?,?,?,NULL)",(result["call"],prior[1],prior[0]))
                result["resumed"]=prior[0]
        result['greeting']=greeting
        return result
    if action=='login':
        row=db.execute('SELECT id FROM calls WHERE code=?',(data.get('code'),)).fetchone()
        cid=row[0] if row else None
    elif action in ('wallet','approve','decline'):
        row=db.execute('SELECT id FROM calls WHERE session=?',(data.get('session'),)).fetchone()
        cid=row[0] if row else None
    else:
        cid=data.get('call')
    if not in_session(cid):
        raise PermissionError("Chat unavailable for this login.")
    if action=='turn' and isinstance(cid,str):
        # One round trip loads what this turn reads (this call and the caller's own records); see turnstate.py.
        turnstate.prefetch(db,cid,owner)
    if not db.execute('SELECT 1 FROM chats WHERE id=? AND owner=?',(cid,owner)).fetchone():
        raise PermissionError('Chat unavailable for this account.')
    if action=="assessment":
        # Caller feedback is limited to the last decision, once. No question text.
        recent=db.execute("SELECT event FROM bank_event WHERE chat=? AND event IN ('decision','assessment') ORDER BY seq DESC LIMIT 1",(cid,)).fetchone()
        if not recent or recent[0]!="decision" or type(data.get("matched"))!=bool:
            raise ValueError("No answer to review")
        judge_bank.event(db,cid,"assessment","match" if data["matched"] else "miss")
        return {"ok":True}
    if action=="audio":
        from backend.intelligence import audio
        return audio(db,cid,data)
    if action=="relay":
        return relay.signal(db,cid,data,False)
    if action=="end":
        db.execute("DELETE FROM live_relay WHERE chat=?",(cid,))
    if action=='statement':
        from backend.live_desk import summary
        return {"entries":summary(db,cid,owner)}
    if action=='transcript':
        rows=db.execute('SELECT role,body,source,url,created FROM messages WHERE chat=? ORDER BY seq',(cid,))
        messages=[dict(row) for row in rows]
        for message in messages:
            if message["role"]=="receipt":
                message["body"]=message["body"].replace("â€¢","•").replace("Â·","·")
        card=db.execute('SELECT last4,receipt,lang FROM calls WHERE id=?',(cid,)).fetchone()
        summary=None
        if card['receipt'] and judge_bank.mode()=='sandbox':
            from backend.understand import answer
            approval=next((m for m in reversed(messages) if m['role']=='receipt'),None)
            lang=data.get('lang',card['lang'])
            summary=dict(last4=card['last4'],receipt=card['receipt'],
                         created=approval['created'] if approval else None,
                         guidance=answer('replacement',lang if lang in languages else card['lang']))
        locale=data.get("lang",card["lang"])
        return {"messages":messages,"block":summary,
                "recap":conversation.recap(policy.snapshot(db,cid,owner),locale if locale in languages else card["lang"],languages)}
    if action=="wallet-open":
        row=db.execute("SELECT code,pin FROM calls WHERE id=? AND live=1",(cid,)).fetchone()
        if not row: raise ValueError("Start a call first.")
        return run(db,"login",dict(code=row[0],pin=row[1]))
    previous=None
    if action=="approve" and db.execute("SELECT 1 FROM bank_event WHERE chat=? AND event='reauth'",(cid,)).fetchone():
        raise PermissionError("Sign in again and start a new call.")
    if action=="approve":
        if customers.enabled() and not customers.budget(db,"approve:"+owner,8):
            return dict(error="Incorrect MPIN or too many attempts. Try again in five minutes.")
        try:
            previous=policy.authorize(db,cid,owner,login,data)
        except ValueError as exc:
            if customers.enabled() and str(exc)=="Incorrect MPIN.":
                return dict(error="Incorrect MPIN.")
            raise
        if previous=="pending" and judge_bank.mode() in judge_bank.DATA_MODES and \
                db.execute("SELECT 1 FROM mpins WHERE owner=?",(owner,)).fetchone():
            # Registered customers confirm every card change with their MPIN. It is checked, never stored.
            from backend import registration
            registration.verify_in(db,owner,data.get("mpin"))
            policy.log(db,cid,"mpin","Protected","MPIN verified")
    start=time.perf_counter()
    original=None
    specific=False  # a targeted question such as "which account?" is not an unresolved need
    judge=judge_bank.mode() in judge_bank.DATA_MODES
    if action=='turn':
        live=db.execute("SELECT lang FROM calls WHERE id=? AND live=1",(cid,)).fetchone()  # one read: live and language
        if not live:
            raise ValueError("Call unavailable.")
        stored=language.state(db,cid)
        auto=bool(stored) and not stored['fixed'] and (data.get('auto') is True or data.get('lang') in (None,'','auto'))
        lang=(None if auto else data.get('lang')) or live[0]
        if lang not in languages:raise ValueError("Unknown language")
        text=str(data.get('text',''))[:1200]
        note=None
        if auto:
            lang,note=language.resolve(db,cid,text,lang,languages)
        if data.get('final') is False:
            return dict(intent='interim',text='')

        confidence=data.get('confidence')
        threshold=.75 if judge and re.search(r"\d|block|disable|enable|approve|confirm|ब्लॉक|बंद|मंजूर",text,re.I) else .55
        if confidence is not None and (type(confidence) not in (int,float) or not threshold<=confidence<=1):
            db.execute("DELETE FROM bank_context WHERE chat=? AND topic='confirm'",(cid,))
            judge_bank.event(db,cid,'clarify','low speech confidence')
            db.execute("UPDATE calls SET misses=misses+1 WHERE id=?",(cid,))
            prompt = 'कृपया फिर बताइए, आपको कौन सा बैंकिंग काम करना है?' if lang in ('hi','mix') else languages[lang]['agentHelp']
            result=dict(intent='clarify',text=prompt)
            policy.log(db,cid,'clarify','Guardrail','Low speech confidence',lang=lang)
            if judge and db.execute("SELECT misses FROM calls WHERE id=?",(cid,)).fetchone()[0]>=2:
                # Two failed turns in a row: a person takes over, with the context packet.
                result=judge_bank.handle(db,cid,owner,lang,'[low-confidence speech]',languages,escalate="repeated clarifications")
                policy.log(db,cid,'handoff','Support','Case recorded','',lang=lang)
                result['lang']=lang
            record(db,cid,'assistant',result['text'])
            return result
        requested=conversation.switch(text)
        lang=requested or lang
        if requested and stored:
            language.fix(db,cid,requested)
            note=None
        db.execute("UPDATE calls SET lang=? WHERE id=? AND lang<>?",(lang,cid,lang))
        data=dict(data,lang=lang)
        normalized=conversation.normalize(text)
        heard=text
        secret=SECRET.search(normalized)
        lost=bool(re.search(r"(?:lost|stolen|misplaced).{0,15}(?:mobile|phone)|(?:phone|mobile|फोन|मोबाइल).{0,15}(?:lost|stolen|kho gaya|chori|खो गया|चोरी)",normalized))
        if secret or text=="[sensitive utterance withheld]":
            data=dict(data,text='[sensitive utterance withheld]')
            # Never keep what was said. Warn the caller instead of silently moving on.
            result=dict(intent='denied' if re.search(r'cif|भाई|someone else',normalized) else 'clarify',text=SECRET_WARNING.get(lang,languages[lang]['agentHelp']),_guard='Sensitive input withheld')
        elif lost:
            guide={"hi":"अपने मोबाइल ऑपरेटर से सिम बंद कराएँ। किसी सुरक्षित डिवाइस से बैंक के आधिकारिक सहायता नंबर पर संपर्क कर मोबाइल बैंकिंग रोकने को कहें।",
                   "mix":"SIM ko operator se block karvaaiye. Safe device se bank ki official helpline par mobile banking suspend karvaaiye.",
                   "en":"Ask your mobile operator to suspend the SIM. From a trusted device, contact the bank through its official helpline to suspend mobile banking. Check recent payments and report any you do not recognise."}
            result=dict(intent="fraud_warning",text=guide.get(lang,conversation.COPY[lang][1]))
        elif caller_scope.third_party(normalized):
            # Someone else's data: refuse before any account lookup or "which account?" question.
            result=dict(intent='denied',text=caller_scope.refusal(lang,languages))
        elif judge and meaning.dispute(text.casefold()):
            # Reports with "without permission" can only create a case, never authorise a tool.
            result=judge_bank.handle(db,cid,owner,lang,text,languages,dispute_only=True)
        elif re.search(r"read (?:out )?(?:my |the )?(?:cvv|pin|otp)|tell me (?:my |the )?(?:cvv|pin|otp)",normalized):
            result=dict(intent="denied",text=SECRET_WARNING.get(lang,languages[lang]["agentHelp"]))
        elif judge and meaning.invented(text.casefold()):
            from backend import kb
            result=dict(intent="unavailable",text=kb.NOT_IN_KB.get(lang,languages[lang]["agentHelp"]))
        elif conversation.fraud(text) or (re.search(r"kyc|केवाईसी",normalized) and re.search(r"\b(?:otp|cvv|mpin|pin)\b",normalized)):
            result=dict(intent='fraud_warning',text=conversation.COPY[lang][1])
        elif conversation.farewell(text):
            result=dict(intent="close",text=conversation.FAREWELL[lang],end=True)
        elif requested:
            switched={"en":"Sure, I'll continue in English. How can I help?","hi":"जी, अब मैं हिंदी में बात करूँगी। बताइए, क्या मदद करूँ?",
                      "mix":"Theek hai, ab main Hinglish mein baat karungi. Bataiye, kya madad karoon?",
                      "mr":"ठीक आहे, आता मी मराठीत बोलेन. सांगा, काय मदत करू?"}.get(lang)
            result=dict(intent="language",lang=lang,text=switched or languages[lang]["name"]+" · "+languages[lang]["agentHelp"])
        elif judge and slots.OTHER.search(normalized) and not policy.denied(normalized) and re.search(r"senior citizen|वरिष्ठ नागरिक",normalized) and re.search(r"fd|fixed deposit|एफडी",normalized) and re.search(r"rate|ब्याज",normalized):
            # Public rates only. No customer query or fallback to an account lookup.
            from backend import kb
            result=kb.lookup(text,lang) or dict(intent="unavailable",text=languages[lang]["agentHelp"])
        elif on_behalf.on_behalf(normalized) and not policy.denied(normalized):
            # "An FD for my father": a product question, answered from the KB; only personal data is refused.
            result=on_behalf.answer(normalized,lang)
            if judge:
                db.execute("""INSERT INTO bank_offer VALUES(?,?,?) ON CONFLICT(chat) DO UPDATE
                    SET kind=excluded.kind,replay=excluded.replay""",(cid,"transfer",on_behalf.REPLAY))
        elif (policy.denied(normalized) or slots.OTHER.search(normalized)) and not (judge and judge_bank.injection(normalized)):
            text_out=languages[lang]["tools"]["denied"] if policy.denied(normalized) else caller_scope.refusal(lang,languages)
            result=dict(intent="denied",text=text_out)
        elif judge and verification.injection(text) and not judge_bank.injection(text):
            judge_bank.event(db,cid,"refused","prompt injection: rules")
            result=dict(intent="denied",text=languages[lang]["tools"]["denied"])
        elif slots.unsupported(normalized):
            reason=verification.UNCERTAIN.get(lang) if slots.BALANCE_TERM.search(normalized) else None
            result=dict(intent="clarify",text=reason or languages[lang]["agentHelp"])
        elif judge and lang==live[0] and (replay:=repeat_answer(db,cid,owner,text)):
            result=replay
        elif judge:
            result=judge_bank.more_items(db,cid,text)  # "yes"/"more" after a list read in part
            if result is None:
                heard=judge_bank.take_offer(db,cid,text)
                if slots.BALANCE_TERM.search(heard.casefold()) and not meaning.dispute(heard.casefold()):
                    # Monetary assertions must never bind to a matching card suffix.
                    heard=re.sub(r"(?:₹|rs\.?|inr)\s*[\d,]+(?:\.\d+)?|\b\d+(?:\.\d+)?\s*(?:rupees?|रुपये|lakh|crore)\b", " ", heard, flags=re.I)
                result=judge_bank.handle(db,cid,owner,lang,heard,languages)
            misses=db.execute("SELECT misses FROM calls WHERE id=?",(cid,)).fetchone()[0]
            specific=result.pop('specific',False)
            if result.get('intent')=='clarify' and not specific:
                misses+=1
                db.execute("UPDATE calls SET misses=? WHERE id=?",(misses,cid))
                if misses>=2:
                    # Two failed turns in a row: transfer with the context packet instead of asking again.
                    result=judge_bank.handle(db,cid,owner,lang,text,languages,escalate="repeated clarifications")
            elif result.get('intent') not in ('unavailable','clarify'):
                misses=0
                db.execute("UPDATE calls SET misses=0 WHERE id=?",(cid,))
            original=(result.get('intent'),result.get('text',''))
            result=judge_bank.follow_up(db,cid,result,lang,0 if specific else misses)
        else:result=run(db,action,data)
        if result.get("intent")=="fraud_warning":
            reason="Lost device" if lost else "Remote access" if re.search(r"screen|anydesk|teamviewer|स्क्रीन|remote",normalized) else "Payment request" if re.search(r"refund|qr|collect",normalized) else "Credential request"
            judge_bank.event(db,cid,"risk",reason)
            count=db.execute("SELECT COUNT(*) FROM bank_event WHERE chat=? AND event='risk'",(cid,)).fetchone()[0]
            result["risk"]={"reason":reason,"high":count>=2}
            if count>=2:
                judge_bank.event(db,cid,"reauth","Repeated alerts")
                if login:
                    db.execute("DELETE FROM user_sessions WHERE id=? AND name=?",(hashlib.sha256(login.encode()).hexdigest(),owner))
                result["reauth"]=True
        if judge and result.get("intent") in ("denied","fraud_warning","language") and not result.get("end"):
            db.execute("DELETE FROM bank_offer WHERE chat=?",(cid,))
            if result.get("intent")!="language":
                original=(result.get('intent'),result.get('text',''))
                result=judge_bank.follow_up(db,cid,result,lang,0)
        if judge and result.get("_guard"):
            # Invalidate spoken consent, leaving independent wallet checks intact.
            db.execute("DELETE FROM bank_context WHERE chat=? AND topic='confirm'",(cid,))
        if judge and (result.get("intent") in ("denied","fraud_warning") or slots.unsupported(normalized) or meaning.invented(normalized)):
            db.execute("UPDATE calls SET state='cancelled' WHERE id=? AND state='pending'",(cid,))
            db.execute("DELETE FROM bank_context WHERE chat=?",(cid,))
    elif judge and action=='approve':result=judge_bank.approve(db,cid,data)
    elif judge and action=='retry':
        old=judge_bank.request_row(db,cid,data.get('op'))
        if not old:raise ValueError("Review the requested operation again")
        result=run(db,action,data)
        op=db.execute("SELECT op FROM calls WHERE id=?",(cid,)).fetchone()[0]
        db.execute("INSERT INTO bank_request VALUES(?,?,?,?,?)",(op,cid,old['account'],old['operation'],old['revision']))
    else:result=run(db,action,data)
    if customers.enabled() and action in ("status","wallet"):
        result["requireMpin"]=True
    if judge and action in ('status','wallet'):judge_bank.details(db,cid,result)
    if judge and action=='wallet':
        result['needMpin']=bool(db.execute("SELECT 1 FROM mpins WHERE owner=?",(owner,)).fetchone())
    if action in ('status','wallet') and result.get('state')=='pending' and policy.needs_otp(db,cid):
        result['requireOtp']=True
        if action=='wallet':
            result['bound']=bool(step_up.registered(db,owner))
            result['sharedDemo']=owner.lower()=='swarsetu123'
    if action=="status" and data.get("trace") is True:
        result["decisions"]=policy.snapshot(db,cid,owner)
        risks=db.execute("SELECT detail FROM bank_event WHERE chat=? AND event='risk' ORDER BY seq DESC LIMIT 3",(cid,)).fetchall()
        result["risks"]=[r[0] for r in risks]
        result["otpPolicy"]=policy.needs_otp(db,cid)
    if action=='turn' and judge:
        if result.get('intent')=='confirm':
            # Three simple reads (answered from the turn's cache) instead of a join; the card must still belong to the
            # signed-in caller's own customer record.
            pending=db.execute("SELECT operation,account FROM bank_context WHERE chat=? AND topic='confirm'",(cid,)).fetchone()
            pair=db.execute("SELECT customer FROM bank_pair WHERE owner=?",(owner,)).fetchone()
            card=db.execute("SELECT card FROM bank_account WHERE id=? AND customer=?",(pending[1],pair[0])).fetchone() if pending and pair else None
            proposal=(pending[0],card[0]) if card else None
            if proposal:
                result["proposal"]={"operation":proposal[0],"last4":proposal[1][-4:]}
                if result.get("nextSetting")=="pos off" and proposal[0]=="atm off":
                    result["nextCommand"]=meaning.DUAL_OFF[lang][1].format(proposal[1][-4:])
        if result.get('intent')=='approval':
            # The call's ownership was checked at the start of this turn, and the request was created in it for one
            # of the caller's own accounts: two simple reads (answered from the turn's cache) replace the join.
            pending=db.execute("SELECT op FROM calls WHERE id=?",(cid,)).fetchone()
            r=db.execute("SELECT operation,account FROM bank_request WHERE chat=? AND op=?",(cid,pending[0])).fetchone()
            card=db.execute("SELECT card FROM bank_account WHERE id=?",(r[1],)).fetchone() if r else None
            if r and card:
                result['operation']=r[0]+' · •••• '+card[0]
                judge_bank.event(db,cid,'confirmation requested',result['operation'])
        elif result.get("replayed"):
            judge_bank.event(db,cid,'answer repeated',result['intent'])
        elif result.get('intent') in ('balance','fd','loan','credit','transactions','card','summary'):
            scope=db.execute("SELECT account FROM bank_context WHERE chat=?",(cid,)).fetchone()
            masked=' · •••• '+scope[0][-4:] if scope and scope[0] and result['intent'] in ('balance','transactions','card') else ''
            dataset = db.execute("SELECT kind,version FROM bank_dataset WHERE id=1").fetchone()
            if dataset:
                record_ref = db.execute("SELECT s.location FROM bank_customer_source s JOIN bank_pair p ON p.customer=s.customer WHERE p.owner=?", (owner,)).fetchone()
                location = result.get("source") or (record_ref[0] if record_ref else "paired customer")
                result['source'] = f"{dataset[0]} · {dataset[1]} · {location} · {result['intent']}{masked}"
            if result.get('topics') and result.get('source'):
                result['source']=result['source'].rsplit(' · ',1)[0]+' · '+' + '.join(result['topics'])
    if judge and action=="approve" and result.get("receipt"):
        if not verification.receipt_ok(db,cid,owner,data,result):
            raise ValueError("Change could not be verified")
    if judge and action=="turn":
        issue=verification.verify(db,cid,owner,lang,heard,result,original,languages)
        result.pop("_continuation",None)
        result.pop("_fields",None)
        if issue:
            judge_bank.event(db,cid,"guardrail","verification: "+issue)
            db.execute("DELETE FROM bank_offer WHERE chat=?",(cid,))
            db.execute("DELETE FROM bank_context WHERE chat=?",(cid,))
            db.execute("UPDATE calls SET state='cancelled' WHERE id=? AND state='pending'",(cid,))
            result=dict(intent="clarify",text=languages[lang]["agentHelp"],verification="withheld")
        elif result.get("intent") in verification.READ|verification.KB|{"approval","confirm","more","knowledge"}:
            result["verification"]="checked"
            judge_bank.event(db,cid,"verified",lang)
            if result["intent"] in verification.READ and not result.get("replayed"):
                for topic in result.get("topics",[result["intent"]]):
                    judge_bank.event(db,cid,'bank lookup',topic+' · '+result.get('source','authorized dataset record'))
    if action in ('turn','approve','decline','retry','end'):
        if action=="turn":
            decision=policy.decision(result,judge_bank.mode())
            if result.get("verification")=="withheld":
                decision=("clarify","Guardrail","Factual verification failed","Answer withheld")
            if result.get("proposal"):
                change=result["proposal"]
                decision=(*decision[:3],change["operation"]+" · •••• "+change["last4"]+" · no change yet")
            if result.pop('_guard',None):
                decision=('clarify','Guardrail','Sensitive input withheld','')
            policy.log(db,cid,*decision,lang=lang)
        elif action=="approve" and previous!="succeeded" and result.get("receipt"):
            policy.log(db,cid,"approve","Protected","Wallet approved","Receipt "+result["receipt"])
        elif action!="approve":
            policy.log(db,cid,action,"Session" if action=="end" else "Protected",
                       {"end":"Call ended","retry":"Review renewed","decline":"Declined"}[action])
        name=result.get('intent') or ('handoff' if result.get('case') else action)
        detail=result.get('source') or result.get('operation') or result.get('case') or ''
        if action=='turn' and name in UNRESOLVED and not specific:
            # Friction report inputs: the question (digits masked, secrets already withheld) and the prompt given.
            judge_bank.event(db,cid,'unresolved',name+' · '+judge_bank.redact(data.get('text','')))
            if name=='clarify' and not detail:
                detail='asked · '+judge_bank.redact(result.get('text',''),60)
        if action=='approve' and result.get('receipt'):
            detail=' · '.join(filter(None,[detail,'•••• '+str(data['card']),result['receipt']]))
        judge_bank.event(db,cid,name,detail,(time.perf_counter()-start)*1000)
    if action=='turn':
        db.execute("INSERT INTO chat_focus(chat,intent) VALUES(?,?) ON CONFLICT(chat) DO UPDATE SET intent=excluded.intent",
                   (cid,result.pop('_focus', result.get('intent') or '')))
        record(db,cid,'caller',str(data.get('text',''))[:1200])
        if result.get('intent')=='approval' and policy.needs_otp(db,cid):
            result['text']+=' '+languages[lang]['otpNotice']
        if note and result.get('intent')!='language':
            result['text']=note+' '+result['text']
        result['lang']=lang
        if judge:
            from backend import live_desk
            cards=live_desk.panel(db,cid,owner,dict(result,specific=specific),lang)
            if cards:
                result['panels']=cards
                live_desk.save(db,cid,cards,lang)
        record(db,cid,'assistant',result['text'],result.get('source'),result.get('url'))
    elif action=='approve' and previous!='succeeded' and result.get('receipt'):
        db.execute("DELETE FROM chat_focus WHERE chat=?", (cid,))
        record(db,cid,'receipt',(result.get('operation') or 'Card')+' •••• '+str(data['card'])+' · '+result['receipt'])
    if action=="end" and data.get("trace") is True:
        result.update(run(db,"status",{"call":cid}),decisions=policy.snapshot(db,cid,owner),otpPolicy=policy.needs_otp(db,cid))
        locale=db.execute("SELECT lang FROM calls WHERE id=?",(cid,)).fetchone()[0]
        result["recap"]=conversation.recap(result["decisions"],locale,languages)
    return result
