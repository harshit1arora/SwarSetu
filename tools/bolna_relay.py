"""Loopback relay. Only this port should be forwarded to Bolna during a rehearsal."""

import requests
from flask import Flask, Response, request

relay = Flask(__name__, static_folder=None)
relay.config["MAX_CONTENT_LENGTH"] = 65536


@relay.get("/bolna/v1/models")
@relay.post("/bolna/v1/chat/completions")
def forward():
    if not request.headers.get("Authorization", "").startswith("Bearer "):
        return "", 401
    try:
        with requests.Session() as client:
            client.trust_env = False
            result = client.request(
                request.method, "http://127.0.0.1:8831" + request.path,
                data=request.get_data(),
                headers={"Authorization": request.headers["Authorization"],
                         "Content-Type": "application/json"},
                allow_redirects=False, timeout=(2, 20))
    except requests.RequestException:
        return "", 502
    if result.status_code != 200:
        return "", result.status_code
    return Response(result.content, content_type=result.headers["Content-Type"],
                    headers={"Cache-Control": "no-store"})


if __name__ == "__main__":
    relay.run(host="127.0.0.1", port=8833, debug=False, threaded=True)
