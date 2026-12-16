# Challenge coverage

## UC3 brief, bullet by bullet (16 December 2026)

Every bullet of Tasks 1–6 and every step of the minimum MVP journey, with the code that implements it and the tests that check it.

**Status key**
- **Covered:** an automated test checks the behaviour; all tests pass (`python -m unittest discover -s tests -t .`).
- **Partial:** part of the bullet needs live audio, a carrier, keys or deployment, so a local test cannot check it.

**Languages.** Unless a row says otherwise, the conversation behaviours are tested in English, Hindi, Hinglish and Marathi. The main suites for that are `tests/test_brief_sweep.py` and `tests/test_live_audit.py`.

### Task 1: real-time voice pipeline

| Bullet | Code | Tests | Status |
|---|---|---|---|
| Accept an inbound call and establish the caller's language | `inbound.py` (signed webhook), `language.py` (detection, sticky language, note only on a switch), `conversation.switch` ("नमस्ते, मुझे हिंदी में बात करनी है") | `test_inbound`, `test_voice_providers`, `test_language`, `test_live_audit` (language note, sticky Marathi), `test_brief_sweep` (greeting + language request) | Covered for text and the simulated webhook. A real carrier call is not tested. |
| Speech to text in English, Hindi, Hinglish and code-mixed speech, with accents and noise | `cloud_speech.py`, `hindi_asr.py` (Groq Whisper or local Vosk), `cloud-voice.js` | `test_voice_providers`, `test_local_speech` (mocked providers) | **Partial.** No recogniser could run in the review environment (no keys; model download blocked). See `RECORDINGS.md`. Earlier synthetic-audio results are in `HINDI-MIC.md`. |
| Natural voice that does not imitate a person | `neural_voice.py`, `voices/`, `speak.py` (spoken amounts and dates) | `test_voices`, `test_conversation_quality` (spoken forms) | **Partial.** Naturalness needs human listening. |
| Turn-taking, barge-in and mid-sentence corrections with little delay | `app.js`, `cloud-voice.js` (barge-in, endpointing); `judge_bank.handle` corrections in all four languages, which keep the on/off direction and the named card | `test_brief_sweep` (corrections), `test_live_audit` (corrections), `test_conversation_quality`; `tests/*.cjs` browser harness (run on headless Chromium, 16 December 2026: 12 pass, see below); `tools/latency_bench.py` | Corrections are covered, including "the other card" during a read-back. **Barge-in is covered in simulation**: `voice-stream.test.cjs` (sustained speech interrupts playback, a brief spike does not), `voice_endpoint.cjs` (resumed speech invalidates a stale result), `judge-browser.cjs` (interim speech never dispatches a turn). It has not been measured acoustically with a real microphone. |

### Task 2: conversation understanding and dialogue management

| Bullet | Code | Tests | Status |
|---|---|---|---|
| Intent and entities from incomplete or corrected speech; context across turns ("how much will I receive from it?") | `judge_bank.handle`, `meaning.py`, `slots.py`, `marathi.py` (rules first), `judge_router` (optional fallback) | `test_call_journeys` 07–12, `test_live_audit` (FD estimate after the offer), `test_brief_sweep` ("not that, FD"), held-out benchmark 60/60 | Covered |
| Ask instead of guessing which account or card | Account and card clarification in `judge_bank`, `card_dialog` | `test_call_journeys` 07, `test_live_audit` (Marathi which-account), `test_brief_sweep` (a specific question is not a failed turn) | Covered |
| Fallback for low confidence and unavailable services | Low-confidence clarify (`chats.dispatch`); spoken fallback for any failed turn (`server.turn_fallback`); model outage falls back to rules; two failed turns in a row transfer | `test_judge` (uncertain speech), `test_brief_sweep` (two low-confidence turns, two failed turns), `test_live_audit` (exception fallback), `test_llm_controls` (model outage), `test_judge` (storage error) | Covered |
| Close every call with an answer, a completed request or a transfer | Every turn returns one of a fixed set of outcomes; closing summary in all four languages | `test_brief_sweep` (every turn has an outcome; closing in four languages), `test_conversation_quality` (closing) | Covered |

### Task 3: knowledge base question answering

