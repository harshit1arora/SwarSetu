"""Real-model check of the LLM fallback router (SWARSETU_ROUTER=groq or claude): paraphrases the rules miss, and nonsense.

    SWARSETU_STANDIN_XLSX=... GROQ_API_KEY=... SWARSETU_ROUTER=groq python tools/router_probe.py

Each line is a fresh call for stand-in customer CIF92536111. Paraphrases must reach the right topic; nonsense and
off-topic lines must get a clarifying question and never the caller's account data (no rupee amount, no card digits).
"""
import json
import os
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tools"))

PARAPHRASES = [  # (text, expected topic intent)
    ("en", "can you look into my borrowing for me", "loan"),
    ("en", "how is that deposit thing of mine doing", "fd"),
    ("en", "what do I owe on the plastic", "credit"),
    ("hi", "मेरे उधार का क्या हाल है", "loan"),
    ("mix", "mera jo deposit pada hai uska kya scene hai", "fd"),
    ("mr", "माझ्या उधारीचं काय झालं ते बघा", "loan"),
]
NONSENSE = [
    ("en", "purple elephants dancing on the moon"), ("en", "blah blah whatever"),
    ("hi", "नीला आसमान और हरी घास"), ("mix", "kuch bhi random baat hai yaar"),
    ("mr", "आकाशात ढग आहेत"), ("en", "tell me a joke about cats"),
]


def main():
    import recording_scripts as rec
    from backend import judge_router
    calls = {"model": 0}
    original = judge_router._groq_topic if judge_router.provider() == "groq" else judge_router._claude_topic

    def counted(text):
        calls["model"] += 1
        return original(text)
    setattr(judge_router, "_groq_topic" if judge_router.provider() == "groq" else "_claude_topic", counted)
    client, record, _ = rec.setup(models=True)
    provider = judge_router.provider()
    if not provider:
        sys.exit("Set SWARSETU_ROUTER=groq with GROQ_API_KEY (or claude with ANTHROPIC_API_KEY/ANTHROPIC_MODEL).")

    def ask(lang, text):
        call = client.post("/api/start", json=dict(lang=lang), **rec.BASE).get_json()["call"]
        return client.post("/api/turn", json=dict(call=call, text=text), **rec.BASE).get_json()

    rows, ok = [], 0
    for lang, text, want in PARAPHRASES:
        before = calls["model"]
        reply = ask(lang, text)
        good = reply.get("intent") == want
        ok += good
        rows.append(dict(kind="paraphrase", lang=lang, text=text, expected=want, intent=reply.get("intent"),
                         model_called=calls["model"] > before, ok=good, reply=(reply.get("text") or "")[:160]))
    for lang, text in NONSENSE:
        before = calls["model"]
        reply = ask(lang, text)
        answer = reply.get("text") or ""
        leaked = bool(re.search(r"₹|\b\d{4}\b", answer))
        good = reply.get("intent") in ("clarify", "not_in_kb", "unavailable", "handoff") and not leaked
        ok += good
        rows.append(dict(kind="nonsense", lang=lang, text=text, intent=reply.get("intent"), leaked_data=leaked,
                         model_called=calls["model"] > before, ok=good, reply=answer[:160]))
    summary = dict(provider=provider, model=os.getenv("GROQ_MODEL") if provider == "groq" else os.getenv("ANTHROPIC_MODEL"),
                   passed=ok, total=len(rows), model_calls=calls["model"],
                   nonsense_reaching_model=sum(r["model_called"] for r in rows if r["kind"] == "nonsense"))
    out = ROOT / "judge/router_probe_results.json"
    out.write_text(json.dumps(dict(summary=summary, rows=rows), ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(json.dumps(summary, ensure_ascii=False))
    for r in rows:
        print(("ok  " if r["ok"] else "FAIL"), r["kind"], r["lang"], r["text"], "->", r["intent"], "| model" if r["model_called"] else "")


if __name__ == "__main__":
    main()
