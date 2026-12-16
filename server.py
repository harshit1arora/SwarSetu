"""Loopback-only voice banking simulator. Run with Python 3.10 or newer."""
from backend.understand import CARDS, answer, retriever
import argparse
import os
from backend import followups
from backend import regional_routing
from backend import assistant_tools
from backend import grounding
from backend import chats
from backend import friction
from backend import judge_bank
from backend import storage
from backend.neural_voice import render_recording
import hashlib
import json
import re
import secrets
import sqlite3
import time
import traceback
from contextlib import closing
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer as BaseHTTPServer

from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent
# Shared exact public asset list for routing and request accounting.
PUBLIC_FILES = {}
PUBLIC_SCRIPTS = ("live-desk", "metrics", "assistance", "ui-copy", "saathi", "relay", "voice-meter", "profile", "customer", "account", "app", "sample", "cloud-voice", "explore", "hindi-capture", "history",
           "phone", "home", "home-locales", "home-scene", "local-hindi-mic", "nav", "operator")
PUBLIC_FILES.update({f"/{name}.js": f"frontend/js/{name}.js" for name in PUBLIC_SCRIPTS})
PUBLIC_FILES.update({"/live-desk.css":"frontend/css/live-desk.css","/saathi.css":"frontend/css/saathi.css", "/style.css":"frontend/css/style.css", "/css/landing.css":"frontend/css/landing.css",
              "/speech-sdk.js":"public/speech-sdk.js", "/three.module.min.js":"public/three.module.min.js"})
for image in ("au-bank.png","swarsetu.svg","banking.jpg"):
    PUBLIC_FILES["/"+image] = "frontend/images/"+image
PUBLIC_FILES.update({'/fonts/'+font.name:'public/fonts/'+font.name for font in (ROOT/'public'/'fonts').glob('*.woff2')})

if not os.getenv("VERCEL"):
    load_dotenv(ROOT / ".env", override=False)
DB = ROOT / "sandbox.sqlite3"
ARTICLE = CARDS['replacement']
token = secrets.token_urlsafe

LANGUAGES=json.loads((ROOT/'data/languages.json').read_text(encoding='utf8'))

class ThreadingHTTPServer(BaseHTTPServer):
    request_queue_size = 256

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # Keep the WAL open between turns so each HTTP request does not force
        # a last-connection checkpoint. Workers still have isolated transactions.
        self.anchor = None
        if not os.getenv("DATABASE_URL"):
            self.anchor = storage.sqlite(DB, check_same_thread=False)
            self.anchor.row_factory = sqlite3.Row
            self.anchor.execute("PRAGMA synchronous=NORMAL")  # WAL mode: see storage.connect
            self.anchor.execute("SELECT count(*) FROM sqlite_master").fetchone()

    def server_close(self):
        super().server_close()
        if getattr(self,"anchor",None):
            self.anchor.close()
            self.anchor = None


from backend import customers

def init():
    with closing(storage.connect(DB)) as db:
        if isinstance(db, sqlite3.Connection):
            db.execute("PRAGMA journal_mode=WAL")
        storage.begin_write(db)
        # Serverless workers share the same database. Run bootstrap once per
        # immutable deployment under the existing transaction-scoped DDL lock.
        deployment = os.getenv("VERCEL_DEPLOYMENT_ID") if isinstance(db, storage.Postgres) else None
        if deployment:
            db.execute("CREATE TABLE IF NOT EXISTS swar_bootstrap (slot INTEGER PRIMARY KEY, deployment TEXT NOT NULL)")
            current = db.execute("SELECT deployment FROM swar_bootstrap WHERE slot=1").fetchone()
            if current and current[0] == deployment:
                db.commit()
                return
        chats.create_tables(db)
        db.executescript("""
        CREATE TABLE IF NOT EXISTS limits(bucket TEXT PRIMARY KEY, hits INTEGER, expires REAL);
        CREATE TABLE IF NOT EXISTS phone_checks(owner TEXT PRIMARY KEY, challenge TEXT, expires REAL, suffix TEXT, verified REAL);
        CREATE INDEX IF NOT EXISTS phone_suffix ON phone_checks(suffix);
        CREATE TABLE IF NOT EXISTS mobile_users(phone TEXT PRIMARY KEY, owner TEXT UNIQUE, salt BLOB, digest BLOB);
        CREATE TABLE IF NOT EXISTS phone_auth(sid TEXT PRIMARY KEY, phone TEXT, lang TEXT, phase TEXT, expires REAL);
        CREATE TABLE IF NOT EXISTS operator_access(key TEXT PRIMARY KEY);
        CREATE TABLE IF NOT EXISTS cases(ref TEXT PRIMARY KEY, call_id TEXT UNIQUE, language TEXT,
          issue TEXT, stage TEXT DEFAULT 'Open', created REAL);
        CREATE TABLE IF NOT EXISTS users(name TEXT PRIMARY KEY, salt BLOB, digest BLOB);
        CREATE TABLE IF NOT EXISTS profile_names(owner TEXT PRIMARY KEY, display_name TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS user_sessions(id TEXT PRIMARY KEY, name TEXT, expiry REAL);
        CREATE TABLE IF NOT EXISTS calls(id TEXT PRIMARY KEY, code TEXT UNIQUE, pin TEXT,
          lang TEXT, live INTEGER DEFAULT 1, attempts INTEGER DEFAULT 0, session TEXT,
          expiry REAL, op TEXT, state TEXT DEFAULT 'idle', until REAL, last4 TEXT, receipt TEXT,
          topic TEXT DEFAULT '', misses INTEGER DEFAULT 0, case_id TEXT);
        CREATE TABLE IF NOT EXISTS cards(owner TEXT, last4 TEXT, blocked INTEGER DEFAULT 0,
          PRIMARY KEY(owner,last4));
        CREATE TABLE IF NOT EXISTS audit(op TEXT PRIMARY KEY, owner TEXT, last4 TEXT, receipt TEXT);
        CREATE TABLE IF NOT EXISTS login_failures(name TEXT PRIMARY KEY, failures INTEGER NOT NULL, locked_until REAL);
        CREATE TABLE IF NOT EXISTS registrations(token TEXT PRIMARY KEY, customer TEXT NOT NULL, phone TEXT,
          started REAL, verified REAL, expires REAL NOT NULL, via TEXT NOT NULL DEFAULT 'customer');
        CREATE TABLE IF NOT EXISTS mpins(owner TEXT PRIMARY KEY, salt BLOB NOT NULL, digest BLOB NOT NULL);
        CREATE TABLE IF NOT EXISTS case_routing(ref TEXT PRIMARY KEY, team TEXT NOT NULL, summary TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS registered_phones(number_hash TEXT PRIMARY KEY, owner TEXT UNIQUE NOT NULL);
        CREATE TABLE IF NOT EXISTS password_resets(token TEXT PRIMARY KEY, owner TEXT NOT NULL, phone TEXT NOT NULL,
          started REAL, expires REAL NOT NULL);
        """)
        if not db.execute("SELECT 1 FROM operator_access").fetchone():
            db.execute("INSERT INTO operator_access VALUES(?)", (token(32),))
        db.execute("""INSERT INTO cases(ref,call_id,language,issue,created)
                   SELECT case_id,id,lang,coalesce(nullif(topic,''),'General assistance'),0
                   FROM calls WHERE case_id IS NOT NULL ON CONFLICT DO NOTHING""")
        customers.seed(db)
        if deployment:
            db.execute("""INSERT INTO swar_bootstrap VALUES(1,?)
                          ON CONFLICT(slot) DO UPDATE SET deployment=excluded.deployment""", (deployment,))
        db.commit()