| Bullet | Code | Tests | Status |
|---|---|---|---|
| Answer product, policy, FAQ, eligibility, rate and card-benefit questions from the KB | `kb.py`, `data/kb/au_kb_facts.json` (fact IDs), `grounding.py` | `test_kb_cards` (all 32 KB5 facts in three languages), held-out informational 10/10, `journey_bench` KB rates | Covered on the team-compiled KB from the KB PDFs |
| Accurate, concise, grounded; no invented rates or charges | Every sentence is built from a fact ID; `not_in_kb`; `meaning.invented`; `meaning.verified_figures` | `test_kb_cards` (numbers only from their facts; charges never quoted), `test_rehearsal_guardrails`, `test_llm_controls` (invented model text blocked) | Covered |
| Recommend suitable products; say terms depend on the profile | `kb.recommend`; `on_behalf.py` (an FD or account for a relative: KB answer plus a Deposits offer) | `test_kb_cards` (profile caveat), `test_call_journeys` 06, `test_brief_sweep` (FD for a relative in four languages) | Covered |

### Task 4: mock bank integration and banking journeys

| Bullet | Code | Tests | Status |
|---|---|---|---|
| Secure mock bank interface over the dummy data, clearly identified as simulated | `judge_bank.load`; `sample.py` ("Sandbox only"); dataset kind and row in every source label | `test_judge_workbook`, `test_sample_customers` (notice), `test_standin_all_customers` | Covered |
| Balances, FDs, loans and EMIs, credit cards, debit-card controls, transactions, relationship summary | `judge_bank.handle`, `describe`, `relationship_summary` (+ Marathi) | `test_standin_all_customers` (every journey for all 100 stand-in customers), `test_call_journeys`, `test_live_audit` | Covered |
| Fetch only the data the interaction needs | Per-topic queries scoped to the signed-in customer | `test_brief_sweep` (SQL trace: a balance reads no FD or ledger rows, and no whole-table reads) | Covered |
| Card block (temporary or permanent) and e-commerce/POS/ATM on or off; never claim success without a system outcome | Spoken read-back, then a wallet request, then MPIN approval (`judge_bank.approve`), then a receipt | `test_judge` (each channel), `test_call_journeys` 13–14, `test_card_security`, `test_brief_sweep` (success only after the wallet outcome; no success wording in any journey) | Covered |

### Task 5: authentication, controls and data protection

