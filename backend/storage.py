"""Postgres connection exposing the small SQL interface used by the sandbox."""
import atexit
import os
import sqlite3
from contextlib import closing, contextmanager, nullcontext
from threading import Lock
import psycopg
from psycopg_pool import PoolTimeout, TooManyRequests

DATABASE_ERRORS = (sqlite3.DatabaseError, psycopg.Error, PoolTimeout, TooManyRequests)

_pool_lock = Lock()
_pools = {}
_writer = Lock()


def get_pool(url):
    from psycopg.rows import class_row
    from psycopg_pool import ConnectionPool
    with _pool_lock:
        if url not in _pools:
            _pools[url] = ConnectionPool(
                url, min_size=0, max_size=int(os.getenv("SWARSETU_POOL_SIZE", "8")),
                timeout=10, max_waiting=128, max_idle=60, open=True,
                kwargs={"row_factory": class_row(Row), "prepare_threshold": None},
            )
            atexit.register(_pools[url].close)
        return _pools[url]


@contextmanager
def request_transaction(path, owner_for=None, writer=None):
    # Serialize local SQLite writers before they contend for a filesystem lock.
    gate = nullcontext() if os.getenv("DATABASE_URL") else _writer
    with gate, (nullcontext(writer) if writer is not None else closing(connect(path))) as db, db:
        if isinstance(db, Postgres) and owner_for:
            # Exclusive maintenance and inbound operations still fence web requests.
            owner = owner_for(db)
            if not owner:
                raise PermissionError("Sign in first.")
            db.execute("SELECT pg_advisory_xact_lock_shared(793887201) AS fence, "
                       "pg_advisory_xact_lock(101,hashtext(?)) AS locked", (owner,))
        else:
            begin_write(db)
        yield db


def connect(path):
    url = os.environ.get("DATABASE_URL")
    if url:
        return Postgres(url)
    if os.environ.get("VERCEL"):
        raise RuntimeError("Configure DATABASE_URL before serving requests")
    db = sqlite3.connect(path, timeout=8)
    db.row_factory = sqlite3.Row
    # The sandbox database runs in WAL mode (server.init). NORMAL is SQLite's recommended setting for WAL: commits
    # survive an application crash and skip the per-commit fsync, which was about half of a local turn's time.
    db.execute("PRAGMA synchronous=NORMAL")
    return db


class Row(dict):
    """A Postgres row that behaves like sqlite3.Row: index or name lookup, and iteration over VALUES.

    dict iteration yields keys, so `for topic, value in rows` or `(name,) = row` silently unpacked column
    names on Postgres ("topic", "value") while SQLite gave the data. dict(row), row.keys(), row.get() and
    json.dumps(row) are unchanged.
    """
    def __getitem__(self, key):
        if isinstance(key, int):
            return tuple(self.values())[key]
        return super().__getitem__(key)

    def __iter__(self):
        return iter(tuple(self.values()))


def placeholders(sql, params):
    """SQLite '?' placeholders to psycopg '%s'. With parameters, psycopg reads every '%' as a placeholder,
    so a literal % (LIKE 'clarify%') must be doubled; without parameters the query is sent as written."""
    if not params:
        return sql, None
    return sql.replace("%", "%%").replace("?", "%s"), params


class Postgres:
    def __init__(self, url):
        self.pool = get_pool(url)
        self.connection = self.pool.getconn()

    def execute(self, sql, params=()):
        return self.connection.execute(*placeholders(sql, params))

    def executemany(self, sql, params):
        with self.connection.cursor() as cursor:
            cursor.executemany(placeholders(sql, True)[0], params)

    def executescript(self, script):
        schema = script.replace(" BLOB", " BYTEA").replace(" REAL", " DOUBLE PRECISION")
        schema = schema.replace("seq INTEGER PRIMARY KEY", "seq BIGSERIAL PRIMARY KEY")
        for statement in schema.split(";"):
            if statement.strip():
                self.execute(statement)

    def commit(self):
        self.connection.commit()

    def close(self):
        if self.connection is not None:
            connection, self.connection = self.connection, None
            try:
                connection.rollback()
            finally:
                self.pool.putconn(connection)

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        if exc[0] is None:
            self.connection.commit()
        else:
            self.connection.rollback()


def begin_write(db):
    if isinstance(db, Postgres):
        # Match SQLite's single-writer semantics across serverless workers.
        db.execute("SELECT pg_advisory_xact_lock(793887201) AS locked")
    else:
        db.row_factory = sqlite3.Row
        db.execute("BEGIN IMMEDIATE")
