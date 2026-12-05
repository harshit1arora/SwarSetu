"""Postgres connection exposing the small SQL interface used by the sandbox."""
import os
import sqlite3


def connect(path):
    url = os.environ.get("DATABASE_URL")
    if url:
        return Postgres(url)
    if os.environ.get("VERCEL"):
        raise RuntimeError("Configure DATABASE_URL before serving requests")
    return sqlite3.connect(path, timeout=8)


class Row(dict):
    def __getitem__(self, key):
        if isinstance(key, int):
            return tuple(self.values())[key]
        return super().__getitem__(key)


class Postgres:
    def __init__(self, url):
        import psycopg
        from psycopg.rows import class_row
        self.connection = psycopg.connect(url, row_factory=class_row(Row), prepare_threshold=None)

    def execute(self, sql, params=()):
        return self.connection.execute(sql.replace("?", "%s"), params)

    def executemany(self, sql, params):
        with self.connection.cursor() as cursor:
            cursor.executemany(sql.replace("?", "%s"), params)

    def executescript(self, script):
        schema = script.replace(" BLOB", " BYTEA").replace(" REAL", " DOUBLE PRECISION")
        schema = schema.replace("seq INTEGER PRIMARY KEY", "seq BIGSERIAL PRIMARY KEY")
        for statement in schema.split(";"):
            if statement.strip():
                self.execute(statement)

    def commit(self):
        self.connection.commit()

    def close(self):
        self.connection.close()

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.connection.__exit__(*exc)


def begin_write(db):
    if isinstance(db, Postgres):
        # Match SQLite's single-writer semantics across serverless workers.
        db.execute("SELECT pg_advisory_xact_lock(793887201) AS locked")
    else:
        db.row_factory = sqlite3.Row
        db.execute("BEGIN IMMEDIATE")
