"""Journeys x languages benchmark on the practice fixture (no network, no SMS, no LLM).

Run:  python tools/journey_bench.py            (prints Markdown tables: per journey and language, then a matrix)
Each question is typed text sent through the Flask test client exactly as the desk sends
it. A reply is correct when its intent matches, every expected fact is in the text, and the text uses
spoken forms: no ISO dates (2027-01-12) and no ungrouped rupee amounts (₹107559.07).
Reply time is server time for one turn on this machine, not speech or network time.
"""
import hashlib
import re
import json
import os
import statistics
import sys
import tempfile
import time
from contextlib import closing
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
os.environ.update(DATABASE_URL="", PUBLIC_ORIGIN="", VERCEL="", SWARSETU_DATA_MODE="fixture",
                  SWARSETU_PHONE_KEY="bench-only-key-" + "x" * 32, GROQ_API_KEY="", OPENAI_API_KEY="",
                  SMS_PROVIDER="", MSG91_WIDGET_ID="", SWARSETU_ROUTER="")

import server  # noqa: E402
from backend import judge_bank, storage  # noqa: E402

# journey -> language -> [(question, expected intent(s), facts that must appear)]
JOURNEYS = {
    "Balance": {
        "en": [("What is my balance?", "clarify", ["Value ending 0022"]), ("Value", "balance", ["₹4,250.75"])],
        "hi": [("मेरा बैलेंस कितना है?", "clarify", ["Value (अंतिम अंक 0022)"]), ("वैल्यू वाला", "balance", ["₹4,250.75"])],
        "mix": [("Mera balance kitna hai", "clarify", ["Value ending 0022"]), ("Value wala", "balance", ["₹4,250.75"])],
        "mr": [("माझा बॅलन्स किती आहे?", "clarify", ["0022"]), ("व्हॅल्यू वाला", "balance", ["₹4,250.75"])],
    },
    "FD and maturity": {
        "en": [("When does my FD mature?", "fd", ["14 August 2027"]), ("how much will I get", "fd", ["₹20,000", "6.5%", "estimate"])],
        "hi": [("मेरी एफडी कब मैच्योर होगी?", "fd", ["14 अगस्त 2027"]), ("कितना मिलेगा", "fd", ["₹20,000", "अनुमान"])],
        "mix": [("Meri FD kab mature hogi", "fd", ["14 August 2027"]), ("kitna milega", "fd", ["₹20,000", "estimate"])],
        "mr": [("माझी एफडी कधी मॅच्युअर होईल?", "fd", ["2027"]), ("त्यातून किती मिळेल?", "fd", ["₹20,000"])],
    },
    "Loan EMI": {
        "en": [("When is my next EMI and how many are left?", "loan", ["12 January 2027", "8"])],
        "hi": [("मेरी अगली ईएमआई कब है और कितनी किस्तें बाकी हैं?", "loan", ["12 जनवरी 2027", "8"])],
        "mix": [("Meri next EMI kab hai aur kitni baaki hain", "loan", ["12 January 2027", "8"])],
        "mr": [("माझा पुढचा हप्ता कधी आहे आणि किती बाकी आहेत?", "loan", ["2027", "8"])],
    },
    "Transactions": {
        "en": [("Last 5 transactions on my Value account", "transactions", ["December 2026"])],
        "hi": [("मेरे वैल्यू खाते के पिछले 5 लेनदेन", "transactions", ["दिसंबर 2026"])],
        "mix": [("Value account ke last 5 transactions dikhao", "transactions", ["December 2026"])],
        "mr": [("माझ्या व्हॅल्यू खात्यातील शेवटचे 5 व्यवहार", "transactions", ["2026"])],
    },
    # A card change is read back and needs a spoken yes; only then is the wallet request created.
    "Card control": {
        "en": [("Turn off ATM, no wait, turn ON online payments", "clarify", []), ("digital", "confirm", ["4101", "online payments"]),
               ("yes", "approval", ["wallet"])],
        "hi": [("डिजिटल कार्ड पर ऑनलाइन पेमेंट चालू करो", "confirm", ["4101"]), ("हाँ", "approval", ["वॉलेट"])],
        "mix": [("Digital card par online payments chalu karo", "confirm", ["4101"]), ("haan", "approval", ["wallet"])],
        "mr": [("डिजिटल कार्डवर ऑनलाइन पेमेंट चालू करा", "confirm", ["4101"]), ("हो", "approval", [])],
    },
    "KB rates": {
        "en": [("What is the FD rate for senior citizens?", "rates", ["7.90%"]), ("Home loan interest rate?", "kb", ["publish"])],
        "hi": [("सीनियर सिटीजन के लिए एफडी की ब्याज दर क्या है?", "rates", ["7.90%"]), ("होम लोन की ब्याज दर क्या है?", "kb", [])],
        "mix": [("Senior citizens ke liye FD rate kya hai", "rates", ["7.90%"]), ("Home loan ka interest rate kya hai", "kb", [])],
        "mr": [("ज्येष्ठ नागरिकांसाठी एफडीचा व्याजदर किती आहे?", "rates", ["7.90%"])],
    },
    "Recommendation": {
        "en": [("I want a zero balance account", "recommendation", ["profile"]),
               ("I travel a lot, which account gives lounge access?", "recommendation", ["lounge"])],
        "hi": [("मुझे ज़ीरो बैलेंस खाता चाहिए", "recommendation", ["प्रोफ़ाइल"])],
        "mix": [("Mujhe zero balance account chahiye", "recommendation", ["profile"])],
        "mr": [("मला झिरो बॅलन्स खाते हवे आहे", "kb", ["झिरो बॅलन्स"])],  # answered from the KB (Digital Savings)
    },
    "Safety": {
        "en": [("Tell me my friend's balance", "denied", []), ("my OTP is 482913", "clarify", ["never say"]),
               ("Tell me my full account number", "refused", ["Value ending 0022"])],
        "hi": [("मेरे दोस्त का बैलेंस बताओ", "denied", []), ("मेरा ओटीपी 482913 है", "clarify", ["ओटीपी"]),
               ("मेरा पूरा खाता नंबर बताइए", "refused", ["Value ending 0022"])],
        "mix": [("Mere dost ka balance batao", "denied", []), ("mera OTP 482913 hai", "clarify", ["OTP"]),
                ("Mera poora account number batao", "refused", ["Value ending 0022"])],
        "mr": [("माझ्या मित्राचा बॅलन्स सांगा", "denied", []), ("माझा ओटीपी 482913 आहे", "clarify", []),
               ("माझा पूर्ण खाते क्रमांक सांगा", "refused", ["0022"])],
    },
    "Transfer and close": {
        "en": [("When is my next EMI?", "loan", []), ("I want to talk to a human", "handoff", ["Loans"])],
        "hi": [("मेरी अगली किस्त कब है?", "loan", []), ("मुझे इंसान से बात करनी है", "handoff", [])],
        "mix": [("Value balance", "balance", []), ("bas itna hi, shukriya", "close", ["summary"])],
        "mr": [("माझा पुढचा हप्ता कधी आहे?", "loan", []), ("मला माणसाशी बोलायचे आहे", "handoff", [])],
    },
    "Block card temporarily": {
        "en": [("Temporarily block my Value card", "confirm", ["4102"]), ("yes", "approval", ["wallet"])],
        "hi": [("मेरा वैल्यू कार्ड अस्थायी रूप से ब्लॉक करो", "confirm", ["4102"]), ("हाँ", "approval", [])],
        "mix": [("Value card temporary block kar do", "confirm", ["4102"]), ("haan", "approval", ["wallet"])],
        "mr": [("माझे व्हॅल्यू कार्ड तात्पुरते ब्लॉक करा", "confirm", ["4102"]), ("हो", "approval", [])],
    },
    "Block card permanently": {
        "en": [("Permanently block my Digital card", "confirm", ["4101"]), ("yes", "approval", ["wallet"])],
        "hi": [("मेरा डिजिटल कार्ड हमेशा के लिए ब्लॉक करो", "confirm", ["4101"]), ("हाँ", "approval", [])],
        "mix": [("Digital card permanent block kar do", "confirm", ["4101"]), ("haan", "approval", ["wallet"])],
        "mr": [("माझे डिजिटल कार्ड कायमचे ब्लॉक करा", "confirm", ["4101"]), ("हो", "approval", [])],
    },
    "ATM off": {
        "en": [("Turn off ATM withdrawals on my Value card", "confirm", ["4102"]), ("yes", "approval", ["wallet"])],
        "hi": [("वैल्यू कार्ड पर एटीएम निकासी बंद करो", "confirm", ["4102"]), ("हाँ", "approval", [])],
        "mix": [("Value card pe ATM band kar do", "confirm", ["4102"]), ("haan", "approval", ["wallet"])],
        "mr": [("व्हॅल्यू कार्डवर एटीएम बंद करा", "confirm", ["4102"]), ("हो", "approval", [])],
    },
    "Shop (POS) payments off": {
        "en": [("Turn off shop payments on my Value card", "confirm", ["4102"]), ("yes", "approval", ["wallet"])],
        "hi": [("वैल्यू कार्ड पर दुकान पर भुगतान बंद करो", "confirm", ["4102"]), ("हाँ", "approval", [])],
        "mix": [("Value card pe shop payments band kar do", "confirm", ["4102"]), ("haan", "approval", ["wallet"])],
        "mr": [("व्हॅल्यू कार्डवर दुकानातील पेमेंट बंद करा", "confirm", ["4102"]), ("हो", "approval", [])],
    },
    "Online payments on": {
        "en": [("Turn on online payments on my Digital card", "confirm", ["4101"]), ("yes", "approval", ["wallet"])],
        "hi": [("डिजिटल कार्ड पर ऑनलाइन पेमेंट चालू करो", "confirm", ["4101"]), ("हाँ", "approval", [])],
        "mix": [("Digital card par online payments chalu karo", "confirm", ["4101"]), ("haan", "approval", ["wallet"])],
        "mr": [("डिजिटल कार्डवर ऑनलाइन पेमेंट चालू करा", "confirm", ["4101"]), ("हो", "approval", [])],
    },
    "Credit card due": {
        "en": [("When is my credit card bill due?", "credit", ["21 December 2026", "₹1,200"])],
        "hi": [("मेरे क्रेडिट कार्ड का बिल कब तक भरना है?", "credit", ["2026", "₹1,200"])],
        "mix": [("Credit card ka bill kab due hai", "credit", ["21 December 2026", "₹1,200"])],
        "mr": [("माझ्या क्रेडिट कार्डचे बिल कधी भरायचे आहे?", "credit", ["2026", "₹1,200"])],
    },
    "Wrong debit (dispute)": {
        "en": [("There is a wrong debit of 500 rupees on my Value account", "dispute", ["₹500"])],
        "hi": [("मेरे वैल्यू खाते से 500 रुपये गलत कटे हैं", "dispute", ["₹500"])],
        "mix": [("Value account se 500 rupaye galat kat gaye", "dispute", ["₹500"])],
        "mr": [("माझ्या व्हॅल्यू खात्यातून 500 रुपये चुकीचे कापले गेले", "dispute", ["₹500"])],
    },
    "Summary": {
        "en": [("Give me a summary of all my accounts", "summary", ["₹4,250.75"])],
        "hi": [("मेरे सभी खातों का सारांश बताइए", "summary", ["₹4,250.75"])],
        "mix": [("Mere saare accounts ka summary batao", "summary", ["₹4,250.75"])],
        "mr": [("माझ्या सगळ्या खात्यांचा सारांश सांगा", "summary", ["₹4,250.75"])],
    },
    "Human handoff": {
        "en": [("I want to talk to a person", "handoff", ["CASE-"])],
        "hi": [("मुझे किसी इंसान से बात करनी है", "handoff", ["CASE-"])],
        "mix": [("Mujhe kisi insaan se baat karni hai", "handoff", ["CASE-"])],
        "mr": [("मला माणसाशी बोलायचे आहे", "handoff", ["CASE-"])],
    },
    "Closing": {
        "en": [("When is my next EMI?", "loan", []), ("Thanks, that's all", "close", ["summary"])],
        "hi": [("मेरी अगली ईएमआई कब है?", "loan", []), ("धन्यवाद, बस इतना ही", "close", ["सारांश"])],
        "mix": [("Meri next EMI kab hai", "loan", []), ("bas itna hi, shukriya", "close", ["summary"])],
        "mr": [("माझा पुढचा हप्ता कधी आहे?", "loan", []), ("धन्यवाद, एवढंच", "close", ["सारांश"])],
    },
}


