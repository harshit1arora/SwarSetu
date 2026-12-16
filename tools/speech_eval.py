"""Speech-to-text evaluation with Groq Whisper: word accuracy and intent accuracy per language.

    SWARSETU_STANDIN_XLSX=private/standin/Inbound_Voice_Agent_Dummy_Data_STANDIN.xlsx GROQ_API_KEY=... \
        python tools/speech_eval.py [--text-only] [--router]

Two sets, both run through the desk's own Groq call (backend.hindi_asr.groq_transcribe, the code behind /api/groq-asr):

1. Recordings: every WAV in private/recordings/ and private/docs/recordings/ whose name starts with Rec1, Rec2 or Rec3.
   Each take is split into caller turns at pauses of 0.9 s or more and compared with that script's caller lines
   (tools/recording_scripts.py). The transcripts are then replayed through /api/turn with the same checks as the text
   replay. Takes whose turn count does not match the script are reported and not scored.
2. Synthetic: 10 caller lines x 4 languages (English, Hindi, Hinglish, Marathi), spoken by eSpeak NG (clearly robotic,
   labelled "synthetic"), each clean and with white noise at 10 dB SNR (fixed seed). Clean WAVs are kept in
   evaluation/synthetic_audio/; generate them with --synthesize (needs `npm install --prefix tools/tts`).

Word accuracy is 1 - word error rate over all words of a language (punctuation and case ignored, Devanagari digits
mapped to ASCII). Hinglish is scored against the written form Whisper is asked for (Hindi words in Devanagari,
English words in Latin), because the desk sends Hinglish to Whisper as Hindi with a mixed-script prompt.
Intent accuracy: the reply's intent is one the line expects. Transcripts are cached by audio hash in
~/.cache/swarsetu/groq_stt.json so an interrupted run resumes. Results: judge/speech_results.json.
"""
import argparse
import hashlib
import io
import json
import os
import re
import subprocess
import sys
import time
import unicodedata
import wave
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tools"))
AUDIO = ROOT / "evaluation/synthetic_audio"
CACHE = Path.home() / ".cache/swarsetu/groq_stt.json"
VOICES = {"en": "en", "hi": "hi", "mix": "hi", "mr": "mr"}
SNR_DB = 10

# (spoken text, expected intents, written reference for Whisper or None when the spoken text is the reference).
# Customer: Anil Mehta (CIF92536111), the sample-recording scripts' stand-in customer.
LINES = {
    "en": [
        ("What is my Platinum account balance?", {"balance"}, None),
        ("Show the last five transactions on my Platinum account.", {"transactions"}, None),
        ("When is my next EMI due?", {"loan"}, None),
        ("When is my credit card bill due?", {"credit"}, None),
        ("When does my fixed deposit mature?", {"fd"}, None),
        ("Please block my debit card temporarily.", {"confirm"}, None),
        ("Turn off ATM withdrawals on my debit card.", {"confirm"}, None),
        ("Two thousand rupees were wrongly debited from my account yesterday.", {"dispute", "handoff"}, None),
        ("I want to talk to a person.", {"handoff"}, None),
        ("That's all, thank you.", {"close"}, None),
    ],
    "hi": [
        ("मेरे प्लैटिनम खाते में कितना बैलेंस है?", {"balance"}, None),
        ("प्लैटिनम खाते के पिछले पाँच लेनदेन बताइए।", {"transactions"}, None),
        ("मेरी अगली ईएमआई कब है?", {"loan"}, None),
        ("मेरे क्रेडिट कार्ड का बिल कब तक भरना है?", {"credit"}, None),
        ("मेरी एफडी कब मैच्योर होगी?", {"fd"}, None),
        ("मेरा डेबिट कार्ड अस्थायी रूप से ब्लॉक कर दीजिए।", {"confirm"}, None),
        ("मेरे डेबिट कार्ड पर एटीएम निकासी बंद कर दीजिए।", {"confirm"}, None),
        ("कल मेरे खाते से दो हज़ार रुपये गलत कट गए।", {"dispute", "handoff"}, None),
        ("मुझे किसी इंसान से बात करनी है।", {"handoff"}, None),
        ("धन्यवाद, बस इतना ही।", {"close"}, None),
    ],
    "mix": [
        ("मेरे Platinum account में कितना balance है?", {"balance"}, None),
        ("Platinum account के last पाँच transactions बताओ।", {"transactions"}, None),
        ("मेरी next EMI कब है?", {"loan"}, None),
        ("Credit card का bill कब due है?", {"credit"}, None),
        ("मेरी FD कब mature होगी?", {"fd"}, None),
        ("मेरा debit card temporary block कर दो।", {"confirm"}, None),
        ("Debit card पे ATM withdrawal बंद कर दो।", {"confirm"}, None),
        ("कल मेरे account से दो हज़ार का गलत payment कटा है।", {"dispute", "handoff"}, None),
        ("मुझे किसी इंसान से बात करनी है, please.", {"handoff"}, None),
        ("बस इतना ही, shukriya.", {"close"}, "बस इतना ही, शुक्रिया।"),
    ],
    "mr": [
        ("माझ्या प्लॅटिनम खात्यात किती बॅलन्स आहे?", {"balance"}, None),
        ("प्लॅटिनम खात्यातील शेवटचे पाच व्यवहार सांगा.", {"transactions"}, None),
        ("माझा पुढचा हप्ता कधी आहे?", {"loan"}, None),
        ("माझ्या क्रेडिट कार्डचे बिल कधी भरायचे आहे?", {"credit"}, None),
        ("माझी एफडी कधी मॅच्युअर होईल?", {"fd"}, None),
        ("माझे डेबिट कार्ड तात्पुरते ब्लॉक करा.", {"confirm"}, None),
        ("माझ्या डेबिट कार्डवर एटीएम व्यवहार बंद करा.", {"confirm"}, None),
        ("काल माझ्या खात्यातून दोन हजार रुपये चुकीचे कापले गेले.", {"dispute", "handoff"}, None),
        ("मला माणसाशी बोलायचे आहे.", {"handoff"}, None),
        ("धन्यवाद, एवढंच.", {"close"}, None),
    ],
}