def api(db, path, a):
    now = time.time()
    if path in ('inbox','case-update','friction','intelligence'):
        key=db.execute('SELECT key FROM operator_access').fetchone()[0]
        if not secrets.compare_digest(key,str(a.get('key',''))):
            raise ValueError('Enter your local operator key.')
        if path=="intelligence":
            from backend.operations import dashboard
            return dashboard(db)
        if path=='case-update' and a.get("signal"):
            from backend import relay
            case=db.execute("SELECT call_id FROM cases WHERE ref=?",(a.get("ref"),)).fetchone()
            if not case:
                raise ValueError("Unknown case")
            return relay.signal(db,case[0],a,True)
        if path=='case-update':
            transitions={'Open':'Claimed','Claimed':'Resolved'}
            previous=a.get('stage')
            if previous not in transitions or not db.execute('UPDATE cases SET stage=? WHERE ref=? AND stage=?',
                    (transitions[previous],a.get('ref'),previous)).rowcount:
                raise ValueError('Case has changed. Refresh the inbox.')
        if path=='friction':
            return friction.report(db)
        rows=db.execute("""SELECT cases.ref,language,issue,stage,c.state,c.last4,c.receipt,r.team,r.summary FROM cases
                         JOIN calls c ON c.id=cases.call_id LEFT JOIN case_routing r ON r.ref=cases.ref
                         ORDER BY created DESC,cases.ref""")
        cases=[dict(row) for row in rows]
        # Batch traces in two queries regardless of the number of cases.
        by_ref={c["ref"]:[] for c in cases}
        for row in db.execute("""SELECT c.ref,e.event,e.detail,e.created,e.ms FROM bank_event e
                                JOIN cases c ON c.call_id=e.chat ORDER BY e.seq"""):
            entry=dict(row)
            by_ref.setdefault(entry.pop("ref"),[]).append(entry)
        for case in cases:
            case['events']=by_ref[case["ref"]]
            case['clarifications']=sum(e['event']=='clarify' for e in case['events'])
        recent={}
        for row in db.execute("""SELECT e.chat,e.event,e.detail,e.created,e.ms FROM bank_event e JOIN
                (SELECT chat,MAX(created) AS latest FROM bank_event GROUP BY chat ORDER BY latest DESC,chat LIMIT 25) r
                ON e.chat=r.chat ORDER BY r.latest DESC,e.chat,e.seq"""):
            entry=dict(row)
            recent.setdefault(entry.pop("chat"),[]).append(entry)
        interactions=[dict(id=hashlib.sha256(chat.encode()).hexdigest()[:16],events=trace)
                      for chat,trace in recent.items()]
        repeated=sum(sum(e['event']=='clarify' for e in item['events'])>=2 for item in interactions)
        return dict(cases=cases,interactions=interactions,repeatedClarifications=repeated,friction=friction.report(db))
    if path == 'start':
        lang = a.get('lang','en')
        if lang not in LANGUAGES: raise ValueError('Unknown language')
        cid, code, pin = token(24), secrets.token_hex(4).upper(), str(secrets.randbelow(900000)+100000)
        db.execute('INSERT INTO calls(id,code,pin,lang) VALUES(?,?,?,?)',(cid,code,pin,lang))
        if not customers.enabled():db.executemany('INSERT INTO cards(owner,last4) VALUES(?,?)',[(cid,'4242'),(cid,'8751')])
        return dict(call=cid,code=code,pin=pin)
    if path == 'login':
        c = db.execute('SELECT * FROM calls WHERE code=?',(a.get('code'),)).fetchone()
        if not c or not c['live'] or c['attempts']>=5: return dict(error='Pairing unavailable. Start a new call.')
        if not secrets.compare_digest(c['pin'],str(a.get('pin',''))):
            db.execute('UPDATE calls SET attempts=attempts+1 WHERE id=?',(c['id'],))
            return dict(error='Incorrect demo PIN.')
        key = token(24)
        db.execute('UPDATE calls SET session=?,expiry=?,attempts=0 WHERE id=?',(key,now+600,c['id']))
        return dict(session=key)
    bank = path in ('wallet','approve','decline')
    col = 'session' if bank else 'id'
    c = db.execute(f'SELECT * FROM calls WHERE {col}=?',(a.get(col if bank else 'call'),)).fetchone()
    if not c or (bank and c['expiry']<now): raise ValueError('Session unavailable.')
    cid=c['id']
    def update(**values):
        db.execute('UPDATE calls SET '+','.join(k+'=?' for k in values)+' WHERE id=?',(*values.values(),cid))
    state=c['state']
    if state=='pending' and c['until']<=now:
        state='expired'
        update(state=state)
        chats.policy.log(db,cid,'expiry','Protected','Request expired')
    if path=='retry':
        if not c['live'] or state not in ('expired','declined') or a.get('op')!=c['op']:
            raise ValueError('Refresh the request status before retrying.')
        update(op=token(18),state='pending',until=now+300)
        return dict(ok=True)
    if path in ('status','wallet'):
        data=dict(lang=c['lang'],until=c['until'] if state=='pending' else None,state=state,op=c['op'],last4=c['last4'],receipt=c['receipt'],live=c['live'],case=c['case_id'])
        if path=='status' and state=='pending':
            data['eligibleLast4']=[row[0] for row in db.execute(
                'SELECT last4 FROM cards WHERE owner=? AND blocked=0 ORDER BY last4',(cid,))]
        if bank:
            data['cards']=[dict(x) for x in db.execute('SELECT last4,blocked FROM cards WHERE owner=? ORDER BY last4',(cid,))]
        return data
    if path in ('approve','decline'):
        if not c['live'] or not c['op'] or c['op']!=a.get('op'): raise ValueError('Request is no longer active.')
        card=a.get('card')
        if state=='succeeded' and path=='approve' and card==c['last4']: return dict(receipt=c['receipt'])
        if state!='pending': raise ValueError('Request is no longer pending.')
        if path=='decline':
            update(state='declined')
            return dict(ok=True)
        if not db.execute('UPDATE cards SET blocked=1 WHERE owner=? AND last4=? AND blocked=0',(cid,card)).rowcount:
            raise ValueError('Select an active card in this wallet.')
        receipt=secrets.token_hex(4).upper()
        db.execute('INSERT INTO audit VALUES(?,?,?,?)',(c['op'],cid,card,receipt))
        update(state='succeeded',last4=card,receipt=receipt)
        return dict(receipt=receipt)
    if path=='end':
        update(live=0,state='cancelled' if state=='pending' else state)
        return dict(ok=True)
    if path!='turn' or not c['live']: raise ValueError('Call unavailable.')
    t=str(a.get('text','')).lower().strip()[:1200]
    lang=a.get('lang',c['lang'])
    if lang not in LANGUAGES: raise ValueError('Unknown language')
    update(lang=lang)
    pack=LANGUAGES[lang]
    regional='greeting' in pack
    def has(key):
        return regional and any(term in t for term in pack[key].split(','))
    def reply(key, en, hi, mix, **more):
        if key=="approval": more["intent"]="approval"
        if regional:
            text=pack[key].format(case=more.get('case',''),digits=c['last4'],receipt=c['receipt'])
            return dict(text=text,**more)
        return dict(text={'en': en, 'hi': hi, 'mix': mix}[lang], **more)
    def handoff():
        case=c['case_id'] or 'CASE-'+secrets.token_hex(3).upper()
        db.execute('INSERT INTO cases(ref,call_id,language,issue,created) VALUES(?,?,?,?,?) ON CONFLICT DO NOTHING',
                   (case,cid,lang,'Lost debit card' if c['topic']=='lost' else 'Banking assistance',now))
        db.execute("INSERT INTO case_routing VALUES(?,?,?) ON CONFLICT(ref) DO NOTHING",
                   (case,'Cards' if c['topic']=='lost' else 'General',
                    f"Team {'Cards' if c['topic']=='lost' else 'General'}. Language: {lang}. Sandbox call."))
        update(case_id=case,state='cancelled' if state=='pending' else state)
        return reply('handoff', 'Your sandbox support case is '+case+'. Please keep this reference. Your request is in the operator inbox.',
                     'आपका सहायता केस '+case+' है। कृपया इसे संभालकर रखिए। आपका अनुरोध प्रतिनिधि के पास भेज दिया गया है।', 'आपका support reference '+case+' है। इसे संभालकर रखिए। आपकी request operator inbox में पहुँच गई है।',case=case)
    acknowledgement = r'(?:(?:ठीक है|ठीक|धन्यवाद|शुक्रिया|कोई बात नहीं|okay|ok|thanks|thank you|theek hai|shukriya)[ ,.!।]*)+'
    if re.fullmatch(acknowledgement, t) or (regional and t.strip('।.! ') == pack['ack']):
        update(misses=0)
        return reply('thanks', "You're welcome.", "जी, आपका स्वागत है।", "जी, you’re welcome।")
    if state == 'pending' and re.fullmatch(r'(?:क्या आप (?:यह |इसे )?कर सकते हैं|can you do (?:it|that)|aap kar sakte hain)[ ?।]*', t):
        return reply('approval', 'I have started the request. Please open the banking app and approve the specific card to complete the block.',
                     'मैंने अनुरोध शुरू कर दिया है। कार्ड ब्लॉक करने के लिए कृपया बैंकिंग ऐप में अपना कार्ड चुनकर पुष्टि कीजिए।', 'जी, आपकी request शुरू हो गई है। कृपया banking app में अपना card चुनकर approve कीजिए।')
    cancel = re.search(r"\bcancel\b|रद्द|(?:don.t|do not|never|mat|नहीं|मत).{0,18}(?:block|freeze|ब्लॉक|करो|कीजिए)|(?:block|ब्लॉक|freeze).{0,12}(?:nahi|nahin|नहीं|मत)", t)
    if cancel or has('cancel') or has('cancelWord'):
        if state=='pending': update(state='cancelled')
        return reply('cancelled' if state=='pending' else 'unchanged', 'Of course. I’ll leave things as they are.','जी, मैं आगे कोई कार्रवाई नहीं करूँगी।','जी, मैं आगे कोई action नहीं लूँगी।')
    # An unlock request must never be interpreted as "block", or open a case.
    if re.search(r'\bunblock\b|\bunlock\b|अनब्लॉक', t):
        return dict(intent='clarify',text=pack['agentHelp'])
    explicit_agent = re.search(
        r'^(?:human|representative|agent|insaan)[.!? ]*$|'
        r'(?:speak|talk|connect|transfer|want|need).{0,28}(?:human|representative|agent)|'
        r'(?:agent|representative|insaan).{0,20}(?:baat|connect)|'
        r'(?:प्रतिनिधि|इंसान|एजेंट).{0,20}(?:बात|जोड़)', t)
    if explicit_agent:
        return handoff()
    if has('agent') and (t.strip(' .!?।') in pack['agent'].split(',') or regional_routing.recognized(t,lang)=='handoff'): return handoff()
    question = followups.account_detail(t, lang)
    if question:
        kind, digits = question
        row = db.execute("SELECT f.intent,h.owner FROM chats h LEFT JOIN chat_focus f ON f.chat=h.id WHERE h.id=?", (cid,)).fetchone()
        topic, _, previous_detail = ((row[0] or '') if row else '').partition(':')
        if kind == 'repeat' and topic == 'card_status':
            digits = previous_detail or None
        latest = kind == 'last_transactions' or (kind == 'repeat' and previous_detail == 'latest')
        if topic in ('get_balance','last_transactions','card_status','pin') and kind in (topic,'repeat'):
            if topic == 'pin':
                return answer('pin', lang)
            result = assistant_tools.read(db,topic,row[1],cid,pack,latest=latest,digits=digits)
            if result:
                scope = digits or ('latest' if latest else '')
                if scope:
                    result['_focus'] = topic + ':' + scope
                return result
        return dict(intent='clarify',text=pack['agentHelp'])
    detail = followups.detail_for(t, lang)
    if detail:
        recent = db.execute("SELECT source FROM messages WHERE chat=? AND role='assistant' ORDER BY seq DESC LIMIT 8", (cid,))
        for previous in recent:
            if previous[0] == CARDS['fees']['title']:
                continue
            if previous[0] not in (CARDS['replacement']['title'], CARDS['delivery']['title']):
                break
            update(misses=0)
            return answer(detail, lang)
        return dict(intent='clarify', text=pack['agentHelp'])
    if grounding.general(t,lang) and re.search(r"minimum|interest|loan|senior|%|annual|guarantee|न्यूनतम|ब्याज", t):
        return dict(intent="clarify",text=pack["agentHelp"])
    tool=assistant_tools.pick(t)
    if tool=="deny":
        return dict(intent="denied",text=pack['tools']['denied'])
    regional_intent=regional_routing.recognized(t,lang)
    if regional_intent=="handoff" and tool is None: return handoff()
    if regional_intent in ("get_balance","last_transactions","card_status") and tool in (None,"get_balance","last_transactions","card_status"):
        tool=regional_intent
    if tool in ("get_balance","last_transactions","card_status"):
        owner=db.execute("SELECT owner FROM chats WHERE id=?",(cid,)).fetchone()
        if not owner: raise PermissionError("Sign in first.")
        return assistant_tools.read(db,tool,owner[0],cid,pack)
    if tool=="raise_dispute":
        result=handoff()
        db.execute("UPDATE cases SET issue=? WHERE ref=?",("Transaction dispute review",result["case"]))
        return dict(result,intent=tool,text=pack['tools']['dispute'].format(case=result["case"]))
    if tool=="handoff": tool=None  # Only an explicit caller request opens a support case.
    intent="block" if tool=="block_card" else (regional_intent or retriever().match(t,lang))
    card_subject=re.search(r'card|wallet|purse|batua|बटुए|कार्ड|बटुआ|पर्स',t)
    educational=re.search(r'how (?:do|can|would|should) (?:i|one)|what if|hypothetical|if i (?:lose|lost)|क्या होगा|कैसे ब्लॉक|कैसे बंद|kaise block|kaise band|ho ja[ay]e',t)
    if c['topic']=='lost' and re.fullmatch(r'(?:what next|ab kya|अब क्या)[? ।]*',t):
        intent='replacement'
    # A new/another card after a loss refers to replacement unless the caller
    # is asking about a separate detail such as arrival time, charges or PIN.
    if c['topic']=='lost' and re.search(r'नया कार्ड|दूसरा|की जगह|naya (?:debit )?card|another card',t) and not re.search(r'कितने दिन|कब|शुल्क|कितना|पिन|fee|when|how long|kab|kitn|pin',t):
        intent='replacement'
    if state=='succeeded' and re.fullmatch(r'(?:yes please|हाँ|हां|haan|yes)[? ।.!]*',t):
        intent='replacement'
    if re.fullmatch(r'(?:please )?block (?:my )?(?:debit )?card[.! ]*',t):
        intent='block'
    explicit_request=re.search(r'(?:debit )?card (?:ko )?(?:rok|band|block|freeze) (?:do|karo|kar|dijiye|karwa)|(?:डेबिट )?कार्ड (?:को )?(?:बंद|ब्लॉक) (?:कर|कीजिए)',t)
    if explicit_request and not educational and not re.search(r'\b(?:mat|nahi|nahin)\b|नहीं|मत',t):
        intent='block'
    if lang=='mix' and re.search(r'replacement|naya card',t) and re.search(r'kitne din|kab tak|kab milega',t):
        intent='delivery'
    if regional:
        card_subject=card_subject or has('noun')
        educational=educational or has('how') or has('hypothetical')
        if card_subject and (has('loss') or has('explicit')):
            intent='block_info' if educational else 'block'
        if has('replacement') and regional_intent not in ('delivery','fees'): intent='replacement'
        if has('delivery') and (card_subject or c['topic']=='lost'): intent='delivery'
        if has('kyc') and has('savings') and intent in ('unsupported','kyc','eligibility','video'): intent='kyc'
        if has('pin') and card_subject: intent='pin'
        if has('fees') and card_subject: intent='fees'
    if intent=='block' and educational:
        intent='block_info'
    if has('credit') and intent in ('block','block_info','replacement','pin','usage'): intent='unsupported'
    if intent in CARDS:
        update(misses=0)
        return answer(intent,lang)
    if intent=='agent': intent='unsupported'
    if intent=='block' and card_subject and not re.search(r'credit|क्रेडिट|नहीं करना|not lost',t):
        if state=='succeeded':
            return reply('confirmed', 'Card ending '+c['last4']+' is already blocked. You can ask about replacement.',
                         c['last4']+' वाला कार्ड ब्लॉक है। आप चाहें तो मैं नया कार्ड लेने का तरीका बता सकती हूँ।', c['last4']+' वाला card पहले ही block हो चुका है। क्या मैं replacement के steps बताऊँ?')
        if state!='pending': update(op=token(18),state='pending',until=now+300,topic='lost',misses=0)
        return reply('approval', 'I can help with that. Please sign in to the demo banking app, choose your lost card and confirm that you’d like to block it.',
                     'जी, मैं आपकी मदद कर सकती हूँ। कृपया डेमो बैंकिंग ऐप में साइन इन कीजिए। अपना खोया हुआ कार्ड चुनिए और उसे ब्लॉक करने की पुष्टि कीजिए।', 'जी, मैं help कर सकती हूँ। Please demo banking app में sign in कीजिए। अपना खोया हुआ card चुनिए और block request approve कीजिए।')
    update(misses=c['misses']+1)
    return dict(intent='clarify',text=pack['agentHelp'])


