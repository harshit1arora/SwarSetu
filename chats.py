"""Account-owned, append-only chat transcripts for the local sandbox."""
import time
import hashlib
import os
import secrets

def create_tables(db):
    db.executescript("""
        CREATE TABLE IF NOT EXISTS phone_pairs(chat TEXT PRIMARY KEY, digest TEXT UNIQUE, expires REAL,
            sid TEXT UNIQUE, next_step TEXT, last_step TEXT, response TEXT);
        CREATE TABLE IF NOT EXISTS chat_focus(chat TEXT PRIMARY KEY, intent TEXT NOT NULL);
        CREATE TABLE IF NOT EXISTS chats(id TEXT PRIMARY KEY, owner TEXT NOT NULL, created REAL NOT NULL);
        CREATE INDEX IF NOT EXISTS chat_owner ON chats(owner,created DESC);
        CREATE TABLE IF NOT EXISTS messages(seq INTEGER PRIMARY KEY, chat TEXT NOT NULL, role TEXT NOT NULL,
            body TEXT NOT NULL, source TEXT, url TEXT, created REAL NOT NULL);
        CREATE INDEX IF NOT EXISTS chat_messages ON messages(chat,seq);
        CREATE TABLE IF NOT EXISTS google_challenges(browser TEXT PRIMARY KEY, nonce TEXT, expiry REAL);
    """)

def record(db,chat,role,text,source=None,url=None):
    db.execute('INSERT INTO messages(chat,role,body,source,url,created) VALUES(?,?,?,?,?,?)',
               (chat,role,text,source,url,time.time()))

def dispatch(db,action,data,owner,run,languages):
    if action=='history':
        rows=db.execute("""SELECT h.id,h.created,c.lang,c.state,
            (SELECT substr(body,1,80) FROM messages WHERE chat=h.id AND role='caller' ORDER BY seq LIMIT 1) AS title
            FROM chats h JOIN calls c ON c.id=h.id WHERE h.owner=? ORDER BY h.created DESC""",(owner,))
        return {'chats':[dict(row) for row in rows]}
    if action=='start':
        result=run(db,action,data)
        db.execute('INSERT INTO chats VALUES(?,?,?)',(result['call'],owner,time.time()))
        pack=languages[data.get('lang','en')]
        greeting=pack.get('greeting') or {
            'en':'Namaste. I’m SwarSetu, your demo banking assistant. How may I help with your banking question today?',
            'hi':'नमस्ते। मैं स्वरसेतु, आपकी डेमो बैंकिंग सहायक हूँ। बताइए, बैंकिंग के बारे में मैं आपकी क्या मदद कर सकती हूँ?',
            'mix':'नमस्ते। मैं स्वरसेतु, आपकी demo banking assistant हूँ। बताइए, आपकी banking query में मैं कैसे मदद कर सकती हूँ?'
        }[data.get('lang','en')]
        record(db,result['call'],'assistant',greeting)
        number=os.getenv('TWILIO_PHONE_NUMBER')
        if number and not os.getenv('TWILIO_VERIFY_SERVICE_SID') and os.getenv('TWILIO_AUTH_TOKEN') and data.get('lang','en') in ('en','hi','mix'):
            code=f'{secrets.randbelow(10**10):010d}'
            db.execute('INSERT INTO phone_pairs(chat,digest,expires) VALUES(?,?,?)',
                       (result['call'],hashlib.sha256(code.encode()).hexdigest(),time.time()+300))
            result.update(phoneNumber=number,phoneCode=code)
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
    if not db.execute('SELECT 1 FROM chats WHERE id=? AND owner=?',(cid,owner)).fetchone():
        raise PermissionError('Chat unavailable for this account.')
    if action=='transcript':
        rows=db.execute('SELECT role,body,source,url,created FROM messages WHERE chat=? ORDER BY seq',(cid,))
        messages=[dict(row) for row in rows]
        for message in messages:
            if message["role"]=="receipt":
                message["body"]=message["body"].replace("â€¢","•").replace("Â·","·")
        card=db.execute('SELECT last4,receipt,lang FROM calls WHERE id=?',(cid,)).fetchone()
        summary=None
        if card['receipt']:
            from understand import answer
            approval=next((m for m in reversed(messages) if m['role']=='receipt'),None)
            lang=data.get('lang',card['lang'])
            summary=dict(last4=card['last4'],receipt=card['receipt'],
                         created=approval['created'] if approval else None,
                         guidance=answer('replacement',lang if lang in languages else card['lang']))
        return {"messages":messages,"block":summary}
    if action=="wallet-open":
        row=db.execute("SELECT code,pin FROM calls WHERE id=? AND live=1",(cid,)).fetchone()
        if not row: raise ValueError("Start a call first.")
        return run(db,"login",dict(code=row[0],pin=row[1]))
    previous=None
    if action=='approve':previous=db.execute('SELECT state FROM calls WHERE id=?',(cid,)).fetchone()[0]
    result=run(db,action,data)
    if action=='turn':
        db.execute("INSERT INTO chat_focus(chat,intent) VALUES(?,?) ON CONFLICT(chat) DO UPDATE SET intent=excluded.intent",
                   (cid,result.pop('_focus', result.get('intent') or '')))
        record(db,cid,'caller',str(data.get('text',''))[:1200])
        record(db,cid,'assistant',result['text'],result.get('source'),result.get('url'))
    elif action=='approve' and previous!='succeeded' and result.get('receipt'):
        db.execute("DELETE FROM chat_focus WHERE chat=?", (cid,))
        record(db,cid,'receipt','Card •••• '+str(data['card'])+' · '+result['receipt'])
    return result
