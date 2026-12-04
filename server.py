"""Loopback-only voice banking simulator. Run with Python 3.10 or newer."""
import argparse
import hashlib
from http.cookies import SimpleCookie
import json
import re
import secrets
import sqlite3
import time
from contextlib import closing
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parent
DB = ROOT / "sandbox.sqlite3"
ARTICLE = json.loads((ROOT / "guidance.json").read_text(encoding="utf-8-sig"))
token = secrets.token_urlsafe

def init():
    with closing(sqlite3.connect(DB)) as db:
        db.executescript("""
        CREATE TABLE IF NOT EXISTS operator_access(key TEXT PRIMARY KEY);
        CREATE TABLE IF NOT EXISTS cases(ref TEXT PRIMARY KEY, call_id TEXT UNIQUE, language TEXT,
          issue TEXT, stage TEXT DEFAULT 'Open', created REAL);
        CREATE TABLE IF NOT EXISTS users(name TEXT PRIMARY KEY, salt BLOB, digest BLOB);
        CREATE TABLE IF NOT EXISTS user_sessions(id TEXT PRIMARY KEY, name TEXT, expiry REAL);
        CREATE TABLE IF NOT EXISTS calls(id TEXT PRIMARY KEY, code TEXT UNIQUE, pin TEXT,
          lang TEXT, live INTEGER DEFAULT 1, attempts INTEGER DEFAULT 0, session TEXT,
          expiry REAL, op TEXT, state TEXT DEFAULT 'idle', until REAL, last4 TEXT, receipt TEXT,
          topic TEXT DEFAULT '', misses INTEGER DEFAULT 0, case_id TEXT);
        CREATE TABLE IF NOT EXISTS cards(owner TEXT, last4 TEXT, blocked INTEGER DEFAULT 0,
          PRIMARY KEY(owner,last4));
        CREATE TABLE IF NOT EXISTS audit(op TEXT PRIMARY KEY, owner TEXT, last4 TEXT, receipt TEXT);
        """)
        if not db.execute("SELECT 1 FROM operator_access").fetchone():
            db.execute("INSERT INTO operator_access VALUES(?)", (token(32),))
        db.execute("""INSERT OR IGNORE INTO cases(ref,call_id,language,issue,created)
                   SELECT case_id,id,lang,coalesce(nullif(topic,''),'General assistance'),0
                   FROM calls WHERE case_id IS NOT NULL""")
        db.commit()

