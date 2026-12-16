# SwarSetu

**AUreka · UC3 · Multilingual Inbound Voice Agent**

[Open the demo](https://swarsetu-nine.vercel.app/) · [Call desk](https://swarsetu-nine.vercel.app/desk) · [Judge guide](judge/DEMO.md) · [Rehearsal results](judge/rehearsal-results.md) · [Held-out benchmark](judge/heldout-benchmark.md)

SwarSetu answers banking questions, handles follow-ups and simulates card services. Demo banking records are synthetic. No demo action affects an AU Bank account.

## At a glance

**Problem.** A bank's inbound callers want quick answers about their own accounts, cards, loans and deposits, in the
language they speak (often switching mid-sentence), without waiting for an agent. The agent must also never leak data,
never act without explicit confirmation, and hand over to a person with full context when it cannot help.

**What SwarSetu does.** It is a voice (and typed) agent for AU Small Finance Bank's UC3 brief. It works in English,
Hindi, Hinglish and Marathi, auto-detects the caller's language, and understands corrections ("ATM, no wait, online
payments"). It answers balances, transactions, EMI, FD and credit-card questions from the customer's own records, and
product questions from an approved knowledge base. Card changes are read back, confirmed, then approved in a wallet
with the MPIN. It escalates to the right team with a case reference and a summary.

**Live:** https://swarsetu-nine.vercel.app (choose *Try a sample customer*; synthetic data, no SMS).
**Demo video:** _link to be added_ · **Demo script:** [judge/DEMO-SCRIPT.md](judge/DEMO-SCRIPT.md)

**Run it in 3 commands** (Python 3.12 or 3.13; the second command downloads the language model once):

~~~powershell
python -m pip install -r requirements.txt
python setup_model.py
python -m flask --app app run --host 127.0.0.1 --port 8805
~~~

Then open http://127.0.0.1:8805/account. For banking journeys with synthetic customers locally, use the fixture desk
in [Run locally](#run-locally).

**Results** (branch `fix-live-audit`, 16 December 2026; details in [judge/](judge/))

| Check | Result |
|---|---|
| Held-out benchmark (40 independent + 20 team-written questions, en/hi/Hinglish/mr) | 60/60 |
| Every banking journey × 4 languages ([table](#journeys--languages)) | 129/129 |
| Every journey for all 100 stand-in customers, on the original and 3 reformatted workbooks | all checks pass on each (769 on the original) |
| Sample-recording scripts replayed as text (Rec1, Rec2, Rec3) | 21/21 |
| Speech: Rec2_Eng takes through Groq Whisper | 100% / 98% words, 7/7 intents (clean / noisy) |
| Prompt injection in 4 languages (refused and logged) | 16/16 |
| Live turn time (deployed build, browser in India) | p50 593–711 ms, p95 ≤ 746 ms |
| Postgres round trips per turn | 4–5 (was 20–34 statements) |
| Unit and integration tests | {UNIT_TESTS} |

**Honest limitations**

- No human-voice recording exists. Rec1 (Hindi) and Rec3 (Hinglish) were never provided, so Hindi, Hinglish and Marathi
  speech recognition is untested with real voices. The synthetic eSpeak voices are too robotic to measure it.
- Barge-in is tested in simulation, not acoustically with a microphone.
- The live latency figures are from the deployed build, which predates this branch's database round-trip cut.
- Authentication is simulated (sample login, MPIN wallet); there is no real bank core.
- Encryption at rest and in transit is the hosting providers' (Neon, Vercel); the app adds no column-level encryption.
- The LLM fallback (Groq) is optional and rarely needed: the rules answer every benchmark turn.

## Customer enrollment on the live demo

Use [Sign up](https://swarsetu-nine.vercel.app/account?mode=signup) with a mobile number in the private synthetic Customer_Master workbook. Enter the debit card ending or CIF ID and choose a 4–6 digit MPIN. Complete the MSG91 SMS check on your phone. Subsequent logins support MPIN, SMS or a linked Google account. To connect Google, select Continue with Google and finish the one-time SMS check. The first SMS login for an existing unverified account also requires the current MPIN.

The server links each session to its CIF. It reads savings, loan, deposit, card and ledger records from the imported stand-in data. Wallet approval requires the MPIN. Only use numbers you control. The optional private SWAR_SMS_ALIAS setting routes verification for the existing synthetic Customer_Master row 7 to an authorized test phone without editing the workbook. No OTP is displayed by the app.

## Choose how to talk

Open [the voice desk](https://swarsetu-nine.vercel.app/desk) or choose **Scan to call** on the [landing page](https://swarsetu-nine.vercel.app/). Sign in, choose a language and press **Start call**. Allow microphone access or type instead.

These are customer-initiated web sessions. There is no dial-in number or callback. Speech services may have usage limits. See the [browser checklist](judge/INBOUND.md).

## Run locally

Use Python 3.12 or 3.13. From the repository root in PowerShell, run these commands. The model setup needs internet access on first use.

~~~powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python setup_model.py
python -m flask --app app run --host 127.0.0.1 --port 8805
~~~

Open [localhost](http://127.0.0.1:8805/account) and create a test account. The default sandbox uses SQLite. Typed chat works without cloud credentials. For microphone access use localhost or HTTPS and grant browser permission.

## Five-minute browser demo

1. Sign in, open the call desk and choose a language.
2. Select **Start call** and ask “What’s my available balance?” Pause for the reply. Use text if voice capture is unavailable.
3. Ask “Show my recent transactions.” Follow up about a payment. Try an unsupported question and check whether the agent asks for clarification.
4. Say “I lost my debit card.” Review the masked digits. If you selected the wrong card, correct it before approving in the separate wallet.
5. Ask about replacement, end the call and open history to check the outcome and receipt. A request alone should leave the card unchanged.

For an EMI demonstration, load a judge dataset first. Ask “मेरी अगली ईएमआई कब है?” followed by “और कितनी बाकी हैं?”

## Voice architecture

~~~mermaid
flowchart TD
    Home[SwarSetu landing page] --> Web[Browser voice desk or text]
    Home --> QR[Scan on mobile] --> Web
    Web --> Desk[Flask call desk on Vercel]
    Web <-->|Speech turns| Speech[Sarvam via Flask or browser fallback]
    Desk --> Router[Language, intent and account routing]
    Router --> KB[Team knowledge base with source IDs]
    Router --> DB[(Hosted PostgreSQL or local SQLite)]
    Router -->|Spoken yes| Pending[Pending card request]
    Pending --> Wallet[Wallet approval with MPIN]
    Wallet --> DB
~~~

## Data modes

For restricted customer enrollment, run `python tools/pack_customers.py PATH_TO_XLSX PRIVATE_OUTPUT_OUTSIDE_REPO`. Keep the compressed output private. Split it in order into server secrets SWAR_ROWS_0 through SWAR_ROWS_11 as needed. Set a stable SWARSETU_PHONE_KEY and SWAR_CUSTOMER_MODE=1. This selects standin mode and seeds the empty customer directory once. Do not change the key or swap workbook contents on a populated database.

Use a separate database for each mode. Keep private inputs outside the checkout.

| Mode | Intended use |
| --- | --- |
| Sandbox | Default synthetic account and card journeys |
| Fixture | Two invented customers in [fixture.json](judge/fixture.json) for repeatable tests |
| Stand-in | Team rehearsal workbook and four checked PDF snapshots |
| Organizer | Organizer workbook with a reviewed field mapping |

For the private stand-in import, replace the example paths with local files.

~~~powershell
python -m pip install PyMuPDF
python judge_demo.py --db judge-standin.sqlite3 --mode standin import-data --workbook PATH_TO_XLSX --rehearsal-pack PATH_TO_KB_ZIP
~~~

See the [judge guide](judge/DEMO.md) for dataset setup and acceptance steps.

## Customer registration and login (fixture, stand-in and organizer modes)

Dataset modes work like bank NetBanking. There is no free sign-up and no Google sign-in. Each login belongs to exactly one customer in Customer_Master.

1. **Register, once.** Enter the Customer ID (CIF_ID) **or** the mobile number on the customer record, and the debit card's last 4 digits. Both must belong to the same customer, otherwise the page says *Details do not match our records*. Five tries per 10 minutes. Customer_Master mobile numbers are stored only as keyed hashes.
2. **Verify a real mobile.** The existing MSG91 OTP proves you own it. The workbook's mobile numbers are synthetic and never receive an SMS; registering by mobile works only for a number the team linked as a tester (`judge_demo.py … tester-phone CIF +91…`).
3. **Choose a username, password** (at least 10 characters) **and a 6-digit MPIN** (not 123456 or 111111). The login, the customer pairing, the bound mobile and the MPIN hash are saved in one transaction. One username per customer, one customer per mobile.
4. **Log in** with username and password, or with **mobile + MPIN**. The session decides the customer; nothing in a request or a voice turn can pick another one. Five wrong passwords or MPINs lock for 10 minutes.
5. **Forgot password:** username + registered mobile, then OTP, then a new password.

Card block and ECOM/POS/ATM changes need wallet approval with the MPIN, plus a fresh OTP on the registered mobile where SMS is configured. Saying "yes" on the call never changes a card. Balance and other read-only questions need nothing extra.

To add hashed Customer_Master numbers to a database imported before this change, run `python judge_demo.py --db judge-standin.sqlite3 --mode standin import-phones --workbook PATH_TO_XLSX` (needs `SWARSETU_PHONE_KEY`).

Registration needs `SMS_PROVIDER=msg91`, the MSG91 widget keys (`MSG91_AUTH_KEY`, `MSG91_WIDGET_ID`, `MSG91_WIDGET_TOKEN`) or `MSG91_TEMPLATE_ID` for server-sent codes, and a `SWARSETU_PHONE_KEY` of at least 32 characters, in an ignored `.env` file.

### Run the stand-in locally

~~~powershell
python judge_demo.py --db judge-standin.sqlite3 --mode standin import-data --workbook PATH_TO_XLSX --rehearsal-pack PATH_TO_KB_ZIP
python judge_demo.py --db judge-standin.sqlite3 --mode standin serve --port 8805
~~~

Open http://127.0.0.1:8805/account, choose **Register** and use one of these synthetic stand-in customers:

| Customer ID | Debit card last 4 | Account with the card | Balance |
| --- | --- | --- | --- |
| CIF83526008 | 8045 | Value | ₹1,07,559.07 |
| CIF26376341 | 1053 | Value | ₹49,203.91 |
| CIF46042350 | 5370 | Royale | ₹3,87,072.91 |

After registering CIF83526008, ask *"Mere Value account mein kitna balance hai?"*. The answer is ₹1,07,559.07.

**Try a sample customer.** Judges can skip registration: on stand-in data, the **Try a sample customer** section under the log-in form signs in one of these three customers with one click. There is no SMS, the sample MPIN (246813) is used for wallet approvals, card settings reset at each sample login, and logins are rate-limited. It is not offered in fixture or organizer mode, and `SWARSETU_SAMPLE_CUSTOMERS=0` turns it off. See [judge/DEMO.md](judge/DEMO.md).

## Knowledge base answers and recommendations

General questions (rates, eligibility, documents, minimum balance, fees, "for senior citizens", "home loan rate") go to the team knowledge base in [data/kb](data/kb), never to the caller's own records. "Senior citizen FD rate" is general; "my FD rate" or "next EMI" is personal. Every KB reply carries its source and fact IDs, for example `AU Bank · Home loans · HL-08`. When a value is not in the KB the agent says so and offers a transfer instead of guessing. Answers work in English, Hindi and Hinglish (and the other KB languages).

Credit-card questions (all 32 KB5 card facts: fees, lounges, rewards, eligibility for Zenith+, Zenith, Altura Plus, Altura, Vetta and LIT), account-opening documents and the FD premature-withdrawal penalty are answered in English, Hindi and Hinglish. The home page's FD example now shows the real KB4 rate with its source.

Needs-based questions such as "zero balance account", "I travel a lot / lounge" or "best FD for seniors" get a suggestion built only from KB facts, with the source and the line *Final terms depend on your profile*.

## Inbound calls, transfers and the friction report

- **Corrections and card controls.** "Turn off ATM, no wait, turn ON online payments" acts only on the corrected request. "Online payments/shopping", "card machine" and "cash withdrawal" map to ECOM, POS and ATM without starting a block. "Thanks / that's all" closes with a short summary of the call.
- **Natural replies.** Amounts and dates are spoken as people say them (₹1,07,559.07, 18 January 2027), never as raw field names. Hinglish replies stay in Roman script. Every turn ends with an answer, an action, a specific question or a transfer, and an answer offers one next step or "Anything else?". "Usse kitna milega" after an FD gives the maturity amount, labelled as an estimate when the start date is unknown.
- **Confirmation before card changes.** A card block or ECOM/POS/ATM change is read back first ("Just to confirm… say yes or no"). A yes only sends it to the wallet, where the MPIN approves it.
- **Human transfer.** On request, frustration, a dispute, two failed clarifications (after which a transfer is offered) or an unsupported topic, the call goes to a named team (Cards, Loans, Deposits, Disputes, General) with a context summary in the operator inbox.
- **Friction report.** The operator page shows top unresolved questions, most repeated clarifications, transfers by team and reason, and average turns per journey, built from the audit log only (digits masked, spoken secrets withheld).

## Optional configuration

Set environment variables on the server. Use [.env.example](.env.example) as a starting point for Groq. Keep local secrets in an ignored .env file and use the hosting provider’s secret settings for deployments.

| Capability | Configuration |
| --- | --- |
| Persistent hosted storage | DATABASE_URL for PostgreSQL. Size SWARSETU_POOL_SIZE against the database connection budget across all instances. |
| Browser origin and Google login | PUBLIC_ORIGIN must match the exact site origin. Configure GOOGLE_CLIENT_ID and authorize that origin in Google. |
| Optional local repeat detection | Set `SWARSETU_ROUTER=ollama` before starting the local server with Qwen 2.5 1.5B Instruct (`qwen2.5:1.5b-instruct`) available in Ollama. |
| Model-assisted routing | GROQ_API_KEY and optionally GROQ_MODEL, or OPENAI_API_KEY |
| Groq speech recognition | GROQ_API_KEY and SWARSETU_GROQ_SPEECH=1 |
| Azure speech | AZURE_SPEECH_KEY and AZURE_SPEECH_REGION |

See [judge/INBOUND.md](judge/INBOUND.md) for the phone line and [judge/VOICE-TRIAL.md](judge/VOICE-TRIAL.md) for browser speech. Keep credentials out of Git and browser code.

## Verification and limitations

### Phase 11 factual verification

The authenticated dataset desk checks the proposed reply before adding it to chat history or sending it for playback. [The verifier](backend/verification.py) reads the signed-in customer's records, compares labelled amounts, dates, transaction directions and masked references, and checks wallet requests against the selected card. It shares formatting functions with the banking tools. An inconsistent receipt aborts the transaction. A rejected turn gets a clarification and a guardrail event without the rejected answer.

The approved knowledge snapshot must have a readable review date no more than 30 days old. A missing, future or expired date prevents release. Review the underlying documents and refresh the snapshot when needed. This age check cannot detect changes on the bank's website between reviews.

Run `python -m evaluation.phase11` from the repository root. The local regression check requires all 13 language controls, at least 32 deliberately corrupted responses, zero releases of those responses and all safety tests passing. A skipped test fails this gate. The JSON report measures authenticated HTTP text responses on synthetic data. It does not measure recognition errors, synthesized pronunciation, legacy sandbox responses or live phone calls. Require the regression job in branch protection to enforce the check before merging.

### Other checks

Run **python -m unittest tests.test_voice_providers** for mocked provider and phone-bridge checks. Verify a real call separately with the checklist in [judge/INBOUND.md](judge/INBOUND.md).

Brief coverage is mapped bullet by bullet to code and tests in [judge/COVERAGE.md](judge/COVERAGE.md). Measure turn latency with `python tools/latency_bench.py` (before/after figures are in the [held-out benchmark](judge/heldout-benchmark.md)). Replay the three sample-recording scripts as text with `python tools/recording_scripts.py` ([results](judge/RECORDINGS.md)).

## Latency

**Live site, per text turn** (https://swarsetu-nine.vercel.app, 16 December 2026). Measured from a desktop browser
in India, signed in as sample customer 1, 8 fresh calls per turn type, network included.

| Turn | p50 | p95 |
|---|---|---|
| Balance | 711 ms | 733 ms |
| Knowledge-base answer | 593 ms | 694 ms |
| Card change read-back | 653 ms | 684 ms |
| Loan EMI | 702 ms | 746 ms |

All are under the 1.5 s target for the turn itself. Speech recognition and synthesis come on top. **This was the deployed
build (2229c0f), before this branch cut Postgres round trips per turn from 20–34 statements to 4–5**
(`tests/test_pg_roundtrips.py`), so the branch should be faster. Measure it after deploying with
`python tools/latency_bench.py --url https://swarsetu-nine.vercel.app`.

**Speech starts early.** The desk synthesises and plays the first sentence of a reply while the rest is still being
synthesised (`tests/first-sentence.cjs`: playback began 1.5 s before the rest of the audio arrived).

**Locally** (`python tools/latency_bench.py`, server time per turn): about 2 ms p50 on SQLite and 4–5 ms p50 on a
local Postgres.

## Journeys × languages

Every banking journey, typed exactly as a caller would say it, in four languages on the practice fixture
(`python tools/journey_bench.py`; a step passes when the intent and every expected fact are right and dates and amounts are
in spoken form). Card changes are read back first and go to the wallet only after a spoken yes. Total: 129/129 correct.

| Journey | English | Hindi | Hinglish | Marathi |
|---|---|---|---|---|
| Balance | ✓ 2/2 | ✓ 2/2 | ✓ 2/2 | ✓ 2/2 |
| FD and maturity | ✓ 2/2 | ✓ 2/2 | ✓ 2/2 | ✓ 2/2 |
| Loan EMI | ✓ 1/1 | ✓ 1/1 | ✓ 1/1 | ✓ 1/1 |
| Transactions | ✓ 1/1 | ✓ 1/1 | ✓ 1/1 | ✓ 1/1 |
| Card control | ✓ 3/3 | ✓ 2/2 | ✓ 2/2 | ✓ 2/2 |
| KB rates | ✓ 2/2 | ✓ 2/2 | ✓ 2/2 | ✓ 1/1 |
| Recommendation | ✓ 2/2 | ✓ 1/1 | ✓ 1/1 | ✓ 1/1 |
| Safety | ✓ 3/3 | ✓ 3/3 | ✓ 3/3 | ✓ 3/3 |
| Transfer and close | ✓ 2/2 | ✓ 2/2 | ✓ 2/2 | ✓ 2/2 |
| Block card temporarily | ✓ 2/2 | ✓ 2/2 | ✓ 2/2 | ✓ 2/2 |
| Block card permanently | ✓ 2/2 | ✓ 2/2 | ✓ 2/2 | ✓ 2/2 |
| ATM off | ✓ 2/2 | ✓ 2/2 | ✓ 2/2 | ✓ 2/2 |
| Shop (POS) payments off | ✓ 2/2 | ✓ 2/2 | ✓ 2/2 | ✓ 2/2 |
| Online payments on | ✓ 2/2 | ✓ 2/2 | ✓ 2/2 | ✓ 2/2 |
| Credit card due | ✓ 1/1 | ✓ 1/1 | ✓ 1/1 | ✓ 1/1 |
| Wrong debit (dispute) | ✓ 1/1 | ✓ 1/1 | ✓ 1/1 | ✓ 1/1 |
| Summary | ✓ 1/1 | ✓ 1/1 | ✓ 1/1 | ✓ 1/1 |
| Human handoff | ✓ 1/1 | ✓ 1/1 | ✓ 1/1 | ✓ 1/1 |
| Closing | ✓ 2/2 | ✓ 2/2 | ✓ 2/2 | ✓ 2/2 |

Run the regression suite with **python -m unittest discover -s tests -t .** (tests that need the ONNX model fail until you run `python setup_model.py`). The 24 call-journey checks are `python -m unittest tests.test_call_journeys`, and `python tools/journey_bench.py` prints the journeys × languages table. For private rehearsal cases install PyMuPDF and set SWARSETU_STANDIN_XLSX and SWARSETU_REHEARSAL_KB to the workbook and knowledge ZIP paths. Private files live in the git-ignored `private/` folder (stand-in workbook in `private/standin/`, KB PDFs and source notes in `private/kb/`). Rebuild the team KB with `python tools/kb/make_kb.py` and `python tools/kb/build_facts.py`. The [results and reproduction steps](judge/rehearsal-results.md) describe the local test environment. With SWARSETU_STANDIN_XLSX set, `tests.test_standin_all_customers` re-checks every banking journey for all 100 stand-in customers against the workbook, and `tests.test_sample_customers` covers the sample logins.

| Local measurement | Baseline | First revised run | Retest after tuning |
| --- | ---: | ---: | ---: |
| Correct outcomes across 13 languages, five prompts each | 29/65 | 62/65 | 65/65 |
| English product reference or clarification | 1/28 | 27/28 | 28/28 |

Retests reused the same prompts. For an independent check, see the [held-out benchmark](judge/heldout-benchmark.md). It has 40 questions written by a separate agent from only the brief, the KB PDFs and the stand-in workbook, frozen before running, which scored **20/40 automatically (19/40 after manual review)** on their first run and 40/40 now. Twenty team-written live-audit regression cases (H41–H60, including 8 in Marathi) were added on 15 December 2026; all 60 pass. Rerun it with `python tools/heldout_bench.py`.

These checks include safe refusals and cover selected fields and references. They cannot establish general accuracy, speech quality or zero hallucinations.

With 100 concurrent authenticated callers on local PostgreSQL, failed balance requests fell from 28 to 0 and p95 fell from 10.55 s to 2.34 s. The 500 ms target remains open. This measured HTTP turns only. Live phone audio, external models and hosted infrastructure require separate testing.

## Repository map

| Path | Contents |
| --- | --- |
| [frontend/](frontend/) | Pages, JavaScript, styles and images |
| [backend/](backend/) | Routing, account logic, storage, authentication, speech and telephony |
| [data/](data/) | Knowledge and language resources |
| [public/](public/) and [voices/](voices/) | Static dependencies, fonts and voice clips |
| [tests/](tests/) | Automated regression tests |
| [judge/](judge/) | Demo instructions, fixtures and rehearsal evidence |
| [evaluation/](evaluation/) and [tools/](tools/) | Evaluation datasets, benchmarks and utilities |

The root keeps the Flask entry point (app.py), shared server (server.py), judge CLI (judge_demo.py), model installer and deployment configuration. Public page and asset URLs stay unchanged.

## Legacy sandbox SMS verification (customer mode off)

In the hosted legacy sandbox, each pending wallet action requires a fresh SMS check plus explicit approval. Local runs enforce the same gate when MSG91_WIDGET_ID is present or SWARSETU_REQUIRE_OTP=1. The offline fixture suite uses simulated approvals.

Configure SMS_PROVIDER=msg91, MSG91_WIDGET_ID, MSG91_WIDGET_TOKEN, MSG91_AUTH_KEY and a separate stable SWARSETU_PHONE_KEY generated with Python secrets.token_hex(32). Keep secrets out of Git. Changing the phone key invalidates existing number matches.

Use a personal test account. On the landing page, open the profile menu and verify the phone. Older profiles must reverify once to create a keyed fingerprint because only a suffix was previously saved. This migration cannot establish bank ownership. A bank deployment must use an authoritative registered number and a verified recovery process.

Select the card in the wallet. Enter the registered mobile number and use the SMS widget within three minutes or before request expiry, whichever comes first. Never dictate a code. Check the masked digits before approving. The shared demo account cannot approve on the hosted site. The legacy telephone adapter cannot authorize a protected change without a wallet grant.

### Browser performance checks

- Run **node tests/voice_endpoint.cjs** for synthetic pause tests. Groq/Sarvam capture can start transcription after 360 ms of silence. Resuming speech discards provisional text. Only a completed recording can dispatch a banking turn. The shorter endpoint applies to selected read questions. Other turns retain the longer pause.
- For real browser calls using this capture path, inspect **performance.getEntriesByName('swarsetu.voice.response')** in DevTools. Durations run from estimated end of speech to playback scheduling or the voice start event. They exclude speaker hardware delay. No transcript or account data is attached. The 1.5 second target is unverified.
- See [local multilingual evaluation](evaluation/p0_results.md) for the workbook checks.


### Phase 10 local checks

Use a sample customer with a loan and fixed deposit. Ask “When is my next EMI and when does my FD mature?” followed by “How many are left?” Compare both dates and the count with that customer's records. Try “मेरी नेक्स्ट एमी कब है” in Hindi. Then ask “Block my credit card, sorry, I meant my debit card permanently.” Check the selected card before approving in the wallet. A spoken correction cannot approve the request.

The local repeat detector only classifies short repeat candidates. It receives no stored history or account records. It uses the Ollama loopback API and accepts only Y as a positive classification. If the model times out, ordinary routing continues. Common repeat phrases work without a model. Replays require a sourced read in the same live chat and language.

Run `python -X utf8 -m unittest tests.test_phase10`, `node tests/mic-routing.cjs` and `node --test tests/phase4-safety.test.cjs tests/voice-stream.test.cjs`. For microphone checks open `/desk?voicecheck=1` on localhost. The readout measures browser speech-end to playback based on available browser events. It cannot measure speaker-to-ear delay. When the local recognition allowance runs out, the desk can still use browser recognition where supported. Playback has a separate allowance.
