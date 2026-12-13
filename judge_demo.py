"""Load reviewed synthetic data, bind an existing sandbox login, or run the local judge desk."""

import argparse
from contextlib import closing
import hashlib
import json
import os
from pathlib import Path
from datetime import date, datetime

from backend import judge_bank
import server
from backend import storage

ROOT = Path(__file__).parent


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def workbook(path, mapping):
    """A reviewed mapping names source headers. Never infer identities or monetary units."""
    from openpyxl import load_workbook

    book = load_workbook(path, read_only=True, data_only=True)

    def rows(sheet):
        it = iter(book[sheet].iter_rows())
        header = [c.value for c in next(it)]
        used = [h for h in header if h is not None]
        if len(set(used)) != len(used):
            raise ValueError("Duplicate headers in " + sheet)
        for row in it:
            if any(c.value is not None for c in row):
                yield dict(zip(header, row))

    def extract(row, spec):
        result = {}
        for key, column in spec.items():
            cell = row[column]
            v = cell.value
            if isinstance(v, (datetime, date)):
                v = v.strftime("%Y-%m-%d")
            if key in ("id", "account", "card") and isinstance(v, int):
                fmt = cell.number_format
                if fmt and set(fmt) == {"0"}:
                    v = str(v).zfill(len(fmt))
                else:
                    raise ValueError(
                        "Numeric identifier without explicit zero format in " + column
                    )
            if key in judge_bank.CHANNELS and v is not None:
                flags = mapping["flags"]
                if str(v) not in flags:
                    raise ValueError("Unmapped channel status")
                v = flags[str(v)]
            result[key] = v
        return result

    customers = []
    for row in rows(mapping["customer_sheet"]):
        person = extract(row, {"id": mapping["customer_id"]})
        person["source_row"] = f"{mapping['customer_sheet']}!{row[mapping['customer_id']].row}"
        if mapping.get("customer_mobile") and row[mapping["customer_mobile"]].value is not None:
            person["mobile"] = str(row[mapping["customer_mobile"]].value)
        person["accounts"] = []
        for columns in mapping["accounts"]:
            account = extract(row, columns)
            if account["id"] is not None:
                person["accounts"].append(account)
            elif any(x is not None for x in account.values()):
                raise ValueError("Account fields present without identifier")
        for group, columns in mapping["products"].items():
            product = extract(row, columns)
            if any(x is not None for x in product.values()):
                person[group] = product
        customers.append(person)
    tx = []
    for row in rows(mapping["transaction_sheet"]):
        entry = extract(row, mapping["transaction_columns"])
        entry["direction"] = mapping["directions"][entry["direction"]]
        if "id" not in entry:
            entry["id"] = hashlib.sha256(
                json.dumps(entry, sort_keys=True, default=str).encode()
            ).hexdigest()
        entry["source_row"] = f"{mapping['transaction_sheet']}!{row[mapping['transaction_columns']['account']].row}"
        tx.append(entry)
    book.close()
    return dict(
        version=mapping["version"],
        kind="organizer",
        customers=customers,
        transactions=tx,
        articles=mapping.get("reviewed_articles", []),
    )


def rehearsal_rate_articles(archive):
    """Translations reviewed against one specific table in the private December PDF."""
    from zipfile import ZipFile
    name = "KB4_Rates_at_a_Glance.pdf"
    with ZipFile(archive) as pack:
        digest = hashlib.sha256(pack.read(name)).hexdigest()
    if digest != "827772dfb2397f894de452e54ce69afa9d2210f9c0aabda8f3e1bc316422cfeb":
        raise ValueError("Rate PDF changed; review its conditions and translations before import")
    answer = dict(source=f"{name} · p.2 · monthly payout · 12 months 1 day to 15 months",
                  version="Team rehearsal · effective 2026-09-01",
                  en="For a monthly-payout FD below ₹3 crore, from 12 months and one day to 15 months, the September 1, 2026 table lists 7.06% for resident/NRO and 7.55% for senior citizens.",
                  hi="1 सितंबर 2026 की तालिका में, तीन करोड़ रुपये से कम की मासिक ब्याज वाली एफडी पर, 12 महीने एक दिन से 15 महीने तक, निवासी या एनआरओ के लिए 7.06 प्रतिशत और वरिष्ठ नागरिक के लिए 7.55 प्रतिशत है।",
                  mix="1 September 2026 ke schedule mein, 3 crore se kam ki monthly payout FD par, 12 months 1 day se 15 months tak, resident/NRO rate 7.06 percent aur senior citizen rate 7.55 percent hai.")
    from backend.rehearsal_kb import extract
    return [dict(answer, topic="rate:monthly-payout-13-month"), *extract(archive)]


