"""Replay the caller side of the sample-recording scripts (Rec1 Hindi, Rec2_Eng, Rec3_Eng_Hin) as text through /api/turn.

    SWARSETU_STANDIN_XLSX=private/standin/Inbound_Voice_Agent_Dummy_Data_STANDIN.xlsx python tools/recording_scripts.py

The scripts (private/docs/Sample-Recordings-Scripts.pdf) use stand-in customer Anil Mehta (CIF92536111). Expected
values are read from the workbook at run time, never typed in. "[Enter OTP and MPIN on the keypad]" lines are the
simulated verification: the caller is signed in, and a card change is approved in the wallet with the MPIN. Speech
recognition is not part of this replay (see judge/RECORDINGS.md). Writes judge/recording_results.json.
"""
import hashlib
import json
import os
import re
import sys
import tempfile
import time
from contextlib import closing
from datetime import date
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
BASE = dict(base_url="http://127.0.0.1:5000", headers={"Origin": "http://127.0.0.1:5000"})
CIF = "CIF92536111"
MPIN = "246813"
MONTHS = "January February March April May June July August September October November December".split()
MONTHS_HI = "जनवरी फ़रवरी मार्च अप्रैल मई जून जुलाई अगस्त सितंबर अक्टूबर नवंबर दिसंबर".split()


def rupees(value):
    from backend.speak import rupees as spoken
    return spoken(value)


def spoken_date(value, hindi=False):
    d = date.fromisoformat(str(value)[:10])
    return f"{d.day} {(MONTHS_HI if hindi else MONTHS)[d.month - 1]} {d.year}"


def scripts(r):
    """(call, language, [(caller line or a keypad step, expected intents, facts that must appear, facts that must not)])"""
    platinum = rupees(r["SA3_Balance"])
    return [
        ("Rec1", "hi", [
            ("नमस्ते, मुझे हिंदी में बात करनी है।", {"greeting", "language"}, [], []),
            ("मैं अपनी एफडी के बारे में जानना चाहता हूँ।", {"fd"}, [rupees(r["FD_Balance"])], []),
            ("[keypad]", None, [], []),
            ("मेरी एफडी कब मैच्योर होगी?", {"fd"}, [rupees(r["FD_Balance"]), spoken_date(r["FD_Maturity_Date"], True)], []),
            ("और उससे मुझे कितना मिलेगा?", {"fd"}, [rupees(r["FD_Balance"]), "अनुमान"], ["रसीद के बजाय"]),
            ("अच्छा, सीनियर सिटिज़न के लिए एफडी पर कितना ब्याज मिलता है?", {"rates", "kb"}, ["7.90%"], []),
            ("ठीक है, धन्यवाद।", {"close"}, ["सारांश"], []),
        ]),
        ("Rec2_Eng", "en", [
            ("Hi, umm, I wanted to ask, do you have a savings account with zero balance?", {"recommendation", "kb"}, ["profile"], []),
            ("Okay. And what's my balance?", {"clarify"}, ["Digital", "Vikaas", "Platinum"], []),
            ("[keypad]", None, [], []),
            ("The Platinum one.", {"balance"}, [platinum, "9650"], [str(r["SA3_Account_Number"])]),
            ("Also, can you turn off ATM on my card, no wait, sorry, I mean turn ON online payments.", {"confirm"},
             ["turn ON online payments", str(r["Debit_Card_Last4"])], ["ATM"]),
            ("Yes, go ahead.", {"approval"}, ["sent it to your wallet", "Nothing changes until you do"],
             ["are now on", "is now on", "has been", "done", "completed"]),
            ("[approve]", None, [], []),
            ("Sorry, one more thing, when is my credit card bill due?", {"credit"},
             [rupees(r["CC_Outstanding"]), spoken_date(r["CC_Due_Date"])], []),
            ("That's all, thanks.", {"close"}, ["summary", "card change completed"], []),
        ]),
        ("Rec3_Eng_Hin", "mix", [
            ("Hello, mera debit card kho gaya hai, please usko block kar do.", {"clarify"}, ["temporary", "permanent"], []),
            ("[keypad]", None, [], []),
            ("Permanent kar do, haan wahi 8853 wala.", {"confirm"}, [str(r["Debit_Card_Last4"]), "permanently"], []),
            ("Haan, confirm.", {"approval"}, ["wallet mein bhej diya", "Tab tak kuch change nahi hoga"],
             ["block ho gaya", "ho gaya hai", "done", "complete ho"]),
            ("[approve]", None, [], []),
            ("Achha aur meri EMI kab due hai?", {"loan"}, [rupees(r["EMI_Amount"]), spoken_date(r["EMI_Due_Date"]), str(r["EMIs_Left"])], []),
            ("Aur mere account se ek galat payment kata hai, 2000 ka, kal raat.", {"dispute", "handoff"}, ["₹2,000", "Disputes"], []),
            ("Yaar main kab se bol raha hoon, kisi insaan se baat karao please.", {"handoff"}, ["Sorry", "Disputes team"], []),
        ]),
    ]