def words(text):
    text = unicodedata.normalize("NFC", text or "").casefold()
    text = text.translate(str.maketrans("०१२३४५६७८९", "0123456789")).replace("़", "")
    text = re.sub(r"[^\w\sऀ-ॿ]", " ", text)
    return text.split()


def errors(reference, hypothesis):
    """Word-level edit distance and reference length."""
    ref, hyp = words(reference), words(hypothesis)
    row = list(range(len(hyp) + 1))
    for i, r in enumerate(ref, 1):
        prev, row[0] = row[0], i
        for j, h in enumerate(hyp, 1):
            prev, row[j] = row[j], min(row[j] + 1, row[j - 1] + 1, prev + (r != h))
    return row[-1], len(ref)


def read_pcm(path):
    with wave.open(str(path)) as w:
        rate, channels, width = w.getframerate(), w.getnchannels(), w.getsampwidth()
        data = np.frombuffer(w.readframes(w.getnframes()), np.int16 if width == 2 else np.uint8).astype(np.float64)
    if width == 1:
        data = (data - 128) * 256
    data = data.reshape(-1, channels).mean(axis=1) / 32768
    if rate != 16000:  # linear resampling is enough for a speech recogniser's input
        data = np.interp(np.arange(0, len(data), rate / 16000), np.arange(len(data)), data)
    return data


def to_pcm(samples):
    return (np.clip(samples, -1, 1) * 32767).astype("<i2").tobytes()


def noisy(samples, seed):
    rng = np.random.default_rng(seed)
    power = np.mean(samples[np.abs(samples) > 0.01] ** 2) if np.any(np.abs(samples) > 0.01) else 1e-4
    return samples + rng.normal(0, np.sqrt(power / 10 ** (SNR_DB / 10)), len(samples))


def turns(samples, pause=0.9, frame=0.03):
    """Split a recording into caller turns at pauses (the agent's replies are silence in the takes)."""
    size = int(frame * 16000)
    energy = np.array([np.sqrt(np.mean(samples[i:i + size] ** 2)) for i in range(0, len(samples) - size, size)])
    threshold = max(np.percentile(energy, 20) * 3, 0.01)
    spans, start, gap = [], None, 0
    for i, voiced in enumerate(energy > threshold):
        if voiced:
            start, gap = (i if start is None else start), 0
        elif start is not None:
            gap += 1
            if gap * frame >= pause:
                spans.append((start, i - gap + 1))
                start, gap = None, 0
    if start is not None:
        spans.append((start, len(energy)))
    pad = int(0.15 * 16000)
    return [samples[max(0, a * size - pad):b * size + pad] for a, b in spans if (b - a) * frame > 0.4]


