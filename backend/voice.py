"""Browser speech through Sarvam (server-side key) and the public phone-line options.

SwarSetu is inbound only: callers ring SwarSetu's Bolna number (see backend/bolna.py). There is no
"request a call" or outbound dialling, and only browser sessions need a Bolna API key and agent ID."""
import base64
import io
import json
import os
import re
import time
import wave
from contextlib import closing

import requests
from flask import Response, jsonify, request
import server
from backend import web_desk, vapi
from backend import bolna, storage
from backend.mobile_auth import within_limits


def enabled():
    if os.getenv("VOICE_TRIAL_ENABLED") != "1":
        return False
    if not os.getenv("VERCEL"):
        return True
    return (os.getenv("VERCEL_ENV")=="production" and bool(os.getenv("DATABASE_URL"))
            and len(os.getenv("SWARSETU_PHONE_KEY",""))>=32)


def sarvam():
    # The optional Bolna transport must not disable speech on the normal browser desk.
    return enabled() and bool(os.getenv("SARVAM_API_KEY"))


def owner():
    with closing(storage.connect(server.DB)) as db:
        return server.account(db,"profile",{},request.headers.get("Cookie",""))[0]["name"]


def locale(lang):
    return {"or":"od","mix":"hi"}.get(lang,lang)+"-IN"


# Reuse TLS connections across STT/TTS without sharing cookies or mutable sessions.
_speech_pool=requests.adapters.HTTPAdapter(pool_connections=1,pool_maxsize=16,max_retries=0)


def speech_post(url,**kwargs):
    client=requests.Session()
    client.mount("https://api.sarvam.ai/",_speech_pool)
    try:
        return client.post(url,allow_redirects=False,**kwargs)
    finally:
        client.adapters.pop("https://api.sarvam.ai/")
        client.close()


def speech(kind, user):
    lang=request.args.get("lang")
    if not sarvam() or (lang not in server.LANGUAGES and not (lang == "auto" and kind == "recognize")) or kind not in ("recognize","speak"):
        return jsonify(error="Speech unavailable"),503
    # Interim microphone previews must not consume the playback allowance.
    bucket = "sarvam-tts" if kind == "speak" else "sarvam"
    if not within_limits((bucket+":"+user,40,600), (bucket+"-total",80,86400)):
        return jsonify(error="Rehearsal limit reached"),429
    headers={"api-subscription-key":os.environ["SARVAM_API_KEY"]}
    try:
        if kind=="recognize":
            request.max_content_length=964096
            pcm=request.get_data()
            if request.mimetype!="application/octet-stream" or not pcm or len(pcm)%2:
                return jsonify(error="Expected 16 kHz PCM"),400
            buf=io.BytesIO()
            with wave.open(buf,"wb") as wav:
                wav.setparams((1,2,16000,0,"NONE",""))
                wav.writeframes(pcm)
            r=speech_post("https://api.sarvam.ai/speech-to-text",headers=headers,
                files={"file":("turn.wav",buf.getvalue(),"audio/wav")},
                data={"model":"saaras:v4","language_code":"unknown" if lang == "auto" else locale(lang),
                      "mode":"codemix" if lang=="mix" else "transcribe"},timeout=(3,12))
            r.raise_for_status()
            return jsonify(text=r.json()["transcript"]),200,{"Cache-Control":"no-store"}
        data=request.get_json(silent=True)
        text=data.get("text") if isinstance(data,dict) else None
        if lang=="as" or not isinstance(text,str) or not 0<len(text)<=750:
            return jsonify(error="Use device voice"),400
        r=speech_post("https://api.sarvam.ai/text-to-speech",headers=headers,
            json={"model":"bulbul:v4-flash","speaker":"simran_enhi_customer",
                  "text":text,"language_code":locale(lang),"pace":0.85 if data.get("rate") == 0.78 else 1.15,
                  "output_audio_codec":"wav"},timeout=(3,10))
        r.raise_for_status()
        audio=base64.b64decode(r.json()["audios"][0],validate=True)
        if not audio.startswith(b"RIFF"):
            raise ValueError()
        return Response(audio,mimetype="audio/wav",headers={"Cache-Control":"no-store"})
    except (requests.RequestException,ValueError,KeyError,IndexError,TypeError):
        return jsonify(error="Speech provider unavailable"),502


def install(app):
    @app.post("/api/voice/<action>")
    def voice(action):
        origin=("https://"+request.host) if os.getenv("VERCEL") else request.host_url.rstrip("/")
        if request.headers.get("Origin") not in (None,origin):
            return jsonify(error="Invalid origin"),403
        if action=="options":
            # Only SwarSetu's own inbound number. "" means the AI phone line is not live yet.
            line=bolna.inbound_number() or vapi.number()
            return jsonify(inbound=bool(line),aiNumber=line),200,{"Cache-Control":"no-store"}
        user=owner()
        if not user:
            return jsonify(error="Sign in first."),401
        if action=="web-config":
            return jsonify(bolna=enabled() and web_desk.configured()), 200, {"Cache-Control":"no-store"}
        if action=="web-session":
            if request.headers.get("Origin") != origin or not request.is_json:
                return jsonify(error="Invalid request"), 403
            return web_desk.session(user, within_limits) if enabled() else (jsonify(error="Web calling unavailable"),503)
        if action in ("recognize","speak"):
            return speech(action,user)
        return jsonify(error="Unknown voice action"),400
