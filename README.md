# SwarSetu

**AUreka · UC3 · Multilingual Inbound Voice Agent**

[Open the demo](https://swarsetu-nine.vercel.app/) · [Call desk](https://swarsetu-nine.vercel.app/desk) · [Judge guide](judge/DEMO.md) · [Rehearsal results](judge/rehearsal-results.md) · [Held-out benchmark](judge/heldout-benchmark.md)

SwarSetu answers banking questions, handles follow-ups and simulates card services. Demo banking records are synthetic. No demo action affects an AU Bank account.

## Customer enrollment on the live demo

Use [Sign up](https://swarsetu-nine.vercel.app/account?mode=signup) with a mobile number in the private synthetic Customer_Master workbook. Enter the debit card ending or CIF ID and choose a 4–6 digit MPIN. Complete the MSG91 SMS check on your phone. Subsequent logins support MPIN, SMS or a linked Google account. To connect Google, select Continue with Google and finish the one-time SMS check. The first SMS login for an existing unverified account also requires the current MPIN.

The server links each session to its CIF. It reads savings, loan, deposit, card and ledger records from the imported stand-in data. Wallet approval requires the MPIN. Only use numbers you control. The optional private SWAR_SMS_ALIAS setting routes verification for the existing synthetic Customer_Master row 7 to an authorized test phone without editing the workbook. No OTP is displayed by the app.

## Choose how to talk

SwarSetu is **inbound only**: you talk to it in the browser or ring its own phone line. It never calls you.

| Landing page option | How it works |
| --- | --- |
| [Talk to SwarSetu](https://swarsetu-nine.vercel.app/desk) | Sign in, press **Start call** and allow microphone access. The language is detected from your first words (English, Hindi, Hinglish and 10 more); the picker is only an override. Speak hands-free, replay a reply or type instead. |
| [Call us directly](https://swarsetu-nine.vercel.app/?phone=inbound) | Shows SwarSetu's own Bolna number when `BOLNA_INBOUND_NUMBER` is set, otherwise **AI phone line coming soon**. Registered callers are recognised by caller ID and type their MPIN on the keypad before any account details. AU Bank's helpline is never shown as SwarSetu. |

Use fictional details during rehearsal calls, which may be recorded. Never say a PIN, password, CVV or SMS code.

**Browser languages** — English, Hindi, Hinglish, Gujarati, Marathi, Tamil, Telugu, Kannada, Malayalam, Bengali, Punjabi, Assamese and Odia.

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
    Home --> Dial[Call us directly: SwarSetu's Bolna number]
    Web --> Desk[Flask call desk on Vercel]
    Web <-->|Speech turns| Speech[Sarvam via Flask or browser fallback]
    Dial --> Bolna[Bolna inbound agent]
    Bolna <-->|Phone audio, STT and voice| Caller[Caller's phone]
    Bolna -->|Every turn: custom LLM /bolna/v1/chat/completions| Bridge[SwarSetu phone bridge]
    Bridge -->|Caller ID hash, keypad MPIN| Identity[Registered customer]
    Bridge --> Desk
    Desk --> Router[Language, intent and account routing]
    Router --> KB[Team knowledge base with source IDs]
    Router --> DB[(Hosted PostgreSQL or local SQLite)]
    Router -->|Spoken yes| Pending[Pending card request]
    Pending --> Wallet[Wallet approval with MPIN]
    Wallet --> DB
~~~

### What happens on a phone call

1. The caller rings SwarSetu's Bolna number. Bolna transcribes each turn and sends it to **/bolna/v1/chat/completions** (an OpenAI-compatible "custom LLM", bearer `BOLNA_BRIDGE_SECRET`) with `SWAR_CALL={call_sid} SWAR_FROM={from_number}` in the prompt. SwarSetu writes every reply; Bolna's own LLM is not used.
2. The caller's number is hashed and matched to a registered mobile. That only selects whose MPIN to ask for. Before any personal data the caller types the 6-digit MPIN on the keypad and presses # (Bolna sends `dtmf_number: …`). Unknown callers get KB answers only.
3. Verified turns run through the same call desk as the browser. Card changes are read back, need a spoken yes, and then wallet approval with the MPIN.
4. The language is detected from the first words, confirmed once and switched automatically if the caller changes language.

Full setup and the first-call checklist: [judge/INBOUND.md](judge/INBOUND.md).

**Protected actions.** Customer mode checks the owner, selected card, expiry, MPIN and explicit wallet approval. A spoken confirmation alone cannot authorize a protected wallet change.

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

- **Inbound calls (Bolna).** A Bolna agent on SwarSetu's own number calls `/bolna/*`. Caller ID picks the registered customer, then the caller verifies with a keypad MPIN or a one-time SMS link before any personal data. Unverified callers get general KB help only. Setup steps: [judge/INBOUND.md](judge/INBOUND.md). The home page shows **Call us directly** only when `BOLNA_INBOUND_NUMBER` is set.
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
| Model-assisted routing | GROQ_API_KEY and optionally GROQ_MODEL, or OPENAI_API_KEY |
| Groq speech recognition | GROQ_API_KEY and SWARSETU_GROQ_SPEECH=1 |
| Azure speech | AZURE_SPEECH_KEY and AZURE_SPEECH_REGION |
| Sarvam speech and FAQ classification | Set SARVAM_API_KEY on the server. Configure phone speech separately in Bolna. |
| Bolna inbound phone line | BOLNA_BRIDGE_SECRET (32+ characters), BOLNA_INBOUND_NUMBER, DATABASE_URL on Vercel, optional MSG91_LINK_TEMPLATE_ID for the SMS-link route. No Bolna API key: SwarSetu never dials out. See [judge/INBOUND.md](judge/INBOUND.md). |
| Legacy Twilio adapter | Optional and separate from Bolna: point Twilio at /phone/incoming and /phone/status over HTTPS. Card changes there also need a spoken yes. |

See [judge/INBOUND.md](judge/INBOUND.md) for the phone line and [judge/VOICE-TRIAL.md](judge/VOICE-TRIAL.md) for browser speech. Keep credentials out of Git and browser code.

## Verification and limitations

Run **python -m unittest tests.test_voice_providers** for mocked provider and phone-bridge checks. Verify a real call separately with the checklist in [judge/INBOUND.md](judge/INBOUND.md).

Run the regression suite with **python -m unittest discover -s tests -t .** (tests that need the ONNX model fail until you run `python setup_model.py`). The 24 call-journey checks are `python -m unittest tests.test_call_journeys`, and `python tools/journey_bench.py` prints the journeys × languages table. For private rehearsal cases install PyMuPDF and set SWARSETU_STANDIN_XLSX and SWARSETU_REHEARSAL_KB to the workbook and knowledge ZIP paths. Private files live in the git-ignored `private/` folder (stand-in workbook in `private/standin/`, KB PDFs and source notes in `private/kb/`). Rebuild the team KB with `python tools/kb/make_kb.py` and `python tools/kb/build_facts.py`. The [results and reproduction steps](judge/rehearsal-results.md) describe the local test environment. With SWARSETU_STANDIN_XLSX set, `tests.test_standin_all_customers` re-checks every banking journey for all 100 stand-in customers against the workbook, and `tests.test_sample_customers` covers the sample logins.

| Local measurement | Baseline | First revised run | Retest after tuning |
| --- | ---: | ---: | ---: |
| Correct outcomes across 13 languages, five prompts each | 29/65 | 62/65 | 65/65 |
| English product reference or clarification | 1/28 | 27/28 | 28/28 |

Retests reused the same prompts. For an independent check, see the [held-out benchmark](judge/heldout-benchmark.md). It has 40 questions written by a separate agent from only the brief, the KB PDFs and the stand-in workbook, frozen before running, and scored **20/40 automatically (19/40 after manual review)**. Rerun it with `python tools/heldout_bench.py`.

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

### Inbound AI line and performance checks

- Assign an owned inbound-capable number (Twilio or Plivo, for keypad input) to the Bolna agent that uses the SwarSetu custom model. Set BOLNA_INBOUND_NUMBER in E.164 format only after the first-call checklist passes. The number is public. Never use the bank support number here.
- Run **node tests/voice_endpoint.cjs** for synthetic pause tests. Groq/Sarvam capture can start transcription after 360 ms of silence. Resuming speech discards provisional text. Only a completed recording can dispatch a banking turn. The shorter endpoint applies to selected read questions. Other turns retain the longer pause.
- For real browser calls using this capture path, inspect **performance.getEntriesByName('swarsetu.voice.response')** in DevTools. Durations run from estimated end of speech to playback scheduling or the voice start event. They exclude speaker hardware delay. No transcript or account data is attached. The 1.5 second target is unverified.
- **python tools/check_live_bridge.py** explicitly targets production using BOLNA_BRIDGE_SECRET from the environment. It sends six simultaneous general-help requests with no call ID, so no customer data is touched and nothing is dialled. Compare cold and warm runs separately. HTTP durations exclude telephony, transcription and synthesis.
- See [local multilingual evaluation](evaluation/p0_results.md) for the workbook checks.
