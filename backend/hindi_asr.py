"""Optional loopback Hindi ASR. Audio exists only for the duration of the request."""

import json
import os
import io
import wave
import requests
from functools import lru_cache
from pathlib import Path
from threading import Lock
from contextlib import closing

from flask import jsonify, request
import server
from backend import storage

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


def groq_enabled():
    return os.getenv("SWARSETU_GROQ_SPEECH") == "1" and bool(os.getenv("GROQ_API_KEY"))


def groq_transcribe(pcm, lang, timeout=(3, 12)):
    """Transcribe 16 kHz mono 16-bit PCM with Groq Whisper, exactly as the desk's /api/groq-asr does.

    Returns {"text": ...}, plus "confidence": 0 when Whisper's segment statistics suggest silence or a hallucination.
    Raises requests.RequestException (or KeyError/ValueError) when the provider fails.
    """
    audio = io.BytesIO()
    with wave.open(audio, "wb") as writer:
        writer.setparams((1, 2, 16000, 0, "NONE", ""))
        writer.writeframes(pcm)
    data = {"model": "whisper-large-v3", "temperature": "0", "response_format": "verbose_json"}
    data["language"] = "hi" if lang == "mix" else lang
    if lang == "mix":
        data["prompt"] = "हिंदी और English में बैंकिंग बातचीत। शब्दावली: EMI, due date, balance, instalment, debit card."
    result = requests.post("https://api.groq.com/openai/v1/audio/transcriptions",
                           headers={"Authorization": "Bearer " + os.environ["GROQ_API_KEY"].strip()},
                           files={"file": ("turn.wav", audio.getvalue(), "audio/wav")}, data=data, timeout=timeout)
    result.raise_for_status()
    payload = result.json()
    segments = payload.get("segments") or []
    # Treat likely silence or repeated, low likelihood speech as uncertain.
    uncertain = any(s.get("no_speech_prob", 0) > 0.65 or s.get("avg_logprob", 0) < -1.0
                    or s.get("compression_ratio", 0) > 2.4 for s in segments)
    response = {"text": payload["text"].strip()}
    if uncertain or prompt_echo(response["text"]):
        response["confidence"] = 0
    return response


GLOSSARY = ("emi", "due date", "balance", "instalment", "debit card")


def prompt_echo(text):
    """Whisper sometimes returns its prompt for unclear audio. Treat that as no speech, never as the caller's words:
    "शब्दावली और EMI, due date, balance..." would otherwise be read as a loan question."""
    low = (text or "").casefold()
    if "शब्दावली" in low or "बैंकिंग बातचीत" in low:
        return True
    positions = [low.find(term) for term in GLOSSARY]
    found = [p for p in positions if p >= 0]
    return len(found) >= 3 and found == sorted(found)


def install(app):
    @app.post("/api/groq-asr")
    def groq_listen():
        if not groq_enabled():
            return jsonify(error="Speech provider unavailable"), 503
        if request.headers.get("Origin") not in (None, request.host_url.rstrip("/")):
            return jsonify(error="Invalid origin"), 403
        with closing(storage.connect(server.DB)) as db:
            if not server.account(db, "profile", {}, request.headers.get("Cookie", ""))[0]["name"]:
                return jsonify(error="Sign in first"), 403
        lang = request.args.get("lang")
        if lang not in server.LANGUAGES:
            return jsonify(error="Unknown language"), 400
        request.max_content_length = 964096
        if request.mimetype != "application/octet-stream":
            return jsonify(error="Expected PCM audio"), 400
        pcm = request.get_data()
        if not pcm or len(pcm) % 2:
            return jsonify(error="Invalid PCM"), 400
        try:
            response = groq_transcribe(pcm, lang)
        except (requests.RequestException, KeyError, ValueError):
            return jsonify(error="Speech recognition unavailable"), 503
        return jsonify(response), 200, {"Cache-Control": "no-store"}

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