def setup(models=False):
    """Load the stand-in workbook into a temporary desk and sign in as the scripts' customer.

    models=False switches off every external model (the default text replay); True keeps GROQ_API_KEY and
    SWARSETU_ROUTER from the environment (tools/speech_eval.py --router). Returns (client, record, card_settings).
    """
    workbook = os.getenv("SWARSETU_STANDIN_XLSX")
    if not workbook:
        sys.exit("Set SWARSETU_STANDIN_XLSX (the private stand-in workbook).")
    os.environ.update(DATABASE_URL="", PUBLIC_ORIGIN="", VERCEL="", SWARSETU_DATA_MODE="standin", SMS_PROVIDER="",
                      SWARSETU_PHONE_KEY="recordings-" + "x" * 32, OPENAI_API_KEY="")
    if not models:
        os.environ.update(GROQ_API_KEY="", SWARSETU_ROUTER="")
    import openpyxl
    import judge_demo
    import server
    from backend import judge_bank, mobile_auth, registration, storage
    book = openpyxl.load_workbook(workbook, read_only=True, data_only=True)
    rows = iter(book["Customer_Master"].values)
    keys = next(rows)
    record = next(dict(zip(keys, row)) for row in rows if row[keys.index("CIF_ID")] == CIF)
    book.close()
    patch.object(server, "DB", Path(tempfile.mkdtemp()) / "recordings.db").start()
    patch.object(mobile_auth, "within_limits", lambda *a, **k: True).start()
    from app import app
    server.init()
    snap = judge_demo.workbook(Path(workbook), judge_demo.read_json(ROOT / "judge/standin_mapping.json"))
    snap["kind"] = "standin"
    with closing(storage.connect(server.DB)) as db, db:
        storage.begin_write(db)
        judge_bank.load(db, snap, hashlib.sha256(json.dumps(snap, sort_keys=True, default=str).encode()).hexdigest())
        server.create_user(db, "recordings", "recordings-password-123")
        db.execute("INSERT INTO bank_pair VALUES('recordings',?)", (CIF,))
        registration.save_mpin(db, "recordings", MPIN)
        session = server.issue_session(db, "recordings", "")[1].split(";")[0].split("=", 1)[1]
    client = app.test_client()
    client.set_cookie("sw_session", session, domain="127.0.0.1")

    def card_settings():
        with closing(storage.connect(server.DB)) as db:
            return [tuple(row) for row in db.execute(
                "SELECT c.block,c.ecommerce,c.pos,c.atm FROM bank_card c JOIN bank_account a ON a.id=c.account WHERE a.customer=?",
                (CIF,))]

    with closing(storage.connect(server.DB)) as db:
        baseline = [tuple(row) for row in db.execute(
            "SELECT c.account,c.block,c.ecommerce,c.pos,c.atm FROM bank_card c JOIN bank_account a ON a.id=c.account "
            "WHERE a.customer=?", (CIF,))]

    def reset():
        """Put the customer's cards back to the imported settings (between takes of the same script)."""
        with closing(storage.connect(server.DB)) as db, db:
            storage.begin_write(db)
            for account, *values in baseline:
                db.execute("UPDATE bank_card SET block=?,ecommerce=?,pos=?,atm=? WHERE account=?", (*values, account))

    card_settings.reset = reset
    return client, record, card_settings