def turn_fallback(handler, a, code):
    """Spoken apology for a turn that failed after validation (storage, guardrail or code error)."""
    try:
        with closing(storage.connect(DB)) as db, db:
            storage.begin_write(db)
            owner=handler.owner(db)
            row=db.execute("""SELECT c.id,c.lang FROM calls c JOIN chats h ON h.id=c.id
                WHERE h.owner=? AND c.id=? AND c.live=1""",(owner,a.get('call'))).fetchone() if owner else None
            if not row:
                return None
            cid,lang=row[0],row[1] if row[1] in LANGUAGES else 'en'
            text=chats.TURN_FALLBACK.get(lang,chats.TURN_FALLBACK['en'])
            chats.judge_bank.event(db,cid,'request failed','turn · '+str(code))
            chats.policy.log(db,cid,'fallback','Guardrail','Turn failed · spoken fallback','',lang=lang)
            chats.record(db,cid,'caller',str(a.get('text',''))[:1200] if not chats.looks_secret(str(a.get('text',''))) else '[sensitive utterance withheld]')
            chats.record(db,cid,'assistant',text)
            return dict(intent='fallback',text=text,lang=lang,fallback=True)
    except storage.DATABASE_ERRORS:
        # Storage itself is down: still answer, without a trail we cannot write.
        return dict(intent='fallback',text=chats.TURN_FALLBACK['en'],fallback=True)


