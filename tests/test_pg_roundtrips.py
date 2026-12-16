"""Database round trips per caller turn on a real Postgres (the live site's database type), counted on the wire.

A small proxy sits between the app and Postgres and delays every server reply by a fixed 60 ms, like a network link.
A request that waits for the server N times then takes about N x 60 ms, so its elapsed time counts its real round trips
(the per-request rate-limit statement included), whatever the driver does internally. Startup and authentication are excluded by warming the connection pool first.

Runs when a Postgres is available: set SWARSETU_TEST_PG_URI to an admin URI of a disposable local server, or install
the `pgserver` package (a self-contained Postgres). Otherwise it is skipped. It never touches Neon or Vercel.
"""
import hashlib
import json
import os
import shutil
import socket
import struct
import tempfile
import threading
import time
import unittest
from contextlib import closing
from pathlib import Path
from unittest.mock import patch
from urllib.parse import quote

ROOT = Path(__file__).resolve().parents[1]
FIXTURE = ROOT / "judge" / "fixture.json"
BASE = dict(base_url="http://127.0.0.1:5000", headers={"Origin": "http://127.0.0.1:5000"})
LIMIT = 5


def admin_uri():
    if os.getenv("SWARSETU_TEST_PG_URI"):
        return os.getenv("SWARSETU_TEST_PG_URI"), None
    try:
        import pgserver
    except ImportError:
        return None, None
    folder = Path(tempfile.mkdtemp(prefix="swar-pg-"))
    server = pgserver.get_server(folder, cleanup_mode="stop")
    return server.get_uri(), server


class WireCounter:
    """Unix-socket proxy that adds a fixed one-way delay to every server reply, like a network link.

    The client waits for the server once per round trip, so a turn takes about (round trips x DELAY). Replies that are
    already on their way travel together (they share the delay), exactly as on a real link. A turn's round trips are its
    elapsed time divided by DELAY, rounded; the app's own work (a few milliseconds) stays well under half a DELAY.
    """
    DELAY = 0.06

    def __init__(self, upstream_socket):
        self.upstream = upstream_socket
        self.folder = tempfile.mkdtemp(prefix="swar-proxy-")
        self.path = os.path.join(self.folder, ".s.PGSQL.5432")
        self.listener = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        self.listener.bind(self.path)
        self.listener.listen(16)
        threading.Thread(target=self._accept, daemon=True).start()

    def _accept(self):
        while True:
            try:
                client, _ = self.listener.accept()
            except OSError:
                return
            server = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
            server.connect(self.upstream)
            threading.Thread(target=self._pump, args=(client, server, 0), daemon=True).start()
            threading.Thread(target=self._pump, args=(server, client, self.DELAY), daemon=True).start()

    @staticmethod
    def _pump(source, target, delay):
        import queue
        line = queue.Queue()

        def deliver():
            while True:
                due, data = line.get()
                if data is None:
                    break
                wait = due - time.monotonic()
                if wait > 0:
                    time.sleep(wait)
                try:
                    target.sendall(data)
                except OSError:
                    break
            for s in (source, target):
                try:
                    s.shutdown(socket.SHUT_RDWR)
                except OSError:
                    pass

        threading.Thread(target=deliver, daemon=True).start()
        try:
            while True:
                data = source.recv(65536)
                if not data:
                    break
                line.put((time.monotonic() + delay, data))
        except OSError:
            pass
        line.put((0, None))

    def close(self):
        self.listener.close()
        shutil.rmtree(self.folder, ignore_errors=True)


@unittest.skipUnless(admin_uri.__name__ and (os.getenv("SWARSETU_TEST_PG_URI") or __import__("importlib").util.find_spec("pgserver")),
                     "No local Postgres (set SWARSETU_TEST_PG_URI or install pgserver)")
