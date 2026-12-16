"""Local voice routing check. One 16 kHz mono PCM WAV per language, named hi.wav etc.
Run python -m evaluation.voice_balance <directory> --recognize only with a speech budget.
Without --recognize only the intended question text is tested. Uses sample customer 3.
"""
import argparse
import json
from pathlib import Path
from time import perf_counter
import wave

import requests


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path, nargs="?")
    parser.add_argument("--port", type=int, default=9180)
    parser.add_argument("--recognize", action="store_true")
    args = parser.parse_args()
    questions = json.loads(Path(__file__).with_name("voice_balance_prompts.json").read_text("utf8"))
    audio = {}
    if args.recognize:
        if not args.directory:
            parser.error("Provide the recording directory")
        for lang in questions:
            with wave.open(str(args.directory / (lang + ".wav"))) as wav:
                if wav.getparams()[:3] != (1, 2, 16000) or not 0 < wav.getnframes() <= 480000:
                    parser.error(f"Invalid recording for {lang}")
                audio[lang] = wav.readframes(wav.getnframes())
    base = f"http://127.0.0.1:{args.port}"
    with requests.Session() as client:
        client.trust_env = False
        client.headers.update(Origin=base)

        def post(path, **kwargs):
            response = client.post(base + "/api/" + path, timeout=25, allow_redirects=False, **kwargs)
            response.raise_for_status()
            return response.json()

        post("sample/login", json={"slot": 3})
        passed = 0
        for lang, prompt in questions.items():
            elapsed = None
            if args.recognize:
                start = perf_counter()
                result = post("voice/recognize?lang=" + lang, data=audio[lang],
                              headers={"Content-Type": "application/octet-stream"})
                elapsed = round((perf_counter() - start) * 1000)
                prompt = result.get("text", "").strip()
                if not prompt:
                    print(lang, "empty transcript")
                    continue
            call = post("start", json={"lang":lang})["call"]
            try:
                reply = post("turn", json={"lang":lang, "text":prompt, "call":call})
                correct = reply["intent"] == "clarify" and all(d in reply["text"] for d in ("2984", "0161"))
                passed += int(correct)
                print(lang, "expected choice" if correct else "miss", "ASR ms", elapsed)
            finally:
                post("end", json={"call":call})
        print("Audio" if args.recognize else "Text", passed, "/", len(questions))
        return int(passed != len(questions))


if __name__ == "__main__":
    raise SystemExit(main())
