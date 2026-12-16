"""Verified standalone IVR with account-scoped challenges bound to a signed CallSid."""
import re
import time
from contextlib import closing
from flask import request
from backend import chats
from backend import mobile_auth
import server
from backend import storage

def customer_owner(db,phone,pin=None):
    from backend import customers, step_up
    cif,_,_=customers.lookup(db,phone)
    row=db.execute("SELECT owner FROM bank_pair WHERE customer=?",(cif,)).fetchone()
    if not row:raise ValueError()
    step_up.check_number(db,row[0],phone)
    if pin is not None and not customers.check_pin(db,row[0],pin):raise ValueError()
    return row[0]

def verify_owner(db,phone,pin):
    if server.customers.enabled():return customer_owner(db,phone,pin)
    return mobile_auth.verify_pin(db,phone,pin)

def handle(action,sid,root,origin,add,say):
    def gather(next_action,prompt,lang="en",**opts):
        menu=add(root,"Gather",action=origin+"/phone/"+next_action,method="POST",timeout="15",**opts)
        say(menu,prompt,lang)
        add(root,"Hangup")
    phone=request.form.get("From","")
    if action=="incoming":
        gather("language","Say English, Hindi or Hinglish, or press one, two or three.",input="dtmf speech",numDigits="1",language="en-IN")
        return
    if not re.fullmatch(r"\+[1-9]\d{7,14}",phone):raise ValueError()
    digits=request.form.get("Digits","")
    if action=="language":
        spoken=request.form.get("SpeechResult","").lower().strip(" .।")
        lang={"1":"en","2":"hi","3":"mix","english":"en","hindi":"hi","हिन्दी":"hi","हिंदी":"hi","hinglish":"mix","हिंग्लिश":"mix"}.get(digits or spoken)
        if not lang:raise ValueError()
        with closing(storage.connect(server.DB)) as db,db:
            storage.begin_write(db)
            if server.customers.enabled():customer_owner(db,phone)
            elif not db.execute("SELECT 1 FROM mobile_users WHERE phone=?",(phone,)).fetchone():raise ValueError()
            inserted=db.execute("INSERT INTO phone_auth VALUES(?,?,?,?,?) ON CONFLICT(sid) DO NOTHING",(sid,phone,lang,"otp",time.time()+300)).rowcount
        if inserted:mobile_auth.verify(phone)
        gather("otp","Enter the six-digit SMS code." if lang=="en" else "एस एम एस का छह अंकों वाला कोड डालें।",lang,input="dtmf",numDigits="6")
        return
    with closing(storage.connect(server.DB)) as db:
        row=db.execute("SELECT lang,phase FROM phone_auth WHERE sid=? AND phone=? AND expires>?",(sid,phone,time.time())).fetchone()
    if not row or row[1]!=action:raise ValueError()
    lang=row[0]
    if action=="otp":
        mobile_auth.verify(phone,digits)
        with closing(storage.connect(server.DB)) as db,db:
            if not db.execute("UPDATE phone_auth SET phase='mpin' WHERE sid=? AND phase='otp'",(sid,)).rowcount:raise ValueError()
        gather("mpin","Enter your MPIN, then press hash." if lang=="en" else "अपना एम पिन डालें और हैश दबाएँ।",lang,input="dtmf",numDigits="6")
        return
    if not mobile_auth.limit("mpin:"+phone,5,600):raise ValueError()
    with closing(storage.connect(server.DB)) as db,db:
        storage.begin_write(db)
        owner=verify_owner(db,phone,digits)
        if not db.execute("DELETE FROM phone_auth WHERE sid=? AND phase='mpin' AND expires>?",(sid,time.time())).rowcount:raise ValueError()
        chat=chats.dispatch(db,"start",{"lang":lang,"ivr":True},owner,server.api,server.LANGUAGES)
        db.execute("INSERT INTO phone_pairs(chat,sid,expires) VALUES(?,?,?)",(chat["call"],sid,time.time()+600))
    add(root,"Redirect",origin+"/phone/pair",method="POST")
