"""Tolerant workbook import: formats seen in real exports load; unreadable rows are skipped and reported."""
import os
import subprocess
import sys
import tempfile
import unittest
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path

from openpyxl import Workbook

from backend import workbook_import as wi

ROOT = Path(__file__).resolve().parents[1]
MAPPING = ROOT / "judge/standin_mapping.json"
HEADER = ["Customer_Name", "Mobile_Number", "CIF_ID", "SA1_Account_Number", "SA1_Account_Type", "SA1_Balance",
          "SA2_Account_Number", "SA2_Account_Type", "SA2_Balance", "FD_Balance", "FD_Interest_Rate_Pct", "FD_Maturity_Date",
          "Loan_Balance", "EMI_Amount", "EMIs_Paid", "EMIs_Left", "EMI_Due_Date", "Debit_Card_Last4", "Debit_Card_Type",
          "Debit_ECOM_Status", "Debit_POS_Status", "Debit_ATM_Status", "Credit_Card_Type", "CC_Outstanding", "CC_Limit",
          "CC_Bill_Date", "CC_Due_Date", "Branch"]


class Values(unittest.TestCase):
    def setUp(self):
        self.report = wi.Report()

    def test_dates(self):
        for value, expected in ((datetime(2027, 1, 12), "2027-01-12"), (date(2027, 1, 12), "2027-01-12"),
                                ("2027-01-12", "2027-01-12"), ("12/01/2027", "2027-01-12"), ("12-01-2027", "2027-01-12"),
                                ("12.01.2027", "2027-01-12"), ("12-Jan-2027", "2027-01-12"), ("12 January 2027", "2027-01-12"),
                                ("Jan 12, 2027", "2027-01-12"), (46399, "2027-01-12"), ("25/12/2026", "2026-12-25"),
                                ("NA", None), ("", None), (None, None)):
            with self.subTest(value=value):
                self.assertEqual(wi.as_date(value, self.report, "x"), expected)
        for bad in ("12/25/2026", "sometime", "31/02/2027"):
            with self.subTest(bad=bad), self.assertRaises((wi.Skip, ValueError)):
                wi.as_date(bad, self.report, "x")

    def test_numbers(self):
        for value, expected in ((107559.07, "107559.07"), ("1,07,559.07", "107559.07"), ("₹ 1,07,559.07", "107559.07"),
                                ("Rs. 500", "500"), ("INR 1,200.50", "1200.50"), (" 42 ", "42"), ("N/A", None), ("-", None)):
            with self.subTest(value=value):
                self.assertEqual(wi.as_number(value, self.report, "x"), expected)
        for bad in ("twelve", True, "1.2.3"):
            with self.subTest(bad=bad), self.assertRaises(wi.Skip):
                wi.as_number(bad, self.report, "x")
        self.assertEqual(Decimal(wi.as_number("₹3,85,000", self.report, "x")), Decimal(385000))

    def test_identifiers_never_guess(self):
        self.assertEqual(wi.as_identifier(45, "card", None, self.report, "x"), "0045")          # data dictionary: 4 digits
        self.assertEqual(wi.as_identifier("2730911417075364", "id", None, self.report, "x"), "2730911417075364")
        self.assertEqual(wi.as_identifier(5881399869, "mobile", None, self.report, "x"), "5881399869")
        for inexact in (2730911417075364.0, 9007199254740993, 1.5):
            with self.subTest(inexact=inexact), self.assertRaises(wi.Skip):
                wi.as_identifier(inexact, "id", None, self.report, "x")

    def test_flags_and_directions(self):
        for value, expected in (("ON", True), ("off", False), ("Y", True), ("No", False), ("Enabled", True),
                                ("Disabled", False), (True, True), ("1", True), ("0", False), ("NA", None)):
            self.assertEqual(wi.as_flag(value, self.report, "x"), expected, value)
        with self.assertRaises(wi.Skip):
            wi.as_flag("maybe", self.report, "x")
        for value, expected in (("CR", "credit"), ("Dr", "debit"), ("Credit", "credit"), ("D", "debit")):
            self.assertEqual(wi.as_direction(value, self.report, "x"), expected)

    def test_header_keys(self):
        for spelling in ("CIF_ID", "cif id", "CIF-ID", "Cif.Id", " cif_id "):
            self.assertEqual(wi.key(spelling), wi.key("CIF_ID"))
        self.assertEqual(wi.key("FD Interest Rate %"), wi.key("FD_Interest_Rate_Pct"))


