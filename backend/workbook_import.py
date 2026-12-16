"""Tolerant reader for the organisers' customer workbook (UC3 brief format).

The reviewed mapping (judge/standin_mapping.json) names the source columns. Real files drift from it, so this reader
accepts, and reports:

- header and sheet names that differ only in case, spaces, underscores, hyphens or dots ("CIF ID", "cif_id");
- blank cells and "NA", "N/A", "-", "null", "none", "nil";
- numbers stored as text ("1,07,559.07", "₹ 1,07,559.07", "Rs. 500");
- dates as Excel dates, Excel serial numbers or text (2027-01-12, 12/01/2027, 12-01-2027, 12.01.2027, 12-Jan-2027,
  12 January 2027, Jan 12, 2027); day-first for Indian data;
- ON/OFF written as on/off, Y/N, yes/no, enabled/disabled, active/inactive, true/false, 1/0;
- CR/DR written as credit/debit, cr/dr, c/d;
- account types in any case ("value" -> "Value");
- missing 2nd or 3rd account columns, and extra sheets or columns (ignored and listed).

It never guesses an identity or a unit. A numeric identifier is zero-padded only where the data dictionary fixes its
length (account 16, card 4, mobile 10 digits); a number longer than 15 digits (a 16-digit account stored as a
number, which Excel may already have rounded) is rejected, not trusted. A row that cannot be read is skipped and listed in the report;
the rest still load. Only a missing customer sheet or customer-ID column stops the import.
"""
import hashlib
import json
import re
from datetime import date, datetime, timedelta
from decimal import Decimal, InvalidOperation

BLANK = {"", "na", "n/a", "n.a.", "-", "--", "null", "none", "nil", "nan", "#n/a"}
ON = {"on", "y", "yes", "enabled", "enable", "active", "true", "1", "allowed"}
OFF = {"off", "n", "no", "disabled", "disable", "inactive", "false", "0", "blocked", "not allowed"}
CREDIT = {"cr", "credit", "c", "credited"}
DEBIT = {"dr", "debit", "d", "debited"}
MONTHS = {m: i for i, names in enumerate(
    ("jan january", "feb february", "mar march", "apr april", "may", "jun june", "jul july", "aug august",
     "sep sept september", "oct october", "nov november", "dec december"), 1) for m in names.split()}
LENGTHS = {"id": 16, "account": 16, "card": 4, "mobile": 10}   # Data_Dictionary: fixed digit counts
EXCEL_EPOCH = date(1899, 12, 30)


def key(name):
    """Header comparison key: case, spaces, underscores, hyphens, dots and % do not matter."""
    text = str(name or "").casefold().replace("%", "pct")
    text = re.sub(r"[\s_\-./]+", "", text)
    return text.replace("percent", "pct")


class Report:
    def __init__(self):
        self.sheets_ignored, self.columns_ignored, self.columns_missing = [], {}, {}
        self.renamed, self.loaded, self.skipped = {}, {}, []
        self.warnings = {}

    def warn(self, kind, example):
        entry = self.warnings.setdefault(kind, dict(count=0, examples=[]))
        entry["count"] += 1
        if len(entry["examples"]) < 3:
            entry["examples"].append(example)

    def as_dict(self):
        return dict(rows_loaded=self.loaded, rows_skipped=self.skipped, sheets_ignored=self.sheets_ignored,
                    columns_renamed=self.renamed, columns_missing=self.columns_missing,
                    columns_ignored=self.columns_ignored, warnings=self.warnings)

    def text(self):
        lines = ["Import report"]
        lines.append("  Rows loaded: " + ", ".join(f"{k} {v}" for k, v in self.loaded.items()))
        lines.append(f"  Rows skipped: {len(self.skipped)}")
        lines += [f"    - {s}" for s in self.skipped[:20]]
        if len(self.skipped) > 20:
            lines.append(f"    ... and {len(self.skipped) - 20} more")
        for title, values in (("Columns matched by a different spelling", self.renamed),
                              ("Mapped columns not in the file (treated as blank)", self.columns_missing),
                              ("Extra columns ignored", self.columns_ignored)):
            if values:
                lines.append(f"  {title}:")
                lines += [f"    - {sheet}: {', '.join(map(str, cols))}" for sheet, cols in values.items()]
        if self.sheets_ignored:
            lines.append("  Extra sheets ignored: " + ", ".join(self.sheets_ignored))
        if self.warnings:
            lines.append("  Warnings:")
            for kind, entry in self.warnings.items():
                lines.append(f"    - {kind}: {entry['count']} (e.g. {'; '.join(map(str, entry['examples']))})")
        return "\n".join(lines)


