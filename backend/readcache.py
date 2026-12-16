"""Per-turn read cache: complete slices of a few tables are loaded once, later simple reads are answered from memory.

Why: on Postgres every statement is a network round trip, and one turn used to run 20-34 of them. turnstate.prefetch
loads, in one round trip, the complete rows a turn reads (this call, its language, offer, context and focus, the
caller's accounts, cards and details, this call's events and messages). A "partition" is all rows of one table that
share one value of one column, e.g. every bank_event row with chat = <this call>.

Safety rules (a cache miss is always allowed, a wrong answer never):
- A SELECT is answered only when it reads one table with simple AND conditions, one of them an equality on the
  column and value of a complete partition. Joins, aggregates, sub-queries or anything else go to the database.
- A write to a cached table is applied to the cached rows when it is a plain INSERT/UPSERT/UPDATE/DELETE whose values
  and conditions can be evaluated exactly. Otherwise every partition of that table is dropped, so the next read goes
  to the database. Writes still always go to the database.
- The cache lives for one transaction only and is cleared on commit, rollback and close.
"""
import re

NORMAL = re.compile(r"\s+")
SELECT = re.compile(r"SELECT (?P<cols>.+?) FROM (?P<table>\w+)(?: WHERE (?P<where>.+?))?"
                    r"(?: ORDER BY (?P<order>\w+)(?P<desc> DESC| ASC)?)?(?: LIMIT (?P<limit>\d+))?", re.I | re.S)
INSERT = re.compile(r"INSERT INTO (?P<table>\w+)\s*(?:\((?P<cols>[\w ,]+)\))? VALUES ?\((?P<values>.+?)\)"
                    r"(?: ON CONFLICT(?:\((?P<target>\w+)\))? DO (?P<action>NOTHING|UPDATE SET (?P<sets>.+)))?", re.I | re.S)
UPDATE = re.compile(r"UPDATE (?P<table>\w+) SET (?P<sets>.+?) WHERE (?P<where>.+)", re.I | re.S)
DELETE = re.compile(r"DELETE FROM (?P<table>\w+)(?: WHERE (?P<where>.+))?", re.I | re.S)
WRITE = re.compile(r"\s*(?:INSERT|UPDATE|DELETE|REPLACE|CREATE|DROP|ALTER)\b", re.I)
COND = re.compile(r"(?P<col>\w+) ?(?P<op>=|<>|!=|<=|>=|<|>| IS NOT| IS| NOT LIKE| LIKE) ?(?P<val>\?|'[^']*'|-?\d+(?:\.\d+)?|NULL)$", re.I)
SET = re.compile(r"(?P<col>\w+) ?= ?(?P<val>\?|'[^']*'|-?\d+(?:\.\d+)?|NULL|excluded\.\w+|(?P<self>\w+) ?(?P<sign>[+-]) ?(?P<step>\d+))$", re.I)


class Miss(Exception):
    pass


def normal(sql):
    return NORMAL.sub(" ", sql).strip().rstrip(";")


def split_top(text, sep=","):
    """Split on commas or ANDs that are not inside parentheses or quotes."""
    parts, depth, quote, start, i = [], 0, False, 0, 0
    word = sep.strip().upper()
    while i < len(text):
        ch = text[i]
        if ch == "'":
            quote = not quote
        elif not quote and ch == "(":
            depth += 1
        elif not quote and ch == ")":
            depth -= 1
        elif not quote and depth == 0:
            if sep == "," and ch == ",":
                parts.append(text[start:i])
                start = i + 1
            elif sep != "," and text[i:i + len(word) + 2].upper() == f" {word} ":
                parts.append(text[start:i])
                start = i + len(word) + 2
                i = start
                continue
        i += 1
    parts.append(text[start:])
    return [p.strip() for p in parts]


class Cursor:
    """What a cached SELECT returns: rows with name and index access, like sqlite3.Row and storage.Row."""

    def __init__(self, rows):
        self._rows = rows
        self.rowcount = -1
        self.description = None

    def fetchone(self):
        return self._rows[0] if self._rows else None

    def fetchall(self):
        return list(self._rows)

    def __iter__(self):
        return iter(list(self._rows))


