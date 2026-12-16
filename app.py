"""WSGI transport for the shared banking sandbox routes."""
from email.message import Message
from io import BytesIO
from types import SimpleNamespace
from flask import Flask, Response, request
import os
from dotenv import load_dotenv
import server
from server import Handler, init, ROOT
from backend import mobile_auth
from backend import registration
from backend import cloud_speech, voice
from backend import sample

app = Flask(__name__, static_folder=None)
app.config["MAX_CONTENT_LENGTH"] = 8000
if not os.getenv("VERCEL"):
    load_dotenv(ROOT / ".env.voice.local",override=False)
init()
if os.getenv("SWARSETU_INBOUND")=="1":
    from backend import inbound
    inbound.install(app)
voice.install(app)
mobile_auth.install(app)
registration.install(app)
sample.install(app)
cloud_speech.install(app)
from backend import hindi_asr
hindi_asr.install(app)


_ANCHORS = {}


def sqlite_anchor(local_desk=False):
    """Under `flask run` on local SQLite, keep one connection open to the database, as server.py's HTTP server does.

    Without it every request closes the last connection to the WAL database, which makes SQLite checkpoint and fsync
    on each turn (about half of a local turn's time). Requests are already serialised for SQLite (storage._writer).
    Not used on Vercel, with DATABASE_URL (Postgres) or outside `flask run` (tests keep their own temporary databases).
    """
    if os.getenv("DATABASE_URL") or os.getenv("VERCEL"):
        return None
    if not local_desk and os.getenv("FLASK_RUN_FROM_CLI") != "true" and str(server.DB) not in _ANCHORS:
        return None
    import sqlite3
    path = str(server.DB)
    if path not in _ANCHORS:
        from backend import storage
        anchor = storage.sqlite(path, check_same_thread=False)
        anchor.row_factory = sqlite3.Row
        anchor.execute("PRAGMA synchronous=NORMAL")
        _ANCHORS[path] = anchor
    return _ANCHORS[path]


class RequestAdapter(Handler):
    def __init__(self):
        self.server = SimpleNamespace(server_port=int(request.environ.get('SERVER_PORT',5000)), anchor=sqlite_anchor())
        self.path = request.path
        self.headers = Message()
        for key, value in request.headers:
            self.headers[key] = value
        self.rfile = BytesIO(request.get_data())
        self.wfile = BytesIO()
        self.out_headers = []
        self.status = 200

    def send_response(self, code, message=None):
        self.status = code

    def send_header(self, name, value):
        self.out_headers.append((name, value))

    def end_headers(self):
        pass

    def send_error(self, code, message=None, explain=None):
        self.send(code, b"Request unavailable", "text/plain")


@app.route("/", defaults={"path": ""}, methods=["GET", "POST"])
@app.route("/<path:path>", methods=["GET", "POST"])
def serve(path):
    handler = RequestAdapter()
    if request.method == "POST":
        handler.do_POST()
    else:
        handler.do_GET()
    if path=="bank":
        handler.send_header("Content-Security-Policy","frame-ancestors 'self'")
        handler.send_header("X-Frame-Options","SAMEORIGIN")
    return Response(handler.wfile.getvalue(), status=handler.status, headers=handler.out_headers)
