# Sample recordings

## What is available

The brief names three sample recordings: Rec1 (Hindi), Rec2_Eng (English) and Rec3_Eng_Hin (Hinglish). The team's scripts for them are in `private/docs/Sample-Recordings-Scripts.pdf`.

The private folder holds only three takes of Rec2_Eng, all made with text-to-speech:

| File | Format | Length |
|---|---|---|
| `Rec2_Eng_TTS_female.wav` | 16 kHz mono, 16-bit | 57 s |
| `Rec2_Eng_TTS_female_noisy.wav` | 16 kHz mono, 16-bit | 57 s |
| `Rec2_Eng_TTS_male.wav` | 16 kHz mono, 16-bit | 57 s |

**Rec1 and Rec3_Eng_Hin are not in the repository or `private/`.** No human-voice recording of any script is available.

## Speech recognition: not run (16 December 2026)

The speech pipeline could not be run on these files in the review environment:

- **No cloud keys.** There is no `.env`; only `.env.example` exists. Without them the Groq (Whisper) and Sarvam recognisers are off.
- **No local model.** The offline Hindi recogniser needs a Vosk model (see `HINDI-MIC.md`), and none is present. Installing an offline Whisper recogniser worked, but downloading its model was refused by the network allowlist.

So there is **no word-error or intent score from audio** in this run. To produce one on a machine with the keys:

1. Set `GROQ_API_KEY` and `SWARSETU_GROQ_SPEECH=1`, or set `SWARSETU_HINDI_ASR_DIR` to a Vosk model.
2. Start the desk (`python -m flask --app app run --port 8805`).
3. Play each WAV into the desk microphone, or post it to the speech endpoint.
4. Compare the transcript with the script and the reply with the expected column below.

## Text replay of the three scripts (run)

`tools/recording_scripts.py` sends each script's caller lines, as written, through `/api/turn`. It uses the scripts' customer, Anil Mehta (CIF92536111), with language auto-detect on. Expected values are read from the stand-in workbook at run time.

The "[Enter OTP and MPIN on the keypad]" lines are handled as follows:

- **Verification:** the caller is already signed in, which is the simulated verification.
- **Card changes:** each change is approved in the wallet with the MPIN, as the keypad step would do.

Results are in `judge/recording_results.json`.

```powershell
$env:SWARSETU_STANDIN_XLSX = "private\standin\Inbound_Voice_Agent_Dummy_Data_STANDIN.xlsx"
python tools/recording_scripts.py
```

**Result: 21/21 checked steps pass** (19 caller lines plus 2 wallet approvals; keypad lines are not scored).

| Call | Checks | What the agent did |
|---|---|---|
| Rec1 (Hindi) | 6/6 | Switched to Hindi on "नमस्ते, मुझे हिंदी में बात करनी है". Gave the FD (₹9,05,000, 7.25%, 23 सितंबर 2029), then a labelled maturity estimate for "उससे कितना मिलेगा". Gave the senior FD rate from the rates sheet (7.90%). Closed with a summary. |
| Rec2_Eng | 8/8 | Recommended zero-balance accounts with the profile caveat. Asked which of the three accounts; gave the Platinum ••9650 balance ₹6,90,548.94. Read back "turn ON online payments" for card 8853, not ATM. Sent it to the wallet only after "Yes, go ahead", and the wallet approval returned a receipt. Gave the credit card due date. Closed with a summary that includes the completed card change. |
| Rec3_Eng_Hin | 7/7 | Asked temporary or permanent, then confirmed a permanent block of 8853 and sent it to the wallet after "Haan, confirm"; the approval returned a receipt. Gave the EMI (₹4,750, 7 January 2027, 60 left). Treated "galat payment … 2000 ka" as a ₹2,000 amount, listed the nearest debits and offered a dispute. Transferred the frustrated "kab se bol raha hoon, kisi insaan se baat karao" to the Disputes team with an apology. |

**Fixed while doing this.** Four defects showed up in the replay and are fixed, with tests in `tests/test_brief_sweep.py`:

1. A greeting and a language request in one sentence ("नमस्ते, मुझे हिंदी में बात करनी है") was not taken as a language request.
2. "Haan, confirm" was not taken as consent.
3. "kab se bol raha hoon" was not recognised as frustration.
4. A person requested right after a dispute went to the topic team, not Disputes.

**Differences from the script's expected column**

- **Credit card due date.** The script expects 28 Dec 2026. The current stand-in workbook has 27 January 2027 for this customer, and the agent says that. The replay checks the workbook.
- **Card changes.** The script expects "online payments are now on" after the yes. The agent instead sends the change to the wallet and says nothing changes until it is approved with the MPIN. It never claims success before the wallet outcome. The receipt comes from the wallet approval.
- **Barge-in (Rec2 line 7).** Barge-in is an audio behaviour. In a text replay the line is simply the next turn.

## Limitations

- Accents, background noise, barge-in timing and voice latency are untested.
- No recording of a human voice exists in the repository.
- Text replay checks only the dialogue and the banking outcomes.
