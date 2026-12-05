# SwarSetu voice banking sandbox

Install Python dependencies with `python -m pip install -r requirements.txt`, then run `python setup_model.py` once to download and verify the pinned tokenizer and multilingual encoder (about 135 MB). Run `python server.py` and open http://127.0.0.1:8765. The server binds only to loopback. The SQLite file holds synthetic cards, operation status and block receipts. Each new call provisions a fresh two-card wallet.

1. Choose a language from the navbar or call desk and start a call. Press **Speak** to interrupt playback and record a turn. Try “Mera debit card kho gaya hai. Can you block it?” You can also type.
2. Open **Open banking app** in the separate tab. Enter the displayed pairing code and demo PIN. Select one card and approve its block within five minutes.
3. Return to the call desk. The committed receipt appears and is read aloud when speech synthesis is available. Ask “Ab replacement kaise milega?” The assistant cites the official AU Bank replacement guidance.
4. Try a fresh call and decline the request, or end the call while approval is pending. The wallet must stay unchanged. Request a representative to create a simulated support case.

Speech recognition and voices come from the browser and OS. Some browsers send microphone audio to their speech service. Use invented details. The picker offers English, Hindi, Gujarati, Marathi, Tamil, Telugu, Kannada, Malayalam, Bengali, Punjabi, Assamese, Odia and Hinglish. Hinglish uses hi-IN; each other language requests its Indian speech locale. Spoken replies use locally stored neural recordings. The demo assembles receipt digits on the device’s local server. English, Hindi, Hinglish, Gujarati, Marathi, Tamil, Telugu, Kannada, Malayalam and Bengali use Indian female neural voices. Assamese, Odia and Punjabi use language-specific Meta MMS voices. Speaker timbre varies by language. These are synthesized recordings. Microphone recognition remains browser-dependent. Typed conversation works without a speech engine. Switch the selector to choose the reply language. A multilingual MiniLM sentence encoder runs locally with ONNX Runtime. It ranks paraphrases for banking intents and reviewed answer passages, including Roman-script Hinglish. Minimum similarity and separation from the second-best intent are required. Uncertain questions lead to clarification or a sandbox handoff. The answer library is a dated snapshot. AU links appear with each informational answer. The pairing credentials are visible by design for a one-person demo. There are no live AU Bank accounts, phone numbers, replacement orders or external bank connections.

Run `python test_flow.py` for isolated HTTP integration tests. Use `python server.py --port 8766 --db demo.sqlite3` for a separate instance.

## Audio, approvals and operator handoff

Open **Check microphone and speaker** on the call desk, select a language, play the sample and try a short phrase. The check displays the recognized words without sending them to the call controller. During a call, **Replay last reply slowly** repeats the latest assistant message using its original language.

The call desk and customer app show the five-minute approval window. An expired or declined request can be retried from the call desk. The new operation needs a fresh selection and confirmation in the customer app.

Ask for a representative to create a case. Visit **Operator inbox** in the footer and enter the operator key for the running database. Run `python server.py --operator-key` in this project directory to display the key for the default database. For a custom database, include the same `--db` argument as the running server. On the original desktop workspace, that command is `python server.py --db ../../work/live.sqlite3 --operator-key`. The inbox shows the issue, language and card status and supports claiming and resolving cases. The key is held in page memory until lock or reload.

### Knowledge and intent tests

Run `python -m unittest test_flow test_language` after model setup. The tests cover paraphrases, linked answers, unknowns and approval boundaries. The reviewed summaries, official URLs, review dates, translations and retrieval examples are in `au_knowledge.json`. To use another model directory, set `SWARSETU_MODEL_DIR`.

### Browser acceptance test


From the repository root on Windows with Edge installed, install Playwright with `npm install --no-save playwright`. Create a local `work` directory and run `python server.py --port 8771 --db work/feature-qa.sqlite3` in one terminal. Run `node tests/feature-flow.cjs` in another. Use a disposable QA database. This test simulates speech input and playback and exercises all three languages.


### Regional browser acceptance tests

Run a separate test server on port 8772 with a disposable SQLite database. Set SWARSETU_TEST_DB to its absolute path, install Playwright and Chromium (or set SWARSETU_BROWSER to a browser executable), then run `node tests/regional-flow.cjs`. Each regional language is exercised on a phone viewport through a sourced FAQ, a lost-card request, separate approval, receipt, replay and operator case resolution. The test uses simulated speech events. It does not establish recognition accuracy or audible voice quality on a physical device.

## Accounts and saved conversations

The call desk, wallet and history require an active account session. Use **＋ New chat** to close the active call and start a fresh one. **Chat history** contains the account’s greetings, turns, cited AU links and block receipts. The server stores these in the SQLite file passed to --db (sandbox.sqlite3 by default). Pre-login demo sessions have no verified owner and are not assigned to an account. Audio input is not recorded by the application.

Google Identity Services is optional. Create a **Web application** OAuth client in your Google Cloud project, configure its consent screen, and add the exact sandbox origin under Authorized JavaScript origins (e.g. http://localhost:8765 when using localhost). Set GOOGLE_CLIENT_ID to the public web client ID before launching the server. No client secret is needed. Password login works independently. The server verifies Google’s signed ID token, audience, issuer, expiry and a one-use browser-bound nonce. It keys accounts by Google subject and keeps them separate from password accounts.

## Dial-in demo

Use a voice-capable Twilio number. In Vercel Production set `TWILIO_PHONE_NUMBER` to its E.164 number, `TWILIO_AUTH_TOKEN` to its owning account’s auth token (sensitive), and `PUBLIC_ORIGIN` to the exact public HTTPS origin with no trailing slash. Redeploy after changing environment variables.

In the number’s Voice configuration set **A call comes in** to HTTP POST at `https://swarsetu-nine.vercel.app/phone/incoming`, and **Call status changes** to POST at `https://swarsetu-nine.vercel.app/phone/status`. Use the public domain that matches PUBLIC_ORIGIN. The server verifies Twilio's signature and called number before admitting the call.

Sign in on the call desk, select English, Hindi or Hinglish and start a chat. Dial the displayed number and enter its single-use ten-digit phone code within five minutes. Keep the desk open. Speak your lost-card request, use **Open banking app** to approve the demo card, then return to the dialer and press **1** for the confirmation, receipt and replacement guidance. Caller ID alone does not identify or authorize a user. Hang up when finished. The browser desk remains available in all 13 languages.
