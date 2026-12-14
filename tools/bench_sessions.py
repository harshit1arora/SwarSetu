"""100 simultaneous local HTTP sessions with distinct chat IDs across two fixture accounts."""
import threading
import hashlib
import json
import math
import os
import secrets
import statistics
import sys
import time
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from tests.test_judge import JudgeJourney
from backend import storage, speak
import server

def quantiles(values):
    return dict(
        n=len(values),
        p50_ms=round(statistics.median(values), 2),
        p95_ms=round(sorted(values)[math.ceil(0.95 * len(values)) - 1], 2),
    )


def main():
    os.environ.update(SWAR_CUSTOMER_MODE="",VERCEL="",DATABASE_URL="",SWARSETU_ROUTER="",OPENAI_API_KEY="",GROQ_API_KEY="")
    t=JudgeJourney()
    t.setUp()
    try:
        origin = f"http://127.0.0.1:{t.http.server_port}/api/"

        def post(path, payload, cookie):
            req = Request(
                origin + path,
                json.dumps(payload).encode(),
                {"Content-Type": "application/json", "Cookie": cookie},
            )
            with urlopen(req,timeout=30) as r:
                return json.load(r), r.headers.get("Set-Cookie", "").split(";")[0]

        name = "fixture-reader"
        with closing(storage.connect(server.DB)) as db, db:
            storage.begin_write(db)
            server.create_user(db,name,secrets.token_urlsafe(20))
            other=server.issue_session(db,name,"")[1].split(";")[0]
            db.execute("INSERT INTO bank_pair VALUES(?,?)", (name, "0002"))

        barrier=threading.Barrier(100,timeout=30)
        def read(i):
            cookie = other if i % 2 else t.cookie
            cid=post("start",dict(lang="en"),cookie)[0]["call"]
            barrier.wait()
            start=time.perf_counter()
            result=post("turn",dict(call=cid,text="Digital balance"),cookie)[0]
            ms=(time.perf_counter()-start)*1000
            return cid,ms,speak.rupees(120 if i%2 else 0) in result["text"] and ("₹120" if not i%2 else "₹0") not in result["text"]
        with ThreadPoolExecutor(100) as pool:
            results=list(pool.map(read,range(100)))
        report=dict(owners=2,unique_chats=len({r[0] for r in results}),correct=sum(r[2] for r in results),
                    localhost_http=quantiles([r[1] for r in results]))
        print(json.dumps(report))
        (ROOT/"evaluation"/"local_sessions.json").write_text(json.dumps(report,indent=2))
        assert report["correct"]==report["unique_chats"]==100
    finally:
        t.doCleanups()

if __name__=="__main__":
    main()
