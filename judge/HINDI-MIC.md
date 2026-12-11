# Hindi and Hinglish localhost mic trial

The local speech option uses the small Hindi Vosk acoustic model and an unrestricted vocabulary decoder. It returns a transcript, including possible errors, to the existing authenticated turn endpoint. Loan and product aliases cover Devanagari and romanized banking terms. Sensitive operations still require explicit, separate wallet approval.

## Start the local build

Install `vosk==0.3.45` in addition to the existing project dependencies. Download [Vosk Hindi small model](https://alphacephei.com/vosk/models/vosk-model-small-hi-0.22.zip), verify SHA-256 `7c50a10866889f0ac21d912c20537a055a597ed09fc1d3e5bcd798f9f0017e48`, then extract it outside the repository. Set `SWARSETU_HINDI_ASR_DIR` to the directory that contains `am/final.mdl`. Start the fixture desk with `python judge_demo.py --db PATH-TO-fixture.sqlite3 --mode fixture serve --port 8805`. Use the paired practice account described in DEMO.md. The feature requires a secure browser context (localhost qualifies), AudioWorklet support and microphone permission. Azure credentials are optional. Audio is submitted as 16 kHz mono PCM to the signed-in local server and discarded after recognition.

## Paired speech benchmark

Run `python tools/bench_hi_mix.py` using the offline speech benchmark dependencies, then run `python tools/score_hi_mix.py` against the fixture server on port 8805 with `JUDGE_USER` and `JUDGE_PASSWORD` set to a local login paired to fixture customer 0001. The baseline uses the same eight synthetic eSpeak Hindi clips and Whisper base as the previous offline harness. The candidate uses the local HTTP Vosk endpoint. Each turn starts a fresh chat. Both balance trials have Digital account context. Eight local PCM files generated under the checkout's parent directory enable exact paired replay. The baseline and candidate judge outputs, transcripts and word edit counts are in hi_mix_asr_results.json.

| Selected language | Correct banking response before → after | Word error rate before → after |
|---|---|---|
| Hindi | 0/4 → 3/4 | 100.0% → 38.5% |
| Hinglish | 0/4 → 2/4 | 103.8% → 53.8% |

Word error rate uses word insertions, deletions and substitutions over the number of reference words. An unrelated clarification does not count as a correct card-selection prompt. The two card requests remained unresolved and produced clarification, without approval or mutation. The results characterize this small synthetic sample and local recognizers. They do not measure Google/Azure recognition or a human Android call.

## Android rehearsal

On the host, connect the phone by USB and authorize USB debugging. Run `./tools/android-local.ps1` to forward only port 8805 to the host's loopback server and open the desk on the phone. Sign in and select Hindi or Hinglish. Press Start call once, allow microphone access, and speak in your own words.

1. Ask when your next EMI is due and how many instalments remain. Fixture customer 0001 has eight instalments remaining and a due date of 12 January 2027.
2. Ask to temporarily block a debit card. If asked which one, say the account type. Check both the transcript and the masked identifier. Digital ends in 4101 and Value ends in 4102.
3. Try correcting the selection before approval. Open the wallet, review the temporary operation and the corrected masked digits, then approve. A receipt should appear only after the wallet confirms success.
4. Return to the desk to hear the outcome, end the call and reopen the transcript. For an incorrect transcript or wrong card, cancel the request in the wallet and record the failure.

## Phone recognition and the two unresolved card requests

Dialled speech goes to Twilio Gather. The application requests hi-IN for both Hindi and Hinglish and leaves the underlying recognizer/model selection to Twilio. Spoken output requests Polly.Aditi. The Vosk endpoint receives browser PCM only. The dialled path now supplies Hindi banking phrase hints. Their acoustic effect needs carrier trials. [Gather configuration](https://www.twilio.com/docs/voice/twiml/gather#hints)

The historical Hindi decoder produced “मेरा रास्ता रूप से थी” (confidence 0.80), losing the card, action and duration. Hinglish produced “मेरा वैल्यू था” (0.44), retaining only the account label. These failures originated in recognition before selection or approval. Both transcripts are now regression inputs: they must clarify and leave the call idle. Inferring a block from either would be unsafe. Fresh real-speaker recovery and pronunciation remain open.
