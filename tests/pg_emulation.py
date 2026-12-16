"""Run the real storage.Postgres adapter over SQLite, with the two Postgres behaviours SQLite hides.

1. When parameters are passed, psycopg treats every bare % as a placeholder ("LIKE 'clarify%'" fails; '%%' is a literal %).
2. Rows are storage.Row dicts, not sqlite3.Row tuples, so code that unpacks a row must get values, not keys.

No Postgres server is needed. Advisory-lock statements are accepted and ignored (one process, one writer).
"""
import re
import sqlite3
from contextlib import contextmanager, nullcontext
from unittest.mock import patch

from backend import storage

PLACEHOLDER = re.compile(r"%[s%]")


class _Cursor:
    def __init__(self, cursor):
        self._cursor = cursor
        self.rowcount = cursor.rowcount if cursor else 0
        self.description = cursor.description if cursor else None

    def _row(self, row):
        names = [d[0] for d in self._cursor.description]
        return storage.Row(zip(names, row))

    def fetchone(self):
        row = self._cursor.fetchone() if self._cursor and self._cursor.description else None
        return self._row(row) if row is not None else None

    def fetchall(self):
        return list(self)

    def __iter__(self):
        if not self._cursor or not self._cursor.description:
            return iter(())
        return (self._row(r) for r in self._cursor)

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    def executemany(self, sql, params):
        self._cursor.executemany(_translate(sql), params)


def _translate(sql, params=True):
    if not params:
        # Without parameters psycopg sends the query as written: % is not special.
        return sql.replace("BIGSERIAL PRIMARY KEY", "INTEGER PRIMARY KEY")
    if "%" in PLACEHOLDER.sub("", sql):
        # psycopg: "only '%s', '%b', '%t' are allowed as placeholders"
        raise storage.psycopg.ProgrammingError("query contains a bare %: " + sql[:80])
    sql = re.sub(r"%(s|%)", lambda m: "?" if m.group(1) == "s" else "%", sql)
    return sql.replace("BIGSERIAL PRIMARY KEY", "INTEGER PRIMARY KEY")


class _Connection:
    def __init__(self, path):
        self.db = sqlite3.connect(path, timeout=8)

    autocommit = False

    def execute(self, sql, params=None):
        if "pg_advisory" in sql:
            return _Cursor(None)
        command = sql.strip().upper()
        if command in ("BEGIN", "COMMIT", "ROLLBACK"):   # explicit transaction statements (storage.Postgres.batched)
            if command == "BEGIN" and not self.db.in_transaction:
                self.db.execute("BEGIN")
            elif command == "COMMIT":
                self.db.commit()
            elif command == "ROLLBACK":
                self.db.rollback()
            return _Cursor(None)
        return _Cursor(self.db.execute(_translate(sql, params), params or ()))

    def cursor(self):
        return _Cursor(self.db.cursor())

    def pipeline(self):
        # psycopg pipeline mode batches round trips; SQLite has no network, so statements simply run in order.
        return nullcontext()

    def commit(self):
        self.db.commit()

    def rollback(self):
        self.db.rollback()


class EmulatedPostgres(storage.Postgres):
    def __init__(self, path):
        self.pool = None
        self.connection = _Connection(path)

    def close(self):
        if self.connection is not None:
            connection, self.connection = self.connection, None
            connection.rollback()
            connection.db.close()


@contextmanager
def postgres(path):
    """storage.connect returns the Postgres adapter for the given SQLite file while active."""
    with patch.object(storage, "connect", lambda _path: EmulatedPostgres(path)):
        yield