def session_cookie(header):
    return next((p.strip().partition('=')[2] for p in header.split(';') if p.strip().startswith('sw_session=')), '')


def step_browser(cookie):
    return hashlib.sha256(cookie.get('sw_google','').encode()).hexdigest()

def account(db, action, data, cookie_header):
    # Google's g_state can contain raw JSON. Parsing the whole header as
    # SimpleCookie discards even valid session cookies after that value.
    cookie = {}
    for part in cookie_header.split(';'):
        name, sep, value = part.strip().partition('=')
        if sep and name in ('sw_session', 'sw_google'):
            cookie.setdefault(name, value)
    sid = cookie.get('sw_session', '')
    session_hash = hashlib.sha256(sid.encode()).hexdigest()
    if action in ('profile-details','profile-save','profile-phone','profile-confirm'):
        owner = account(db,'profile',{},cookie_header)[0]['name']
        if not owner:
            raise PermissionError('Sign in first.')
        from backend.profile_settings import edit
        return edit(db, owner, session_hash, action, data, issue_session)
    if customers.enabled() and action not in ('profile','logout','google','google-config'):
        return customers.account(db,action,data,session_hash,issue_session,step_browser(cookie))
    if action=='google-config':
        client=os.environ.get('GOOGLE_CLIENT_ID','')
        if not client:return {'enabled':False},None
        nonce, browser=token(32),token(32)
        db.execute('DELETE FROM google_challenges WHERE expiry<=?',(time.time(),))
        db.execute('INSERT INTO google_challenges VALUES(?,?,?)',(hashlib.sha256(browser.encode()).hexdigest(),nonce,time.time()+300))
        return {'enabled':True,'client':client,'nonce':nonce},'sw_google='+browser+'; Max-Age=300; Path=/; HttpOnly; SameSite=Strict'
    if action=='google':
        from google.oauth2 import id_token
        from google.auth.transport.requests import Request
        client=os.environ.get('GOOGLE_CLIENT_ID')
        if not client:raise ValueError('Google sign-in needs a configured Web client ID.')
        browser=cookie.get('sw_google','')
        challenge=hashlib.sha256(browser.encode()).hexdigest()
        row=db.execute('SELECT nonce FROM google_challenges WHERE browser=? AND expiry>?',(challenge,time.time())).fetchone()
        if not row:raise ValueError('Reload the sign-in page to try Google again.')
        try:
            identity=id_token.verify_oauth2_token(str(data.get('credential','')),Request(),client)
        except Exception as exc:
            raise ValueError('Google could not verify this sign-in.') from exc
        if not identity.get('sub') or not secrets.compare_digest(row[0],str(identity.get('nonce',''))):
            raise ValueError('Google sign-in did not match this browser.')
        db.execute('DELETE FROM google_challenges WHERE browser=?',(challenge,))
        if customers.enabled():
            return customers.google(db,identity['sub'],challenge,session_hash,issue_session)
        owner='google:'+identity['sub']
        if db.execute("SELECT 1 FROM mobile_users WHERE owner=?",(owner,)).fetchone():
            raise ValueError("Sign in with your registered mobile and MPIN.")
        display_name=identity.get('given_name')
        if not isinstance(display_name,str) or not display_name.strip():
            parts=str(identity.get('name') or '').split()
            display_name=parts[0] if parts else None
        if isinstance(display_name,str) and display_name.strip():
            db.execute('INSERT INTO profile_names(owner,display_name) VALUES(?,?) ON CONFLICT(owner) DO UPDATE SET display_name=excluded.display_name',
                       (owner,display_name.strip()[:100]))
        return issue_session(db,owner,session_hash)
    if action == 'profile':
        row = db.execute('SELECT s.name,p.display_name FROM user_sessions s LEFT JOIN profile_names p ON p.owner=s.name WHERE s.id=? AND s.expiry>?', (session_hash,time.time())).fetchone()
        if row and customers.enabled() and row[0].startswith("visitor:"):
            if not db.execute("SELECT 1 FROM phone_bindings WHERE owner=?", (row[0],)).fetchone():
                return {"name":None,"displayName":None},None
        elif row and customers.enabled() and not db.execute('SELECT 1 FROM customer_pins p JOIN bank_pair b ON b.owner=p.owner WHERE p.owner=?',(row[0],)).fetchone():
            row=None
        if not row:return {'name':None,'displayName':None},None
        return {'name':row[0],'displayName':row[1] or (row[0] if ':' not in row[0] else None)},None
    if action == 'logout':
        db.execute('DELETE FROM user_sessions WHERE id=?', (session_hash,))
        return {'ok':True}, 'sw_session=; Max-Age=0; Path=/; HttpOnly; SameSite=Strict'
    if action not in ('signup','signin'):
        raise ValueError('Unknown account action.')
    if action == 'signup' and judge_bank.mode() in judge_bank.DATA_MODES:
        # Every login in a dataset mode must belong to exactly one customer.
        raise ValueError('New users register with their Customer ID and debit card.')
    name, password = credentials(data)
    if action == 'signup':
        create_user(db, name, password)
    else:
        locked = db.execute('SELECT locked_until FROM login_failures WHERE name=?',(name,)).fetchone()
        if locked and locked[0] and locked[0] > time.time():
            raise ValueError(LOCKED)
        row = db.execute('SELECT salt,digest FROM users WHERE name=?',(name,)).fetchone()
        digest = hashlib.scrypt(password.encode(),salt=row[0] if row else secrets.token_bytes(16),n=16384,r=8,p=1)
        if not row or not secrets.compare_digest(row[1],digest):
            raise LoginFailed(name)
        db.execute('DELETE FROM login_failures WHERE name=?',(name,))
    if db.execute("SELECT 1 FROM mobile_users WHERE owner=?",(name,)).fetchone():
        raise ValueError("Sign in with your registered mobile and MPIN.")
    return issue_session(db,name,session_hash)


