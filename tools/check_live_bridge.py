"""Bounded, no-dial production bridge smoke check. Never send customer data."""
import os
import time
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
import requests

URL = "https://swarsetu-nine.vercel.app/bolna/v1/chat/completions"
CASES = [
    ("en", ["I lost my card"], "lost"),
    ("hi", ["मेरा कार्ड खो गया"], "खो"),
    ("en", ["my balance"], "sign in"),
    ("hi", ["मेरा बैलेंस"], "साइन इन"),
    ("en", ["lost my card", "what now"], "unchanged"),
    ("hi", ["कार्ड खो गया", "अब क्या"], "ब्लॉक नहीं"),
]


def main():
    auth = {"Authorization": "Bearer " + os.environ["BOLNA_BRIDGE_SECRET"]}
    barrier = Barrier(len(CASES))

    def check(case):
        lang, turns, marker = case
        messages = [{"role":"system", "content":"SWAR_LANG="+lang}]
        messages.extend({"role":"user", "content":q} for q in turns)
        barrier.wait(timeout=10)
        start = time.monotonic()
        try:
            response = requests.post(URL, headers=auth, json={"messages":messages},
                                     timeout=(5,20), allow_redirects=False)
            reply = response.json()["choices"][0]["message"]["content"]
            ok = response.status_code == 200 and marker in reply.lower() and not any(c.isdigit() for c in reply)
        except (requests.RequestException, ValueError, KeyError, IndexError, TypeError):
            ok = False
        return ok, round(1000*(time.monotonic()-start))

    with ThreadPoolExecutor(max_workers=len(CASES)) as pool:
        results = list(pool.map(check, CASES))
    print("Concurrent bridge turns (pass, HTTP ms)", results)
    if not all(ok for ok,_ in results):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
