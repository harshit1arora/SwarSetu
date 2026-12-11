"""Optional loopback Hindi ASR. Audio exists only for the duration of the request."""

import json
import os
from functools import lru_cache
from pathlib import Path
from threading import Lock
from contextlib import closing

from flask import jsonify, request
import server, storage

_lock = Lock()


def enabled():
    directory = os.environ.get("SWARSETU_HINDI_ASR_DIR")
    return bool(directory and (Path(directory) / "am/final.mdl").is_file())


@lru_cache(maxsize=1)
def _load(directory):
    from vosk import Model

    return Model(directory)


def transcribe(pcm):
    from vosk import KaldiRecognizer

    with _lock:
        model = _load(os.environ["SWARSETU_HINDI_ASR_DIR"])
    rec = KaldiRecognizer(model, 16000)
    rec.SetWords(True)
    parts = []
    for i in range(0, len(pcm), 8000):
        if rec.AcceptWaveform(pcm[i : i + 8000]):
            parts.append(json.loads(rec.Result()))
    parts.append(json.loads(rec.FinalResult()))
    words = [w for p in parts for w in p.get("result", [])]
    return dict(
        text=" ".join(w["word"] for w in words),
        confidence=sum(w["conf"] for w in words) / len(words) if words else 0,
    )


def install(app):
    @app.post("/api/local-hindi-asr")
    def listen():
        if not enabled():
            return jsonify(error="Local Hindi recognition unavailable"), 503
        if request.headers.get("Origin") not in (None, request.host_url.rstrip("/")):
            return jsonify(error="Invalid origin"), 403
        with closing(storage.connect(server.DB)) as db:
            if not server.account(db, "profile", {}, request.headers.get("Cookie", ""))[
                0
            ]["name"]:
                return jsonify(error="Sign in first"), 403
        request.max_content_length = 384000
        if (
            request.mimetype != "application/octet-stream"
            or not request.content_length
            or request.content_length > 384000
        ):
            return jsonify(error="Expected at most twelve seconds of PCM"), 400
        pcm = request.get_data()
        if len(pcm) % 2:
            return jsonify(error="Invalid PCM"), 400
        result = transcribe(pcm)
        response = jsonify(result)
        response.headers["Cache-Control"] = "no-store"
        return response
