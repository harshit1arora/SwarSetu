"""Optional offline synthetic audio benchmark. Requires espeakng-loader, Whisper base, torch and scipy."""

import ctypes as c
import json
import sys
import time
from pathlib import Path
import espeakng_loader as es
import numpy as np
import torch
import whisper
from scipy.signal import resample_poly

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from tests.test_judge import JudgeJourney


def run(all_languages=False):
    t = JudgeJourney()
    t.setUp()
    try:
        engine = c.CDLL(str(es.get_library_path()))
        hz = engine.espeak_Initialize(
            2, 0, str(Path(es.get_data_path()).parent).encode(), 0
        )
        parts = []
        first_output = []

        @c.CFUNCTYPE(c.c_int, c.POINTER(c.c_short), c.c_int, c.c_void_p)
        def collect(samples, n, events):
            if samples and n and not first_output:
                first_output.append(time.perf_counter())
            if samples and n:
                parts.append(np.ctypeslib.as_array(samples, shape=(n,)).copy())
            return 0

        engine.espeak_SetSynthCallback(collect)
        torch.set_num_threads(4)
        asr = whisper.load_model("base", device="cpu")
        rng = np.random.default_rng(42)
        results = []
        bank_cases = json.loads(
            (ROOT / "judge/audio_holdout.json").read_text(encoding="utf-8-sig")
        )
        if all_languages:
            topics, *questions = [
                line.split("|")
                for line in (ROOT / "evaluation/account_followups.psv")
                .read_text(encoding="utf8")
                .splitlines()
            ]
            header, *examples = [
                line.split("|")
                for line in (ROOT / "evaluation/phrases.psv")
                .read_text(encoding="utf8")
                .splitlines()
            ]
            openers = {r[0]: r for r in examples}
            import os

            os.environ["SWARSETU_DATA_MODE"] = "sandbox"
            bank_cases = {
                lang: list(zip(qs, topics[1:], ["", "₹", "8751", ""]))
                for lang, *qs in questions
            }
        for lang, cases in bank_cases.items():
            voice = "hi" if lang == "mix" else lang
            if (
                voice not in whisper.tokenizer.LANGUAGES
                or engine.espeak_SetVoiceByName(voice.encode()) != 0
            ):
                for q, intent, fact in cases:
                    results.append(
                        dict(
                            lang=lang,
                            prompt=q,
                            expected=intent,
                            completed=False,
                            actual="unavailable",
                        )
                    )
                continue
            for i, (q, intent, fact) in enumerate(cases):
                parts.clear()
                raw = q.encode() + b"\0"
                engine.espeak_Synth(raw, len(raw), 0, 1, 0, 1, None, None)
                pcm = resample_poly(
                    np.concatenate(parts).astype("float32") / 32768, 16000, hz
                )
                if i == 1 and not all_languages:
                    pcm += rng.normal(
                        0, float(np.sqrt(np.mean(pcm**2))) / 8, len(pcm)
                    ).astype("float32")
                cid = t.api("start", lang=lang)["call"]
                if all_languages:
                    t.api("turn", call=cid, text=openers[lang][header.index(intent)])
                start = time.perf_counter()
                heard = asr.transcribe(
                    pcm,
                    language=voice,
                    fp16=False,
                    temperature=0,
                    condition_on_previous_text=False,
                    sample_len=36,
                )["text"].strip()
                decoded = time.perf_counter()
                res = (
                    t.api("turn", call=cid, text=heard)
                    if heard
                    else {"intent": "no speech", "text": ""}
                )
                replied = time.perf_counter()
                # Time to first available synthesized output buffer (no sound device in this benchmark).
                encoded = res["text"].encode() + b"\0"
                first_output.clear()
                if res["text"]:
                    engine.espeak_Synth(encoded, len(encoded), 0, 1, 0, 1, None, None)
                first_ms = (
                    round((first_output[0] - start) * 1000) if first_output else None
                )
                results.append(
                    dict(
                        first_reply_pcm_ms=first_ms,
                        channel="synthetic local replay",
                        lang=lang,
                        noise="white, 18 dB SNR"
                        if i == 1 and not all_languages
                        else "clean",
                        prompt=q,
                        transcript=heard,
                        expected=intent,
                        expected_fact=fact,
                        actual=res.get("intent"),
                        reply=res["text"],
                        completed=res.get("intent") == intent and fact in res["text"],
                        decode_ms=round((decoded - start) * 1000),
                        http_ms=round((replied - decoded) * 1000),
                    )
                )
        (
            ROOT
            / "judge"
            / ("regional_audio_results.json" if all_languages else "audio_results.json")
        ).write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding="utf8")
    finally:
        t.doCleanups()


if __name__ == "__main__":
    run("--all-languages" in sys.argv)