class MessyWorkbook(unittest.TestCase):
    """A small synthetic workbook with good, messy and broken rows: no crash, a clear report, the good rows load."""

    def build(self, path):
        book = Workbook()
        ws = book.active
        ws.title = "customer master"
        ws.append([h.lower().replace("_", " ") for h in HEADER])
        ws.append(["A", "5000000001", "CIF00000001", "1000000000000001", "value", "₹1,00,000.50", "NA", "NA", "NA",
                   "Rs. 50,000", "7.5", "12-Jan-2027", "2,00,000", "5000", "3", "9", "05/02/2027", 45, "visa gold",
                   "Y", "N", "on", "NA", "NA", "NA", "NA", "NA", "Main"])
        ws.append(["B", "5000000002", "CIF00000002", 2730911417075364, "Value", 1, None, None, None, None, None, None,
                   None, None, None, None, None, "1234", "Visa Gold", "ON", "ON", "ON", None, None, None, None, None, "x"])
        ws.append(["C", "5000000003", "CIF00000003", "1000000000000003", "Current", 1, None, None, None, None, None, None,
                   None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, "x"])
        ws.append(["D", "5000000004", "CIF00000004", "1000000000000004", "Digital", "2500", None, None, None, None, None,
                   None, None, None, None, None, "next week", "4321", "RuPay Platinum", "Y", "Y", "Y", None, None, None,
                   None, None, "x"])
        ws.append(["E", "5000000005", "CIF00000001", "1000000000000005", "Digital", 1] + [None] * 22)
        tx = book.create_sheet("Last 5 Transactions")
        tx.append(["Account Number", "Txn Date", "Description", "Credit/Debit", "Amount"])
        tx.append(["1000000000000001", "10/12/2026", "UPI/Amazon", "Debit", "1,234.50"])
        tx.append(["1000000000000001", date(2026, 12, 11), "Refund", "CR", 99])
        tx.append(["9999999999999999", date(2026, 12, 11), "Elsewhere", "DR", 5])
        tx.append(["1000000000000001", date(2026, 12, 12), "Odd", "XX", 5])
        book.create_sheet("Pivot")
        book.save(path)

    def test_report_instead_of_crash(self):
        import json
        path = Path(tempfile.mkdtemp()) / "messy.xlsx"
        self.build(path)
        snapshot, report = wi.read(path, json.loads(MAPPING.read_text()))
        ids = [c["id"] for c in snapshot["customers"]]
        self.assertEqual(ids, ["CIF00000001"])                     # only the readable customer loads
        first = snapshot["customers"][0]
        self.assertEqual(first["accounts"], [dict(id="1000000000000001", type="Value", balance="100000.50", card="0045",
                                                  card_type="Visa Gold", ecommerce=True, pos=False, atm=True)])
        self.assertEqual(first["fd"], dict(balance="50000", rate="7.5", maturity="2027-01-12"))
        self.assertEqual(first["loan"]["due"], "2027-02-05")
        self.assertEqual(len(snapshot["transactions"]), 2)
        skipped = "\n".join(report.skipped)
        for reason in ("too long to be exact", "'Current' is not one of", "unreadable date 'next week'",
                       "appears twice", "is not a loaded customer's account", "neither CR nor DR"):
            self.assertIn(reason, skipped)
        text = report.text()
        for line in ("Rows loaded: customer master 1, Last 5 Transactions 2", "Rows skipped: 6",
                     "Extra sheets ignored: Pivot", "branch", "Mapped columns not in the file"):
            self.assertIn(line, text)

    def test_no_customer_sheet_is_a_clear_error(self):
        import json
        path = Path(tempfile.mkdtemp()) / "empty.xlsx"
        book = Workbook()
        book.active.title = "Sheet1"
        book.save(path)
        with self.assertRaisesRegex(ValueError, "Sheet 'Customer_Master' not found; sheets in the file: Sheet1"):
            wi.read(path, json.loads(MAPPING.read_text()))


@unittest.skipUnless(os.getenv("SWARSETU_STANDIN_XLSX"), "needs the private stand-in workbook")
class ThreeFormats(unittest.TestCase):
    """Three differently formatted copies of the stand-in workbook; every journey for every customer on each."""

    def test_every_customer_every_journey_on_each_format(self):
        out = Path(tempfile.mkdtemp())
        subprocess.run([sys.executable, str(ROOT / "tools/make_workbook_variants.py"), os.environ["SWARSETU_STANDIN_XLSX"],
                        str(out)], check=True, capture_output=True)
        for name in ("lowercase_text", "numbers_and_serials", "no_third_account"):
            with self.subTest(format=name):
                env = dict(os.environ, SWARSETU_STANDIN_XLSX=str(out / f"{name}.expected.xlsx"),
                           SWARSETU_IMPORT_XLSX=str(out / f"{name}.xlsx"))
                run = subprocess.run([sys.executable, "-m", "unittest", "tests.test_standin_all_customers"], cwd=ROOT,
                                     env=env, capture_output=True, text=True, timeout=300)
                self.assertEqual(run.returncode, 0, run.stderr[-2000:])


if __name__ == "__main__":
    unittest.main()