class Cache:
    def __init__(self, row_type):
        self.row_type = row_type          # storage.Row
        self.parts = {}                   # (table, column, value) -> list of row dicts (complete)
        self.columns = {}                 # table -> column order
        self.exact = {}                   # (normalized sql, params) -> rows, for statements primed as a whole
        self.hits = 0

    # --- loading ------------------------------------------------------------------------------------------------
    def load(self, table, column, value, columns, rows):
        self.columns[table] = list(columns)
        self.parts[(table, column, value)] = [dict(zip(columns, row)) for row in rows]

    def prime(self, sql, params, rows):
        self.exact[(normal(sql), tuple(params or ()))] = rows

    # --- reads --------------------------------------------------------------------------------------------------
    def read(self, sql, params):
        """Rows for a SELECT, or None when the cache cannot answer it exactly."""
        key = (normal(sql), tuple(params or ()))
        if key in self.exact:
            self.hits += 1
            return list(self.exact[key])
        try:
            rows = self._select(key[0], list(key[1]))
        except Miss:
            return None
        self.hits += 1
        return rows

    def _select(self, sql, params):
        m = SELECT.fullmatch(sql)
        if not m or not m.group("where") or "(" in m.group("table"):
            raise Miss
        table = m.group("table")
        conds = self._conds(m.group("where"), params)
        if params:
            raise Miss  # unused parameters: the statement shape is not what we parsed
        rows = self._partition(table, conds)
        rows = [r for r in rows if all(self._test(r, c) for c in conds)]
        if m.group("order"):
            col = m.group("order")
            if rows and col not in rows[0]:
                raise Miss
            rows.sort(key=lambda r: (r.get(col) is None, r.get(col)), reverse=bool(m.group("desc") and "DESC" in m.group("desc").upper()))
        if m.group("limit"):
            rows = rows[:int(m.group("limit"))]
        return [self._project(r, m.group("cols"), table) for r in rows]

    def _partition(self, table, conds):
        for col, op, val in conds:
            if op == "=" and (table, col, val) in self.parts:
                return self.parts[(table, col, val)]
        raise Miss

    def _project(self, row, cols, table):
        if cols.strip() == "*":
            return self.row_type((c, row[c]) for c in self.columns[table])
        out = []
        for col in split_top(cols):
            name = col.split(" AS ")[-1].strip() if " AS " in col.upper() else col
            source = col.split(" ")[0]
            if re.fullmatch(r"\d+", source):
                out.append((name, int(source)))
            elif re.fullmatch(r"\w+", source) and source in row:
                out.append((name, row[source]))
            else:
                raise Miss
        return self.row_type(out)

    def _conds(self, where, params):
        conds = []
        for part in split_top(where, " AND "):
            c = COND.fullmatch(part)
            if not c:
                raise Miss
            conds.append((c.group("col"), " ".join(c.group("op").upper().split()), self._value(c.group("val"), params)))
        return conds

    @staticmethod
    def _value(token, params):
        if token == "?":
            if not params:
                raise Miss
            return params.pop(0)
        if token.upper() == "NULL":
            return None
        if token.startswith("'"):
            return token[1:-1]
        return float(token) if "." in token else int(token)

    @staticmethod
    def _test(row, cond):
        col, op, val = cond
        if col not in row:
            raise Miss
        have = row[col]
        if op in ("IS", "IS NOT"):
            return (have is None) == (op == "IS")
        if have is None or val is None:
            return False                                      # SQL: comparisons with NULL are never true
        if op in ("LIKE", "NOT LIKE"):
            pattern = "^" + re.escape(str(val)).replace("%", ".*").replace("_", ".") + "$"
            return bool(re.match(pattern, str(have), re.S)) == (op == "LIKE")
        if isinstance(have, (int, float)) != isinstance(val, (int, float)):
            raise Miss                                        # mixed types: let the database decide
        return {"=": have == val, "<>": have != val, "!=": have != val, "<": have < val, ">": have > val,
                "<=": have <= val, ">=": have >= val}[op]

    # --- writes -------------------------------------------------------------------------------------------------
    def write(self, sql, params):
        sql = normal(sql)
        tables = {t for (t, _, _) in self.parts}
        target = re.match(r"(?:INSERT INTO|UPDATE|DELETE FROM)\s+(\w+)", sql, re.I)
        name = target.group(1) if target else None
        self.exact = {k: v for k, v in self.exact.items() if not name or not re.search(r"\b%s\b" % re.escape(name), k[0])}
        if not target:
            self.clear()                                      # DDL or anything unexpected: forget everything
            return
        if name not in tables:
            return
        try:
            if sql.upper().startswith("INSERT"):
                self._insert(sql, list(params or ()))
            elif sql.upper().startswith("UPDATE"):
                self._update(sql, list(params or ()))
            else:
                self._delete(sql, list(params or ()))
        except Miss:
            self.drop(name)

    def drop(self, table):
        self.parts = {k: v for k, v in self.parts.items() if k[0] != table}

    def clear(self):
        self.parts.clear()
        self.exact.clear()

    def _insert(self, sql, params):
        m = INSERT.fullmatch(sql)
        if not m:
            raise Miss
        table = m.group("table")
        cols = [c.strip() for c in m.group("cols").split(",")] if m.group("cols") else self.columns.get(table)
        values = split_top(m.group("values"))
        if not cols or len(cols) != len(values):
            raise Miss
        row = dict(zip(cols, (self._value(v, params) for v in values)))
        if params:
            raise Miss
        full = {c: row.get(c) for c in self.columns[table]}
        if "seq" in full and full["seq"] is None:             # an append-only log: keep insertion order
            full["seq"] = 1 + max((r.get("seq") or 0 for (t, _, _), rows in self.parts.items() if t == table for r in rows), default=0)
        for (t, col, val), rows in self.parts.items():
            if t != table or full.get(col) != val:
                continue
            key = m.group("target")
            existing = [r for r in rows if key and r.get(key) == full.get(key)]
            if existing and m.group("action") and m.group("action").upper() == "NOTHING":
                continue
            if existing and m.group("sets"):
                for part in split_top(m.group("sets")):
                    s = SET.fullmatch(part)
                    if not s or not s.group("val").lower().startswith("excluded."):
                        raise Miss
                    existing[0][s.group("col")] = full[s.group("val").split(".", 1)[1]]
            elif existing:
                raise Miss                                    # a conflict we cannot resolve exactly
            else:
                if key is None and m.group("action"):
                    raise Miss
                rows.append(dict(full))
        # A new row may belong to a partition that is not loaded: that partition is simply not cached.

    def _update(self, sql, params):
        m = UPDATE.fullmatch(sql)
        if not m:
            raise Miss
        sets = []
        for part in split_top(m.group("sets")):
            s = SET.fullmatch(part)
            if not s or s.group("val").lower().startswith("excluded."):
                raise Miss
            if s.group("self"):
                sets.append((s.group("col"), "step", (s.group("self"), s.group("sign"), int(s.group("step")))))
            else:
                sets.append((s.group("col"), "value", self._value(s.group("val"), params)))
        conds = self._conds(m.group("where"), params)
        if params:
            raise Miss
        for (t, _, _), rows in self.parts.items():
            if t != m.group("table"):
                continue
            for row in rows:
                if all(self._test(row, c) for c in conds):
                    for col, kind, value in sets:
                        if col not in row:
                            raise Miss
                        if kind == "value":
                            row[col] = value
                        else:
                            base = row.get(value[0])
                            if not isinstance(base, (int, float)):
                                raise Miss
                            row[col] = base + value[2] if value[1] == "+" else base - value[2]

    def _delete(self, sql, params):
        m = DELETE.fullmatch(sql)
        if not m or not m.group("where"):
            raise Miss
        conds = self._conds(m.group("where"), params)
        if params:
            raise Miss
        for key, rows in self.parts.items():
            if key[0] == m.group("table"):
                rows[:] = [r for r in rows if not all(self._test(r, c) for c in conds)]


def is_write(sql):
    return bool(WRITE.match(sql))
