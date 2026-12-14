"""Public inbound calls. No caller-supplied identity can open a banking session."""
import json
import os
import re
import secrets
from flask import Response, jsonify, request
from backend import bolna, language, mobile_auth


def number():
    line = os.getenv("VAPI_INBOUND_NUMBER", "").strip()
    if len(os.getenv("VAPI_BRIDGE_SECRET", "")) >= 32 and re.fullmatch(r"\+1[2-9]\d{9}", line):
        return line
    return ""


def answer(messages):
    turns = [m["content"].strip()[:1200] for m in messages
             if isinstance(m, dict) and m.get("role") == "user"
             and isinstance(m.get("content"), str) and m["content"].strip()]
    if not turns:
        return "नमस्ते, मैं स्वरसेतु हूँ। बताइए, मैं आपकी क्या मदद कर सकती हूँ?"
    lang = next((language.detect(q) for q in reversed(turns) if language.detect(q)), "hi")
    lang = bolna.phone_lang(lang)
    if bolna.CLOSING.fullmatch(turns[-1].casefold()):
        return bolna.say("goodbye", lang)
    result = bolna.public_turn(turns, lang, False)
    if result["intent"] in ("verify", "block_info"):
        safe = {
            "hi": "खाते की जानकारी या कार्ड पर कार्रवाई के लिए स्वरसेतु वेबसाइट पर साइन इन करें और कॉल डेस्क खोलें। पिन या ओटीपी कभी न बोलें।",
            "mix": "Account details ya card action ke liye SwarSetu par sign in karke call desk kholiye. PIN ya OTP kabhi mat boliye.",
            "en": "For account details or card changes, sign in to the SwarSetu call desk. Never say a PIN or verification code."
        }[lang]
        if result["intent"] == "verify":
            return safe
        return result["text"].removesuffix(bolna.say("register_first",lang)).strip() + " " + safe
    return result["text"]


def install(app):
    @app.post("/vapi/v1/chat/completions")
    def vapi_completion():
        key = os.getenv("VAPI_BRIDGE_SECRET", "")
        if len(key) < 32 or not secrets.compare_digest(
                request.headers.get("Authorization","").encode(), ("Bearer " + key).encode()):
            return jsonify(error="Unauthorized"), 401
        request.max_content_length = 65536
        data = request.get_json(silent=True)
        if not isinstance(data, dict) or not isinstance(data.get("messages"), list):
            return jsonify(error="Invalid messages"), 400
        if not mobile_auth.limit("vapi-bridge", 300, 600):
            return jsonify(error="Please retry later"), 429
        text = answer(data["messages"][-64:])
        message = {"role": "assistant", "content": text}
        meta = dict(id="chatcmpl-"+secrets.token_hex(10), model="swarsetu")
        if not data.get("stream"):
            return jsonify(**meta, object="chat.completion", choices=[
                dict(index=0, message=message, finish_reason="stop")])
        def chunk(delta, reason):
            payload = dict(**meta, object="chat.completion.chunk", choices=[
                dict(index=0, delta=delta, finish_reason=reason)])
            return "data: " + json.dumps(payload, ensure_ascii=False) + "\n\n"
        return Response(chunk(message,None)+chunk({},"stop")+"data: [DONE]\n\n",
                        mimetype="text/event-stream", headers={"Cache-Control":"no-store"})
