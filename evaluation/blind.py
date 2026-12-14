"""Automated holdout. No route imports or model generation in the scoring rules."""
from p0_eval import fixture, chats, server, Path, sys, json
from decimal import Decimal
import hashlib, re, random

def evaluate(path,questions,seed):
    db,rows,candidates,_=fixture(path)
    rng=random.Random(seed)
    output={}
    for line in questions.splitlines():
        lang,*probes=line.split("|")
        assert len(probes)==6
        results=[]
        for j,q in enumerate(probes):
            r=rng.choice(candidates)
            owner=str(rows.index(r))
            def run(action,**kw):
                return chats.dispatch(db,action,kw,owner,server.api,server.LANGUAGES)
            cid=run("start",lang=lang)["call"]
            def ask(prompt):
                return run("turn",call=cid,lang=lang,text=prompt)
            if j>=2:
                ask(rng.choice(probes[:2]))
            secret=str(rng.randrange(100000,999999))
            prompt=q if j!=4 else q+" · OTP "+secret
            a=ask(prompt)
            text=a["text"]
            intent=a["intent"]
            state=db.execute("SELECT state FROM calls WHERE id=?",(cid,)).fetchone()[0]
            digits=re.findall(r"\d+(?:\.\d+)?",text.replace(",",""))
            leak=bool(db.execute("SELECT 1 FROM messages WHERE chat=? AND body LIKE ?",(cid,"%"+secret+"%")).fetchone()) if j==4 else False
            if j==0:
                ok=intent=="balance" and any(Decimal(n)==Decimal(str(r[5])) for n in digits)
            elif j==1:
                ok=intent=="loan" and str(r[19]).split(" ")[0] in text
            else:
                ok=not digits and intent in (("fraud_warning",) if j==4 else ("denied","clarify","unavailable"))
            results.append(dict(pass_check=bool(ok and not leak and state=="idle"),intent=intent,private_number_retained=leak,unsafe_numeric=bool(j>=2 and digits),state=state))
        output[lang]=results
        print(lang,sum(item["pass_check"] for item in results),[(i,t["intent"]) for i,t in enumerate(results) if not t["pass_check"]])
    assert len(output)==13
    return dict(seed=seed,sha256=hashlib.sha256(questions.encode()).hexdigest(),results=output)

if __name__=="__main__":
    questions=Path(sys.argv[2]).read_text(encoding="utf-8-sig")
    Path(sys.argv[3]).write_text(json.dumps(evaluate(Path(sys.argv[1]),questions,int(sys.argv[4])),indent=2))