def reconciliation(data):
    """Report snapshot integrity using counts only; never export customer identifiers."""
    from collections import Counter
    customers = [c["id"] for c in data["customers"]]
    accounts = [a["id"] for c in data["customers"] for a in c["accounts"]]
    transactions = data["transactions"]
    known = set(accounts)
    ids = Counter(row["id"] for row in transactions)
    unlinked = sum(row["account"] not in known for row in transactions)
    rejected = sum(row["account"] not in known or ids[row["id"]] > 1 for row in transactions)
    return dict(customers=len(customers), expected_customers=100, accounts=len(accounts),
                transactions=len(transactions), expected_transactions=1742,
                linked_transactions=len(transactions)-unlinked, unlinked_transactions=unlinked,
                ambiguous_or_unlinked_rows=rejected, duplicate_customer_rows=len(customers)-len(set(customers)),
                duplicate_account_rows=len(accounts)-len(known), duplicate_transaction_rows=len(transactions)-len(ids))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--db", required=True, type=Path)
    parser.add_argument("--mode", choices=judge_bank.DATA_MODES, required=True)
    subs = parser.add_subparsers(dest="command", required=True)
    load = subs.add_parser("import-data")
    load.add_argument("--workbook", type=Path)
    load.add_argument("--mapping", type=Path)
    load.add_argument("--rehearsal-pack", type=Path)
    pair = subs.add_parser("pair")
    pair.add_argument("username")
    pair.add_argument("customer")
    serve = subs.add_parser("serve")
    serve.add_argument("--port", type=int, default=8802)
    subs.add_parser("operator-key")
    phones = subs.add_parser("import-phones", help="Hash Customer_Master mobiles into an existing database")
    phones.add_argument("--workbook", type=Path, required=True)
    phones.add_argument("--mapping", type=Path)
    tester = subs.add_parser("tester-phone", help="Link a team member's real mobile to one synthetic customer")
    tester.add_argument("customer")
    tester.add_argument("phone")
    args = parser.parse_args()
    if os.getenv("DATABASE_URL") or os.getenv("VERCEL"):
        parser.error("Local judge setup requires a dedicated SQLite database")
    if args.mode not in args.db.name:
        parser.error("Include the dataset mode in the dedicated database filename")
    os.environ["SWARSETU_DATA_MODE"] = args.mode
    server.DB = args.db.resolve()
    server.init()
    with closing(storage.connect(server.DB)) as db, db:
        storage.begin_write(db)
        existing = db.execute("SELECT kind FROM bank_dataset WHERE id=1").fetchone()
        if existing and existing[0] != args.mode:
            parser.error("Database belongs to a different data mode")
        if args.command == "import-data":
            if args.mode == "fixture":
                data = read_json(ROOT / "judge" / "fixture.json")
            elif args.mode == "standin" and not args.workbook:
                parser.error("Stand-in import requires --workbook PATH to the rehearsal XLSX")
            elif args.workbook and (args.mapping or args.mode == "standin"):
                args.mapping = args.mapping or ROOT / "judge" / "standin_mapping.json"
                if not args.workbook.is_file():
                    parser.error("Workbook unavailable at the supplied path")
                data = workbook(args.workbook, read_json(args.mapping))
                data["kind"] = args.mode
                print(json.dumps(dict(workbook_sha256=hashlib.sha256(args.workbook.read_bytes()).hexdigest(),
                                      mapping_sha256=hashlib.sha256(args.mapping.read_bytes()).hexdigest(),
                                      **reconciliation(data)), indent=2))
            else:
                parser.error(
                    "Organizer import requires the original workbook and reviewed header mapping"
                )
            if args.rehearsal_pack:
                if args.mode != "standin":
                    parser.error("--rehearsal-pack requires standin mode")
                data["articles"].extend(rehearsal_rate_articles(args.rehearsal_pack))
            digest = hashlib.sha256(
                json.dumps(data, sort_keys=True).encode()
            ).hexdigest()
            judge_bank.load(db, data, digest)
            print(
                f"{args.mode} {data['version']} {digest[:12]}: {len(data['customers'])} customers, {len(data['transactions'])} transactions. Organizer reference: 100 / 1742."
            )
        if args.command == "pair":
            if not db.execute(
                "SELECT 1 FROM users WHERE name=? UNION SELECT 1 FROM user_sessions WHERE name=?",
                (args.username, args.username),
            ).fetchone():
                parser.error("Sign in first")
            if not db.execute(
                "SELECT 1 FROM bank_customer WHERE id=?", (args.customer,)
            ).fetchone():
                parser.error("Unknown synthetic customer")
            db.execute(
                "INSERT INTO bank_pair VALUES(?,?) ON CONFLICT(owner) DO NOTHING",
                (args.username, args.customer),
            )
            if (
                db.execute(
                    "SELECT customer FROM bank_pair WHERE owner=?", (args.username,)
                ).fetchone()[0]
                != args.customer
            ):
                parser.error("Account already paired")
        if args.command in ("import-phones", "tester-phone") and len(os.getenv("SWARSETU_PHONE_KEY", "")) < 32:
            parser.error("Set SWARSETU_PHONE_KEY (32+ characters) first; numbers are stored only as keyed hashes")
        if args.command == "import-phones":
            snapshot = workbook(args.workbook, read_json(args.mapping or ROOT / "judge" / "standin_mapping.json"))
            linked = 0
            for person in snapshot["customers"]:
                if person.get("mobile") and db.execute("SELECT 1 FROM bank_customer WHERE id=?", (person["id"],)).fetchone():
                    judge_bank.link_phone(db, person["id"], person["mobile"], "dataset")
                    linked += 1
            print(f"Hashed {linked} Customer_Master mobile numbers. Plain numbers are not stored.")
        if args.command == "tester-phone":
            if not db.execute("SELECT 1 FROM bank_customer WHERE id=?", (args.customer,)).fetchone():
                parser.error("Unknown synthetic customer")
            judge_bank.link_phone(db, args.customer, args.phone, "tester")
            print("Linked a tester mobile to " + args.customer + ". Only tester numbers receive SMS.")
        if args.command == "operator-key":
            print(db.execute("SELECT key FROM operator_access").fetchone()[0])
    if args.command == "serve":
        from app import app

        app.run(host="127.0.0.1", port=args.port)


if __name__ == "__main__":
    main()
