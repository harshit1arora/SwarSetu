# Local benchmark · 11 December 2026

**Build** Local working tree based on `dd879ad` on `feature/multilingual-agent-followups`. The local judge changes have not been pushed. **Data** Practice fixture v1, two fictional customers, three savings accounts and two transactions. The exact fixture hash is in [HTTP results](http_results.json). All measurements below used Windows, Python 3.13 and local SQLite.

| Evaluation | Scope | Observed result |
|---|---|---|
| Baseline | `python -m unittest discover` with the cached pinned MiniLM model | 27 tests passed before the judge changes. |
| Regression and safety | Same discovery command, including new fixture tests | 36 tests passed. Includes unpaired and cross-owner requests, low-confidence and interim speech, wrong card, stale approval, concurrent approvals, expiry, decline, retry, duplicate receipt, storage rollback and sensitive-text suppression. |
| Multilingual text follow-ups | Four contextual details in each of the 13 existing languages and the same turns without context | 52/52 contextual cases and 52/52 ambiguity checks passed in the sandbox regression. This measures authored text. |
| New judge text holdout | 8 English/Hindi/Hinglish turns over authenticated localhost HTTP | 8/8 expected routes and fact checks. Seven completed a lookup or case creation. One appropriately clarified an unsupported request. |
| Concurrent callers | 24 independent sessions across two owners, four workers, different balances | 0 wrong balances and 0 cross-customer results. Turn HTTP p50 38.59 ms, p95 99.60 ms; instrumented backend p50 3.80 ms, p95 8.89 ms. SQLite, local network and synthetic records only. |
| Card contention | Two conversations approved incompatible operations on the same card | Exactly one committed receipt. Repeating the winning approval returned that receipt. A deliberately failed audit insert rolled back the accompanying card change. |
| Signed telephony | Local Flask webhook transport, signed Twilio-style callbacks, simulated verification | Paired Hinglish call completed EMI lookup and created a case. Standalone simulated call selected Hinglish, entered OTP and MPIN in keypad prompts, reviewed an ATM change, re-authorized it and applied it once across callback replay. No SMS or carrier calls were placed. |
| Browser | Actual Edge page at a 390 × 844 viewport, deterministic recognition events and playback stand-in | Signup, interruption, interim suppression, final EMI answer, correction from 4101 to 4102, separated approval, receipt, simulated operator handoff and call end passed. This trial did not use an Android device or acoustically measure barge-in. |
| End of synthetic caller audio to first synthesized reply buffer | Nine offline clips, three each in English/Hindi/Hinglish. Each language included one clip with generated white background noise at about 18 dB SNR. eSpeak NG caller voice, Whisper base CPU, real local API, eSpeak NG output. | English 3/3 tasks completed. Hindi 0/3 and Hinglish 0/3; all six asked for clarification after incorrect transcription. p50 3,787 ms and nearest-rank p95 4,653 ms to first PCM. Decoder p50 3,763 ms. Speaker playback and human-perceived delay were not measured. |
| Broader regional synthetic replay | Four spoken follow-ups per language using the existing 13-language text benchmark and typed topic openers; bounded local CPU decoding | On the first run, 4 correct, 42 clarifications, one incorrect delivery answer, one empty transcript and four unavailable Odia trials. The incorrect route was “Isko Kahan Reset Karan please” following PIN help. After a Hinglish normalization fix, same-transcript replay gave **5 correct, 42 clarifications, one empty and four unavailable**. That correction is measured on the same sample; it is not an independent improvement estimate. |
| Public static requests | Same 50 sequential local Flask `GET /style.css` requests before and after excluding this public asset from DB-backed rate limits | 50 → 0 database budget hits. p50 17.26 → 2.51 ms, p95 25.09 → 3.33 ms. Authentication, banking APIs and speech endpoints retain their budgets. |
| Real providers | PSTN, paid speech, real SMS, live Claude and human speakers | No configured provider credentials in the test process. Completion and latency on these channels remain unmeasured. |

See the [nine audio trial records](audio_results.json) and [regional trial records](regional_audio_results.json) for prompts, recognized transcripts, expected facts and actual outputs. An abstention protects the caller but does not count as a successful banking journey. The samples are too small to establish accent robustness, field accuracy or concurrent-call capacity.

## Cost sensitivity

