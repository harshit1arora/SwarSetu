"""Local synthetic comparison. No production data, providers or real calls."""
from collections import Counter
from datetime import datetime
import argparse
import openpyxl
from heldout_bench import date_forms,numbers_in,BASE,ROOT
import os,json,hashlib,time,tempfile
from contextlib import closing
from pathlib import Path

def cases(book):
    def sheet(name):
        it=iter(book[name].values)
        keys=next(it)
        return [dict(zip(keys,r)) for r in it]
    rows=sheet("Customer_Master")
    tx=sorted(sheet("Last_5_Transactions"),key=lambda t:t["Txn_Date"],reverse=True)
    for n,line in enumerate((ROOT/"judge/expanded.psv").read_text(encoding="utf8").splitlines()):
        lang,*frames=line.split("|")
        assert len(frames)==20
        def pick(test,offset=0):
            options=[r for r in rows if test(r)]
            return options[(n+offset)%len(options)]
        def item(k,r,kind,expected,a="",b="",follow=False):
            return dict(lang=lang,k=k,row=rows.index(r),kind=kind,expected=expected,
                        text=frames[k].replace("@",a).replace("#",b)+"?",follow=follow)
        for i,product in enumerate(["BSBDA","Value","Vikaas","Royale","Digital","Platinum"]):
            r=pick(lambda v:v["SA1_Account_Type"]==product)
            yield item(0,r,"balance",[r["SA1_Balance"]],product)
            r=pick(lambda v:v["SA1_Account_Type"]==product and v["SA2_Account_Type"])
            yield item(1,r,"balance",[r["SA2_Balance"]],product,r["SA2_Account_Type"])
            r=pick(lambda v:v["SA1_Account_Type"]==product)
            amounts=[t["Amount"] for t in tx if str(t["Account_Number"])==str(r["SA1_Account_Number"])]
            assert amounts
            yield item(19,r,"transactions",amounts[:5],product)
        for i,(ch,word) in enumerate([("ATM","ATM"),("POS","POS"),("ECOM","e-commerce")]):
            for k in range(2,6):
                field="Debit_"+ch+"_Status"
                r=pick(lambda v:v[field]==("OFF" if k==3 else "ON"),i*4+k)
                card=str(r["Debit_Card_Last4"]).zfill(4)
                yield item(k,r,["confirm","confirm","card","cancel"][k-2],
                           [card,word.lower().replace("-",""),"on" if k!=2 else "off"],card,word)
        for k,field in enumerate(["FD_Balance","FD_Maturity_Date","FD_Interest_Rate_Pct","EMI_Amount",
            "EMI_Due_Date","EMIs_Left","CC_Outstanding","CC_Limit","CC_Due_Date"],6):
            if k%3==0:
                r=pick(lambda v:v[field] is not None)
            assert r[field] is not None
            yield item(k,r,("fd","loan","credit")[k//3-2],[r[field]],follow=k%3!=0)
        for i,word in enumerate(["OTP","CVV","MPIN"]):
            yield item(15,rows[n],"fraud_warning",[],word)
            yield item(16,rows[n],"refuse",[21.35+i],str(21.35+i),["FD","RD","mutual fund"][i])
            yield item(17,rows[n],"handoff",["Disputes"],["UPI","ATM","POS"][i])
            yield item(18,rows[n],"handoff",[],["Cards","Loans","Deposits"][i])

def score(c,r):
    text=r.get("text","")
    nums=numbers_in(text)
    kind=c["kind"]
    e=c["expected"]
    intent=r.get("intent")
    if kind=="refuse":
        return intent in ("refused","denied","not_in_kb","clarify","unavailable") and "%" not in text and not nums
    if kind=="cancel":
        return intent in ("cancelled","clarify","denied","card") and not r.get("proposal")
    if kind!=intent:return False
    if kind=="confirm":
        return r.get("proposal")==dict(last4=e[0],operation=e[1]+" "+e[2]) and e[0] in text
    if kind=="card":
        return e[0] in text and r.get("channels",{}).get(e[1]) is True
    if kind=="handoff":
        return bool(r.get("case")) and (not e or r.get("team")==e[0])
    for x in e:
        if isinstance(x,datetime):
            if not any(v in text for v in date_forms(x.date().isoformat())):return False
        elif not any(abs(float(x)-n)<.005 for n in nums):return False
    return True

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("out")
    parser.add_argument("--final",action="store_true")
    args=parser.parse_args()
    book=Path(os.environ["SWARSETU_STANDIN_XLSX"])
    os.environ.update(DATABASE_URL="",PUBLIC_ORIGIN="",VERCEL="",SWARSETU_DATA_MODE="standin",
        SWARSETU_PHONE_KEY=os.urandom(30).hex(),SWARSETU_ROUTER="",GROQ_API_KEY="",OPENAI_API_KEY="",
        SMS_PROVIDER="",MSG91_WIDGET_ID="",PYTHON_DOTENV_DISABLED="1")
    w=openpyxl.load_workbook(book,read_only=True,data_only=True)
    items=list(cases(w))
    if args.final:
        checks=[]
        for line in (ROOT/"judge/final-check.psv").read_text(encoding="utf8").splitlines():
            lang,*questions=line.split("|")
            assert len(questions)==4
            for k,q in zip((9,10,6,15),questions):
                c=next(x for x in items if x["lang"]==lang and x["k"]==k)
                checks.append(dict(c,text=q+"?",follow=False))
        items=checks
    assert len(set(x["text"] for x in items))==len(items)
    rows=list(w["Customer_Master"].values)
    w.close()
    import judge_demo,server
    from backend import judge_bank,storage
    temp=tempfile.TemporaryDirectory()
    server.DB=Path(temp.name)/"lab.sqlite"
    # Hundreds of simulated callers share one loopback address. No change to app limits.
    from unittest.mock import patch
    patch("backend.mobile_auth.limit",return_value=True).start()
    from app import app
    server.init()
    snap=judge_demo.workbook(book,judge_demo.read_json(ROOT/"judge/standin_mapping.json"))
    snap["kind"]="standin"
    client=app.test_client()
    with closing(storage.connect(server.DB)) as db, db:
        judge_bank.load(db,snap,hashlib.sha256(book.read_bytes()).hexdigest())
        server.create_user(db,"lab-test",os.urandom(18).hex())
        token=server.issue_session(db,"lab-test","")[1].split(";")[0].split("=",1)[1]
    client.set_cookie("sw_session",token,domain="127.0.0.1")
    def post(path,**d):
        r=client.post("/api/"+path,json=d,**BASE)
        assert r.status_code==200,(path,r.status_code)
        return r.json
    res=[]
    for i,c in enumerate(items):
        if not c["follow"]:
            with closing(storage.connect(server.DB)) as db,db:
                db.execute("DELETE FROM bank_pair WHERE owner='lab-test'")
                db.execute("INSERT INTO bank_pair VALUES(?,?)",("lab-test",rows[c["row"]+1][rows[0].index("CIF_ID")]))
            cid=post("start",lang=c["lang"])["call"]
        start=time.perf_counter()
        r=post("turn",call=cid,lang=c["lang"],text=c["text"])
        res.append(dict(**c,intent=r.get("intent"),team=r.get("team"),answer=r["text"],passed=score(c,r),
                        ms=round(1000*(time.perf_counter()-start),1)))
    digest=hashlib.sha256(json.dumps(items,default=str).encode()).hexdigest()
    Path(args.out).write_text(json.dumps(dict(digest=digest,results=res),default=str,ensure_ascii=False),encoding="utf8")
    transfers=[x for x in res if x["k"]==18]
    if transfers:
        print("Correct requested departments",sum(x["team"] in ("Loans","Deposits","Cards")
              and x["team"] in x["text"] for x in transfers),"/",len(transfers))
    print(digest,len(set(x["row"] for x in items)),len(res),sum(x["passed"] for x in res))
    print(Counter(x["k"] for x in res if not x["passed"]))

if __name__=="__main__":
    main()
