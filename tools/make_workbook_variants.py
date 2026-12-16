"""Build three differently formatted copies of a UC3 customer workbook, to test tolerant import.

    python tools/make_workbook_variants.py SOURCE.xlsx OUT_DIR

The source follows the brief's Data_Dictionary (Customer_Master, Last_5_Transactions). Same customers and figures,
written the way real exports drift. Each variant is written as <name>.xlsx with <name>.expected.xlsx: the expected
values in the original layout, which the all-customers check reads instead of the importer's output.

- lowercase_text: sheet and column names lower-case with spaces; amounts as text ("₹1,07,559.07"); dates as
  DD/MM/YYYY text; ON/OFF as Y/N; CR/DR as Credit/Debit; blank cells as "NA"; account types lower-case; an extra
  column and an extra sheet.
- numbers_and_serials: column names upper-case with hyphens; card last-4 and mobile numbers as plain numbers (leading
  zeros lost); dates as Excel serial numbers; some amounts as plain-number text; ON/OFF as Enabled/Disabled; blank cells
  as "-"; columns in a different order.
- no_third_account: the SA3 columns removed (and those accounts' transactions with them); dates as "12-Jan-2027";
  amounts as "Rs. 1,234.50"; ON/OFF as on/off/True/False; blank cells left empty or "N/A"; an extra notes sheet.
Synthetic data only: the output stays with its source (keep it out of the repository if the source is private).
"""
import random
import sys
from datetime import date, datetime
from pathlib import Path

from openpyxl import Workbook, load_workbook

MONTHS = "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split()


def indian(n):
    whole, _, frac = f"{abs(n):.2f}".partition(".")
    head, tail = whole[:-3], whole[-3:]
    groups = []
    while len(head) > 2:
        groups.insert(0, head[-2:])
        head = head[:-2]
    text = ",".join(([head] if head else []) + groups + [tail])
    return ("-" if n < 0 else "") + text + "." + frac


def as_date(v):
    return v.date() if isinstance(v, datetime) else v


def read(path):
    book = load_workbook(path, read_only=True, data_only=True)
    sheets = {}
    for name in ("Customer_Master", "Last_5_Transactions"):
        rows = list(book[name].iter_rows(values_only=True))
        sheets[name] = (list(rows[0]), [list(r) for r in rows[1:] if any(c is not None for c in r)])
    book.close()
    return sheets


def save(path, sheets, extra=None, formats=None):
    book = Workbook()
    book.remove(book.active)
    for name, (header, rows) in sheets.items():
        ws = book.create_sheet(name)
        ws.append(header)
        for row in rows:
            ws.append(row)
        for column, fmt in (formats or {}).get(name, {}).items():
            for cell in ws[column][1:]:
                cell.number_format = fmt
    for name, lines in (extra or {}).items():
        ws = book.create_sheet(name)
        for line in lines:
            ws.append(line)
    book.save(path)


def kind_of(column):
    if column.endswith(("_Balance", "_Amount", "Outstanding", "CC_Limit")) or column == "Amount":
        return "money"
    if column.endswith("_Date"):
        return "date"
    if column.endswith("_Status"):
        return "flag"
    return "text"


def lowercase_text(sheets):
    (ch, crows), (th, trows) = sheets["Customer_Master"], sheets["Last_5_Transactions"]
    out_c = []
    for row in crows:
        new = []
        for column, v in zip(ch, row):
            k = kind_of(column)
            if v is None:
                new.append("NA")
            elif k == "money":
                new.append("₹" + indian(float(v)))
            elif k == "date":
                d = as_date(v)
                new.append(f"{d.day:02d}/{d.month:02d}/{d.year}")
            elif k == "flag":
                new.append("Y" if v == "ON" else "N")
            elif column.endswith("_Account_Type"):
                new.append(str(v).lower())
            else:
                new.append(v)
        out_c.append(new + ["Main branch"])
    out_t = []
    for row in trows:
        acc, day, desc, direction, amount = row
        d = as_date(day)
        out_t.append([acc, f"{d.day:02d}/{d.month:02d}/{d.year}", desc, "Credit" if direction == "CR" else "Debit", indian(float(amount))])
    header = [h.lower().replace("_", " ") for h in ch] + ["branch name"]
    return {"customer master": (header, out_c), "last 5 transactions": ([h.lower().replace("_", " ") for h in th], out_t)}, \
        {"notes": [["Exported for review"]]}


