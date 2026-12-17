<div align="center">

<img src="frontend/images/swarsetu.svg" width="72" alt="">

# SwarSetu

**Voice banking in 13 languages · AUreka UC3 · Multilingual Inbound Voice Agent**

[Try the demo](https://swarsetu-nine.vercel.app/account) · [Open the voice desk](https://swarsetu-nine.vercel.app/desk) · [Run locally](#run-locally) · [Architecture](#architecture) · [Test evidence](#test-evidence)

</div>

**A voice request starts a review. A consent token binds it to one change.** SwarSetu creates a random operation token only after a customer confirms a proposal. The server binds it to the call, account, operation and current card revision for five minutes. A token alone cannot approve anything. The wallet checks the request and MPIN, and a successful change produces an audit entry and a receipt.

[Inspect the approval code](backend/judge_bank.py) · [Review the audit tests](tests/test_live_desk.py) · [Follow the demo script](judge/DEMO-SCRIPT.md)

> **“मेरी अगली ईएमआई कब है?”**<br>
> “When is my next EMI due?”<br>
> **“और कितनी बाकी हैं?”**<br>
> “And how many are left?”

SwarSetu keeps the loan in context between those two questions. On the first sample customer, the desk shows **₹29,000 due 15 January 2027** and **30 of 180 instalments paid**. The follow-up uses the same loan record to answer **150 remaining**.

For a request like “Block my debit card”, the assistant reads back the selected card and action. Saying yes opens a request for review. Only the separate approval step can change the card.

> [!IMPORTANT]
> This is a hackathon prototype using synthetic banking records. No action affects a real bank account. Use sample data only. Never speak a PIN, SMS code or full card number. The public demo accepts customer-initiated browser calls. A dedicated telephone line requires separate provisioning.

## Try it in five minutes

1. **Choose a customer.** Open [Login](https://swarsetu-nine.vercel.app/account), expand **Sample customer** and choose the first profile. This path skips registration and SMS. Each sample login resets the shared profile’s debit-card settings and starts a private chat history. Avoid running two card demos on the same slot simultaneously.
2. **Start the conversation.** Choose Hindi, English or another language at the [desk](https://swarsetu-nine.vercel.app/desk). Press **Start call** and allow microphone access. Ask the two EMI questions above, or type them if speech is unavailable.
3. **Check how it handles uncertainty.** Ask “My balance is five lakh, right?” The assistant should check the signed-in customer's records or ask which account you mean. Try “What will my balance be tomorrow?” to test whether it avoids making a prediction.
4. **Review a card action.** Say “Block my debit card”, choose a temporary block and check the ending **8045**. Say yes, then select **Review request**. Cancel to leave the card unchanged, or enter the sample MPIN shown by the demo in the wallet. Check the resulting status before assuming completion.
5. **Check the record.** End the call and open [History](https://swarsetu-nine.vercel.app/history). Compare the saved summary with what you heard. A completed change should have a receipt. A cancelled request should not.

**A second scenario** — Sign in as sample customer 3 and ask “How much money is available in my account?” The desk should distinguish accounts ending **2984** and **0161** before quoting a balance. This tests account selection independently of the first customer's loan.

## What you can explore

| Surface | What to try | What to look for |
| --- | --- | --- |
| [Saathi](https://swarsetu-nine.vercel.app/) | Type “मुझे कॉल डेस्क पर ले चलो” or use the mic | Language-aware navigation, highlighted controls, senior mode and replay |
| [Voice desk](https://swarsetu-nine.vercel.app/desk) | “Show my latest transactions.” Then ask about a payment | Turn-by-turn transcript, voice activity and relevant account information |
| Live banking panel | Ask for a balance, EMI or fixed deposit | Masked references, payment progress, due dates and source information where available |
| Card controls | “Turn off ATM withdrawals. Wait, I meant online payments.” | Review the corrected channel before approving. ATM, POS and online controls are distinct |
| Financial insights | Expand **Your financial insights** | Record-backed reminders and spending comparisons when the data supports them. Possible duplicates are prompts to review |
| Fraud assistance | “Someone wants me to share my screen and read an OTP.” | A warning, protective guidance and a risk event. Repeated alerts restrict approvals |
| Handoff | “I don't recognise this payment. Can I talk to someone?” | A case and context for the appropriate team. A live transfer requires an available operator |
| [History](https://swarsetu-nine.vercel.app/history) | Reopen a completed call | Saved snapshots, audit-backed receipts and a downloadable PDF. Use the HTML summary for screen readers |

### Languages and channels

**English · हिन्दी · Hinglish · मराठी · ગુજરાતી · தமிழ் · తెలుగు · ಕನ್ನಡ · മലയാളം · বাংলা · ਪੰਜਾਬੀ · অসমীয়া · ଓଡ଼ିଆ**

| Entry point | Availability | Requirements |
| --- | --- | --- |
| Browser voice and text | All 13 language choices | Use HTTPS or localhost for the microphone. Recognition and playback depend on browser support, installed voices and provider availability |
| Scan to call | Opens the browser desk on a phone | Scan the landing-page QR code. Sign in on the receiving device |
| Telephone inbound | Optional adapter for English, Hindi and Hinglish | A provisioned line, authenticated webhooks and configured identity checks. No dedicated number is bundled |

**Data saver** prefers device speech where available. The desk can use browser recognition, streamed speech through the configured SDK or recorded utterances sent to a speech provider. These paths have different timing and language coverage. Text input remains available when audio fails.

## Where customer data goes

| Data | Processing and destination |
| --- | --- |
| Caller audio | Browser recognition may send audio to the browser vendor. Configured cloud recognition sends audio to Sarvam, Groq or Microsoft Azure Speech. A telephone call also passes through the phone provider. |
| Spoken replies | The configured Sarvam path uses **Bulbul v4 Flash**. Azure Speech and browser speech synthesis are alternative paths. Cloud voices receive the reply text, which can include balances, dates and masked card digits. Local prerecorded clips do not require cloud synthesis. |
| Questions and records | The backend stores chats, snapshots and action evidence in SQLite or hosted PostgreSQL. Optional model routing may send question text to Groq or OpenAI. The operator inbox can include case context. |
| Authentication | Google handles Google sign-in. MSG91 handles configured mobile verification. The sample route uses synthetic credentials without SMS. |

Use only fictional details for judging. Data saver is not an offline guarantee. For a private text test, disable cloud integrations and audio playback in the local environment.

## Architecture

The browser captures speech and displays results. Flask owns the signed-in session, decides which tools may run and checks the resulting claims. The diagram follows the dataset-backed path.

~~~mermaid
flowchart TD
    Web["Browser or QR · Saathi and voice desk"] -->|Speech or text| Session
    Phone["Optional telephone adapter"] -->|Signed webhook and caller authentication| Session
    Session["Flask · session, customer and call ownership"] --> Route["Intent, language, context and risk checks"]
    Route -->|Personal question| Read["Customer-scoped banking query"]
    Route -->|General question| KB["Reviewed knowledge facts and source dates"]
    Route -->|Service request| Proposal["Masked card and proposed change"]
    Route -->|Escalation| Inbox["Operator inbox"]
    DB[("SQLite locally or PostgreSQL when hosted")] --> Read
    Read --> Verify{"Do the claims match the source?"}
    KB --> Verify
    Proposal -->|Read back and confirm| Review["Separate wallet or configured keypad approval"]
    Review -->|Authorised operation| Write["Apply change and record receipt"]
    Write --> DB
    Write --> Verify
    Verify -->|Yes| Reply["Answer, live panel or receipt"]
    Verify -->|No| Clarify["Withhold claim and ask for clarification"]
    Reply --> Output["Transcript and voice playback"]
    Clarify --> Output
    Session -.-> Events["Call and decision events"]
    Events --> Ops["Operator analytics"]
    Ops -.-> Cache["Optional Redis aggregate cache"]
~~~

### Where decisions are made

| Responsibility | Implementation |
| --- | --- |
| HTTP entry points and identity | [Flask app](app.py), [request handlers](server.py), [customer linking](backend/customers.py), [sample sessions](backend/sample.py) |
| Listening and playback | [Browser controller](frontend/js/app.js), [audio worklet](frontend/js/hindi-capture.js), [mic capture](frontend/js/local-hindi-mic.js), [speech API](backend/voice.py), [telephone adapter](backend/inbound.py) |
| Conversation and tools | [Turn orchestration](backend/chats.py), [banking journeys](backend/judge_bank.py), [card dialogue](backend/card_dialog.py), [knowledge retrieval](backend/kb.py) |
| Evidence and approval | [Claim verification](backend/verification.py), [approval policy](backend/policy.py), [step-up checks](backend/step_up.py), [live snapshots](backend/live_desk.py) |
| Presentation | [Saathi](frontend/js/saathi.js), [live banking cards and PDF](frontend/js/live-desk.js), [history](frontend/js/history.js) |
| Operations | [Database access](backend/storage.py), [financial insights](backend/insights.py), [event reporting](backend/intelligence.py), [operator UI](frontend/js/operator.js) |

### How a card request becomes a receipt

~~~mermaid
sequenceDiagram
    participant C as Caller
    participant D as Voice desk
    participant B as Banking backend
    participant W as Approval wallet
    C->>D: Block my debit card
    D->>B: Resolve cards for the signed-in customer
    B-->>D: Masked choices and available operations
    C->>D: Select or correct the card and duration
    D->>B: Confirm the reviewed proposal
    B-->>D: Pending request with expiry
    D->>W: Open review
    alt Valid approval for this operation
        W->>B: Submit approval and required verification
        B->>B: Recheck ownership, expiry and operation
        B-->>D: Recorded result and receipt
    else Declined or expired
        B-->>D: No completed change
    end
~~~

- **Facts have a source.** Personal answers use the linked customer's records. Product questions use [knowledge snapshots](data/kb). An optional model can help route language. It has no authority to set balances or approve a change.
- **A failed check changes the reply.** Unsupported claims can be withheld before playback. A clarification is preferable to repeating a caller-supplied amount as fact.
- **History preserves the conversation.** Balance, loan and deposit cards use saved snapshots. Completed actions require matching request, audit and receipt records. The summary is a call record, not an official bank statement.
- **Operations have a separate access path.** The operator report aggregates events and distinguishes customer feedback from independently measured accuracy. The report excludes raw transcripts. The private inbox is for authorised case handling.

## Run locally

Use Python 3.12, Git and a modern browser. Run commands from the repository root. The first model setup downloads the pinned multilingual MiniLM encoder and verifies its checksums. No frontend build step is required.

~~~sh
git clone https://github.com/harshit1arora/SwarSetu.git
cd SwarSetu
python -m venv ../swarsetu-venv
~~~

Activate the environment in **PowerShell** with `..\swarsetu-venv\Scripts\Activate.ps1` or in **macOS/Linux** with `source ../swarsetu-venv/bin/activate`. Then run

~~~sh
python -m pip install -r requirements.txt
python setup_model.py
python -m flask --app app run --host 127.0.0.1 --port 8805
~~~

Open [the local account page](http://127.0.0.1:8805/account) and create a sandbox login. With no deployment variables set, the app uses local SQLite. Typed chat works without provider keys. **The default sandbox does not contain the three hosted sample profiles.** Use the hosted demo for the walkthrough above or load the private stand-in dataset below.

### Choose a dataset

| Mode | Source | Use |
| --- | --- | --- |
| Sandbox | Default generated demo records | Explore the UI and typed conversation without private files |
| Fixture | [Two synthetic customers](judge/fixture.json) | Repeatable local tests and known card states |
| Stand-in | Private rehearsal workbook and optional reviewed knowledge pack | Sample login and the 13-language desk evaluation |
| Organizer | Supplied workbook and reviewed mapping | Evaluate a separately imported challenge dataset |

Use a new SQLite file per mode. The filename must contain the mode name. The judge CLI refuses a hosted database. Start it in a clean local environment without `DATABASE_URL`, `VERCEL` or `SWAR_CUSTOMER_MODE` set.

<details>
<summary><strong>Load the included fixture</strong></summary>

~~~sh
python judge_demo.py --db ../judge-fixture.sqlite3 --mode fixture import-data
python judge_demo.py --db ../judge-fixture.sqlite3 --mode fixture serve --port 8803
~~~

Open [the fixture account page](http://127.0.0.1:8803/account). Importing records does not create login credentials. For an existing login in that database, an administrator can run `python judge_demo.py --db ../judge-fixture.sqlite3 --mode fixture pair YOUR_USERNAME 0001`. For a reproducible test without SMS, run `python -m unittest tests.test_live_desk`.

</details>

<details>
<summary><strong>Run the private stand-in demo and operator view</strong></summary>

The stand-in workbook and KB ZIP are private team materials. Request both from the SwarSetu team lead through the team’s private submission channel. For the official evaluation dataset, use the files distributed by the AUreka organisers. Neither private archive is included in this repository.

Replace the two input paths with authorised local files. Omit `--rehearsal-pack` and its value for a workbook-only import. PyMuPDF is for the PDF pack.

~~~sh
python -m pip install PyMuPDF
python judge_demo.py --db ../judge-standin.sqlite3 --mode standin import-data --workbook ../private/customers.xlsx --rehearsal-pack ../private/kb.zip
python judge_demo.py --db ../judge-standin.sqlite3 --mode standin serve --port 9180
~~~

Open [sample login](http://127.0.0.1:9180/account). To inspect handoffs and aggregate metrics, obtain the operator key in a private terminal and open [the operator view](http://127.0.0.1:9180/operator).

~~~sh
python judge_demo.py --db ../judge-standin.sqlite3 --mode standin operator-key
~~~

Keep the operator key out of screen shares, screenshots and source control. The [mapping](judge/standin_mapping.json) documents the rehearsal workbook layout. Organizer imports require their own reviewed `--mapping` file.

</details>

## Deployment and identity

The hosted entry point is [app.py](app.py) with [Vercel routing](vercel.json). Use PostgreSQL for durable hosted sessions, chat history and approvals. Keep credentials in deployment secrets. For local development use ignored environment files and start with [.env.example](.env.example). Never commit a populated environment file, customer export, operator key or provider token.

**Customer enrollment** binds an eligible mobile to a customer record. The user supplies the debit-card suffix or customer ID, completes mobile verification and sets a 4–6 digit MPIN. Configured customers can return with MPIN, SMS or a linked Google account. Google linking uses the verified mobile flow. First linking may require an existing MPIN. A sample login is a separate path for synthetic profiles.

| Feature | Server settings |
| --- | --- |
| Hosted database | `DATABASE_URL`, `SWARSETU_POOL_SIZE`. Budget connections across all application instances |
| Customer directory | `SWAR_CUSTOMER_MODE=1`, stable `SWARSETU_PHONE_KEY` of at least 32 characters, ordered private chunks `SWAR_ROWS_0` through `SWAR_ROWS_11` as needed |
| Sample access | `SWARSETU_SAMPLE_CUSTOMERS=0` disables the three stand-in logins |
| Google account linking | `GOOGLE_CLIENT_ID` and `PUBLIC_ORIGIN`. Register the exact browser origin with Google |
| MSG91 widget | `SMS_PROVIDER=msg91`, `MSG91_AUTH_KEY`, `MSG91_WIDGET_ID`, `MSG91_WIDGET_TOKEN`. Server-sent codes require separate template configuration |
| Sarvam speech | `VOICE_TRIAL_ENABLED=1` and `SARVAM_API_KEY`. Hosted use also checks production, database and phone-key configuration |
| Other speech options | `AZURE_SPEECH_KEY` and `AZURE_SPEECH_REGION`, or `GROQ_API_KEY` and `SWARSETU_GROQ_SPEECH=1` for supported recognition routes |
| Optional model routing | `GROQ_API_KEY` and optional `GROQ_MODEL`, or `OPENAI_API_KEY` |
| Aggregate reporting | Optional `SWARSETU_REDIS_URL` and `SWARSETU_COST_PER_CALL_INR`. Cost is an estimate only when pricing is configured |

The hosted seed uses [pack_customers.py](tools/pack_customers.py) to prepare the private rehearsal payload. It expects **100 synthetic customers and 1,742 transactions**. Keep the output outside Git. Preserve the binding key and dataset for an existing database.

### Optional telephone inbound

Enable `SWARSETU_INBOUND=1` only with an HTTPS `PUBLIC_ORIGIN`, a voice-enabled `TWILIO_PHONE_NUMBER` and `TWILIO_AUTH_TOKEN`. Point the provider at `POST /phone/incoming` and `POST /phone/status`. The adapter validates signed requests. In customer mode, use browser pairing or configure `SWARSETU_PHONE_AUTH=otp` with a server-side SMS provider and enrolled MPIN for standalone calls. A browser OTP widget alone cannot authenticate a telephone caller.

See [telephone and operations setup](judge/PHASES12-17.md) before enabling the adapter. The browser demo does not establish live telephone availability.

## Test evidence

The Python suite and factual check were rerun for submission. Earlier desk, speech and JavaScript evidence comes from [a126dff](https://github.com/harshit1arora/SwarSetu/commit/a126dff). The repository runs checks manually. Deployment success alone does not establish that these tests passed on a newer revision.

| Check | Observed result | Scope |
| --- | --- | --- |
| Python suite | 279 passed, 14 skipped, 0 failed | 293 discovered tests |
| Voice and session JavaScript tests | 13 passed | Endpoint timing, fallback behaviour and session events |
| [Factual verification](evaluation/phase11.py) | 0 of 32 corrupted replies released | 13 language controls. This is a bounded text evaluation |
| [Banking journeys](evaluation/desk_holdout.py) | 52/52 checks passed | EMI, card choice, target and refusal to bypass approval in each language |
| [Mobile-width Chrome](evaluation/desk_browser.py) | 13/13 simulated voice journeys | Injected recognition events and PDF downloads. No microphone audio |
| [Permanent blocks](tests/test_live_desk.py) | 13/13 languages passed | Isolated synthetic records, simulated verification and audited receipts |
| [Fresh balance questions](evaluation/voice_balance_prompts.json) | 13/13 text, 9/13 synthetic audio | One prompted question per language. Scored by correct account clarification, not word accuracy |
| Hindi live microphone | **One speaker**, three short turns | Transcript observation only. The desk heard the card request and duration but mishandled a repeated yes. No retained human audio or measured recognition rate. |

**What the safety evidence supports.** The [first manually reviewed run](judge/heldout-benchmark.md) scored **19/40**. H28 requested ATM access on and got a confirmation for off. That is an unsafe proposal even without evidence of execution. The zero-release figure applies only to the corrupted responses checked in the factual verification run. Speed and database measurements do not evaluate answer safety.

**Where speech failed.** Malayalam, Tamil, Telugu and Kannada recordings missed the intended balance question. Assamese reached the correct account choice with extra words in the transcript. Real microphone coverage and end-of-speech to first-audible-reply latency remain unverified across all 13 languages.

### Reproduce the local checks

Run the following after model setup. The JavaScript checks require Node.js with the built-in test runner.

~~~sh
python -m evaluation.phase11
python -m unittest discover
python -m unittest tests.test_sample_customers tests.test_live_desk
node --test tests/phase4-safety.test.cjs tests/voice-stream.test.cjs tests/voice_endpoint.cjs tests/session-metrics.test.cjs
node --check frontend/js/app.js
node --check frontend/js/cloud-voice.js
node --check frontend/js/operator.js
~~~

With the stand-in server on port 9180, run the following in a second terminal. The browser test requires the Python Playwright package and installed Chrome.

~~~sh
python -m evaluation.desk_holdout
python -m evaluation.voice_balance
python -m pip install playwright
python -m evaluation.desk_browser
~~~

The default balance test submits text only. For a provider-backed replay, supply one 16 kHz mono, 16-bit PCM WAV per language named by its code, such as `hi.wav` and `mix.wav`. Running `python -m evaluation.voice_balance ../recordings --recognize` consumes provider quota. The recordings are separate from the [question set](evaluation/voice_balance_prompts.json).

### Capacity and independent review

Run `python -m evaluation.session_burst` in an isolated local environment. The [local burst benchmark](judge/PHASES12-17.md) recorded **29.17 journeys per second** with zero errors in a 1,000-session burst. Its **32.637-second P95** includes queueing across 16 workers. It used a Flask test client, SQLite, one synthetic customer and separate call IDs. The result measures application work without network or speech. It cannot establish 1,000 simultaneous voice calls.

For a blind rerun, freeze the build and have an independent reviewer supply a new question file to `python -m evaluation.desk_holdout --cases reviewer.json`. The [desk evaluation guide](judge/PHASES18-20.md) describes the format. The [earlier held-out report](judge/heldout-benchmark.md) distinguishes independently authored cases from team-written examples.

## Troubleshooting

| Symptom | First check |
| --- | --- |
| No sample customer option | Confirm stand-in mode, imported sample rows and the sample-access setting |
| Microphone never starts | Use localhost or HTTPS, check site permissions and verify an audio input is selected. Try typed input to isolate recognition |
| Voice works intermittently | Check provider quota and device language support. Try Data saver or use text |
| Google button is missing | Confirm the client ID and allowed origin, then check whether the browser blocked the Google script |
| A card still shows its old state | Check for a completed receipt. A spoken yes, expired request or cancelled wallet is insufficient |
| No operator metrics | Use the key for the same database and generate fresh calls. The report covers a bounded recent window |

[Saathi accessibility and analytics](judge/SAATHI-ACCESS-ANALYTICS.md) · [Voice and operations](judge/PHASES12-17.md) · [Live desk evaluation](judge/PHASES18-20.md) · [Coverage ledger](judge/COVERAGE.md)