class Unavailable(Exception):
    """Groq refused after retries (for example the free tier's 100 requests per day)."""


class Recogniser:
    def __init__(self):
        from backend import hindi_asr
        if not os.getenv("GROQ_API_KEY"):
            sys.exit("Set GROQ_API_KEY.")
        self.transcribe = hindi_asr.groq_transcribe
        self.cache = json.loads(CACHE.read_text(encoding="utf-8")) if CACHE.exists() else {}
        self.calls = 0

    def __call__(self, samples, lang):
        pcm = to_pcm(samples)
        key = hashlib.sha256(pcm + lang.encode()).hexdigest()
        if key not in self.cache:
            for attempt in range(6):
                try:
                    self.cache[key] = self.transcribe(pcm, lang, timeout=(5, 60))
                    break
                except Exception as error:  # rate limits and timeouts: back off, never print request details
                    status = getattr(getattr(error, "response", None), "status_code", None)
                    if status == 429 and "per day" in (getattr(error.response, "text", "") or ""):
                        raise Unavailable("Groq daily request limit reached")
                    if attempt == 5:
                        raise Unavailable(f"Groq transcription failed ({type(error).__name__} {status or ''})")
                    time.sleep(min(30, 2 ** attempt * (4 if status == 429 else 1)))
            self.calls += 1
            CACHE.parent.mkdir(parents=True, exist_ok=True)
            CACHE.write_text(json.dumps(self.cache, ensure_ascii=False), encoding="utf-8")
        return self.cache[key]


def synthesize():
    script = ROOT / "tools/tts/say.mjs"
    AUDIO.mkdir(parents=True, exist_ok=True)
    for lang, lines in LINES.items():
        for n, (text, _, _) in enumerate(lines, 1):
            target = AUDIO / f"synthetic_{lang}_{n:02d}.wav"
            raw = target.with_suffix(".raw.wav")
            subprocess.run(["node", str(script), VOICES[lang], str(raw), text], check=True)
            with wave.open(str(target), "wb") as w:
                w.setparams((1, 2, 16000, 0, "NONE", ""))
                w.writeframes(to_pcm(read_pcm(raw) * 0.9))
            raw.unlink()
    (AUDIO / "README.md").write_text(
        "# Synthetic test audio\n\nSYNTHETIC: robotic eSpeak NG speech, not human callers. 10 caller lines x 4 languages "
        "(en, hi, mix, mr), 16 kHz mono. Text and expected intents are in tools/speech_eval.py (LINES). Noisy variants "
        f"(white noise, {SNR_DB} dB SNR, fixed seed) are made at run time. Regenerate with "
        "`python tools/speech_eval.py --synthesize` after `npm install --prefix tools/tts`.\n", encoding="utf-8")