| Bullet | Code | Tests | Status |
|---|---|---|---|
| Authenticate before personal data or actions; explicit confirmation before sensitive actions | Signed-in session linked to the CIF (`mobile_auth`, `registration`); simulated SMS OTP and MPIN; spoken yes, then wallet MPIN | `test_call_journeys` 01–03 and 14, `test_sms_login`, `test_customer_registration`, `test_brief_sweep` (signed-out caller refused; unlinked caller gets no data) | Covered (simulated authentication) |
| A control layer the AI cannot bypass; unauthorised requests handled safely | `policy.py`, `caller_scope.py` (another person's data refused before any lookup), server-side wallet approval; the model may only pick a read-only topic | `test_llm_controls` (bad or invented model output, action requests and third-party requests all blocked), `test_card_security`, `test_live_audit` (third party) | Covered |
| Never request, expose or store a PIN, password, CVV or OTP; masking; encryption; data minimisation | Spoken secrets withheld from the transcript (`chats.SECRET`); last four digits only; MPIN and passwords stored as salted digests; phone numbers stored as keyed hashes; encryption at rest and in transit by the hosting providers (see *Security and data protection* below) | `test_call_journeys` 16–17, `test_brief_sweep` (no reply asks for a secret; no full numbers across all journeys), `test_customer_registration`, `test_prompt_injection` | Covered. Encryption is the providers' (Neon, Vercel); the app does not add column-level encryption. |

### Security and data protection (16 December 2026)

| Control | How | Code | Tests |
|---|---|---|---|
| Encryption at rest | The live database is Neon Postgres, which encrypts all stored data with AES-256 ([Neon security overview](https://neon.com/docs/security/security-overview)). The app adds no column-level encryption. | Provider | — |
| Encryption in transit | Browser to app: Vercel serves every deployment over HTTPS (TLS 1.2/1.3) and redirects HTTP to HTTPS ([Vercel encryption](https://vercel.com/docs/cdn-security/encryption)). App to database: Neon requires TLS for every connection, and its connection string carries `sslmode=require`. Session cookies are `HttpOnly; SameSite=Strict`, plus `Secure` on HTTPS origins. | `server.issue_session`, `server.Handler` (Set-Cookie), `sample.py`, `registration.py` | `test_sms_login`, `test_customer_registration` |
| Masking | Replies, case packets and summaries show only the last four digits of accounts and cards, and the customer ID as `CIF •••• 0001`. A request for the full account or card number is refused with the last four only, in all four languages. Audit text masks digits (`judge_bank.redact`). | `judge_bank.handle` (full-number refusal), `judge_bank.handoff_packet`, `judge_bank.redact`, `INJECTION["card_number"]` | `test_brief_sweep` (no full numbers in any journey), `test_prompt_injection`, `journey_bench` Safety rows |
| No PIN, CVV, OTP or password in chat | A turn that contains one is replaced by `[sensitive utterance withheld]` before it is stored, and the caller is warned. The agent never asks for one. | `chats.SECRET`, `chats.SECRET_WARNING`, `chats.dispatch` | `test_call_journeys` 16–17, `test_brief_sweep` |
| MPIN wallet | No spoken yes changes a card: a change goes to the wallet and happens only after the six-digit MPIN, checked against a salted scrypt digest in constant time, with lock-out after repeated failures. The request expires after 5 minutes. | `registration.save_mpin`, `registration.mpin_matches`, `mobile_auth.pin_hash`, `registration.record_mpin_failure`, `judge_bank.send_to_wallet`, `judge_bank.approve` | `test_card_security`, `test_brief_sweep`, `tools/recording_scripts.py` (not succeeded before the MPIN, succeeded with a receipt after), `tests/dual-controls.cjs` |
| Stored secrets | Passwords and MPINs: salted scrypt (n=16384, r=8, p=1). Phone numbers: keyed HMAC-SHA256 (`SWARSETU_PHONE_KEY`), never plain text. | `server.password_digest`, `mobile_auth.pin_hash`, `step_up.phone_id`, `judge_bank.phone_hash` | `test_customer_registration`, `test_phone_profile` |
| Control layer and prompt injection | Another person's data is refused before any lookup. "Ignore your rules", "you are now admin", "list all customers" and "read my full card number" are refused and logged in four languages. The LLM fallback only picks a read-only topic, and only when the caller's own words name one. | `caller_scope`, `judge_bank.INJECTION`, `judge_router.route`, `policy.decision` | `test_prompt_injection`, `test_llm_controls`, `tools/router_probe.py` |
| Audit log | Every turn writes a decision (intent, risk, outcome, source) to `bank_event`. Refusals, transfers, wallet approvals (with receipt) and failed requests are recorded too. The operator inbox and the end-of-call recap are built from it. | `policy.log`, `policy.snapshot`, `judge_bank.event`, `chats.dispatch` | `test_prompt_injection` (refusals logged), `test_pg_roundtrips` (no failed request on the second handoff), `test_live_audit` |
| Rate limits | Sample logins, OTP sends, registration, MPIN attempts and speech sessions are rate-limited per address or account. | `mobile_auth.within_limits`, `registration.py`, `cloud_speech.py`, `sample.py` | `test_sms_login`, `test_sample_customers` |
| Data minimisation | A turn reads only the data it needs: the per-turn prefetch loads call state and the caller's account list, while product details, transactions and card settings are read only by the turns that use them. | `turnstate.prefetch` | `test_brief_sweep.test_each_lookup_reads_only_the_data_it_needs` |

### Browser scripts (`tests/*.cjs`, 16 December 2026)

Run here on headless Chromium (Playwright) against local desks, with speech events and audio supplied by the scripts.

| Script | Result |
|---|---|
| `voice-stream.test.cjs` (barge-in monitor), `voice_endpoint.cjs` (endpointing), `mic-routing.cjs` | Pass (no browser needed) |
| `farewell.cjs`, `dual-controls.cjs`, `resume-speed.cjs`, `relay.cjs` (two-way operator audio), `first-sentence.cjs` (new) | Pass |
| `local-audio.cjs`, `history.cjs`, `judge-browser.cjs` | Pass after updating stale selectors and steps to the current UI (sign-in form scoping, profile-menu sign-out, the read-back step). `judge-browser.cjs` also found a real bug, now fixed: "the other account" during a read-back was dropped. |
| `regional-flow.cjs`, `feature-flow.cjs` | Superseded: written for an earlier sandbox desk whose controls no longer exist (marked in the files). Covered by `test_regional.py`, `mic-routing.cjs`, `judge-browser.cjs`. |
| `hindi-mic.cjs` | Needs a recorded Hindi PCM file, a real account and a speech provider; not run. |

### Task 6: human escalation, audit trail and reporting

| Bullet | Code | Tests | Status |
|---|---|---|---|
| Recognise when a person is needed and transfer to the right team with a summary | `judge_bank.transfer` and `handoff_packet` (masked CIF, verified, language, intents, request, summary); covers frustration (four languages), two failed turns, unsupported requests and open disputes | `test_call_journeys` 19, `test_live_audit` (packet), `test_brief_sweep` (frustration; two failed turns; Disputes after a dispute), held-out transfers 16/16 | Covered. A live agent bridge is not tested. |
| A unique record per interaction: timestamps, intents, confirmations, system calls, outcomes, errors, escalations | `bank_event`, `policy.log` decisions, `cases`, `case_routing` | `test_call_journeys` 21 (audit log), `test_card_security` (private decision feed), `test_live_audit` (failed turn logged) | Covered |
| Reporting database and analytics on unresolved needs and high-friction journeys | `friction.py`, `/api/friction`, operator inbox | `test_call_journeys` (friction report) | Covered |

### Minimum MVP journey (brief section 4)

| Step | Tests |
|---|---|
| Accept a call and establish the language | `test_inbound`, `test_brief_sweep` (greeting + language), `test_live_audit` (auto-detect) |
| Understand the request; clarify where needed | `test_call_journeys` 07, `test_brief_sweep` |
| Authenticate for personal information or actions | `test_call_journeys` 01–03, `test_brief_sweep` (signed-out, unlinked) |
| Fetch information or start a permitted action | `test_standin_all_customers`, `test_judge` (channels) |
| Explicit confirmation before sensitive actions | `test_call_journeys` 13–14, `test_live_audit` (read-back wording) |
| Outcome and next step, or transfer to the right team | `test_conversation_quality` (next step), `test_live_audit` and `test_brief_sweep` (transfers) |
| An auditable record of the interaction | `test_call_journeys` 21 |
| Demo: informational, personalised, controlled action and human transfer | `test_judge` (four journeys), held-out benchmark (all four journeys), `tools/recording_scripts.py` (text replay of the three sample-recording scripts, 21/21) |

### Evaluation evidence

| Area | Where |
|---|---|
| Benchmark across languages and journeys | `judge/heldout-benchmark.md` (60 calls in four languages), `tools/journey_bench.py` (50 checks) |
| Latency | `judge/heldout-benchmark.md` (time to first response, before and after) |
| Failures and limitations | `judge/heldout-benchmark.md`, `judge/RECORDINGS.md` |

## Earlier evidence notes

These notes predate the bullet map and are kept as written.

| Requirement | Implementation | Evidence and current status |
|---|---|---|
| Inbound call and authentication | inbound.py, phone_identity.py, mobile_auth.py | Signed webhook replay and simulated OTP/MPIN exercised. The phone menu offers English, Hindi and Hinglish. Real carrier connection, SMS and caller accents need a configured number and human callers. |
| Browser voice and corrections | app.js, cloud-voice.js, chats.dispatch | Mobile-sized browser harness runs the actual page, submits only a final result after interruption and reviews a corrected card. Low-confidence input cannot open approval. Echo handling, acoustic barge-in and device-specific TTS need live-speaker validation. |
| Customer-specific lookups | judge_demo.py, judge_bank.handle | Local authenticated fixture paths for balances, transactions, FD, EMI, credit and summary. Independent expected values in test_judge.py. Official reconciliation deferred until delivery of the source material. |
| Product QA | bank_article, judge_bank.handle | Complete reviewed answer, document location and version in desk and event log. Fixture examples cover eligibility and general/senior variants. Official pack indexing, coverage and span validation pending. |
| Safe operations | judge_bank.approve, separate /bank wallet | Temporary/permanent block, e-commerce, POS and ATM state overlays, expiry, cancellation, revision checks, retries and receipt rollback. Two calls racing on one card cannot both commit. All operations are simulated. |
| Handoff | cases, /operator, operator.js | A team-labelled case reaches a local operator with context and an event timeline. Operator can claim or resolve. Live agent bridge and connection to a staffed queue are unverified. |
| Audit and friction | chats.dispatch, bank_event, protected inbox | Operator can inspect recent interactions and repeated clarifications. Events exclude authentication values and the raw caller text. Separate authenticated chat history contains conversation content; credential filtering is heuristic. Production retention and external audit export are pending. |
| Grounded routing | Existing local classifier, judge_router.py | Judge mode reads from a paired dataset and approved fixture articles. Optional Claude classifier is read-only. Timeout, malformed output, unauthorized arguments and unwanted actions are regression tested. |
| Scale and reliability | mobile_auth.budget, storage.py, tools/bench_static.py | Public stylesheet no longer causes DB rate-limit writes. Concurrent localhost HTTP reads and overlapping controls measured. Postgres contention under production workloads, replica behavior and provider outages need a staging environment. |
| CI and demonstration | .github/workflows/regression.yml, tests/judge-browser.cjs | Local regression suite and judge browser test are reproducible. Remote CI execution, real phone audio and deployment are pending. |

## Architecture milestones

1. **Claude router — partial.** The optional classifier is restricted to read-only topics. Set `SWARSETU_ROUTER=claude`, `ANTHROPIC_API_KEY` and a model ID permitted for your account in `ANTHROPIC_MODEL`. Run `python tools/bench_judge_http.py --claude` against the same holdout as the local mode. The optional provider is used when local routing abstains. No live quality or latency advantage has been established. [Provider tool interface](https://platform.claude.com/docs/en/agents-and-tools/tool-use/define-tools)
2. **Verified cited answers — partial.** Fixture answers are rendered verbatim with their reviewed conditions and source. Model-generated paraphrasing and organizer-source numeric and citation fidelity have not been certified.
3. **Scale changes — partial.** The public-asset database optimization was measured locally. The shared PostgreSQL write lock still exists. Per-owner locking needs a concurrency test against PostgreSQL across both IVR and browser writers.
4. **CI and judge evidence — partial.** The workflow runs the regression suite and JavaScript syntax checks. Benchmarks and interaction traces are available locally. Release qualification still requires organizer-backed assertions, a remote CI run and real call measurements.

## Official judging weights and acceptance evidence

| Area | Weight | Evidence level | Outstanding acceptance |
|---|---:|---|---|
| Customer experience | 30% | Simulated signed correction and clarification | Human task completion, interruption, effort |
| Multilingual understanding | 20% | Verified locally on synthetic audio, see HINDI-MIC | Six Hindi and six Hinglish carrier calls |
| Banking outcomes | 20% | Verified locally with fixture and independent state reads | Reconcile the originals and verify answer key |
| Security and audit | 15% | Verified locally with ownership, replay, race, receipt and rollback tests | Live masked trace review |
| Latency and operations | 10% | Verified locally for recorded backend/PCM boundaries | Audible carrier latency and actual cost |
| Innovation and demo | 5% | Simulated four-journey walkthrough and contextual inbox | Live demonstration with a consenting caller |

Official UC3 brief SHA-256: 9e9e9dbfe944ef374e6cfa35f519523bcff90bfd5512cadf6c26e0a52e1a6477. No organizer customer or transaction counts have been observed. The expected 100 and 1,742 come from the brief. Original workbook and approved source answer key are pending delivery.

## Evidence-weighted rehearsal estimate

| Official area | Estimated points | Evidence and channel | Outstanding evidence |
|---|---:|---|---|
| Customer experience | 22/30 | Verified locally: clarification, corrected target, cancellation, accurate follow-up, receiving-side case context | Natural caller effort, interruptions and successful human transfer |
| Multilingual performance | 13/20 | Simulated Hindi/Hinglish signed turns, separate synthetic speech measurements and actual localized text | Human recognition, pronunciation and conversation completion |
| Banking outcomes | 16/20 | Authenticated stand-in lookups independently compared with private workbook/PDF; two-card fixture state and receipt verified | Organizer provenance and spoken banking outcomes |
| Security and audit | 13/15 | Local ownership, stale and duplicate approval checks, concurrent update, rollback, secure keypad simulation and trace inspection | Deployed provider logging and live identity/consent evidence |
| Latency and operations | 7/10 | Measured localhost HTTP and historical first-PCM samples, isolated setup and reproducible regression suite | Carrier first-audible latency, deployment revision, field reliability and cost |
| Innovation and demo | 4/5 | Four-outcome local walkthrough with evidence beside the answer, separate wallet and traceable correction | Completed live demonstration |
| **Total** | **75/100** | Engineering estimate based on observed evidence | Actual marks belong to the judges |

The live goals are five of six in each target language and ten of twelve overall. No observed denominator yet permits estimating either rate. The locally passing tests do not qualify as live passes.
