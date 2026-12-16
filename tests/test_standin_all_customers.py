"""Every banking journey re-checked against the stand-in workbook, for all 100 customers.

Opt-in: needs the private workbook (SWARSETU_STANDIN_XLSX). Each customer is paired with a test login in
turn and asked about balances, FD, EMI, credit card, last transactions, card controls and the
relationship summary; every figure in the reply must match the workbook row, in spoken form.
"""
import datetime
import hashlib
import json
import os
import tempfile
import unittest
from contextlib import closing
from pathlib import Path
from unittest.mock import patch

from openpyxl import load_workbook

ROOT = Path(__file__).resolve().parents[1]
WORKBOOK = os.getenv("SWARSETU_STANDIN_XLSX")
# Import a differently formatted copy instead (tests/test_workbook_variants.py); expected values still come from WORKBOOK.
IMPORT = os.getenv("SWARSETU_IMPORT_XLSX") or WORKBOOK


def iso(value):
    return value.date().isoformat() if isinstance(value, datetime.datetime) else value


@unittest.skipUnless(WORKBOOK, "Private stand-in workbook required")
class StandinAllCustomers(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        env = patch.dict(os.environ, dict(DATABASE_URL="", PUBLIC_ORIGIN="", VERCEL="", SWARSETU_DATA_MODE="standin",
                                          SWARSETU_PHONE_KEY="standin-check-" + "x" * 32, GROQ_API_KEY="",
                                          OPENAI_API_KEY="", SMS_PROVIDER="", MSG91_WIDGET_ID="", SWARSETU_ROUTER=""))
        env.start()
        cls.addClassCleanup(env.stop)
        import judge_demo
        import server
        from backend import judge_bank, storage
        cls.server, cls.storage = server, storage
        db_path = Path(tempfile.mkdtemp()) / "all.db"
        db_patch = patch.object(server, "DB", db_path)
        db_patch.start()
        cls.addClassCleanup(db_patch.stop)
        from app import app
        from backend import mobile_auth
        # ~1,000 turns from one test address: lift the per-IP web limit for this check only.
        quota = patch.object(mobile_auth, "limit", lambda *args, **kwargs: True)
        quota.start()
        cls.addClassCleanup(quota.stop)
        server.init()
        snapshot = judge_demo.workbook(Path(IMPORT), judge_demo.read_json(ROOT / "judge/standin_mapping.json"))
        snapshot["kind"] = "standin"
        with closing(storage.connect(server.DB)) as db, db:
            storage.begin_write(db)
            judge_bank.load(db, snapshot, hashlib.sha256(json.dumps(snapshot, sort_keys=True, default=str).encode()).hexdigest())
            server.create_user(db, "checker", "checker-password-123")
            session = server.issue_session(db, "checker", "")[1].split(";")[0].split("=", 1)[1]
        cls.client = app.test_client()
        cls.client.set_cookie("sw_session", session, domain="127.0.0.1")
        with closing(load_workbook(WORKBOOK, read_only=True, data_only=True)) as book:
            rows = list(book["Customer_Master"].iter_rows(values_only=True))
            cls.customers = [dict(zip(rows[0], r)) for r in rows[1:] if r[2]]
            tx = list(book["Last_5_Transactions"].iter_rows(values_only=True))
            cls.ledger = {}
            for r in tx[1:]:
                cls.ledger.setdefault(str(r[0]), []).append(dict(zip(tx[0], r)))

    def pair(self, cif):
        with closing(self.storage.connect(self.server.DB)) as db, db:
            self.storage.begin_write(db)
            db.execute("DELETE FROM bank_pair WHERE owner='checker'")
            db.execute("INSERT INTO bank_pair VALUES('checker',?)", (cif,))

    def ask(self, call, text):
        out = self.client.post("/api/turn", json=dict(call=call, text=text), base_url="http://127.0.0.1:5000",
                               headers={"Origin": "http://127.0.0.1:5000"}).get_json()
        return out

    def start(self, lang="en"):
        out = self.client.post("/api/start", json=dict(lang=lang), base_url="http://127.0.0.1:5000",
                               headers={"Origin": "http://127.0.0.1:5000"}).get_json()
        self.assertIn("call", out, out)
        return out["call"]

    def test_every_customer_every_journey(self):
        from backend.speak import rupees, day, rate, fd_estimate
        self.assertEqual(len(self.customers), 100)
        problems, checked = [], 0
        for row in self.customers:
            self.pair(row["CIF_ID"])
            call = self.start()
            def expect(question, *facts, absent=()):
                nonlocal checked
                checked += 1
                text = self.ask(call, question).get("text", "")
                if "Shall I read the other" in text:  # a long list is read in part; "yes" reads the rest
                    text += " " + self.ask(call, "yes").get("text", "")
                missing = [f for f in facts if f not in text] + [f for f in absent if f in text]
                if missing:
                    problems.append(f"{row['CIF_ID']} · {question!r} · missing {missing} · got {text[:160]!r}")
            accounts = [(row[f"SA{i}_Account_Number"], row[f"SA{i}_Account_Type"], row[f"SA{i}_Balance"])
                        for i in (1, 2, 3) if row.get(f"SA{i}_Account_Number")]
            for number, kind, balance in accounts:
                expect(f"What is the balance of my account ending {number[-4:]}?", rupees(balance), number[-4:],
                       absent=(number,))
                latest = sorted(self.ledger.get(str(number), []), key=lambda t: t["Txn_Date"], reverse=True)[:5]
                if latest:
                    expect(f"last 5 transactions on my account ending {number[-4:]}",
                           *[rupees(t["Amount"]) for t in latest], day(iso(latest[0]["Txn_Date"])))
            if row["FD_Balance"] is not None:
                expect("When does my FD mature?", day(iso(row["FD_Maturity_Date"])), rupees(row["FD_Balance"]))
                expect("estimate how much will I get", rupees(fd_estimate(row["FD_Balance"], row["FD_Interest_Rate_Pct"])), "estimate")
            else:
                expect("When does my FD mature?", "don't have", absent=("₹",))
            if row["EMI_Amount"] is not None:
                expect("When is my next EMI and how many are left?", rupees(row["EMI_Amount"]),
                       day(iso(row["EMI_Due_Date"])), f"{int(row['EMIs_Left'])} EMIs left")
            if row["CC_Outstanding"] is not None:
                expect("my credit card outstanding and due date", rupees(row["CC_Outstanding"]), rupees(row["CC_Limit"]),
                       day(iso(row["CC_Due_Date"])), day(iso(row["CC_Bill_Date"])))
            if row["Debit_Card_Last4"]:
                states = {"ON": "on", "OFF": "off"}
                expect(f"status of debit card {row['Debit_Card_Last4']}",
                       f"Online payments {states[row['Debit_ECOM_Status']]}", f"shop payments {states[row['Debit_POS_Status']]}",
                       f"ATM withdrawals {states[row['Debit_ATM_Status']]}")
            summary = [rupees(b) for _, _, b in accounts if b is not None]
            if row["FD_Balance"] is not None: summary.append(rupees(row["FD_Balance"]))
            if row["EMI_Amount"] is not None: summary.append(day(iso(row["EMI_Due_Date"])))
            if row["CC_Outstanding"] is not None: summary.append(rupees(row["CC_Outstanding"]))
            expect("relationship summary", *summary)
            self.ask(call, "that's all")
        self.assertEqual(problems, [], f"{len(problems)} of {checked} checks failed:\n" + "\n".join(problems[:40]))

    def test_hindi_and_hinglish_figures_match_every_tenth_customer(self):
        from backend.speak import rupees, day
        problems = []
        for row in self.customers[::10]:
            self.pair(row["CIF_ID"])
            number, balance = row["SA1_Account_Number"], row["SA1_Balance"]
            for lang, ask_balance, ask_emi, ask_summary in (
                    ("hi", f"{number[-4:]} वाले खाते का बैलेंस कितना है?", "मेरी अगली किस्त कब है?", "मेरे खातों का सारांश बताइए"),
                    ("mix", f"{number[-4:]} wale account ka balance kitna hai", "Meri next EMI kab hai", "Mera relationship summary batao")):
                call = self.start(lang)
                checks = [(ask_balance, [rupees(balance)]), (ask_summary, [rupees(balance)])]
                if row["EMI_Amount"] is not None:
                    checks.append((ask_emi, [rupees(row["EMI_Amount"]), day(iso(row["EMI_Due_Date"]), lang)]))
                for question, facts in checks:
                    text = self.ask(call, question).get("text", "")
                    missing = [f for f in facts if f not in text]
                    if lang == "mix" and any("ऀ" <= ch <= "ॿ" for ch in text):
                        missing.append("Roman script")
                    if missing:
                        problems.append(f"{row['CIF_ID']} · {lang} · {question!r} · missing {missing} · got {text[:140]!r}")
        self.assertEqual(problems, [], "\n".join(problems))

    def test_card_controls_target_the_right_card_for_every_customer(self):
        problems = []
        for row in self.customers:
            last4 = row["Debit_Card_Last4"]
            if not last4:
                continue
            self.pair(row["CIF_ID"])
            call = self.start()
            want = "ecommerce off" if row["Debit_ECOM_Status"] == "ON" else "ecommerce on"
            words = "turn off" if want.endswith("off") else "turn on"
            asked = self.ask(call, f"{words} online payments on debit card {last4}")
            if asked.get("intent") != "confirm" or last4 not in asked.get("text", ""):
                problems.append(f"{row['CIF_ID']} · confirm · {asked.get('intent')} · {asked.get('text', '')[:120]!r}")
                continue
            sent = self.ask(call, "yes")
            status = self.client.post("/api/status", json=dict(call=call), base_url="http://127.0.0.1:5000",
                                      headers={"Origin": "http://127.0.0.1:5000"}).get_json()
            if sent.get("intent") != "approval" or status.get("operation") != want or status.get("target") != last4:
                problems.append(f"{row['CIF_ID']} · wallet · {sent.get('intent')} · {status.get('operation')} · {status.get('target')}")
            with closing(self.storage.connect(self.server.DB)) as db:
                unchanged = db.execute("SELECT ecommerce FROM bank_card c JOIN bank_account a ON a.id=c.account WHERE a.card=?",
                                       (last4,)).fetchone()[0] == (1 if row["Debit_ECOM_Status"] == "ON" else 0)
            if not unchanged:
                problems.append(f"{row['CIF_ID']} · card changed before wallet approval")
        self.assertEqual(problems, [], "\n".join(problems[:30]))
