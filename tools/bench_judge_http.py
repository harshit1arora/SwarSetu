"""Reproducible local HTTP holdout and simultaneous independent-owner benchmark."""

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
from backend import storage
import server

CASES = [
    ("en", "loan", "Could you check my upcoming loan due date?", "2027-01-12"),
    ("en", "fd", "When does the FD mature?", "2027-08-14"),
    ("en", "knowledge", "Tell me about practice eligibility, please.", "eighteen"),
    ("en", "clarify", "Quote me a guaranteed return for a cryptocurrency.", None),
    ("hi", "loan", "मेरी अगली किस्त कब देय है?", "2027-01-12"),
    ("hi", "fd", "मेरी एफडी की परिपक्वता तारीख बताइए।", "2027-08-14"),
    ("mix", "loan", "Loan ki next EMI date aur remaining count bata do.", "2027-01-12"),
    ("mix", "handoff", "Mujhe insaan se baat karni hai.", "CASE-"),
]


def quantiles(values):
    return dict(
        n=len(values),
        p50_ms=round(statistics.median(values), 2),
        p95_ms=round(sorted(values)[math.ceil(0.95 * len(values)) - 1], 2),
    )


def main():
    compare = "--claude" in sys.argv
    if compare and not all(
        os.getenv(k) for k in ("ANTHROPIC_API_KEY", "ANTHROPIC_MODEL")
    ):
        raise SystemExit(
            "Set ANTHROPIC_API_KEY and ANTHROPIC_MODEL for the optional live comparison"
        )
    os.environ["SWARSETU_ROUTER"] = "claude" if compare else "local"
    t = JudgeJourney()
    t.setUp()
    try:
        rows = []
        for lang, expected, prompt, fact in CASES:
            cid = t.api("start", lang=lang)["call"]
            a = time.perf_counter()
            r = t.api("turn", call=cid, text=prompt)
            elapsed = (time.perf_counter() - a) * 1000
            passed = r.get("intent") == expected and (not fact or fact in r["text"])
            rows.append(
                dict(
                    lang=lang,
                    channel="typed localhost HTTP",
                    prompt=prompt,
                    expected=expected,
                    expected_fact=fact,
                    actual=r.get("intent"),
                    reply=r["text"],
                    correct=passed,
                    task_completed=bool(passed and expected != "clarify"),
                    ms=round(elapsed, 2),
                )
            )
        origin = f"http://127.0.0.1:{t.http.server_port}/api/"

        def post(path, payload, cookie):
            req = Request(
                origin + path,
                json.dumps(payload).encode(),
                {"Content-Type": "application/json", "Cookie": cookie},
            )
            with urlopen(req) as r:
                return json.load(r), r.headers.get("Set-Cookie", "").split(";")[0]

        name = "fixture-reader"
        _, other = post(
            "account/signup", dict(name=name, password=secrets.token_urlsafe(18)), ""
        )
        with closing(storage.connect(server.DB)) as db, db:
            storage.begin_write(db)
            db.execute("INSERT INTO bank_pair VALUES(?,?)", (name, "0002"))

        def read(i):
            cookie = other if i % 2 else t.cookie
            cid = post("start", dict(lang="en"), cookie)[0]["call"]
            began = time.perf_counter()
            out = post("turn", dict(call=cid, text="Digital balance"), cookie)[0]
            return (time.perf_counter() - began) * 1000, (
                "₹120.00" if i % 2 else "₹0.00"
            ) in out["text"]

        with ThreadPoolExecutor(4) as pool:
            reads = list(pool.map(read, range(24)))
        with closing(storage.connect(server.DB)) as db:
            tools = [
                r[0]
                for r in db.execute("SELECT ms FROM bank_event WHERE event='balance'")
            ]
        report = dict(
            base_commit="dd879ad",
            fixture_sha256=hashlib.sha256(
                (ROOT / "judge/fixture.json").read_bytes()
            ).hexdigest(),
            cases=rows,
            concurrent=dict(
                workers=4,
                owners=2,
                wrong_customer_or_wrong_balance=sum(not ok for _, ok in reads),
                http_turn=quantiles([ms for ms, _ in reads]),
                backend_turn=quantiles(tools),
            ),
        )
        (
            ROOT
            / "judge"
            / ("claude_http_results.json" if compare else "http_results.json")
        ).write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf8")
        if not all(r["correct"] for r in rows) or not all(ok for _, ok in reads):
            raise SystemExit(1)
    finally:
        t.doCleanups()


if __name__ == "__main__":
    main()
