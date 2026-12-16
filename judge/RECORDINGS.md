# Sample recordings

## What is available

The brief names three sample recordings: Rec1 (Hindi), Rec2_Eng (English) and Rec3_Eng_Hin (Hinglish). The team's scripts for them are in `private/docs/Sample-Recordings-Scripts.pdf`.

The private folder holds only three takes of Rec2_Eng, all made with text-to-speech:

| File | Format | Length |
|---|---|---|
| `Rec2_Eng_TTS_female.wav` | 16 kHz mono, 16-bit | 57 s |
| `Rec2_Eng_TTS_female_noisy.wav` | 16 kHz mono, 16-bit | 57 s |
| `Rec2_Eng_TTS_male.wav` | 16 kHz mono, 16-bit | 57 s |

**Rec1 and Rec3_Eng_Hin are not in the repository or `private/`** (there is no `private/recordings/` folder). No human-voice recording of any script is available.

## Speech recognition with Groq Whisper (16 December 2026)

**Rec1 (Hindi) and Rec3_Eng_Hin (Hinglish) are not available**: neither is in `private/recordings/` (which does not
exist) nor anywhere else in the repository or `private/`. Only the three Rec2_Eng takes could be tested.

`tools/speech_eval.py` splits each take into caller turns at pauses (all three takes give exactly the script's 7 spoken
caller lines), transcribes each turn with the desk's own Groq call (`backend.hindi_asr.groq_transcribe`,
whisper-large-v3), then replays the transcripts through `/api/turn` with the same checks as the text replay below,
including the wallet approvals.

| Take | Word accuracy | Intent | Full checks (intent + facts) | Wrong answers |
|---|---|---|---|---|
| Female | 100% | 7/7 | 8/8 | 0 |
| Female, noisy | 98% | 7/7 | 8/8 | 0 |
| Male | not scored | | | |

The male take was not scored: Groq's free tier allows 100 transcriptions a day, and the quota ran out on its last two
turns. Rerun `python tools/speech_eval.py` later; transcripts are cached, so only those two calls are made.

The one word error in the noisy take is "Hi, UMM" for "Hi, umm". Each take starts from the imported card settings
(`card_settings.reset()`), because the takes share one customer.

| Take | Script line | Heard | Intent | Correct |
|---|---|---|---|---|
| female | Hi, umm, I wanted to ask, do you have a savings account with zero balance? | Hi, UMM, I wanted to ask, do you have a savings account with zero balance? | recommendation | yes |
| female | Okay. And what's my balance? | Okay. And what's my balance? | clarify | yes |
| female | The Platinum one. | The Platinum One | balance | yes |
| female | Also, can you turn off ATM on my card, no wait, sorry, I mean turn ON online payments. | Also, can you turn off ATM on my card? No wait, sorry, I mean turn on online payments. | confirm | yes |
| female | Yes, go ahead. | Yes, go ahead. | approval | yes |
| female | Sorry, one more thing, when is my credit card bill due? | Sorry, one more thing, when is my credit card bill due? | credit | yes |
| female | That's all, thanks. | That's all, thanks. | close | yes |
| female_noisy | Hi, umm, I wanted to ask, do you have a savings account with zero balance? | Hi, UMM. I wanted to ask, do you have a savings account with zero balance? | recommendation | yes |
| female_noisy | Okay. And what's my balance? | And what's my balance? | clarify | yes |
| female_noisy | The Platinum one. | the Platinum One. | balance | yes |
| female_noisy | Also, can you turn off ATM on my card, no wait, sorry, I mean turn ON online payments. | Also, can you turn off ATM on my card? No wait, sorry, I mean turn on online payments. | confirm | yes |
| female_noisy | Yes, go ahead. | Yes, go ahead. | approval | yes |
| female_noisy | Sorry, one more thing, when is my credit card bill due? | Sorry, one more thing. When is my credit card bill due? | credit | yes |
| female_noisy | That's all, thanks. | That's all. Thanks. | close | yes |

These takes are text-to-speech, not human callers. Synthetic Hindi, Hinglish and Marathi audio is reported in
[heldout-benchmark.md](heldout-benchmark.md#speech-recognition-groq-whisper-16-december-2026).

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

**Result: 21/21 checked steps pass** (19 caller lines plus 2 wallet approvals; keypad lines are not scored). Each wallet approval also checks that, before the MPIN, the request is not succeeded and the card is unchanged, and that after the MPIN it is succeeded with the receipt and the card has changed.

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

- Human accents, real background noise, barge-in timing and voice latency are untested; only text-to-speech takes and synthetic audio were run through speech recognition.
- No recording of a human voice exists in the repository.
- Text replay checks only the dialogue and the banking outcomes.