def numbers_and_serials(sheets):
    (ch, crows), (th, trows) = sheets["Customer_Master"], sheets["Last_5_Transactions"]
    order = list(range(len(ch)))
    random.Random(7).shuffle(order)
    out_c = []
    for row in crows:
        new = []
        for column, v in zip(ch, row):
            k = kind_of(column)
            if v is None:
                new.append("-")
            elif column in ("Debit_Card_Last4", "Credit_Card_Last4", "Mobile_Number"):
                new.append(int(v))                     # a spreadsheet drops the leading zeros
            elif k == "date":
                new.append((as_date(v) - date(1899, 12, 30)).days)
            elif k == "money":
                new.append(f"{float(v):.2f}" if len(out_c) % 3 == 0 else float(v))
            elif k == "flag":
                new.append("Enabled" if v == "ON" else "Disabled")
            else:
                new.append(v)
        out_c.append([new[i] for i in order])
    header = [ch[i].upper().replace("_", "-") for i in order]
    out_t = [[acc, as_date(day), desc, direction, amount] for acc, day, desc, direction, amount in trows]
    return {"CUSTOMER-MASTER": (header, out_c), "LAST-5-TRANSACTIONS": ([h.upper() for h in th], out_t)}, {}


def no_third_account(sheets):
    (ch, crows), (th, trows) = sheets["Customer_Master"], sheets["Last_5_Transactions"]
    keep = [i for i, h in enumerate(ch) if not h.startswith("SA3_")]
    dropped = {str(row[ch.index("SA3_Account_Number")]) for row in crows if row[ch.index("SA3_Account_Number")]}
    expected_c = [[row[i] for i in keep] for row in crows]
    expected_t = [row for row in trows if str(row[0]) not in dropped]
    expected = {"Customer_Master": ([ch[i] for i in keep], expected_c), "Last_5_Transactions": (th, expected_t)}
    out_c = []
    for n, row in enumerate(expected_c):
        new = []
        for column, v in zip(expected[0 if False else "Customer_Master"][0], row):
            k = kind_of(column)
            if v is None:
                new.append(None if n % 2 else "N/A")
            elif k == "date":
                d = as_date(v)
                new.append(f"{d.day}-{MONTHS[d.month - 1]}-{d.year}")
            elif k == "money":
                new.append("Rs. " + f"{float(v):,.2f}")
            elif k == "flag":
                new.append(("on" if v == "ON" else "off") if n % 2 else (v == "ON"))
            else:
                new.append(v)
        out_c.append(new)
    out_t = [[acc, f"{as_date(day).day}-{MONTHS[as_date(day).month - 1]}-{as_date(day).year}", desc, direction, amount]
             for acc, day, desc, direction, amount in expected_t]
    messy = {"Customer_Master": (expected["Customer_Master"][0], out_c), "Last_5_Transactions": (th, out_t)}
    return messy, {"Notes": [["SA3 accounts are not part of this export"]]}, expected


def main(source, out):
    out.mkdir(parents=True, exist_ok=True)
    sheets = read(source)
    canonical_formats = {"Customer_Master": {}}
    for name, build in (("lowercase_text", lowercase_text), ("numbers_and_serials", numbers_and_serials),
                        ("no_third_account", no_third_account)):
        result = build(sheets)
        messy, extra = result[0], result[1]
        expected = result[2] if len(result) > 2 else sheets
        save(out / f"{name}.xlsx", messy, extra)
        save(out / f"{name}.expected.xlsx", expected, formats=canonical_formats)
        print(out / f"{name}.xlsx")


if __name__ == "__main__":
    if len(sys.argv) != 3:
        sys.exit(__doc__)
    main(Path(sys.argv[1]), Path(sys.argv[2]))