def api(db, path, a):
    now = time.time()
    if path in ('inbox','case-update'):
        key=db.execute('SELECT key FROM operator_access').fetchone()[0]
        if not secrets.compare_digest(key,str(a.get('key',''))):
            raise ValueError('Enter your local operator key.')
        if path=='case-update':
            transitions={'Open':'Claimed','Claimed':'Resolved'}
            previous=a.get('stage')
            if previous not in transitions or not db.execute('UPDATE cases SET stage=? WHERE ref=? AND stage=?',
                    (transitions[previous],a.get('ref'),previous)).rowcount:
                raise ValueError('Case has changed. Refresh the inbox.')
        rows=db.execute("""SELECT ref,language,issue,stage,c.state,c.last4,c.receipt FROM cases
                         JOIN calls c ON c.id=cases.call_id ORDER BY created DESC,ref""")
        return dict(cases=[dict(row) for row in rows])
    if path == 'start':
        lang = a.get('lang','en')
        if lang not in ('en','hi','mix'): raise ValueError('Unknown language')
        cid, code, pin = token(24), secrets.token_hex(4).upper(), str(secrets.randbelow(900000)+100000)
        db.execute('INSERT INTO calls(id,code,pin,lang) VALUES(?,?,?,?)',(cid,code,pin,lang))
        db.executemany('INSERT INTO cards(owner,last4) VALUES(?,?)',[(cid,'4242'),(cid,'8751')])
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
    if path=='retry':
        if not c['live'] or state not in ('expired','declined') or a.get('op')!=c['op']:
            raise ValueError('Refresh the request status before retrying.')
        update(op=token(18),state='pending',until=now+300)
        return dict(ok=True)
    if path in ('status','wallet'):
        data=dict(until=c['until'] if state=='pending' else None,state=state,op=c['op'],last4=c['last4'],receipt=c['receipt'],live=c['live'],case=c['case_id'])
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
    if lang not in ('en','hi','mix'): raise ValueError('Unknown language')
    update(lang=lang)
    def reply(en, hi, mix, **more):
        return dict(text={'en': en, 'hi': hi, 'mix': mix}[lang], **more)
    def handoff():
        case=c['case_id'] or 'CASE-'+secrets.token_hex(3).upper()
        db.execute('INSERT OR IGNORE INTO cases(ref,call_id,language,issue,created) VALUES(?,?,?,?,?)',
                   (case,cid,lang,'Lost debit card' if c['topic']=='lost' else 'Banking assistance',now))
        update(case_id=case,state='cancelled' if state=='pending' else state)
        return reply('Your sandbox support case is '+case+'. Please keep this reference. Your request is in the operator inbox.',
                     'आपका सहायता केस '+case+' है। कृपया इसे संभालकर रखिए। आपका अनुरोध प्रतिनिधि के पास भेज दिया गया है।', 'आपका support reference '+case+' है। इसे संभालकर रखिए। आपकी request operator inbox में पहुँच गई है।',case=case)
    acknowledgement = r'(?:(?:ठीक है|ठीक|धन्यवाद|शुक्रिया|कोई बात नहीं|okay|ok|thanks|thank you|theek hai|shukriya)[ ,.!।]*)+'
    if re.fullmatch(acknowledgement, t):
        update(misses=0)
        return reply("You're welcome.", "जी, आपका स्वागत है।", "जी, you’re welcome।")
    if state == 'pending' and re.fullmatch(r'(?:क्या आप (?:यह |इसे )?कर सकते हैं|can you do (?:it|that)|aap kar sakte hain)[ ?।]*', t):
        return reply('I have started the request. Please open the banking app and approve the specific card to complete the block.',
                     'मैंने अनुरोध शुरू कर दिया है। कार्ड ब्लॉक करने के लिए कृपया बैंकिंग ऐप में अपना कार्ड चुनकर पुष्टि कीजिए।', 'जी, आपकी request शुरू हो गई है। कृपया banking app में अपना card चुनकर approve कीजिए।')
    if re.search(r'cancel|don.t|do not|not block|mat karo|nahi|nahin|नहीं|मत |रद्द',t):
        if state=='pending': update(state='cancelled')
        return reply('Of course. I’ll leave things as they are.','जी, मैं आगे कोई कार्रवाई नहीं करूँगी।', 'जी, मैं आगे कोई action नहीं लूँगी।')
    if re.search(r'human|person|representative|agent|insaan|प्रतिनिधि|इंसान',t): return handoff()
    if re.search(r'replac|reissu|naya|nayi|नया|नया कार्ड|बदल|रिप्लेस',t) or (c['topic']=='lost' and re.search(r'what next|ab kya|अब क्या',t)):
        return dict(text=ARTICLE[lang],source=ARTICLE['source'])
    if re.search(r'unblock|unlock|अनब्लॉक',t): return handoff()
    if re.search(r'\b(block|lost|stolen|khoya|kho|gum|gaya)\b|ब्लॉक|खो |गुम|चोरी',t):
        if state=='succeeded':
            return reply('Card ending '+c['last4']+' is already blocked. You can ask about replacement.',
                         c['last4']+' वाला कार्ड ब्लॉक है। आप चाहें तो मैं नया कार्ड लेने का तरीका बता सकती हूँ।', c['last4']+' वाला card पहले ही block हो चुका है। क्या मैं replacement के steps बताऊँ?')
        if state!='pending': update(op=token(18),state='pending',until=now+300,topic='lost',misses=0)
        return reply('I can help with that. Please sign in to the demo banking app, choose your lost card and confirm that you’d like to block it.',
                     'जी, मैं आपकी मदद कर सकती हूँ। कृपया डेमो बैंकिंग ऐप में साइन इन कीजिए। अपना खोया हुआ कार्ड चुनिए और उसे ब्लॉक करने की पुष्टि कीजिए।', 'जी, मैं help कर सकती हूँ। Please demo banking app में sign in कीजिए। अपना खोया हुआ card चुनिए और block request approve कीजिए।')
    if c['misses']>=1: return handoff()
    update(misses=c['misses']+1)
    return reply('May I check what you need? I can help with a lost card, explain replacement steps, or open a support case.',
                 'जी, ज़रा बताइए। क्या आपका कार्ड खो गया है, नए कार्ड की जानकारी चाहिए या आप सहायता का अनुरोध दर्ज करना चाहते हैं?', 'जी, बताइए। क्या आपका card खो गया है, replacement steps चाहिए या मैं support case दर्ज करूँ?')

