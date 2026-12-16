"""Postgres connection exposing the small SQL interface used by the sandbox."""
import atexit
import os
import sqlite3
from contextlib import closing, contextmanager, nullcontext
from threading import Lock
import psycopg
from psycopg_pool import PoolTimeout, TooManyRequests
from backend import readcache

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
    with gate, (nullcontext(writer) if writer is not None else closing(connect(path))) as db:
        if isinstance(db, Postgres) and owner_for:
            # Pipeline mode: statements are sent without waiting, and the server is only waited on when a result is
            # read. BEGIN and the session lookup, then the locks and the turn's prefetch, then every write and the
            # COMMIT: three round trips for a typical turn instead of one per statement.
            with db.batched():
                owner = owner_for(db)
                if not owner:
                    raise PermissionError("Sign in first.")
                # Exclusive maintenance and inbound operations still fence web requests.
                db.execute("SELECT pg_advisory_xact_lock_shared(793887201) AS fence, "
                           "pg_advisory_xact_lock(101,hashtext(?)) AS locked", (owner,))
                yield db
            return
        with db:
            begin_write(db)
            yield db


class SQLite(sqlite3.Connection):
    """sqlite3 connection that can answer a turn's reads from an attached read cache (see readcache.py)."""
    cache = None

    def execute(self, sql, params=()):
        rows = cached(self, sql, params)
        if rows is not None:
            return readcache.Cursor(rows)
        return super().execute(sql, params)

    def executescript(self, script):
        self.cache = None
        return super().executescript(script)

    def commit(self):
        self.cache = None
        return super().commit()

    def rollback(self):
        self.cache = None
        return super().rollback()

    def __exit__(self, *exc):
        self.cache = None
        return super().__exit__(*exc)

    def close(self):
        self.cache = None
        return super().close()


def cached(db, sql, params):
    """Rows for a SELECT answered by the attached cache, or None. Writes keep the cache in step (write-through)."""
    cache = db.cache
    if cache is None:
        return None
    if readcache.is_write(sql):
        cache.write(sql, params)
        return None
    if sql.lstrip()[:6].upper() == "SELECT":
        return cache.read(sql, params)
    return None


def attach_cache(db, cache):
    db.cache = cache


def sqlite(path, **options):
    return sqlite3.connect(path, factory=SQLite, **options)


def one_statement(path, sql, params=()):
    """Run one self-contained statement and return its rows. On Postgres it runs in autocommit mode: a single statement
    is atomic on its own, so this is one round trip instead of three (BEGIN, statement, COMMIT)."""
    url = os.environ.get("DATABASE_URL")
    if url:
        db = Postgres(url)
        try:
            db.connection.autocommit = True
            cursor = db.connection.execute(*placeholders(sql, params))
            return cursor.fetchall() if cursor.description else []
        finally:
            db.connection.autocommit = False
            db.close()
    with closing(connect(path)) as db, db:
        cursor = db.execute(sql, params)
        return cursor.fetchall() if cursor.description else []


def connect(path):
    url = os.environ.get("DATABASE_URL")
    if url:
        return Postgres(url)
    if os.environ.get("VERCEL"):
        raise RuntimeError("Configure DATABASE_URL before serving requests")
    db = sqlite(path, timeout=8)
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
    cache = None

    def __init__(self, url):
        self.pool = get_pool(url)
        self.connection = self.pool.getconn()

    def execute(self, sql, params=()):
        rows = cached(self, sql, params)
        if rows is not None:
            return readcache.Cursor(rows)
        return self.connection.execute(*placeholders(sql, params))

    def executemany(self, sql, params):
        with self.connection.cursor() as cursor:
            cursor.executemany(placeholders(sql, True)[0], params)

    def executescript(self, script):
        self.cache = None
        schema = script.replace(" BLOB", " BYTEA").replace(" REAL", " DOUBLE PRECISION")
        schema = schema.replace("seq INTEGER PRIMARY KEY", "seq BIGSERIAL PRIMARY KEY")
        for statement in schema.split(";"):
            if statement.strip():
                self.execute(statement)

    def commit(self):
        self.cache = None
        self.connection.commit()

    @contextmanager
    def batched(self):
        """One transaction in psycopg pipeline mode, with BEGIN and COMMIT sent as ordinary pipelined statements.

        psycopg's own transaction handling waits for its implicit BEGIN and adds a sync for commit(). Sending BEGIN and
        COMMIT ourselves (in autocommit mode, so psycopg adds nothing) lets BEGIN travel with the first read and COMMIT
        with the last writes. On any error the pipeline is left and the transaction is rolled back before reuse.
        """
        connection = self.connection
        connection.autocommit = True
        try:
            try:
                with connection.pipeline():
                    connection.execute("BEGIN")
                    yield self
                    self.cache = None
                    connection.execute("COMMIT")
            except BaseException:
                self.cache = None
                try:
                    connection.execute("ROLLBACK")
                except psycopg.Error:
                    pass
                raise
        finally:
            connection.autocommit = False

    def close(self):
        self.cache = None
        if self.connection is not None:
            connection, self.connection = self.connection, None
            try:
                connection.rollback()
            finally:
                self.pool.putconn(connection)

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.cache = None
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
