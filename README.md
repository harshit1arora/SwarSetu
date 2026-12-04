# AUreka-2026---AU-Bank

# SwarSetu voice banking sandbox

Run `python server.py` in this folder, then open http://127.0.0.1:8765 in a desktop browser. Python 3.10+ and its standard library are sufficient. The server binds only to loopback. The SQLite file holds synthetic cards, operation status and block receipts. Each new call provisions a fresh two-card wallet.

1. Choose English, Hindi or Hinglish and start a call. Press **Speak** to interrupt playback and record a turn. Try “Mera debit card kho gaya hai. Can you block it?” You can also type.
2. Open **Open banking app** in the separate tab. Enter the displayed pairing code and demo PIN. Select one card and approve its block within five minutes.
3. Return to the call desk. The committed receipt appears and is read aloud when speech synthesis is available. Ask “Ab replacement kaise milega?” The assistant cites the bundled demonstration article.
4. Try a fresh call and decline the request, or end the call while approval is pending. The wallet must stay unchanged. Request a representative to create a simulated support case.

Speech recognition and voices come from the browser and OS. Some browsers send microphone audio to their speech service. Use invented details. Hinglish uses the Hindi recognition locale. Switch the selector to choose the reply language. The intent router uses a bounded phrase vocabulary; open-ended questions trigger clarification or a simulated handoff. The pairing credentials are visible by design for a one-person demo. There are no live AU Bank accounts, phone numbers, replacement orders or external bank connections.

Run `python test_flow.py` for isolated HTTP integration tests. Use `python server.py --port 8766 --db demo.sqlite3` for a separate instance.

## Audio, approvals and operator handoff

Open **Check microphone and speaker** on the call desk, select a language, play the sample and try a short phrase. The check displays the recognized words without sending them to the call controller. During a call, **Replay last reply slowly** repeats the latest assistant message using its original language.

The call desk and customer app show the five-minute approval window. An expired or declined request can be retried from the call desk. The new operation needs a fresh selection and confirmation in the customer app.

Ask for a representative to create a case. Visit **Operator inbox** in the footer and enter the operator key for the running database. Run `python server.py --operator-key` in this project directory to display the key for the default database. For a custom database, include the same `--db` argument as the running server. The inbox shows the issue, language and card status and supports claiming and resolving cases. The key is held in page memory until lock or reload.


### Browser acceptance test

From the repository root on Windows with Edge installed, install Playwright with `npm install --no-save playwright`. Create a local `work` directory and run `python server.py --port 8771 --db work/feature-qa.sqlite3` in one terminal. Run `node tests/feature-flow.cjs` in another. Use a disposable QA database. This test simulates speech input and playback and exercises all three languages.