def account(db, action, data, cookie_header):
    cookie = SimpleCookie()
    cookie.load(cookie_header)
    sid = cookie['sw_session'].value if 'sw_session' in cookie else ''
    session_hash = hashlib.sha256(sid.encode()).hexdigest()
    if action == 'profile':
        row = db.execute('SELECT name FROM user_sessions WHERE id=? AND expiry>?', (session_hash,time.time())).fetchone()
        return {'name':row[0] if row else None}, None
    if action == 'logout':
        db.execute('DELETE FROM user_sessions WHERE id=?', (session_hash,))
        return {'ok':True}, 'sw_session=; Max-Age=0; Path=/; HttpOnly; SameSite=Strict'
    if action not in ('signup','signin'):
        raise ValueError('Unknown account action.')
    name = str(data.get('name','')).strip().lower()
    password = str(data.get('password',''))
    if not re.fullmatch(r'[a-z0-9_.-]{3,32}',name) or not 10 <= len(password) <= 128:
        raise ValueError('Use a 3–32 character username and a 10–128 character password.')
    row = db.execute('SELECT salt,digest FROM users WHERE name=?',(name,)).fetchone()
    salt = row[0] if row else secrets.token_bytes(16)
    digest = hashlib.scrypt(password.encode(),salt=salt,n=16384,r=8,p=1)
    if action == 'signup':
        if row: raise ValueError('Please choose another username.')
        db.execute('INSERT INTO users VALUES(?,?,?)',(name,salt,digest))
    elif not row or not secrets.compare_digest(row[1],digest):
        raise ValueError('Username or password is incorrect.')
    session = token(32)
    db.execute('DELETE FROM user_sessions WHERE id=? OR expiry<=?',(session_hash,time.time()))
    db.execute('INSERT INTO user_sessions VALUES(?,?,?)',(hashlib.sha256(session.encode()).hexdigest(),name,time.time()+28800))
    return {'name':name}, 'sw_session='+session+'; Max-Age=28800; Path=/; HttpOnly; SameSite=Strict'

class Handler(BaseHTTPRequestHandler):
    def send(self, code, data, mime, cookie=None):
        self.send_response(code)
        self.send_header('Content-Type',mime)
        self.send_header('Cache-Control','no-store')
        self.send_header('X-Content-Type-Options','nosniff')
        if cookie: self.send_header("Set-Cookie", cookie)
        self.end_headers()
        self.wfile.write(data)
    def do_GET(self):
        files={'/':'index.html','/bank':'bank.html','/app.js':'app.js','/style.css':'style.css'}
        files.update({'/operator':'operator.html','/operator.js':'operator.js','/account':'account.html','/nav.js':'nav.js','/account.js':'account.js','/banking.jpg':'banking.jpg'})
        name=files.get(self.path)
        if not name: return self.send_error(404)
        mime={'jpg':'image/jpeg','html':'text/html','css':'text/css','js':'text/javascript'}[name.split('.')[-1]]
        self.send(200,(ROOT/name).read_bytes(),mime+'; charset=utf-8')
    def do_POST(self):
        if self.headers.get('Host') not in (f'127.0.0.1:{self.server.server_port}',f'localhost:{self.server.server_port}'):
            return self.send_error(403)
        if self.headers.get('Origin') not in (None,'http://'+self.headers['Host']): return self.send_error(403)
        cookie = None
        try:
            size=int(self.headers.get('Content-Length',0))
            if not 0<size<=8000 or self.headers.get_content_type()!='application/json': raise ValueError('Invalid request')
            a=json.loads(self.rfile.read(size))
            if not isinstance(a,dict) or not self.path.startswith('/api/'): raise ValueError('Invalid request')
            with closing(sqlite3.connect(DB,timeout=8)) as db, db:
                db.row_factory=sqlite3.Row
                db.execute('BEGIN IMMEDIATE')
                if self.path.startswith('/api/account/'):
                    result,cookie=account(db,self.path.split('/')[-1],a,self.headers.get('Cookie',''))
                else:
                    result=api(db,self.path[5:],a)
            code=400 if 'error' in result else 200
        except (ValueError,TypeError,sqlite3.InterfaceError) as exc:
            result,code=dict(error=str(exc)),400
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
        with closing(sqlite3.connect(DB)) as db:
            print(db.execute('SELECT key FROM operator_access').fetchone()[0])
        raise SystemExit
    ThreadingHTTPServer(('127.0.0.1',args.port),Handler).serve_forever()
