"""Exercise the organizer import format with a generated, private miniature workbook."""
from contextlib import closing
from datetime import date
from pathlib import Path
from tempfile import TemporaryDirectory
import sqlite3
import unittest
from unittest.mock import patch

from openpyxl import Workbook

from backend import judge_bank
from judge_demo import workbook, reconciliation


class WorkbookImport(unittest.TestCase):
    def test_sheet_rows_types_links_and_repeat_import(self):
        with TemporaryDirectory() as folder:
            path = Path(folder) / "mini.xlsx"
            book = Workbook()
            people = book.active
            people.title = "Customer_Master"
            people.append(["customer", "account", "kind", "balance", "card", "due", "remaining"])
            people.append([7, "00002001", "Digital", 0, "4441", date(2027, 4, 9), 3])
            people["A2"].number_format = "0000"
            people.append(["0008", "00002002", "Value", None, None, None, None])
            ledger = book.create_sheet("Last_5_Transactions")
            ledger.append(["acct", "day", "note", "direction", "amount"])
            ledger.append(["00002001", date(2026, 7, 1), "practice refund", "CR", 5])
            book.save(path)
            book.close()
            mapping = dict(version="generated-example", customer_sheet=people.title,
                           customer_id="customer", transaction_sheet=ledger.title,
                           accounts=[dict(id="account", type="kind", balance="balance", card="card")],
                           products=dict(loan=dict(due="due", remaining="remaining")),
                           transaction_columns=dict(account="acct", date="day", description="note",
                                                    direction="direction", amount="amount"), directions={"CR":"credit"})
            snapshot = workbook(path, mapping)
        self.assertEqual(reconciliation(snapshot)["linked_transactions"], 1)
        with patch.dict("os.environ", SWARSETU_DATA_MODE="organizer"), closing(sqlite3.connect(":memory:")) as db:
            judge_bank.schema(db)
            judge_bank.load(db, snapshot, "generated-test")
            self.assertEqual(db.execute("SELECT id FROM bank_customer ORDER BY id").fetchall(), [("0007",), ("0008",)])
            self.assertEqual(db.execute("SELECT balance FROM bank_account ORDER BY id").fetchall(), [("0",), (None,)])
            self.assertEqual(db.execute("SELECT location FROM bank_tx_source").fetchone()[0], "Last_5_Transactions!2")
            self.assertIn("2027-04-09", db.execute("SELECT value FROM bank_detail").fetchone()[0])
            db.execute("UPDATE bank_card SET block='temporary',revision=1")
            judge_bank.load(db, snapshot, "generated-test")
            self.assertEqual(db.execute("SELECT block,revision FROM bank_card").fetchone(), ("temporary", 1))
