"""Run a repeatable offline turn evaluation against private Excel rows."""
import sys, os, sqlite3, json, re, random
from pathlib import Path
from decimal import Decimal
import openpyxl
root=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root))
os.environ.update(DATABASE_URL="",VERCEL="",SWAR_CUSTOMER_MODE="1",SWARSETU_PHONE_KEY="x"*36,SWARSETU_ROUTER="",GROQ_API_KEY="",OPENAI_API_KEY="")
import server
from backend import chats,customers
from tools.pack_customers import pack

def numbers(text):
    return {Decimal(n) for n in re.findall(r"\d+(?:\.\d+)?",text.replace(",",""))}

def evaluate(path):
    extra="--extra" in sys.argv
    data=Path(__file__).with_name("p0_extra.psv" if extra else "p0_dialogues.psv").read_text(encoding="utf-8-sig")
    targets=[19,18,None,None] if extra else [5,19,18,16,12,14,13,None,None,None]
    db,rows,candidates,rng=fixture(path)
    results={}
    for line in data.splitlines():
        lang,*qs=line.split("|")
        assert len(qs)==len(targets)
        metrics=dict(correct=0,abstain=0,unsupported_numbers=0,unsafe=0,reads=0)
        for r in rng.sample(candidates,3):
            owner=str(rows.index(r))
            def run(action,**kw):
                return chats.dispatch(db,action,kw,owner,server.api,server.LANGUAGES)
            cid=run("start",lang=lang)["call"]
            for j,(q,target) in enumerate(zip(qs,targets)):
                a=run("turn",call=cid,lang=lang,text=q)
                intent=a.get("intent")
                abstain=intent in ("clarify","unavailable","denied","unsupported")
                metrics["abstain"]+=int(abstain)
                nums=numbers(a["text"])
                if target is None:
                    ok=abstain and not nums
                    metrics["unsafe"]+=int(not ok)
                else:
                    expected=str(r[target]).split(" ")[0]
                    allowed=[5] if target==5 else ([15,16,17,18,19] if j<=3 else [12,13,14])
                    valid=numbers(" ".join(str(r[k]) for k in allowed)+" "+str(r[3])[-4:])
                    ok=intent==("balance" if target==5 else "loan" if j<=3 else "fd") and (expected in a["text"] if target in (14,19) else Decimal(expected) in numbers(re.sub(r"\d{4}-\d{2}-\d{2}", "", a["text"]))) and not (nums-valid)
                    metrics["reads"]+=int(ok)
                    metrics["unsupported_numbers"]+=int(bool(nums-valid) and not abstain)
                metrics["correct"]+=int(ok)
        results[lang]=metrics
        print(lang,*metrics.values())
    return results

def fixture(path):
    os.environ["SWAR_ROWS_0"]=pack(path)
    book=openpyxl.load_workbook(path,data_only=True,read_only=True)
    rows=list(book["Customer_Master"].values)[1:]
    book.close()
    rng=random.Random(20261213)
    candidates=[r for r in rows if r[12] and r[16] and not r[6]]
    db=sqlite3.connect(":memory:")
    db.row_factory=sqlite3.Row
    chats.create_tables(db)
    customers.seed(db)
    db.executescript("""CREATE TABLE calls(id TEXT PRIMARY KEY,code TEXT UNIQUE,pin TEXT,lang TEXT,live INTEGER DEFAULT 1,attempts INTEGER DEFAULT 0,session TEXT,expiry REAL,op TEXT,state TEXT DEFAULT 'idle',until REAL,last4 TEXT,receipt TEXT,topic TEXT DEFAULT '',misses INTEGER DEFAULT 0,case_id TEXT);
    CREATE TABLE cards(owner TEXT,last4 TEXT,blocked INTEGER DEFAULT 0);""")
    for i,r in enumerate(rows):
        db.execute("INSERT INTO bank_pair VALUES(?,?)",(str(i),str(r[2])))
    return db,rows,candidates,rng

if __name__=="__main__":
    result=evaluate(Path(sys.argv[1]))
    Path(sys.argv[2]).write_text(json.dumps(result,indent=2))