LOCKED = 'Too many failed attempts. Try again in 10 minutes or reset your password.'


class LoginFailed(ValueError):
    def __init__(self, name):
        super().__init__('Username or password is incorrect.')
        self.name = name


def credentials(data):
    name = str(data.get('name','')).strip().lower()
    password = str(data.get('password',''))
    if not re.fullmatch(r'[a-z0-9_.-]{3,32}',name) or not 10 <= len(password) <= 128:
        raise ValueError('Use a 3–32 character username and a 10–128 character password.')
    return name, password


def password_digest(password):
    salt = secrets.token_bytes(16)
    return salt, hashlib.scrypt(password.encode(),salt=salt,n=16384,r=8,p=1)


def create_user(db, name, password):
    if db.execute('SELECT 1 FROM users WHERE name=?',(name,)).fetchone():
        raise ValueError('Please choose another username.')
    db.execute('INSERT INTO users VALUES(?,?,?)',(name,*password_digest(password)))


def record_login_failure(name):
    """Runs after the request transaction rolled back, so the count survives the error."""
    now = time.time()
    with closing(storage.connect(DB)) as db, db:
        storage.begin_write(db)
        row = db.execute('SELECT failures FROM login_failures WHERE name=?',(name,)).fetchone()
        failures = (row[0] if row else 0) + 1
        locked = now + 600 if failures >= 5 else None
        db.execute("""INSERT INTO login_failures VALUES(?,?,?) ON CONFLICT(name) DO UPDATE
            SET failures=excluded.failures,locked_until=excluded.locked_until""",
            (name, 0 if locked else failures, locked))

