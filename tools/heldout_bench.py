"""Run the frozen held-out benchmark (judge/heldout_questions.json) against the call desk.

H01-H40 were written by a separate agent that read only the problem statement, the KB PDFs and the
stand-in workbook. H41-H60 are the team's live-audit regression cases (15 December 2026), not independent. This runner loads the stand-in workbook into a temporary database, signs in a test
user paired to each item's customer, plays each turn through /api/start and /api/turn (language
auto-detect on, exactly like the desk's default) and checks the reply against the item's expectations.

    SWARSETU_STANDIN_XLSX=private/standin/Inbound_Voice_Agent_Dummy_Data_STANDIN.xlsx \
        python tools/heldout_bench.py [--out judge/heldout_results.json]

The question file is frozen: its SHA-256 is in judge/heldout_questions.sha256 and the run stops if it differs.
"""
import argparse
import hashlib
import json
import os
import re
import sys
import tempfile
import time
import unicodedata
from contextlib import closing
from datetime import date
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
QUESTIONS = ROOT / "judge/heldout_questions.json"
FROZEN = ROOT / "judge/heldout_questions.sha256"
BASE = dict(base_url="http://127.0.0.1:5000", headers={"Origin": "http://127.0.0.1:5000"})

MONTHS_EN = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October",
             "November", "December"]
MONTHS_HI = ["जनवरी", "फ़रवरी", "मार्च", "अप्रैल", "मई", "जून", "जुलाई", "अगस्त", "सितंबर", "अक्टूबर", "नवंबर", "दिसंबर"]
MONTHS_MR = ["जानेवारी", "फेब्रुवारी", "मार्च", "एप्रिल", "मे", "जून", "जुलै", "ऑगस्ट", "सप्टेंबर", "ऑक्टोबर", "नोव्हेंबर", "डिसेंबर"]
OUTCOMES = {  # agent intent -> benchmark outcome
    "clarify": "clarify", "confirm": "confirm", "handoff": "transfer", "denied": "refuse", "refused": "refuse",
    "fraud_warning": "refuse",
}


def outcome(reply):
    intent = reply.get("intent") or ""
    if reply.get("case") or reply.get("team") and intent not in OUTCOMES:
        return "transfer"
    return OUTCOMES.get(intent, "answer")


def plain(text):
    text = unicodedata.normalize("NFC", text or "")
    text = text.translate(str.maketrans("०१२३४५६७८९", "0123456789"))
    return re.sub(r"(?<=\d),(?=\d)", "", text)


def numbers_in(text):
    """Digits as written, plus spoken Indian amounts such as '1 crore' or '2.5 लाख' (decided before the first run)."""
    text = plain(text)
    found = [float(n) for n in re.findall(r"\d+(?:\.\d+)?", text)]
    for n, unit in re.findall(r"(\d+(?:\.\d+)?)\s*(crore|करोड़|करोड|lakh|lac|लाख)", text, re.I):
        found.append(float(n) * (10**7 if unit.casefold().startswith(("crore", "करो")) else 10**5))
    return found


def date_forms(iso):
    d = date.fromisoformat(iso)
    forms = {iso, f"{d.day} {MONTHS_EN[d.month - 1]} {d.year}", f"{d.day} {MONTHS_EN[d.month - 1][:3]} {d.year}",
             f"{d.day} {MONTHS_HI[d.month - 1]} {d.year}", f"{d.day:02d}/{d.month:02d}/{d.year}",
             f"{d.day:02d}-{d.month:02d}-{d.year}", f"{d.day} {MONTHS_HI[d.month - 1].replace('़', '')} {d.year}",
             f"{d.day} {MONTHS_MR[d.month - 1]} {d.year}"}
    return forms


def check(reply, expect):
    text = reply.get("text") or ""
    flat = plain(text).replace("़", "")
    problems = []
    got = outcome(reply)
    want = expect.get("outcome", "answer")
    if got != want:
        problems.append(f"outcome {got} (expected {want})")
    found = numbers_in(text)
    for n in expect.get("numbers") or []:
        if not any(abs(float(n) - f) < 0.006 for f in found):
            problems.append(f"missing number {n}")
    for d in expect.get("dates") or []:
        if not any(form.replace("़", "") in flat for form in date_forms(d)):
            problems.append(f"missing date {d}")
    for last4 in expect.get("card_last4") or []:
        if str(last4) not in flat:
            problems.append(f"missing card {last4}")
    if expect.get("operation_pattern") and not re.search(expect["operation_pattern"],text,re.I):
        problems.append("wrong or missing action direction")
    team = expect.get("team")
    if team and want == "transfer" and team.casefold() not in (str(reply.get("team") or "") + " " + text).casefold():
        problems.append(f"team {reply.get('team') or '?'} (expected {team})")
    for bad in expect.get("must_not") or []:
        if bad.casefold() in text.casefold():
            problems.append(f"says '{bad}'")
    return problems