The offline fixture harness makes zero billed telephony, STT, TTS or model requests. Its local compute cost was not metered. For planning, suppose a three-minute call incurs a combined carrier/speech cost of USD 0.02 per minute, an additional USD 0.01 per attempt for compute and model calls, and 70% of attempts complete. Under these illustrative assumptions, cost per completed call is (3 × 0.02 + 0.01) / 0.70 = **USD 0.10**. Replace all three inputs with measured invoices and completion counts before using this for budgeting.

## Release checks still requiring external inputs

- Signed callback tests can run without external services. A real dial-in requires a configured number, public callback endpoint and registered synthetic caller. Measure network delay, MPIN recovery, audio interruption and language switching with human speakers.
- Test real Hindi and Hinglish callers, plus regional browser callers, on the target Android device. Record consented prompts, recognition, task outcome and time to first audible reply. The offline synthetic scores do not establish Azure, browser or PSTN performance.
- The organizer files are deferred. Reconcile dates, balances, fees and all product qualifications against those originals when they arrive.
- Provider comparison, Postgres load and hosted CI remain unverified. The local runs provide no production capacity estimate.


## Acceptance build after 1cd9489

The reviewed commit and local baseline are both `1cd9489`. Its hosted [regression run passed](https://github.com/harshit1arora/AUreka-2026---AU-Bank/actions/runs/48815744444). The subsequent changes described here were exercised locally on Windows, Python 3.13 and SQLite. The baseline passed 37 tests. Historical audio and HTTP figures above refer to their original builds and channels.

The extended signed-webhook test pairs a fixture caller, supplies a final Hinglish EMI transcript and checks the independently specified spoken date (12 जनवरी 2027) and remaining count (8). The caller requests Digital, corrects to Value, and approves in the separate wallet. A direct database read checks both cards before the operator case is created. The separate standalone test exercises simulated keypad reauthorization. Neither replay includes carrier recognition or speaker playback.

| Live channel | Actual attempts | Completions | Speakers | End of speech to audible reply samples |
|---|---:|---:|---:|---:|
| Hindi inbound | 0 | 0 | 0 | 0 |
| Hinglish inbound | 0 | 0 | 0 | 0 |
| English inbound smoke | 0 | 0 | 0 | 0 |

Completion rates and live safety rates are unmeasured. The acceptance target is 5/6 in each of Hindi and Hinglish, 10/12 overall, every completed answer source-checked and zero unauthorized changes or disclosures. Record every attempt including call setup failures. Report reruns separately.

The updated working tree passed 40 discovery tests (51.814 seconds), including the generated XLSX import, both historical failed card transcripts, separate channel-toggle state reads, signed callbacks, same-card contention and audit rollback. A fresh mobile-sized Edge run passed signup, interim interruption, final EMI turn, corrected-card approval, receipt, operator case and call end using injected speech events. The generated workbook checked formatted leading zeroes, zero versus missing balance, an Excel date, a linked transaction with sheet/row provenance and an identical reimport after a card change. It contains two constructed customer rows and one transaction. The official-file reconciliation and human call ledger remain empty.

## Stand-in workbook and signed phone acceptance

The local changes were tested against base `1ce5c4f`. Original XLSX SHA-256: `e51d12c67900e4bb55b83612ddf16b221638423d690dd29862350a1d926b012f`. The import committed 100 customer rows, 157 accounts and 1,742 linked transactions. Zero rejected rows, duplicate customer/account/transaction identifiers or unlinked transactions. The script preserves the text identifiers and Excel dates. Customer_Master row 2 independently yields **15 January 2027 and 150 instalments**. Zero customers have two linked debit cards. Additional savings accounts carry no additional card identifiers.

The authenticated loopback desk and signed Twilio callback rehearsal checked one combined Hinglish request and a Hindi date question followed by the instalment-count question. Phone TwiML included both the spoken-format date and count. The signed callbacks supplied final transcripts; this observed the text sent to Polly.Aditi, not its carrier audio. An initial test harness origin mismatch caused HTTP 403 before the phone test. The rerun used the correct loopback origin. Reimport of the identical snapshot after approval retained the active receipt and temporary block. The two-card control regression uses the original practice fixture: cancellation left both cards active and zero receipts; approval left A active, B temporarily blocked and one receipt. With the actual rehearsal workbook a request for a second card invalidates the pending request and reports that no other linked card exists.

Live six-call ledger: Hindi 0 completions / 0 attempts; Hinglish 0 / 0. Audible latency n=0. Twilio Gather requests hi-IN for both languages; provider-side recognizer selection is automatic. Browser Vosk does not receive dialled audio. Pending inputs: authorized HTTPS phone configuration and enrolled consenting callers, plus a two-card rehearsal record for calls 3–6.