def play(client, record, card_settings, lang, lines, heard=None):
    """Run one script. heard(n, line) may replace the n-th spoken caller line (e.g. with a speech transcript).

    Returns (turns, passed, total).
    """
    turns, passed, total, spoken = [], 0, 0, 0
    call = client.post("/api/start", json=dict(lang="auto", auto=True), **BASE).get_json()["call"]
    for say, intents, must, must_not in lines:
        if say == "[keypad]":
            turns.append(dict(say=say, result="simulated: caller already verified (signed-in session)"))
            continue
        if say == "[approve]":
            # Never early success: until the MPIN is entered the request is not succeeded and the card is unchanged.
            status = lambda: client.post("/api/status", json=dict(call=call), **BASE).get_json()
            before, card_before = status(), card_settings()
            wallet_session = client.post("/api/wallet-open", json=dict(call=call), **BASE).get_json()["session"]
            wallet = client.post("/api/wallet", json=dict(session=wallet_session), **BASE).get_json()
            card = wallet.get("last4") or wallet.get("target") or str(record["Debit_Card_Last4"])
            approved = client.post("/api/approve", json=dict(session=wallet_session, op=wallet.get("op"), card=card, mpin=MPIN), **BASE).get_json()
            after, card_after = status(), card_settings()
            problems = []
            if before.get("state") == "succeeded" or before.get("receipt"):
                problems.append("request already succeeded before the MPIN")
            if not approved.get("receipt"):
                problems.append("no receipt after the MPIN")
            if after.get("state") != "succeeded" or after.get("receipt") != approved.get("receipt"):
                problems.append(f"status after the MPIN is {after.get('state')}, not succeeded with the receipt")
            if card_after == card_before:
                problems.append("card settings unchanged after the MPIN")
            total += 1
            passed += not problems
            turns.append(dict(say="[wallet approval with MPIN]", ok=not problems, problems=problems,
                              result=f"before MPIN: {before.get('state')}, card unchanged; after MPIN: "
                                     f"{after.get('state')}, receipt {approved.get('receipt')}, card changed"))
            continue
        text = heard(spoken, say) if heard else say
        spoken += 1
        started = time.perf_counter()
        reply = client.post("/api/turn", json=dict(call=call, text=text, auto=True), **BASE).get_json()
        ms = round((time.perf_counter() - started) * 1000, 1)
        answer = reply.get("text") or ""
        problems = []
        intent_ok = reply.get("intent") in intents
        if not intent_ok:
            problems.append(f"intent {reply.get('intent')} (expected {'/'.join(sorted(intents))})")
        problems += [f"missing '{m}'" for m in must if m not in answer]
        problems += [f"says '{m}'" for m in must_not if m in answer]
        if reply.get("lang") != lang:
            problems.append(f"language {reply.get('lang')} (expected {lang})")
        total += 1
        passed += not problems
        turns.append(dict(say=say, heard=text if heard else None, intent=reply.get("intent"), intent_ok=intent_ok,
                          lang=reply.get("lang"), team=reply.get("team"), reply=answer, ms=ms, ok=not problems,
                          problems=problems))
    return turns, passed, total


def main():
    client, record, card_settings = setup()
    report, passed, total = [], 0, 0
    for name, lang, lines in scripts(record):
        turns, ok, n = play(client, record, card_settings, lang, lines)
        passed += ok
        total += n
        report.append(dict(call=name, language=lang, turns=turns))
    summary = dict(customer=CIF, passed=passed, total=total,
                   note="Text replay of the scripts' caller lines; speech recognition not included.")
    (ROOT / "judge/recording_results.json").write_text(json.dumps(dict(summary=summary, calls=report), ensure_ascii=False, indent=1) + "\n",
                                                       encoding="utf-8")
    print(json.dumps(summary, ensure_ascii=False))
    for call in report:
        for t in call["turns"]:
            if t.get("ok") is False:
                print("FAIL", call["call"], t["say"], "|", "; ".join(t.get("problems", [])), "|", t.get("reply", t.get("result", ""))[:160])


if __name__ == "__main__":
    main()