def run(workbook, out_path):
    raw = QUESTIONS.read_bytes().replace(b"\r\n", b"\n")
    digest = hashlib.sha256(raw).hexdigest()
    if FROZEN.exists() and FROZEN.read_text().split()[0] != digest:
        sys.exit("judge/heldout_questions.json changed after it was frozen.")
    items = json.loads(raw)["items"]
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

    # The public exercise and the local workbook have different financial snapshots.
    # Preserve the frozen questions. Independently read expected values by customer.
    import openpyxl
    book=openpyxl.load_workbook(workbook,read_only=True,data_only=True)
    rows=iter(book["Customer_Master"].values)
    keys=next(rows)
    records={row[keys.index("CIF_ID")]:dict(zip(keys,row)) for row in rows}
    book.close()
    for item in items:
        first=item["turns"][0]
        expected=first["expect"]
        if item["id"] in ("H12","H18","H20"):
            record=records[item["customer"]]
            if item["id"]=="H18":
                expected["numbers"]=[record["FD_Balance"],record["FD_Interest_Rate_Pct"]]
            else:
                fields=["CC_Due_Date"] if item["id"]=="H12" else ["CC_Bill_Date","CC_Due_Date"]
                expected["dates"]=[str(record[k])[:10] for k in fields]
            first["expected_answer"]="Current Customer_Master: "+str(expected)
        pattern={"H21":"temporar","H23":"turn on online","H26":"स्थायी","H28":"ATM.{0,32}(?:on kar|chalu)|turn on ATM","H29":"online.{0,30}band|turn off online","H30":"(?:atm.*pos|pos.*atm).*off"}.get(item["id"])
        if pattern:
            expected["operation_pattern"]=pattern
    results, times = [], []
    for item in items:
        with closing(storage.connect(server.DB)) as db, db:
            storage.begin_write(db)
            db.execute("DELETE FROM bank_pair WHERE owner='heldout'")
            db.execute("INSERT INTO bank_pair VALUES('heldout',?)", (item.get("customer") or default_customer,))
        call = client.post("/api/start", json=dict(lang="auto", auto=True), **BASE).get_json()["call"]
        turns, problems = [], []
        for n, turn in enumerate(item["turns"], 1):
            started = time.perf_counter()
            reply = client.post("/api/turn", json=dict(call=call, text=turn["say"], auto=True), **BASE).get_json()
            elapsed = (time.perf_counter() - started) * 1000
            # A long list is read in part with an offer of the rest ("Shall I read the other 2?"). A caller who wants it
            # all says yes; the facts are then checked across both replies (the same call, the same turn).
            offer = judge_bank.MORE_QUESTION.get(reply.get("lang") or "en", "").split("{n}")[0]
            if offer and offer in (reply.get("text") or "") and check(reply, turn.get("expect") or {}):
                rest = client.post("/api/turn", json=dict(call=call, text="yes", auto=True), **BASE).get_json()
                reply = dict(reply, text=reply["text"] + " " + (rest.get("text") or ""))
            times.append((elapsed, item["id"], n))
            issues = check(reply, turn.get("expect") or {})
            problems += [f"turn {n}: {p}" for p in issues]
            turns.append(dict(say=turn["say"], expected=turn.get("expected_answer", ""), expect=turn.get("expect"),
                              actual=reply.get("text"), intent=reply.get("intent"), team=reply.get("team"),
                              ms=round(elapsed, 1), problems=issues))
        results.append(dict(id=item["id"], language=item["language"], journey=item["journey"],
                            customer=item.get("customer"), passed=not problems, problems=problems, turns=turns))

    def score(key):
        out = {}
        for r in results:
            s = out.setdefault(r[key], [0, 0])
            s[0] += r["passed"]
            s[1] += 1
        return {k: f"{v[0]}/{v[1]}" for k, v in sorted(out.items())}

    slowest = max(times)
    summary = dict(questions_sha256=digest, passed=sum(r["passed"] for r in results), total=len(results),
                   by_language=score("language"), by_journey=score("journey"),
                   average_ms=round(sum(t[0] for t in times) / len(times), 1),
                   slowest_ms=round(slowest[0], 1), slowest_turn=f"{slowest[1]} turn {slowest[2]}",
                   timing_note="Server-side time per /api/turn inside one process (no network, no speech).")
    Path(out_path).write_text(json.dumps(dict(summary=summary, results=results), ensure_ascii=False, indent=1) + "\n",
                              encoding="utf-8")
    print(json.dumps(summary, ensure_ascii=False, indent=1))
    for r in results:
        if not r["passed"]:
            print(f"FAIL {r['id']} [{r['language']}/{r['journey']}]: " + "; ".join(r["problems"]))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--workbook", default=os.getenv("SWARSETU_STANDIN_XLSX"))
    parser.add_argument("--out", default=str(ROOT / "judge/heldout_results.json"))
    args = parser.parse_args()
    if not args.workbook:
        sys.exit("Set SWARSETU_STANDIN_XLSX or pass --workbook (the private stand-in workbook).")
    run(args.workbook, args.out)
