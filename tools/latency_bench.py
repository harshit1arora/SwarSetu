"""Server time-to-first-response per turn: balance, KB answer and card action (stand-in data, Sample customer 1).

    SWARSETU_STANDIN_XLSX=private/standin/Inbound_Voice_Agent_Dummy_Data_STANDIN.xlsx python tools/latency_bench.py [--n 60] [--profile]
    python tools/latency_bench.py --url https://swarsetu-nine.vercel.app [--n 10] [--slot 1]

With --url the same turns are timed over HTTPS against a deployed site, signed in as a sample customer through
/api/sample/login (synthetic stand-in data; the login resets that sample's cards before and after). Times are
measured at the caller, so they include the network path from where you run it; the server's limits (10 sample
logins per 10 minutes per address) keep the default sample count small.

A text turn's reply is sent whole, so time-to-first-response is the time from the request reaching the app to the
complete JSON reply: Flask test client in one process, configured as under `flask run` (the README's local server),
local SQLite, no network, speech or external model. Each
sample is a fresh call (start + the turn(s) before the measured one are not timed). The first turn of the process
(cold: model load and indexing) is reported separately. --profile prints the top cumulative functions of one turn each.
"""
import argparse
import cProfile
import hashlib
import io
import json
import os
import pstats
import statistics
import sys
import tempfile
import time
from contextlib import closing
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
BASE = dict(base_url="http://127.0.0.1:5000", headers={"Origin": "http://127.0.0.1:5000"})
# (name, turns before the measured one, measured turn)
CASES = (
    ("balance", [], "What is my Value account balance?"),
    ("kb_answer", [], "What is the FD rate for senior citizens?"),
    ("card_action", [], "Turn off ATM withdrawals on my debit card 8045"),
    ("card_yes", ["Turn off ATM withdrawals on my debit card 8045"], "yes"),
)


def percentile(values, p):
    ordered = sorted(values)
    return ordered[max(0, min(len(ordered) - 1, round(p / 100 * len(ordered) + 0.5) - 1))]  # nearest rank


def summarise(times):
    return dict(n=len(times), p50=round(statistics.median(times), 2), p95=round(percentile(times, 95), 2),
                max=round(max(times), 2))


def live(url, n, slot):
    """Time /api/turn on a deployed site over HTTPS (round trip measured at the caller)."""
    import http.cookiejar
    import urllib.error
    import urllib.request
    url = url.rstrip("/")
    opener = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))

    def post(path, body):
        request = urllib.request.Request(url + path, data=json.dumps(body).encode(), method="POST",
                                         headers={"Content-Type": "application/json", "Origin": url})
        started = time.perf_counter()
        try:
            with opener.open(request, timeout=30) as response:
                data = json.loads(response.read() or b"{}")
        except urllib.error.HTTPError as error:
            detail = error.read()[:200].decode(errors="replace")
            sys.exit(f"{path}: HTTP {error.code} {detail}")
        except urllib.error.URLError as error:
            sys.exit(f"{url}{path}: {error.reason}")
        return (time.perf_counter() - started) * 1000, data

    _, who = post("/api/sample/login", dict(slot=slot))
    call = lambda: post("/api/start", dict(lang="en"))[1]["call"]

    def turn(cid, text):
        elapsed, data = post("/api/turn", dict(call=cid, text=text))
        if not data.get("text"):
            sys.exit(f"/api/turn returned no reply text: {str(data)[:200]}")
        return elapsed, data

    cold = turn(call(), CASES[0][2])[0]
    results = {}
    for name, before, text in CASES:
        times = []
        for _ in range(n):
            cid = call()
            for earlier in before:
                turn(cid, earlier)
            times.append(turn(cid, text)[0])
        results[name] = summarise(times)
    post("/api/sample/login", dict(slot=slot))  # puts the sample's cards back to the imported settings
    print(json.dumps(dict(url=url, sample=who.get("label"), first_turn_ms=round(cold, 1), turns=results,
                          note="Round trip per /api/turn measured at the caller over HTTP(S), including the network path."), indent=1))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--n", type=int, default=None, help="samples per turn type (default 60 local, 10 with --url)")
    parser.add_argument("--profile", action="store_true")
    parser.add_argument("--workbook", default=os.getenv("SWARSETU_STANDIN_XLSX"))
    parser.add_argument("--url", help="time a deployed site, e.g. https://swarsetu-nine.vercel.app")
    parser.add_argument("--slot", type=int, default=1, choices=(1, 2, 3), help="sample customer for --url")
    args = parser.parse_args()
    if args.url:
        if not args.url.startswith(("https://", "http://")):
            sys.exit("--url must start with https://")
        return live(args.url, args.n or 10, args.slot)
    args.n = args.n or 60
    if not args.workbook:
        sys.exit("Set SWARSETU_STANDIN_XLSX or pass --workbook.")
    # Measure the README's local server (`python -m flask --app app run`): Flask sets FLASK_RUN_FROM_CLI there.
    os.environ.update(FLASK_RUN_FROM_CLI="true", DATABASE_URL="", PUBLIC_ORIGIN="", VERCEL="", SWARSETU_DATA_MODE="standin", SMS_PROVIDER="",
                      SWARSETU_PHONE_KEY="latency-" + "x" * 32, GROQ_API_KEY="", OPENAI_API_KEY="", SWARSETU_ROUTER="")
    import judge_demo
    import server
    from backend import judge_bank, mobile_auth, storage
    patch.object(server, "DB", Path(tempfile.mkdtemp()) / "latency.db").start()
    patch.object(mobile_auth, "within_limits", lambda *a, **k: True).start()
    from app import app
    server.init()
    snap = judge_demo.workbook(Path(args.workbook), judge_demo.read_json(ROOT / "judge/standin_mapping.json"))
    snap["kind"] = "standin"
    with closing(storage.connect(server.DB)) as db, db:
        storage.begin_write(db)
        judge_bank.load(db, snap, hashlib.sha256(json.dumps(snap, sort_keys=True, default=str).encode()).hexdigest())
    client = app.test_client()
    client.post("/api/sample/login", json=dict(slot=1), **BASE)

    def call():
        return client.post("/api/start", json=dict(lang="en"), **BASE).get_json()["call"]

    def turn(cid, text):
        started = time.perf_counter()
        response = client.post("/api/turn", json=dict(call=cid, text=text), **BASE)
        elapsed = (time.perf_counter() - started) * 1000
        assert response.status_code == 200 and (response.get_json() or {}).get("text"), response.get_data()[:200]
        return elapsed, response.get_json()

    cold, first = turn(call(), CASES[0][2])
    results = {}
    for name, before, text in CASES:
        times = []
        for _ in range(args.n):
            cid = call()
            for earlier in before:
                turn(cid, earlier)
            times.append(turn(cid, text)[0])
        results[name] = summarise(times)
    summary = dict(cold_first_turn_ms=round(cold, 1), turns=results,
                   note="Server time per /api/turn, Flask test client, one process, local SQLite, no network or speech.")
    print(json.dumps(summary, indent=1))
    if args.profile:
        for name, before, text in CASES:
            cid = call()
            for earlier in before:
                turn(cid, earlier)
            profiler = cProfile.Profile()
            profiler.enable()
            turn(cid, text)
            profiler.disable()
            out = io.StringIO()
            pstats.Stats(profiler, stream=out).sort_stats("cumulative").print_stats(22)
            print(f"\n===== {name}: {text}\n" + "\n".join(out.getvalue().splitlines()[6:40]))


if __name__ == "__main__":
    main()