class Skip(ValueError):
    """This row cannot be read; the import continues without it."""


def blank(value):
    return value is None or (isinstance(value, str) and value.strip().casefold() in BLANK)


def as_date(value, report, where):
    if blank(value):
        return None
    if isinstance(value, datetime):
        return value.date().isoformat()
    if isinstance(value, date):
        return value.isoformat()
    if isinstance(value, (int, float)) and 20000 < value < 80000:      # an Excel serial date
        report.warn("Excel serial dates converted", f"{where}: {value}")
        return (EXCEL_EPOCH + timedelta(days=int(value))).isoformat()
    text = str(value).strip()
    m = re.fullmatch(r"(\d{4})-(\d{1,2})-(\d{1,2})(?:[ T].*)?", text)
    if m:
        y, mo, d = map(int, m.groups())
        return date(y, mo, d).isoformat()
    m = re.fullmatch(r"(\d{1,2})[/\-.](\d{1,2})[/\-.](\d{4})", text)
    if m:
        d, mo, y = map(int, m.groups())
        if mo > 12 and d <= 12:
            raise Skip(f"{where}: month-first date {text!r} in a day-first file")
        if d <= 12:
            report.warn("Ambiguous dates read day-first (DD/MM/YYYY)", f"{where}: {text}")
        return date(y, mo, d).isoformat()
    m = re.fullmatch(r"(\d{1,2})[\s\-]+([A-Za-z]+)\.?,?[\s\-]+(\d{4})", text) or None
    if m:
        d, mon, y = m.groups()
        if mon.casefold() in MONTHS:
            return date(int(y), MONTHS[mon.casefold()], int(d)).isoformat()
    m = re.fullmatch(r"([A-Za-z]+)\.?\s+(\d{1,2}),?\s+(\d{4})", text)
    if m and m[1].casefold() in MONTHS:
        return date(int(m[3]), MONTHS[m[1].casefold()], int(m[2])).isoformat()
    raise Skip(f"{where}: unreadable date {text!r}")


def as_number(value, report, where):
    if blank(value):
        return None
    if isinstance(value, bool):
        raise Skip(f"{where}: TRUE/FALSE where a number was expected")
    if isinstance(value, (int, float, Decimal)):
        return str(Decimal(str(value)))
    text = str(value).strip()
    cleaned = re.sub(r"^(?:₹|rs\.?|inr)\s*", "", text, flags=re.I).replace(",", "").replace(" ", "").rstrip("%")
    try:
        number = Decimal(cleaned)
    except InvalidOperation:
        raise Skip(f"{where}: not a number {text!r}") from None
    if not number.is_finite():
        raise Skip(f"{where}: not a number {text!r}")
    report.warn("Numbers stored as text converted", f"{where}: {text}")
    return str(number)


def as_count(value, report, where):
    number = as_number(value, report, where)
    if number is None:
        return None
    if Decimal(number) != Decimal(number).to_integral_value() or Decimal(number) < 0:
        raise Skip(f"{where}: instalment count {value!r} is not a whole number")
    return int(Decimal(number))


def as_identifier(value, field, cell, report, where):
    if blank(value):
        return None
    if isinstance(value, bool):
        raise Skip(f"{where}: TRUE/FALSE where an identifier was expected")
    if isinstance(value, float):
        if not value.is_integer():
            raise Skip(f"{where}: identifier stored as an inexact number ({value!r}); store it as text")
        value = int(value)
    if isinstance(value, int):
        # Excel keeps 15 significant digits: a 16-digit account number stored as a number may already have lost its
        # last digit, so it is never trusted.
        if len(str(abs(value))) > 15:
            raise Skip(f"{where}: identifier {str(value)[:4]}... is too long to be exact as a number; store it as text")
        text, fmt = str(value), getattr(cell, "number_format", "") or ""
        if fmt and set(fmt) == {"0"}:
            return text.zfill(len(fmt))
        width = LENGTHS.get(field)
        if width and len(text) < width:
            report.warn("Numeric identifiers zero-padded to the data dictionary length", f"{where}: {text} -> {text.zfill(width)}")
            return text.zfill(width)
        report.warn("Numeric identifiers read as text", f"{where}: {text}")
        return text
    text = str(value).strip()
    if field in LENGTHS and re.fullmatch(r"\d+\.0", text):
        text = text[:-2]
    return text


