"""Authenticated browser speech recognition and playback."""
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
from backend import storage
from backend.choice_voice import choice_digits
from backend.mobile_auth import within_limits


def enabled():
    if os.getenv("VOICE_TRIAL_ENABLED") != "1":
        return False
    if not os.getenv("VERCEL"):
        return True
    return (os.getenv("VERCEL_ENV")=="production" and bool(os.getenv("DATABASE_URL"))
            and len(os.getenv("SWARSETU_PHONE_KEY",""))>=32)


def sarvam():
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
        from backend.operations import protect
        return protect("recognition" if "speech-to-text" in url else "synthesis",
                       lambda:client.post(url,allow_redirects=False,**kwargs))
    finally:
        client.adapters.pop("https://api.sarvam.ai/")
        client.close()


def speech(kind, user):
    lang=request.args.get("lang")
    if not sarvam() or (lang not in server.LANGUAGES and not (lang == "auto" and kind == "recognize")) or kind not in ("recognize","speak"):
        return jsonify(error="Speech unavailable"),503
    if kind=='speak':
        data=request.get_json(silent=True)
        text=data.get('text') if isinstance(data,dict) else None
        if isinstance(text,str) and len(text)<=750 and choice_digits(lang,text):
            if not within_limits(('choice:'+user,60,600)):
                return jsonify(error='Please retry later'),429
            rate=data.get('rate')
            audio=server.render_recording(lang,text,rate if rate in (.78,.91,1.25) else 1.25)
            return Response(audio,mimetype='audio/wav',headers={'Cache-Control':'no-store','X-SwarSetu-Audio':'local-choice'})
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
            return jsonify(text=r.json()["transcript"]),200,{"Cache-Control":"no-store", **usage("STT_INR_PER_MINUTE", len(pcm)/1920000)}
        data=request.get_json(silent=True)
        text=data.get("text") if isinstance(data,dict) else None
        if lang=="as" or not isinstance(text,str) or not 0<len(text)<=750:
            return jsonify(error="Use device voice"),400
        r=speech_post("https://api.sarvam.ai/text-to-speech",headers=headers,
            json={"model":"bulbul:v4-flash","speaker":"simran_enhi_customer",
                  "text":text,"language_code":locale(lang),"pace":data.get("rate") if data.get("rate") in (0.78,0.91,1.25) else 1.15,
                  "output_audio_codec":"wav"},timeout=(3,10))
        r.raise_for_status()
        audio=base64.b64decode(r.json()["audios"][0],validate=True)
        if not audio.startswith(b"RIFF"):
            raise ValueError()
        return Response(audio,mimetype="audio/wav",headers={"Cache-Control":"no-store", **usage("TTS_INR_PER_1000_CHARS", len(text)/1000)})
    except (requests.RequestException,ValueError,KeyError,IndexError,TypeError):
        return jsonify(error="Speech provider unavailable"),502


def usage(cost_key, units):
    """Optional configured INR unit rate. Missing or invalid rates stay unpriced."""
    import math
    try:
        cost = float(os.environ[cost_key]) * units
    except (KeyError, ValueError):
        return {}
    return {"X-Voice-Cost-INR": f"{cost:.8f}"} if math.isfinite(cost) and cost >= 0 else {}


def install(app):
    @app.get("/api/voice/phrase/<code>/<tag>")
    def phrase(code, tag):
        # Public sentence fragments only, never customer data.
        from backend.neural_voice import ROOT
        if code not in ("hi", "en", "mix") or tag not in ("emi", "loan", "duration", "closing"):
            return "", 404
        clip = ROOT / code / (tag + ".wav")
        if not clip.is_file():
            return "", 404
        return Response(clip.read_bytes(), mimetype="audio/wav",
                        headers={"Cache-Control": "public, max-age=86400"})

    @app.post("/api/saathi/listen")
    def guide_listen():
        # Public navigation only. No account access, TTS or client-supplied prompts.
        origin = "https://" + request.host if os.getenv("VERCEL") else request.host_url.rstrip("/")
        if request.headers.get("Origin") != origin:
            return jsonify(error="Invalid origin"), 403
        if not sarvam():
            return jsonify(error="Speech unavailable"), 503
        request.max_content_length = 320000
        if request.mimetype != "application/octet-stream":
            return jsonify(error="Expected PCM"), 400
        pcm = request.get_data()
        if len(pcm) < 6400 or len(pcm) % 2:
            return jsonify(error="Invalid recording"), 400
        ip = (request.headers.get("X-Vercel-Forwarded-For") if os.getenv("VERCEL") else request.remote_addr) or "unknown"
        if not within_limits(("guide:" + ip, 20, 600), ("guide-total", 80, 86400)):
            return jsonify(error="Please type instead"), 429
        buf = io.BytesIO()
        with wave.open(buf, "wb") as wav:
            wav.setparams((1, 2, 16000, 0, "NONE", ""))
            wav.writeframes(pcm)
        try:
            assamese = request.headers.get("X-Guide-Language") == "as"
            result = speech_post("https://api.sarvam.ai/speech-to-text",
                headers={"api-subscription-key": os.environ["SARVAM_API_KEY"]},
                files={"file": ("guide.wav", buf.getvalue(), "audio/wav")},
                data=({"model": "saaras:v4", "language_code": "as-IN", "mode": "transcribe"}
                      if assamese else {"model": "saaras:v3", "language_code": "unknown", "mode": "codemix"}),
                timeout=(3, 8))
            result.raise_for_status()
            body = result.json()
            text = body.get("transcript")
            if not isinstance(text, str) or not text.strip():
                return jsonify(error="No speech"), 422
            code = str(body.get("language_code")).split("-")[0]
            code = "or" if code == "od" else code
            return jsonify(text=text[:180], language=code if code in server.LANGUAGES else ""), 200, {"Cache-Control":"no-store", **usage("STT_INR_PER_MINUTE", len(pcm)/1920000)}
        except (requests.RequestException, ValueError, AttributeError):
            return jsonify(error="Speech unavailable"), 502

    @app.post("/api/voice/<action>")
    def voice(action):
        origin=("https://"+request.host) if os.getenv("VERCEL") else request.host_url.rstrip("/")
        if request.headers.get("Origin") not in (None,origin):
            return jsonify(error="Invalid origin"),403
        user=owner()
        if not user:
            return jsonify(error="Sign in first."),401
        if action in ("recognize","speak"):
            return speech(action,user)
        return jsonify(error="Unknown voice action"),400
