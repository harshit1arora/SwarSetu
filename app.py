"""WSGI transport for the shared banking sandbox routes."""
from email.message import Message
from io import BytesIO
from types import SimpleNamespace
from flask import Flask, Response, request
from server import Handler, init
from backend import inbound
from backend import mobile_auth
from backend import registration
from backend import bolna
from backend import cloud_speech

app = Flask(__name__, static_folder=None)
app.config["MAX_CONTENT_LENGTH"] = 8000
init()
mobile_auth.install(app)
registration.install(app)
bolna.install(app)
cloud_speech.install(app)
from backend import hindi_asr
hindi_asr.install(app)
inbound.install(app)


class RequestAdapter(Handler):
    def __init__(self):
        self.server = SimpleNamespace(server_port=int(request.environ.get('SERVER_PORT',5000)))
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
    return Response(handler.wfile.getvalue(), status=handler.status, headers=handler.out_headers)
