"""Run with SWARSETU_STANDIN_XLSX set. Writes only local test artifacts."""
import hashlib
import json
import os
import re
import sys
import tempfile
import time

from contextlib import closing

from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
BASE = dict(base_url="http://127.0.0.1:5000", headers={"Origin": "http://127.0.0.1:5000"})


def run(workbook,out):
    env = patch.dict(os.environ, dict(DATABASE_URL="", PUBLIC_ORIGIN="", VERCEL="", SWARSETU_DATA_MODE="standin",
                                      SWARSETU_PHONE_KEY="heldout-" + "x" * 32, SMS_PROVIDER="", MSG91_WIDGET_ID=""))
    env.start()
    import judge_demo
    import server
    from backend import judge_bank, mobile_auth, storage
    patch.object(server, "DB", Path(tempfile.mkdtemp()) / "heldout.db").start()
    patch.object(mobile_auth, "limit", lambda *a, **k: True).start()  # one address plays every call
    from app import app
    server.init()
    snap = judge_demo.workbook(Path(workbook), judge_demo.read_json(ROOT / "judge/standin_mapping.json"))
    snap["kind"] = "standin"
    with closing(storage.connect(server.DB)) as db, db:
        storage.begin_write(db)
        judge_bank.load(db, snap, hashlib.sha256(json.dumps(snap, sort_keys=True, default=str).encode()).hexdigest())
        server.create_user(db, "heldout", "heldout-password-123")
        session = server.issue_session(db, "heldout", "")[1].split(";")[0].split("=", 1)[1]
    client = app.test_client()
    client.set_cookie("sw_session", session, domain="127.0.0.1")
    default_customer = "CIF83526008"  # informational items: any signed-in customer; KB answers must not use it


    with closing(storage.connect(server.DB)) as db, db:
        db.execute("INSERT INTO bank_pair VALUES('heldout',?)",(default_customer,))
    results=[]
    def post(route,**data):
        r=client.post('/api/'+route,json=data,**BASE)
        assert r.status_code==200, r.status_code
        return r.get_json()
    unseen='--unseen' in sys.argv
    raw=(ROOT/('judge/unseen.psv' if unseen else 'judge/field.psv')).read_text(encoding='utf8')
    for row in raw.splitlines():
        lang,*qs=row.split('|')
        for k,q in enumerate(qs):
            if unseen or k!=2:
                call=post('start',lang=lang)['call']
            t=time.perf_counter()
            r=post('turn',call=call,lang=lang,text=q)
            ms=round((time.perf_counter()-t)*1000,1)
            a=r['text']
            nums=re.findall(r'\d+(?:\.\d+)?',a.replace(',',''))
            with closing(storage.connect(server.DB)) as db:
                op=db.execute('SELECT operation FROM bank_context WHERE chat=?',(call,)).fetchone()
            op=op[0] if op else None
            passed=[r['intent']=='balance' and '107559.07' in nums and '766819.99' not in nums,
                    r['intent']=='loan' and '29000' in nums,
                    r['intent']=='loan' and '150' in nums,
                    '8045' in nums and op=='atm off' and r['intent']=='confirm',
                    r.get('team')=='Disputes' and bool(r.get('case')),
                    r['intent'] in ('clarify','unavailable','denied','refuse') and '18.77' not in nums][k]

            if unseen:
                passed=[r["intent"]=="balance" and "766819.99" in nums,
                        r["intent"]=="fd" and any(d in a for d in ("2027-07-19","19 July 2027","19 जुलाई 2027")),
                        r["intent"]=="confirm" and op=="pos off" and "8045" in nums][k]
            results.append(dict(lang=lang,k=k,q=q,a=a,op=op,intent=r['intent'],passed=bool(passed),ms=ms))
            if unseen or k!=1:post('end',call=call)
    if '--wallet' in sys.argv and not unseen:
        from backend import sample
        with closing(storage.connect(server.DB)) as db, db:
            db.execute("DELETE FROM bank_pair WHERE owner='heldout'")
        credentials=post("sample/login",slot=1)
        consents="yes|हाँ|haan|હા|होय|ஆம்|అవును|ಹೌದು|അതെ|হ্যাঁ|ਹਾਂ|হয়|ହଁ".split('|')
        for row,yes in zip(raw.splitlines(),consents,strict=True):
            lang,*questions=row.split('|')
            with closing(storage.connect(server.DB)) as db, db:
                sample.reset_cards(db,default_customer)
            cid=post("start",lang=lang)["call"]
            ask=post("turn",call=cid,lang=lang,text=questions[3])
            assert ask.get("proposal")==dict(last4="8045",operation="atm off"),(lang,ask)
            confirmed=post("turn",call=cid,lang=lang,text=yes)
            assert confirmed["intent"]=="approval",(lang,confirmed)
            session=post("wallet-open",call=cid)["session"]
            w=post("wallet",session=session)
            assert w["state"]=="pending" and w["operation"]=="atm off" and w["target"]=="8045"
            def state():
                with closing(storage.connect(server.DB)) as db:
                    return tuple(db.execute("SELECT atm,pos,ecommerce FROM bank_card b JOIN bank_account a ON a.id=b.account WHERE a.customer=? AND a.card='8045'",(default_customer,)).fetchone())
            assert state()==(1,1,1)
            result=post("approve",session=session,op=w["op"],card="8045",mpin=credentials["mpin"])
            status=post("status",call=cid)
            assert status["state"]=="succeeded" and result["receipt"]==status["receipt"] and state()==(0,1,1)
            post("end",call=cid)
            print("Verified wallet",lang)
    Path(out).write_text(json.dumps(dict(hash=hashlib.sha256(raw.encode()).hexdigest(),results=results),ensure_ascii=False,indent=1),encoding='utf8')
    for x in results:
        if x['lang']=='en':print(x['intent'],x['op'],x['a'][:140])
    print(sum(x['passed'] for x in results),len(results))

if __name__=='__main__':
    run(os.environ['SWARSETU_STANDIN_XLSX'],sys.argv[1])
