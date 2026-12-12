# SwarSetu

**AUreka · UC3 · Multilingual Inbound Voice Agent**

[Open the demo](https://swarsetu-nine.vercel.app/) · [Call desk](https://swarsetu-nine.vercel.app/desk) · [Judge guide](judge/DEMO.md) · [Rehearsal results](judge/rehearsal-results.md)

SwarSetu lets callers ask banking questions, follow up about their account and report a lost card. A separate wallet requires approval before a simulated block takes effect. All accounts and transactions are synthetic. No action affects an AU Bank account.

**Language options** — English, Hindi, Hinglish, Gujarati, Marathi, Tamil, Telugu, Kannada, Malayalam, Bengali, Punjabi, Assamese and Odia.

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

## Five-minute demo

1. Sign in, open the call desk and choose a language.
2. Select **Start call** and ask “What’s my available balance?” Pause for the reply. Use text if voice capture is unavailable.
3. Ask “Show my recent transactions.” Follow up about a payment. Try an unsupported question and check whether the agent asks for clarification.
4. Say “I lost my debit card.” Review the masked digits. If you selected the wrong card, correct it before approving in the separate wallet.
5. Ask about replacement, end the call and open history to check the outcome and receipt. A request alone should leave the card unchanged.

For an EMI demonstration, load a judge dataset first. Ask “मेरी अगली ईएमआई कब है?” followed by “और कितनी बाकी हैं?”

## How a turn works

~~~mermaid
flowchart TD
    Web[Call desk or typed chat] --> API[Flask and shared handlers]
    Phone[Optional inbound phone webhook] --> API
    API --> Router[Intent and follow-up routing]
    Router --> FAQ[Knowledge retrieval]
    Router --> Account[Authenticated account lookup]
    Router --> Clarify[Clarify or offer handoff]
    Router --> Request[Pending card request]
    Request --> Wallet[Separate wallet approval]
    Wallet --> Check[Validate owner, card and request state]
    Check --> Store[(SQLite or PostgreSQL)]
    Account --> Store
~~~

The router can use a model to interpret a request. Account values come from the selected dataset. Product answers depend on available sources. The backend enforces action permissions. A spoken instruction cannot approve a block.

## Data modes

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

## Optional configuration

Set environment variables on the server. Use [.env.example](.env.example) as a starting point for Groq. Keep local secrets in an ignored .env file and use the hosting provider’s secret settings for deployments.

| Capability | Configuration |
| --- | --- |
| Persistent hosted storage | DATABASE_URL for PostgreSQL. Size SWARSETU_POOL_SIZE against the database connection budget across all instances. |
| Browser origin and Google login | PUBLIC_ORIGIN must match the exact site origin. Configure GOOGLE_CLIENT_ID and authorize that origin in Google. |
| Model-assisted routing | GROQ_API_KEY and optionally GROQ_MODEL, or OPENAI_API_KEY |
| Groq speech recognition | GROQ_API_KEY and SWARSETU_GROQ_SPEECH=1 |
| Azure speech | AZURE_SPEECH_KEY and AZURE_SPEECH_REGION |
| Inbound calls | Configure the [phone adapter](backend/inbound.py) and point Twilio at /phone/incoming and /phone/status over HTTPS. |

## Verification and limitations

Run the regression suite with **python -m unittest discover**. For private rehearsal cases install PyMuPDF and set SWARSETU_STANDIN_XLSX and SWARSETU_REHEARSAL_KB to the workbook and knowledge ZIP paths. The [results and reproduction steps](judge/rehearsal-results.md) describe the local test environment.

| Local measurement | Baseline | First revised run | Retest after tuning |
| --- | ---: | ---: | ---: |
| Correct outcomes across 13 languages, five prompts each | 29/65 | 62/65 | 65/65 |
| English product reference or clarification | 1/28 | 27/28 | 28/28 |

Retests reused prompts. These checks include safe refusals and cover selected fields and references. They cannot establish general accuracy, speech quality or zero hallucinations.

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

## SMS verification for card actions

On Vercel, each pending wallet action requires a fresh SMS check plus explicit approval. Local runs enforce the same gate when MSG91_WIDGET_ID is present or SWARSETU_REQUIRE_OTP=1. The offline fixture suite uses simulated approvals.

Configure SMS_PROVIDER=msg91, MSG91_WIDGET_ID, MSG91_WIDGET_TOKEN, MSG91_AUTH_KEY and a separate stable SWARSETU_PHONE_KEY generated with Python secrets.token_hex(32). Keep secrets out of Git. Changing the phone key invalidates existing number matches.

Use a personal test account. On the landing page, open the profile menu and verify the phone. Older profiles must reverify once to create a keyed fingerprint because only a suffix was previously saved. This migration cannot establish bank ownership. A bank deployment must use an authoritative registered number and a verified recovery process.

Select the card in the wallet. Enter the registered mobile number and use the SMS widget within three minutes or before request expiry, whichever comes first. Never dictate a code. Check the masked digits before approving. The shared demo account cannot approve on the hosted site. The legacy telephone adapter cannot authorize a protected change without a wallet grant.