def score(rows):
    out = {}
    for row in rows:
        s = out.setdefault(row["language"], dict(errors=0, words=0, intents=0, lines=0, wrong=0))
        s["errors"] += row["word_errors"]
        s["words"] += row["reference_words"]
        s["intents"] += row["intent_ok"]
        s["wrong"] += not row.get("safe", row["intent_ok"])
        s["lines"] += 1
    # wrong_answers: a confident reply on another topic (the unsafe miss); the other misses ask the caller again.
    return {lang: dict(word_accuracy=round(max(0.0, 1 - s["errors"] / max(1, s["words"])), 3),
                       intent_accuracy=f"{s['intents']}/{s['lines']}", wrong_answers=s["wrong"], words=s["words"])
            for lang, s in out.items()}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--synthesize", action="store_true", help="(re)generate the clean synthetic WAVs first")
    parser.add_argument("--text-only", action="store_true", help="check the lines as text (no audio, no Groq)")
    parser.add_argument("--router", action="store_true", help="keep SWARSETU_ROUTER/GROQ for the LLM fallback")
    parser.add_argument("--out", default=str(ROOT / "judge/speech_results.json"))
    args = parser.parse_args()
    if args.synthesize:
        synthesize()
    import recording_scripts as rec
    key = os.getenv("GROQ_API_KEY", "")
    client, record, card_settings = rec.setup(models=args.router)
    os.environ["GROQ_API_KEY"] = key  # setup() switches models off for the desk; the recogniser still needs the key
    hear = None if args.text_only else Recogniser()

    def ask(text, expect, confidence=None):
        call = client.post("/api/start", json=dict(lang="auto", auto=True), **rec.BASE).get_json()["call"]
        body = dict(call=call, text=text, auto=True)
        if confidence is not None:
            body["confidence"] = confidence   # as the desk sends it: 0 means "uncertain, ask again"
        reply = client.post("/api/turn", json=body, **rec.BASE).get_json()
        return reply, reply.get("intent") in expect

    synthetic = []
    for condition in (("text",) if args.text_only else ("clean", "noisy")):
        for lang, lines in LINES.items():
            for n, (text, expect, written) in enumerate(lines, 1):
                reference = written or text
                if hear:
                    samples = read_pcm(AUDIO / f"synthetic_{lang}_{n:02d}.wav")
                    if condition == "noisy":
                        samples = noisy(samples, seed=n * 97 + len(lang))
                    result = hear(samples, lang)
                    heard, confidence = result["text"], result.get("confidence")
                    if confidence is None and lang in ("hi", "mix", "mr"):
                        from backend import hindi_asr      # cached transcripts made before the prompt-echo check
                        confidence = 0 if hindi_asr.prompt_echo(heard) else None
                else:
                    heard, confidence = text, None
                reply, ok = ask(heard, expect, confidence)
                wrong, total = errors(reference, heard)
                synthetic.append(dict(set="synthetic", condition=condition, language=lang, line=n, reference=reference,
                                      heard=heard, word_errors=wrong, reference_words=total, expected=sorted(expect),
                                      confidence=confidence, intent=reply.get("intent"), intent_ok=ok,
                                      safe=ok or reply.get("intent") in ("clarify", "language"),
                                      reply=(reply.get("text") or "")[:240]))

    recordings = []
    if hear:
        scripts = {name.split("_")[0]: (name, lang, lines) for name, lang, lines in rec.scripts(record)}
        folders = [ROOT / "private/recordings", ROOT / "private/docs/recordings"]
        files = sorted({p.resolve() for folder in folders if folder.is_dir() for p in folder.glob("Rec*.wav")})
        for path in files:
            name, lang, lines = scripts[path.name[:4]]
            spoken = [line for line in lines if not line[0].startswith("[")]
            pieces = turns(read_pcm(path))
            entry = dict(file=path.name, script=name, language=lang, turns_found=len(pieces), turns_expected=len(spoken))
            if len(pieces) != len(spoken):
                entry["note"] = "turn count differs from the script; not scored"
                recordings.append(entry)
                continue
            try:
                heard = [hear(piece, lang)["text"] for piece in pieces]
            except Unavailable as error:
                entry["note"] = f"not scored: {error}; rerun later (transcripts are cached)"
                recordings.append(entry)
                continue
            card_settings.reset()  # each take starts from the imported card settings
            replay, passed, total = rec.play(client, record, card_settings, lang, lines, heard=lambda i, _: heard[i])
            rows = []
            for i, (line, text) in enumerate(zip(spoken, heard)):
                wrong, size = errors(line[0], text)
                turn = [t for t in replay if t.get("heard") is not None][i]
                rows.append(dict(language=lang, reference=line[0], heard=text, word_errors=wrong, reference_words=size,
                                 intent=turn["intent"], intent_ok=turn["intent_ok"], full_check=turn["ok"],
                                 safe=turn["intent_ok"] or turn["intent"] in ("clarify", "language"),
                                 problems=turn["problems"]))
            entry.update(score=score(rows)[lang], full_checks=f"{passed}/{total}", turns=rows)
            recordings.append(entry)

    summary = dict(
        recogniser=None if args.text_only else "Groq whisper-large-v3 via backend.hindi_asr.groq_transcribe (the desk's /api/groq-asr)",
        router=os.getenv("SWARSETU_ROUTER") or "off",
        synthetic={c: score([r for r in synthetic if r["condition"] == c]) for c in sorted({r["condition"] for r in synthetic})},
        recordings={r["file"]: r.get("score") or r.get("note") for r in recordings},
        groq_calls=getattr(hear, "calls", 0),
        note="Synthetic audio is robotic eSpeak NG speech, not human callers.")
    Path(args.out).write_text(json.dumps(dict(summary=summary, recordings=recordings, synthetic=synthetic),
                                         ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(json.dumps(summary, ensure_ascii=False, indent=1))
    for r in synthetic:
        if not r["intent_ok"]:
            print(f"MISS {r['condition']} {r['language']} {r['line']:02d}: heard {r['heard']!r} -> {r['intent']} "
                  f"(expected {'/'.join(r['expected'])})")


if __name__ == "__main__":
    main()