def issue_session(db,name,session_hash):
    session = token(32)
    db.execute('DELETE FROM user_sessions WHERE id=? OR expiry<=?',(session_hash,time.time()))
    db.execute('INSERT INTO user_sessions VALUES(?,?,?)',(hashlib.sha256(session.encode()).hexdigest(),name,time.time()+28800))
    return {'name':name}, 'sw_session='+session+'; Max-Age=28800; Path=/; HttpOnly; SameSite=Strict'

class Handler(BaseHTTPRequestHandler):
    def send(self, code, data, mime, cookie=None):
        self.send_response(code)
        self.send_header('Content-Type',mime)
        self.send_header('Content-Length',str(len(data)))
        if getattr(self, 'public_asset', False) and code == 200 and not cookie:
            self.send_header('Cache-Control','public, max-age=300, s-maxage=86400')
        else:
            self.send_header('Cache-Control','no-store')
        if self.path == '/account':
            self.send_header('Cross-Origin-Opener-Policy','same-origin-allow-popups')
        self.send_header('X-Content-Type-Options','nosniff')
        if getattr(self,'public_audio',False): self.send_header('X-SwarSetu-Public-Audio','1')
        if cookie: self.send_header("Set-Cookie", cookie + ("; Secure" if os.environ.get("PUBLIC_ORIGIN","").startswith("https://") else ""))
        self.end_headers()
        try:
            self.wfile.write(data)
        except (BrokenPipeError, ConnectionResetError, ConnectionAbortedError):
            # Barge-in cancels the audio fetch while the server may still be writing.
            pass
    def owner(self,db):
        # Looked up once per request: the transaction gate and the handler both need it.
        if not hasattr(self,'_owner'):
            self._owner=account(db,'profile',{},self.headers.get('Cookie',''))[0]['name']
        return self._owner
    def do_GET(self):
        if self.path in ('/desk','/history','/bank','/profile'):
            with closing(storage.connect(DB)) as db:
                if not self.owner(db):
                    self.send_response(303)
                    self.send_header('Location','/account')
                    self.send_header('Cache-Control','no-store')
                    self.end_headers()
                    return
        if self.path=='/languages.js':
            self.public_asset = True
            payload='window.SWAR_LANGUAGES='+json.dumps(LANGUAGES,ensure_ascii=False)+';'
            return self.send(200,payload.encode(),'text/javascript; charset=utf-8')
        pages = {"profile": "profile", "": "home", "desk": "index", "history": "history", "bank": "bank",
                 "account": "account", "operator": "operator", "explore": "explore"}
        files = {f"/{url}": f"frontend/pages/{page}.html" for url,page in pages.items()}
        if customers.enabled():
            files["/account"]="frontend/pages/customer.html"
        files.update(PUBLIC_FILES)
        name=files.get(self.path)
        if not name: return self.send_error(404)
        extension=name.split('.')[-1]
        self.public_asset = extension != 'html'
        if extension=='woff2': return self.send(200,(ROOT/name).read_bytes(),'font/woff2')
        mime={'png':'image/png','svg':'image/svg+xml','jpg':'image/jpeg','html':'text/html','css':'text/css','js':'text/javascript'}[extension]
        data = (ROOT/name).read_bytes()
        # Invalidate shared browser assets on each production deployment.
        revision = os.getenv('VERCEL_GIT_COMMIT_SHA', '')[:12]
        if extension == 'html' and re.fullmatch('[a-f0-9]{12}', revision):
            data = re.sub(rb'((?:src|href)="/[a-zA-Z0-9./_-]+\.(?:js|css|jpg|svg|png))(?:\?v=\d+)?"',
                          lambda m: m[1]+b'?v='+revision.encode()+b'"', data)
        self.send(200,data,mime+'; charset=utf-8')
    def do_POST(self):
        host = self.headers.get('Host', '')
        public_origin = os.environ.get('PUBLIC_ORIGIN', '')
        origin = ('https://' if public_origin.startswith('https://') else 'http://') + host
        allowed = origin == public_origin if public_origin else host in (
            f'127.0.0.1:{self.server.server_port}', f'localhost:{self.server.server_port}')
        if os.environ.get("VERCEL") and public_origin:
            # Vercel terminates TLS and may rewrite Host on the function hop.
            origin = public_origin
            allowed = True
        if not allowed:
            return self.send_error(403)
        if self.headers.get('Origin') not in (None,origin): return self.send_error(403)
        cookie = None
        a = None
        try:
            size=int(self.headers.get('Content-Length',0))
            if not 0<size<=8000 or self.headers.get_content_type()!='application/json': raise ValueError('Invalid request')
            a=json.loads(self.rfile.read(size))
            if not isinstance(a,dict) or not self.path.startswith('/api/'): raise ValueError('Invalid request')
            if self.path=='/api/speech':
                language=a.get('language')
                if language not in {p['locale'] for p in LANGUAGES.values()}:
                    raise ValueError('Unsupported voice locale.')
                rate=a.get('rate',0.91)
                if rate not in (0.78,0.91,1.25): raise ValueError('Unsupported playback speed.')
                with closing(storage.connect(DB)) as db:
                    if not self.owner(db):raise PermissionError('Sign in first.')
                text=a.get('text','')
                code=a.get('code') or language.split('-')[0]
                if code not in LANGUAGES or LANGUAGES[code]['locale']!=language or not isinstance(text,str) or len(text)>1600:
                    raise ValueError('Invalid voice request.')
                pcm=render_recording(code,text,rate)
                if pcm is None:raise ValueError('Recording unavailable.')
                self.public_audio=any(card.get(code)==text for card in CARDS.values()) or text==LANGUAGES[code].get('sample')
                return self.send(200,pcm,'audio/wav')
            scoped = not self.path.startswith('/api/account/') and self.path[5:] not in ('inbox','case-update','friction','intelligence')
            with storage.request_transaction(DB, self.owner if scoped else None, getattr(self.server,'anchor',None)) as db:
                if self.path.startswith('/api/account/'):
                    result,cookie=account(db,self.path.split('/')[-1],a,self.headers.get('Cookie',''))
                elif self.path[5:] in ('inbox','case-update','friction','intelligence'):
                    result=api(db,self.path[5:],a)
                else:
                    owner=self.owner(db)
                    if not owner:raise PermissionError('Sign in first.')
                    result=chats.dispatch(db,self.path[5:],a,owner,api,LANGUAGES,login=session_cookie(self.headers.get('Cookie','')))
            code=400 if 'error' in result else 200
        except PermissionError as exc:
            result,code=dict(error=str(exc)),403
        except storage.DATABASE_ERRORS:
            result,code=dict(error="Storage is unavailable. The request could not be completed."),503
        except (ValueError,TypeError) as exc:
            result,code=dict(error=str(exc)),400
            if isinstance(exc,LoginFailed):
                try:record_login_failure(exc.name)
                except storage.DATABASE_ERRORS:pass
            if callable(getattr(exc,'record',None)):
                try:exc.record()  # e.g. a wrong wallet MPIN, counted after the rollback
                except storage.DATABASE_ERRORS:pass
        except Exception:
            if self.path!='/api/turn':
                raise
            traceback.print_exc()
            result,code=dict(error='Unexpected error'),500
        if code>=400 and code!=403 and self.path=='/api/turn' and isinstance(a,dict):
            # A caller always hears something: the failed turn is rolled back, then answered with a spoken
            # fallback and logged for audit. Only an owned, live call gets one; anything else keeps its error.
            fallback=turn_fallback(self,a,code)
            if fallback:
                return self.send(200,json.dumps(fallback).encode(),'application/json',cookie)
        if 400<=code<500 and self.path in ('/api/approve','/api/turn','/api/decline','/api/retry') and isinstance(a,dict):
            # Log an owned failure after rollback; never serialize caller input or credentials.
            try:
                with closing(storage.connect(DB)) as audit_db,audit_db:
                    storage.begin_write(audit_db)
                    owner=self.owner(audit_db)
                    row=audit_db.execute("""SELECT c.id FROM calls c JOIN chats h ON h.id=c.id
                        WHERE h.owner=? AND (c.id=? OR c.session=?)""",(owner,a.get('call'),a.get('session'))).fetchone()
                    if row:chats.judge_bank.event(audit_db,row[0],'request failed',self.path.split('/')[-1]+' · '+str(code))
            except storage.DATABASE_ERRORS:pass
        self.send(code,json.dumps(result).encode(),'application/json',cookie)
if __name__=='__main__':
    parser=argparse.ArgumentParser()
    parser.add_argument('--port',type=int,default=8765)
    parser.add_argument('--db',type=Path,default=DB)
    parser.add_argument('--operator-key',action='store_true',help='Show the local operator key for this database')
    args=parser.parse_args()
    DB=args.db
    init()
    if args.operator_key:
        with closing(storage.connect(DB)) as db:
            print(db.execute('SELECT key FROM operator_access').fetchone()[0])
        raise SystemExit
    retriever()  # Load and index before accepting calls.
    ThreadingHTTPServer((os.environ.get('BIND_HOST','127.0.0.1'),args.port),Handler).serve_forever()