class PostgresRoundTrips(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import psycopg
        uri, cls.pg = admin_uri()
        database = "swar_rt_" + os.urandom(4).hex()
        with psycopg.connect(uri, autocommit=True) as admin:
            admin.execute(f"CREATE DATABASE {database}")
            host, port, user = admin.info.host, admin.info.port, admin.info.user
        cls.cleanup = (uri, database)
        cls.proxy = WireCounter(os.path.join(host, f".s.PGSQL.{port}"))
        url = f"postgresql://{quote(user)}@/{database}?host={quote(cls.proxy.folder)}&port=5432"
        cls.env = patch.dict(os.environ, dict(DATABASE_URL=url, PUBLIC_ORIGIN="", VERCEL="", SWARSETU_DATA_MODE="fixture",
                                              SWARSETU_PHONE_KEY="roundtrip-" + "x" * 32, GROQ_API_KEY="", OPENAI_API_KEY="",
                                              SWARSETU_ROUTER="", SMS_PROVIDER=""))
        cls.env.start()
        import server
        from backend import judge_bank, storage
        from app import app
        server.init()
        fixture = json.loads(FIXTURE.read_text(encoding="utf8"))
        with closing(storage.connect(server.DB)) as db, db:
            storage.begin_write(db)
            judge_bank.load(db, fixture, hashlib.sha256(FIXTURE.read_bytes()).hexdigest())
            server.create_user(db, "roundtrips", "roundtrips-password-123")
            db.execute("INSERT INTO bank_pair VALUES('roundtrips','0001')")
            session = server.issue_session(db, "roundtrips", "")[1].split(";")[0].split("=", 1)[1]
        cls.storage, cls.server = storage, server
        cls.client = app.test_client()
        cls.client.set_cookie("sw_session", session, domain="127.0.0.1")
        cls.turn(cls.call(), "Value balance")              # warm the pool and the per-process KB cache

    @classmethod
    def tearDownClass(cls):
        import psycopg
        for pool in list(cls.storage._pools.values()):
            pool.close()
        cls.storage._pools.clear()
        cls.env.stop()
        cls.proxy.close()
        uri, database = cls.cleanup
        with psycopg.connect(uri, autocommit=True) as admin:
            admin.execute(f"DROP DATABASE IF EXISTS {database} WITH (FORCE)")

    @classmethod
    def call(cls):
        return cls.client.post("/api/start", json=dict(lang="en"), **BASE).get_json()["call"]

    @classmethod
    def turn(cls, cid, text):
        response = cls.client.post("/api/turn", json=dict(call=cid, text=text), **BASE)
        assert response.status_code == 200, response.get_data()[:300]
        return response.get_json()

    def measured(self, text, before=()):
        cid = self.call()
        for earlier in before:
            self.turn(cid, earlier)
        started = time.monotonic()
        reply = self.turn(cid, text)
        return round((time.monotonic() - started) / WireCounter.DELAY), reply

    def test_each_turn_type_uses_at_most_five_round_trips(self):
        cases = (("balance", (), "What is my Value account balance?", "balance"),
                 ("KB answer", (), "What is the FD rate for senior citizens?", "rates"),
                 ("card read-back", (), "Turn off ATM on my Value card", "confirm"),
                 ("card yes", ("Turn off ATM on my Value card",), "yes", "approval"),
                 ("FD estimate", ("When does my FD mature?",), "How much will I get?", "fd"),
                 ("handoff", ("When is my next EMI?",), "I want to talk to a person", "handoff"),
                 ("closing", ("When is my next EMI?",), "Thanks, that's all", "close"))
        counts = {}
        for name, before, text, intent in cases:
            with self.subTest(name):
                trips, reply = self.measured(text, before)
                counts[name] = trips
                self.assertEqual(reply["intent"], intent)
                self.assertLessEqual(trips, LIMIT, f"{name}: {trips} round trips")
        print("\nPostgres round trips per turn:", counts)

    def test_second_handoff_in_marathi_reuses_the_open_case(self):
        # Live bug (16 Dec 2026): after an English handoff, the Marathi frustration line crashed the turn on Postgres
        # (open_dispute read a one-column aggregate row as two columns) and the desk showed "Turn failed".
        cid = self.client.post("/api/start", json=dict(lang="auto", auto=True), **BASE).get_json()["call"]
        say = lambda text: self.client.post("/api/turn", json=dict(call=cid, text=text, auto=True), **BASE)
        self.assertEqual(say("When is my next EMI?").status_code, 200)
        first = say("I want to talk to a person").get_json()
        self.assertEqual(first["intent"], "handoff")
        response = say("काही उपयोग नाही, मला माणसाशी बोलायचे आहे")
        self.assertEqual(response.status_code, 200)
        second = response.get_json()
        self.assertEqual(second["intent"], "handoff")
        self.assertEqual(second["lang"], "mr")
        self.assertEqual(second["case"], first["case"])               # the open case is reused, not duplicated
        self.assertIn(first["case"], second["text"])
        self.assertRegex(second["text"], "[ऀ-ॿ]")
        self.assertIn("टीम", second["text"])
        self.assertEqual(second["handoff"]["reason"], "frustration")  # the case packet is updated
        with closing(self.storage.connect(self.server.DB)) as db:
            failed = db.execute("SELECT COUNT(*) FROM bank_event WHERE chat=? AND event='request failed'", (cid,)).fetchone()[0]
        self.assertEqual(failed, 0)

    def test_a_failed_turn_rolls_back_inside_the_pipeline(self):
        from backend import judge_bank
        cid = self.call()
        self.turn(cid, "When is my next EMI?")
        with patch.object(judge_bank, "handle", side_effect=RuntimeError("boom")):
            out = self.turn(cid, "What is my balance?")
        self.assertEqual(out["intent"], "fallback")
        with closing(self.storage.connect(self.server.DB)) as db:
            focus = db.execute("SELECT intent FROM chat_focus WHERE chat=?", (cid,)).fetchone()[0]
        self.assertEqual(focus, "loan")                    # the failed turn wrote nothing
        self.assertEqual(self.turn(cid, "Value balance")["intent"], "balance")


if __name__ == "__main__":
    unittest.main()