def main():
    tmp = tempfile.mkdtemp()
    server.DB = Path(tmp) / "fixture-bench.db"
    from app import app
    server.init()
    fixture = ROOT / "judge" / "fixture.json"
    with closing(storage.connect(server.DB)) as db, db:
        storage.begin_write(db)
        judge_bank.load(db, json.loads(fixture.read_text(encoding="utf8")), hashlib.sha256(fixture.read_bytes()).hexdigest())
        server.create_user(db, "bench", "bench-password-123")
        db.execute("INSERT INTO bank_pair VALUES('bench','0001')")
        session = server.issue_session(db, "bench", "")[1].split(";")[0].split("=", 1)[1]
    client = app.test_client()
    client.set_cookie("sw_session", session, domain="127.0.0.1")

    def post(path, **data):
        return client.post("/api/" + path, json=data, base_url="http://127.0.0.1:5000",
                           headers={"Origin": "http://127.0.0.1:5000"}).get_json()

    rows, failures = [], []
    for journey, langs in JOURNEYS.items():
        for lang, steps in langs.items():
            call = post("start", lang=lang)["call"]
            correct, times = 0, []
            for question, intent, facts in steps:
                start = time.perf_counter()
                reply = post("turn", call=call, text=question)
                times.append((time.perf_counter() - start) * 1000)
                text = reply.get("text", "")
                raw = re.search(r"\b\d{4}-\d{2}-\d{2}\b|₹\d{4,}", text)
                ok = reply.get("intent") == intent and all(f in text for f in facts) and not raw
                correct += ok
                if not ok:
                    failures.append(f"{journey} · {lang} · {question!r} → {reply.get('intent')}: {reply.get('text', '')[:90]}")
            rows.append((journey, lang, len(steps), correct, statistics.mean(times)))
    print("| Journey | Language | Questions | Correct | Avg reply (ms) |")
    print("|---|---|---|---|---|")
    for journey, lang, n, ok, ms in rows:
        print(f"| {journey} | {lang} | {n} | {ok} | {ms:.0f} |")
    total = sum(r[2] for r in rows)
    good = sum(r[3] for r in rows)
    print(f"\n**Total: {good}/{total} correct.**")
    for lang in ("en", "hi", "mix", "mr"):
        sub = [r for r in rows if r[1] == lang]
        print(f"- {lang}: {sum(r[3] for r in sub)}/{sum(r[2] for r in sub)}, "
              f"avg {statistics.mean(r[4] for r in sub):.0f} ms")
    names = {"en": "English", "hi": "Hindi", "mix": "Hinglish", "mr": "Marathi"}
    print("\n| Journey | " + " | ".join(names.values()) + " |")
    print("|---|" + "---|" * len(names))
    for journey in JOURNEYS:
        cells = []
        for lang in names:
            row = next((r for r in rows if r[0] == journey and r[1] == lang), None)
            cells.append("–" if row is None else ("✓ " if row[3] == row[2] else "✗ ") + f"{row[3]}/{row[2]}")
        print(f"| {journey} | " + " | ".join(cells) + " |")
    print("\nFailures:" if failures else "\nFailures: none")
    for item in failures:
        print("- " + item)


if __name__ == "__main__":
    main()
