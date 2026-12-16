"""Issue short-lived Azure Speech access to signed-in callers."""
import os
import hashlib
import time
import re
from contextlib import closing
import requests
from flask import jsonify,request
from backend import hindi_asr
import server
from backend import storage
from backend.mobile_auth import limit

def recognition_available(db,owner):
    # Check before capturing a turn. The speech endpoint still reserves quota atomically.
    keys=[hashlib.sha256(k.encode()).hexdigest() for k in ("sarvam-total","sarvam:"+owner)]
    return not db.execute("""SELECT 1 FROM limits WHERE expires>? AND
        ((bucket=? AND hits>=80) OR (bucket=? AND hits>=40))""",(time.time(),*keys)).fetchone()


def install(app):
    @app.post("/api/cloud-speech")
    def speech_config():
        with closing(storage.connect(server.DB)) as db:
            owner=server.account(db,"profile",{},request.headers.get("Cookie",""))[0]["name"]
        if not owner:return jsonify(error="Sign in first."),403
        from backend.voice import sarvam
        if sarvam():
            with closing(storage.connect(server.DB)) as db:
                available=recognition_available(db,owner)
            return jsonify(enabled=False,sarvam=True,sarvamAsr=available,localHindi=hindi_asr.enabled(),groqSpeech=hindi_asr.groq_enabled())
        region=os.getenv("AZURE_SPEECH_REGION","")
        key=os.getenv("AZURE_SPEECH_KEY")
        if not key or not re.fullmatch(r"[a-z0-9]+",region):return jsonify(enabled=False,localHindi=hindi_asr.enabled(),groqSpeech=hindi_asr.groq_enabled())
        if not limit("speech:"+owner,8,600):return jsonify(error="Speech session limit reached"),429
        try:
            r=requests.post(f"https://{region}.api.cognitive.microsoft.com/sts/v1.0/issueToken",
                            headers={"Ocp-Apim-Subscription-Key":key},timeout=5)
            r.raise_for_status()
        except requests.RequestException:return jsonify(error="Speech provider unavailable"),503
        response=jsonify(enabled=True,region=region,token=r.text,localHindi=hindi_asr.enabled(),groqSpeech=hindi_asr.groq_enabled())
        response.headers["Cache-Control"]="no-store"
        return response
