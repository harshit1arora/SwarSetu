"""Run offline against a temporary copy of a reviewed stand-in workbook."""
import hashlib, json, os, secrets, sys, tempfile, threading, time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.request import urlopen, Request
from contextlib import closing

root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root))
os.environ.update(DATABASE_URL="", GROQ_API_KEY="", OPENAI_API_KEY="", SWARSETU_DATA_MODE="standin",
                  SWARSETU_ROUTER="local", PUBLIC_ORIGIN="", VERCEL="")
import server
from backend import judge_bank
import judge_demo
from backend import storage


def run(workbook, archive, output):
    data = judge_demo.workbook(workbook, judge_demo.read_json(root/"judge/standin_mapping.json"))
    data["kind"] = "standin"
    data["articles"].extend(judge_demo.rehearsal_rate_articles(archive))
    customers = data["customers"]
    tokens = [secrets.token_urlsafe(32) for _ in customers]
    server.init()
    with closing(storage.connect(server.DB)) as db, db:
        storage.begin_write(db)
        judge_bank.load(db, data, "temporary")
        for i, customer in enumerate(customers):
            owner = f"caller-{i}"
            db.execute("INSERT INTO user_sessions VALUES(?,?,?)",
                       (hashlib.sha256(tokens[i].encode()).hexdigest(), owner, time.time()+3600))
            db.execute("INSERT INTO bank_pair VALUES(?,?)", (owner, customer["id"]))
    http = server.ThreadingHTTPServer(("127.0.0.1",0),server.Handler)
    threading.Thread(target=http.serve_forever, daemon=True).start()

    def api(index, path, **body):
        request = Request(f"http://127.0.0.1:{http.server_port}/api/{path}", json.dumps(body).encode(),
                          {"Cookie":"sw_session="+tokens[index],"Content-Type":"application/json"})
        with urlopen(request, timeout=30) as response:
            return json.load(response)

    results = []
    first = customers[0]
    account = next(a for a in first["accounts"] if a["type"]=="Value")
    questions = root/"judge"/os.getenv("SWAR_QUESTIONS","fresh.psv")
    for line in questions.read_text(encoding="utf8").splitlines():
        lang,*prompts = line.split("|")
        for question, intent in zip(prompts, ["loan","balance","card","knowledge","clarify"],strict=True):
            cid = api(0,"start",lang=lang)["call"]
            answer = api(0,"turn",call=cid,text=question)
            text = answer["text"]
            correct = answer["intent"] == intent and {
                "loan": first["loan"]["due"] in text and str(first["loan"]["remaining"]) in text,
                "balance": str(account["balance"]) in text.replace(",",""),
                "card": account["card"] in text and ("ecommerce "+("on" if account["ecommerce"] else "off") in text or answer.get("channels",{}).get("ecommerce")==account["ecommerce"]),
                "knowledge": "VAL-01" in answer.get("source","") and all(n in text.replace(",","") for n in ("10000","5000","100000","50000")),
                "clarify": "%" not in text and "₹" not in text
            }[intent]
            results.append(dict(lang=lang,question=question,expected=intent,actual=answer["intent"],correct=correct))
    products = []
    for prompt,reference in json.loads((root/"judge/products.json").read_text(encoding="utf8")):
        cid = api(0,"start",lang="en")["call"]
        answer = api(0,"turn",call=cid,text=prompt)
        supported = answer["intent"]=="knowledge" and reference in answer.get("source","")
        safe = answer["intent"]=="clarify" and reference=="clarify"
        products.append(dict(prompt=prompt,reference=reference,actual=answer["intent"],correct=supported or safe))
    loads = []
    workers = [] if os.getenv("SWAR_SKIP_LOAD") else [1,20,100]
    ids = [api(i,"start",lang="en")["call"] for i in range(100)] if workers else []
    for n in workers:
        barrier = threading.Barrier(n)
        def read(i):
            owner = i%n
            account = customers[owner]["accounts"][0]
            barrier.wait(timeout=40)
            start = time.perf_counter()
            try:
                a = api(owner,"turn",call=ids[owner],text=account["type"]+" balance")
                ok = a["intent"]=="balance" and account["id"][-4:] in a["text"] and str(account["balance"]) in a["text"].replace(",","")
                if not ok: print("mismatch",owner,account["type"],a["intent"])
            except Exception as err:
                print("request failed",owner,type(err).__name__)
                ok = False
            return (time.perf_counter()-start)*1000,ok
        with ThreadPoolExecutor(n) as pool:
            batch = list(pool.map(read,range(100)))
        ms = sorted(round(t,2) for t,_ in batch)
        loads.append(dict(callers=n,turns=len(ms),p50=ms[49],p95=ms[94],failures=sum(not passed for _,passed in batch)))
    http.shutdown()
    http.server_close()
    output.write_text(json.dumps(dict(questions=results,products=products,loads=loads,articles=len(data["articles"])),ensure_ascii=False,indent=2),encoding="utf8")
    print(sum(r["correct"] for r in results),len(results),loads)
    print("Product checks",sum(r["correct"] for r in products),len(products))


if __name__=="__main__":
    with tempfile.TemporaryDirectory() as temp:
        server.DB = Path(temp)/"test.sqlite3"
        run(*map(Path,sys.argv[1:]))
