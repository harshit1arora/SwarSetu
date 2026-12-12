"""Paired offline ASR comparison using identical synthetic questions (no microphone required)."""

import ctypes as c
import json, sys, os, time
from pathlib import Path
import numpy as np
from scipy.signal import resample_poly
import espeakng_loader as es
import torch, whisper

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from tests.test_judge import JudgeJourney

CASES = [
    ("hi", "अगली किस्त की तारीख क्या है", "loan"),
    ("hi", "मेरी बचत की शेष राशि बताइए", "balance"),
    ("hi", "मुझे प्रतिनिधि से बात करनी है अभी", "handoff"),
    ("hi", "मेरा कार्ड अस्थायी रूप से ब्लॉक कीजिए", "clarify"),
    ("mix", "मेरा लोन कितना बाकी है", "loan"),
    ("mix", "मेरी नेक्स्ट ई एम आई कब ड्यू है", "loan"),
    ("mix", "मेरा वैल्यू कार्ड टेम्पररी ब्लॉक कर दो", "approval"),
    ("mix", "मेरा डिजिटल अकाउंट बैलेंस चेक करो", "balance"),
]


def main():
    t = JudgeJourney()
    t.setUp()
    try:
        lib = c.CDLL(str(es.get_library_path()))
        hz = lib.espeak_Initialize(
            2, 0, str(Path(es.get_data_path()).parent).encode(), 0
        )
        parts = []

        @c.CFUNCTYPE(c.c_int, c.POINTER(c.c_short), c.c_int, c.c_void_p)
        def cb(w, n, ev):
            if w and n:
                parts.append(np.ctypeslib.as_array(w, shape=(n,)).copy())
            return 0

        lib.espeak_SetSynthCallback(cb)
        assert lib.espeak_SetVoiceByName(b"hi") == 0
        torch.set_num_threads(4)
        model = whisper.load_model("base", device="cpu")
        results = []
        for lang, q, want in CASES:
            parts.clear()
            raw = q.encode() + b"\0"
            lib.espeak_Synth(raw, len(raw), 0, 1, 0, 1, None, None)
            pcm = resample_poly(
                np.concatenate(parts).astype("float32") / 32768, 16000, hz
            )
            cid = t.api("start", lang=lang)["call"]
            if want == "balance":
                t.api("turn", call=cid, text="Digital balance")
            text = model.transcribe(
                pcm,
                language="hi",
                temperature=0,
                fp16=False,
                sample_len=36,
                condition_on_previous_text=False,
            )["text"].strip()
            out = t.api("turn", call=cid, text=text)
            clip = ROOT.parent / ("trial-" + str(len(results)) + ".pcm")
            clip.write_bytes((pcm.clip(-1, 1) * 32767).astype("<i2").tobytes())
            results.append(
                dict(
                    language=lang,
                    spoken=q,
                    expected=want,
                    before_text=text,
                    before_intent=out.get("intent"),
                    before_reply=out["text"],
                )
            )
            (ROOT / "judge/hi_mix_asr_results.json").write_text(
                json.dumps(results, ensure_ascii=False, indent=2), encoding="utf8"
            )
    finally:
        t.doCleanups()


if __name__ == "__main__":
    main()
