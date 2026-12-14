"""Bounded, no-dial production bridge smoke check. Never send customer data."""
import os
import re
import argparse
import json
import math
from pathlib import Path
import time
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
import requests

URL = "https://swarsetu-nine.vercel.app/bolna/v1/chat/completions"
CASES = [
    ("en", ["I lost my card"], "block"),
    ("hi", ["मेरा कार्ड खो गया"], "ब्लॉक"),
    ("en", ["my balance"], "register"),
    ("hi", ["मेरा बैलेंस"], "रजिस्टर"),
    ("en", ["lost my card", "what now"], "block"),
    ("hi", ["कार्ड खो गया", "अब क्या"], "ब्लॉक"),
]


def valid_reply(reply, marker):
    # Only the published app name can contain digits. Reject amounts and other numeric disclosures.
    if marker in ("block", "ब्लॉक"):
        reply = re.sub(r"(?<!\w)(?:AU|एयू) 0101 (?=app\b|ऐप)", "", reply, flags=re.I)
    return marker.casefold() in reply.casefold() and not any(c.isdigit() or c == "₹" for c in reply)


def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--workers",type=int,choices=[6,50],default=6)
    parser.add_argument("--report",type=Path)
    parser.add_argument("--warm",action="store_true",help="Connect each client to models before timing turns")
    args=parser.parse_args()
    cases=[CASES[i%len(CASES)] for i in range(args.workers)]
    auth = {"Authorization": "Bearer " + os.environ["BOLNA_BRIDGE_SECRET"]}
    barrier = Barrier(len(cases))

    def check(case):
        lang, turns, marker = case
        # No SWAR_CALL: the bridge answers statelessly with general help only, so no customer data is touched.
        messages = [{"role":"system", "content":"Smoke check"}]
        messages.extend({"role":"user", "content":q} for q in turns)
        session=requests.Session()
        if args.warm:
            try:
                response=session.get(URL.replace("chat/completions","models"),headers=auth,timeout=(8,20),allow_redirects=False)
                response.raise_for_status()
            except requests.RequestException:
                barrier.abort()
                raise
        barrier.wait(timeout=45)
        start = time.monotonic()
        try:
            response = session.post(URL, headers=auth, json={"messages":messages},
                                     timeout=(5,20), allow_redirects=False)
            reply = response.json()["choices"][0]["message"]["content"]
            ok = response.status_code == 200 and valid_reply(reply, marker)
        except (requests.RequestException, ValueError, KeyError, IndexError, TypeError):
            ok = False
        session.close()
        return ok, round(1000*(time.monotonic()-start))

    with ThreadPoolExecutor(max_workers=len(cases)) as pool:
        results = list(pool.map(check, cases))
    ms=sorted(t for ok,t in results if ok)
    report=dict(preconnect=args.warm,channel="production HTTP bridge, public questions, no dialing",
                attempts=len(results),correct=len(ms),under1500=sum(t<1500 for t in ms),
                p50_ms=ms[math.ceil(len(ms)*.50)-1] if ms else None,
                p95_ms=ms[math.ceil(len(ms)*.95)-1] if ms else None)
    print(report)
    if args.report:
        args.report.write_text(json.dumps(report,indent=2))
    if not all(ok for ok,_ in results):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
