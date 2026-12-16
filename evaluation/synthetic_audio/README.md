# Synthetic test audio

SYNTHETIC: robotic eSpeak NG speech, not human callers. 10 caller lines x 4 languages (en, hi, mix, mr), 16 kHz mono. Text and expected intents are in tools/speech_eval.py (LINES). Noisy variants (white noise, 10 dB SNR, fixed seed) are made at run time. Regenerate with `python tools/speech_eval.py --synthesize` after `npm install --prefix tools/tts`.