def as_flag(value, report, where):
    if blank(value):
        return None
    if isinstance(value, bool):
        return value
    text = str(value).strip().casefold()
    if text in ON:
        if text != "on":
            report.warn("ON/OFF spellings normalised", f"{where}: {value}")
        return True
    if text in OFF:
        if text != "off":
            report.warn("ON/OFF spellings normalised", f"{where}: {value}")
        return False
    raise Skip(f"{where}: card setting {value!r} is neither ON nor OFF")


def as_direction(value, report, where):
    text = str(value or "").strip().casefold()
    if text in CREDIT:
        return "credit"
    if text in DEBIT:
        return "debit"
    raise Skip(f"{where}: {value!r} is neither CR nor DR")


def read(path, mapping):
    """Return (snapshot, report). Raises ValueError (with the report text) only when nothing can be loaded."""
    from openpyxl import load_workbook
    from backend import judge_bank

    report = Report()
    book = load_workbook(path, read_only=True, data_only=True)
    sheets = {key(name): name for name in book.sheetnames}

    def sheet(wanted, required):
        name = sheets.get(key(wanted))
        if name is None and required:
            raise ValueError(f"Import report\n  Sheet {wanted!r} not found; sheets in the file: {', '.join(book.sheetnames)}")
        if name and name != wanted:
            report.renamed.setdefault("sheets", []).append(f"{name!r} -> {wanted}")
        return name

    customer_sheet = sheet(mapping["customer_sheet"], True)
    tx_sheet = sheet(mapping["transaction_sheet"], False)
    known = {customer_sheet, tx_sheet} | {sheets.get(key(n)) for n in ("README", "Data_Dictionary", "Account_Card_Mapping")}
    report.sheets_ignored = [n for n in book.sheetnames if n not in known]

    def columns(sheet_name, wanted):
        ws = book[sheet_name]
        rows = ws.iter_rows()
        header = [c.value for c in next(rows)]
        found = {}
        for index, title in enumerate(header):
            if title is None:
                continue
            k = key(title)
            if k in found:
                raise ValueError(f"Import report\n  {sheet_name}: two columns are both {title!r}")
            found[k] = (index, str(title))
        index = {}
        for column in wanted:
            hit = found.get(key(column))
            if hit is None:
                report.columns_missing.setdefault(sheet_name, []).append(column)
                continue
            index[column] = hit[0]
            if hit[1] != column:
                report.renamed.setdefault(sheet_name, []).append(f"{hit[1]!r} -> {column}")
        used = {key(c) for c in wanted}
        extra = [title for k, (_, title) in found.items() if k not in used]
        if extra:
            report.columns_ignored[sheet_name] = extra
        return rows, index

    def cell_of(row, index, column):
        i = index.get(column)
        return (None, None) if i is None or i >= len(row) else (row[i].value, row[i])

    kinds = {k.casefold(): k for k in judge_bank.MAPPING}
    wanted = [mapping["customer_id"]] + ([mapping["customer_mobile"]] if mapping.get("customer_mobile") else [])
    for spec in mapping["accounts"]:
        wanted += list(spec.values())
    for spec in mapping["products"].values():
        wanted += list(spec.values())
    rows, index = columns(customer_sheet, list(dict.fromkeys(wanted)))
    if mapping["customer_id"] not in index:
        raise ValueError(f"Import report\n  {customer_sheet}: no customer ID column {mapping['customer_id']!r}")
    customers, seen = [], set()
    for row in rows:
        if all(blank(c.value) for c in row):
            continue
        line = row[0].row
        where = f"{customer_sheet}!{line}"
        try:
            value, cell = cell_of(row, index, mapping["customer_id"])
            cif = as_identifier(value, "cif", cell, report, f"{where} {mapping['customer_id']}")
            if not cif:
                raise Skip(f"{where}: no customer ID")
            if cif in seen:
                raise Skip(f"{where}: customer {cif} appears twice")
            person = dict(id=cif, source_row=where, accounts=[])
            if mapping.get("customer_mobile"):
                value, cell = cell_of(row, index, mapping["customer_mobile"])
                mobile = as_identifier(value, "mobile", cell, report, f"{where} {mapping['customer_mobile']}")
                if mobile:
                    person["mobile"] = mobile
            for n, spec in enumerate(mapping["accounts"], 1):
                account = {}
                for field, column in spec.items():
                    value, cell = cell_of(row, index, column)
                    at = f"{where} {column}"
                    if field in ("id", "card"):
                        account[field] = as_identifier(value, field, cell, report, at)
                    elif field == "balance":
                        account[field] = as_number(value, report, at)
                    elif field in judge_bank.CHANNELS:
                        account[field] = as_flag(value, report, at)
                    elif field == "type":
                        account[field] = None if blank(value) else str(value).strip()
                    else:
                        account[field] = None if blank(value) else str(value).strip()
                if not account.get("id"):
                    if any(v is not None for k, v in account.items() if k != "card_type" and k not in judge_bank.CHANNELS and k != "card"):
                        raise Skip(f"{where}: account {n} has details but no account number")
                    continue
                kind = kinds.get((account.get("type") or "").casefold())
                if not kind:
                    raise Skip(f"{where}: account type {account.get('type')!r} is not one of {', '.join(judge_bank.MAPPING)}")
                if kind != account["type"]:
                    report.warn("Account types matched ignoring case", f"{where}: {account['type']}")
                account["type"] = kind
                if account.get("card_type"):
                    if account["card_type"].casefold() != judge_bank.MAPPING[kind].casefold():
                        raise Skip(f"{where}: {kind} account with card type {account['card_type']!r}")
                    account["card_type"] = judge_bank.MAPPING[kind]
                account = {k: v for k, v in account.items() if v is not None or k in ("balance",)}
                person["accounts"].append(account)
            for group, spec in mapping["products"].items():
                product = {}
                for field, column in spec.items():
                    value, _ = cell_of(row, index, column)
                    at = f"{where} {column}"
                    if field in ("due", "bill", "maturity"):
                        product[field] = as_date(value, report, at)
                    elif field in ("paid", "remaining"):
                        product[field] = as_count(value, report, at)
                    elif field == "type":
                        product[field] = None if blank(value) else str(value).strip()
                    else:
                        product[field] = as_number(value, report, at)
                if any(v is not None for v in product.values()):
                    person[group] = product
            seen.add(cif)
            customers.append(person)
        except Skip as problem:
            report.skipped.append(str(problem))
    report.loaded[customer_sheet] = len(customers)

    transactions = []
    if tx_sheet:
        tx_columns = mapping["transaction_columns"]
        rows, index = columns(tx_sheet, list(tx_columns.values()))
        accounts = {a["id"] for c in customers for a in c["accounts"]}
        orphans, ids = 0, set()
        for row in rows:
            if all(blank(c.value) for c in row):
                continue
            where = f"{tx_sheet}!{row[0].row}"
            try:
                entry = {}
                for field, column in tx_columns.items():
                    value, cell = cell_of(row, index, column)
                    at = f"{where} {column}"
                    if field == "account":
                        entry[field] = as_identifier(value, "account", cell, report, at)
                    elif field == "date":
                        entry[field] = as_date(value, report, at)
                    elif field == "amount":
                        entry[field] = as_number(value, report, at)
                    elif field == "direction":
                        entry[field] = as_direction(value, report, at)
                    else:
                        entry[field] = None if blank(value) else str(value).strip()
                if not entry.get("account") or not entry.get("date") or entry.get("amount") is None:
                    raise Skip(f"{where}: transaction without account, date or amount")
                if entry["account"] not in accounts:
                    orphans += 1
                    raise Skip(f"{where}: account {entry['account'][-4:]} is not a loaded customer's account")
                entry["description"] = entry.get("description") or ""
                fields = {k: entry[k] for k in ("account", "date", "description", "direction", "amount")}
                entry["id"] = hashlib.sha256(json.dumps(fields, sort_keys=True).encode()).hexdigest()
                if entry["id"] in ids:  # two identical rows (same day, payee and amount) are two transactions
                    entry["id"] = hashlib.sha256((entry["id"] + where).encode()).hexdigest()
                ids.add(entry["id"])
                entry["source_row"] = where
                transactions.append(entry)
            except Skip as problem:
                report.skipped.append(str(problem))
        report.loaded[tx_sheet] = len(transactions)
    book.close()
    if not customers:
        raise ValueError(report.text() + "\n  No customer could be loaded.")
    snapshot = dict(version=mapping["version"], kind="organizer", customers=customers, transactions=transactions,
                    articles=mapping.get("reviewed_articles", []))
    return snapshot, report
