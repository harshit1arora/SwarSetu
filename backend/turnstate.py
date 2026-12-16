"""Load, in one database round trip, everything one caller turn reads; see readcache.py for the rules.

Only rows of this call and the signed-in caller's own account list are loaded: product details (loan, FD, credit
card), transactions and card settings are read only by the turns that need them (brief Task 4, "fetching only the data
the interaction needs"; tests/test_brief_sweep.py checks it). The approved KB articles are kept per
process and dataset version, because they change only when a dataset is imported.
"""
from backend import readcache, storage

ARTICLES_SQL = "SELECT topic,source,version,body FROM bank_article WHERE topic NOT LIKE 'fact:%'"
SOURCE_SQL = "SELECT s.location FROM bank_customer_source s JOIN bank_pair p ON p.customer=s.customer WHERE p.owner=?"
OWNED_SQL = "SELECT 1 FROM chats WHERE id=? AND owner=?"
CUSTOMER = "(SELECT customer FROM bank_pair WHERE owner=?)"
_ARTICLES = {}


def prefetch(db, cid, owner):
    """Attach a read cache to db for this turn. Returns the cache (None when the call is not the caller's)."""
    queries = [
        ("chats", "SELECT * FROM chats WHERE id=? AND owner=?", (cid, owner)),
        ("calls", "SELECT * FROM calls WHERE id=?", (cid,)),
        ("lang_state", "SELECT * FROM lang_state WHERE key=?", (cid,)),
        ("bank_offer", "SELECT * FROM bank_offer WHERE chat=?", (cid,)),
        ("bank_context", "SELECT * FROM bank_context WHERE chat=?", (cid,)),
        ("chat_focus", "SELECT * FROM chat_focus WHERE chat=?", (cid,)),
        ("bank_pair", "SELECT * FROM bank_pair WHERE owner=?", (owner,)),
        ("bank_event", "SELECT * FROM bank_event WHERE chat=?", (cid,)),
        ("messages", "SELECT * FROM messages WHERE chat=?", (cid,)),
        ("bank_request", "SELECT * FROM bank_request WHERE chat=?", (cid,)),
        ("bank_dataset", "SELECT * FROM bank_dataset WHERE id=1", ()),
        ("bank_account", f"SELECT * FROM bank_account WHERE customer={CUSTOMER}", (owner,)),
        ("source", f"SELECT location FROM bank_customer_source WHERE customer={CUSTOMER}", (owner,)),
    ]
    # Send every statement before reading any result: on Postgres (pipeline mode) this is one round trip.
    cursors = [(name, db.execute(sql, params)) for name, sql, params in queries]
    results = {}
    for name, cursor in cursors:
        rows = [tuple(row) for row in cursor.fetchall()]
        columns = [getattr(d, "name", None) or d[0] for d in cursor.description] if cursor.description else []
        results[name] = (columns, rows)
    cache = readcache.Cache(storage.Row)
    columns, rows = results["chats"]
    if not rows:
        cache.prime(OWNED_SQL, (cid, owner), [])
        storage.attach_cache(db, cache)
        return None
    for name, key, value in (("chats", "id", cid), ("calls", "id", cid), ("lang_state", "key", cid), ("bank_offer", "chat", cid),
                             ("bank_context", "chat", cid), ("chat_focus", "chat", cid), ("bank_pair", "owner", owner),
                             ("bank_event", "chat", cid), ("messages", "chat", cid), ("bank_request", "chat", cid),
                             ("bank_dataset", "id", 1)):
        cache.load(name, key, value, *results[name])
    pair = results["bank_pair"][1]
    customer = pair[0][results["bank_pair"][0].index("customer")] if pair else None
    if customer:
        columns, rows = results["bank_account"]
        cache.load("bank_account", "customer", customer, columns, rows)
        for row in rows:
            cache.load("bank_account", "id", row[columns.index("id")], columns, [row])
        cache.prime(SOURCE_SQL, (owner,), [storage.Row([("location", r[0])]) for r in results["source"][1]])
    dataset = results["bank_dataset"]
    if dataset[1]:
        version = tuple(dataset[1][0])
        if version not in _ARTICLES:
            _ARTICLES[version] = [storage.Row(zip(("topic", "source", "version", "body"), tuple(r)))
                                  for r in db.execute(ARTICLES_SQL).fetchall()]
        cache.prime(ARTICLES_SQL, (), _ARTICLES[version])
    storage.attach_cache(db, cache)
    return cache
