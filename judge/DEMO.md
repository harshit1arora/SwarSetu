# SwarSetu judge desk

This build has four data modes. Stand-in mode uses the private rehearsal workbook and optional knowledge pack. Ordinary sandbox users keep their current desk. Fixture mode uses two explicitly invented customers in `judge/fixture.json`. Organizer mode starts empty and requires the organizers’ workbook and a reviewed mapping. Always use a separate SQLite file per mode. Leave production environment variables unset for local judging.

## Run on localhost

From the repository root in PowerShell, with Python 3.12 or 3.13:

```powershell
python -m pip install -r requirements.txt
python setup_model.py
python judge_demo.py --db judge-fixture.sqlite3 --mode fixture import-data
python judge_demo.py --db judge-fixture.sqlite3 --mode fixture serve --port 8803
```

Open http://127.0.0.1:8803/account and choose **Register**. Enter Customer ID `0001` and debit card last 4 `4101`, verify your own mobile with the SMS code, then choose a username and password. For subsequent runs, log in with that username and password. Dataset modes have no free sign-up: every login is paired with exactly one customer. Reimporting the identical snapshot preserves changes and receipts. Use a fresh database filename for a fresh trial.

Without MSG91 keys, an administrator can still pair an existing login from a second terminal:

```powershell
python judge_demo.py --db judge-fixture.sqlite3 --mode fixture pair YOUR_USERNAME 0001
python judge_demo.py --db judge-fixture.sqlite3 --mode fixture operator-key
```

## Try a sample customer (no registration, no SMS)

On a server running stand-in data (`--mode standin`), the **Try a sample customer** section under the log-in form at `/account` (and `/customer`) signs you in as one of three synthetic stand-in customers with one click. It is sandbox only: it is not offered in fixture or organizer mode, and `SWARSETU_SAMPLE_CUSTOMERS=0` turns it off.

| Button | Customer ID | Debit card last 4 | What to try |
| --- | --- | --- | --- |
| Sample customer 1 | CIF83526008 | 8045 | Value ₹1,07,559.07 and Platinum savings, FD, home loan, credit card |
| Sample customer 2 | CIF26376341 | 1053 | Value ₹49,203.91 and Royale savings, loan, credit card |
| Sample customer 3 | CIF46042350 | 5370 | Royale ₹3,87,072.91 and Digital savings, FD, credit card |

- The sample MPIN for wallet approvals is **246813**, shown on screen after sign-in. It works only for the sample users. No SMS code is sent or needed for them, even where SMS step-up is switched on.
- Each sample login puts that customer's debit-card settings back to the imported values, so changes from an earlier judge do not carry over.
- Limits: 10 sample logins per 10 minutes per address and 300 per day in total.
- If a team tester has registered one of these customers with a real mobile, that button answers *registered to a team tester* and the other two still work.

## Register and log in on stand-in data

```powershell
python judge_demo.py --db judge-standin.sqlite3 --mode standin import-data --workbook PATH_TO_XLSX --rehearsal-pack PATH_TO_KB_ZIP
python judge_demo.py --db judge-standin.sqlite3 --mode standin serve --port 8805
```

1. Open http://127.0.0.1:8805/account and choose **Register**.
2. Enter a Customer ID and the debit card's last 4 digits from the table below. A wrong pair shows *Details do not match our records* (5 tries per 10 minutes).
3. Enter your own mobile number and the SMS code. Workbook mobile numbers are synthetic and never receive an SMS.
4. Choose a username and a password of at least 10 characters. You land on the desk, signed in.
5. Log out, then log in with the username and password. Five wrong passwords lock the login for 10 minutes. **Forgot password?** takes the username and registered mobile, sends an OTP, and sets a new password.
6. Ask “Mere Value account mein kitna balance hai?” as CIF83526008. Expected answer: ₹1,07,559.07.
7. Registering the same Customer ID again shows *This customer is already registered. Log in or reset your password.*

| Customer ID | Debit card last 4 | Account with the card | Balance |
| --- | --- | --- | --- |
| CIF83526008 | 8045 | Value | ₹1,07,559.07 |
| CIF26376341 | 1053 | Value | ₹49,203.91 |
| CIF46042350 | 5370 | Royale | ₹3,87,072.91 |

Card block, ECOM/POS/ATM changes and disputes still need a fresh OTP on the registered mobile plus wallet approval.

Use the operator key only in the separate operator page at `/operator`. Open the signed-in caller’s `/desk` in another tab. Select Hinglish and start the call. The browser asks for microphone permission. The script below also works by typing when a speech provider is unavailable.

## Five-minute demonstration

| Time | Caller or operator action | Expected evidence from practice customer 0001 |
|---|---|---|
| 0:00–0:45 | Ask “Tell me about the fixture deposit.” Then ask whether the bank guarantees a cryptocurrency return. | The complete practice terms distinguish 5% general and 5.5% senior for the same twelve-month deposit. The source and version appear under the reply. The unsupported question gets a clarification. These are invented practice rates. |
| 0:45–1:40 | Ask “Meri next EMI kab hai, aur kitni baaki hain?” Then “aur kitni baaki hain?” and “FD maturity?” | Both loan turns say 12 January 2027 and eight remaining instalments. The separate FD matures 14 August 2027. Compare to `customers[0].loan` and `.fd` in the fixture file. |
| 1:40–2:25 | Ask “Show recent transactions”, choose Value, then “Just the latest one”. | The agent clarifies which account. The latest Value entry is the 5 December 2026 practice refund, a credit of ₹60.00. Digital and Value have distinct balances; the Digital balance is genuinely zero. |
| 2:25–3:50 | Start a fresh chat. Ask “Temporarily block my card”, choose Digital, then say “Sorry, doosre account ka.” Open **Review request**. | The first proposed target ends in 4101. The correction creates a different approval for 4102. The wallet reads back the operation and masked digits. Approve there. Check the receipt and ask “Value card status”. For the cancellation variant, decline in the wallet before approving. |
| 3:50–5:00 | Ask to speak to a human representative. Open the operator inbox and claim the case. | The customer hears a case reference. The operator receives the same case, language, routing team and trace. Expand the recent interaction record to see authentication, clarification, lookup, pending approval and outcome. This transfer reaches a simulated inbox. |

For the card walkthrough, start with an unused fixture database if that card was already blocked. A cross-customer check can use a second login explicitly paired to 0002 in the same database. Its Digital balance is ₹120.00.

## Verification commands

```powershell
python -m unittest discover
python tools/bench_judge_http.py
python -m unittest tests.test_inbound tests.test_upgrades tests.test_judge
```

For the optional headless browser integration install Playwright for Node (`npm install --no-save --package-lock=false playwright`, then `npx playwright install chromium`). Run `python tools/bench_browser.py`. Set `BROWSER_EXECUTABLE` if using an existing Edge or Chrome binary. The harness starts a new loopback server and fresh database and closes them after the test. It simulates recognition and playback boundaries; it does not access your microphone.

The optional Windows offline audio harness uses `espeakng-loader`, `openai-whisper`, `scipy`, CPU PyTorch and Whisper base. Install those separately and run `python tools/bench_judge_audio.py` and `python tools/bench_judge_audio.py --all-languages`. The first run may download model weights. These tests generate audio, recognize it, submit the resulting transcript and time the first synthesized reply buffer. For the regional suite, topic-opening turns are typed.

The local benchmark accepts `SWARSETU_MODEL_DIR` for an existing MiniLM model directory. Real browser cloud speech requires `AZURE_SPEECH_REGION` and `AZURE_SPEECH_KEY`. A real inbound call requires a public HTTPS `PUBLIC_ORIGIN`, a configured Twilio number with incoming webhook `/phone/incoming` and completion webhook `/phone/status`, `TWILIO_PHONE_NUMBER`, `TWILIO_AUTH_TOKEN`, and a paired chat or a registered mobile. Standalone OTP also requires `TWILIO_ACCOUNT_SID` and `TWILIO_VERIFY_SERVICE_SID`. Keep keys and the operator credential out of transcripts and screen recordings.

## Organizer handover

Keep the workbooks and recordings outside Git. The pending inputs are Customer_Master, Last_5_Transactions, the data dictionary, account/card mapping, CASA/TD KB, Assets KB, MF/HI/LI/3-in-1 material, the 23 April 2026 rates sheet, and Rec1, Rec2_Eng and Rec3_Eng_Hin. The participant information workbook is a separate file.

After inspecting those inputs, map the real column headings and values in a reviewed JSON manifest. `judge_demo.workbook` accepts `version`, `customer_sheet`, `transaction_sheet`, `customer_id`, `accounts` (one column mapping per slot), `products` (loan/fd/credit column mappings), `transaction_columns`, `flags`, `directions` and optional `reviewed_articles`. An article needs a topic, source location, version and reviewed language texts. Keep material conditions together in each reviewed answer. Source span accuracy and translations must be checked against the originals before publication.

```powershell
python judge_demo.py --db judge-organizer.sqlite3 --mode organizer import-data --workbook ORIGINAL.xlsx --mapping REVIEWED.json
```

Compare the displayed counts to 100 customers and 1,742 transaction rows and independently inspect the customer row and transaction ledger used in the demonstration. The importer rejects ambiguous numeric identifiers, orphan transactions and incompatible card mappings. Monetary and date reconciliation against the organizer workbook remains pending.

## Live acceptance session

Before dial-in, privately enroll consenting test mobiles and bind the corresponding signed-in synthetic accounts using the pairing command above. For browser-assisted authorization use the same bound account on the desk, select the language and enter its short-lived pairing code on the dialled call. For standalone OTP/MPIN use an enrolled phone and the configured verification provider. Configure the number to POST incoming voice to PUBLIC_ORIGIN/phone/incoming and terminal call events to PUBLIC_ORIGIN/phone/status. Disable recordings and exclude keypad payloads from any proxy or provider diagnostics shared with judges.

1. Use a fresh, private test database and independently inspect the source rows and document sections first. Enter the expected answer and masked reference before each attempt. Select fresh eligible cards or reset using a new isolated database between destructive fixture scenarios.
2. Run `python tools/live_call_score.py init ../live-acceptance.csv`. Assign at least three pseudonymous speakers across both languages. Reserve unseen wording or fresh speakers for reruns. The sheet allocates six scenarios per language and one English smoke call. Ask for a task (e.g. find out when payment is due and how many remain) and let the speaker choose their words.
3. Call the configured number. Choose language; authenticate on keypad privately. For a corrected request, check the final four digits and operation, approve separately, then independently read both card states. Include one interruption, one correction within an utterance, ordinary background noise and a cancellation. Compare the case and context in /operator. Case creation or claim demonstrates inbox delivery. Record a human connection only with independent bridge evidence.
4. Append each failed attempt and fresh rerun with unique aliases. Fill actual outcome, completion, clarification count, failure and masked source. Record first_audible_ms only from observed end of caller speech to first audible reply, omitting keypad entry. Leave unmeasured values empty. Run `python tools/live_call_score.py report ../live-acceptance.csv`. Keep the ledger outside Git.
5. Lead the five-minute walkthrough above with the strongest consented Hindi or Hinglish carrier attempt once available. Until then, demonstrate the signed fixture correction explicitly as a replay.

For organizer import, the existing command now prints workbook and mapping SHA-256 digests, linked/unlinked transaction and duplicate counts before database insertion. Preserve the private console report and capture validation errors separately. Compare totals and independently derive the answer key by inspecting the originals. Include source sheet/row or document page, qualifications, category, tenure and effective date. Review the two rate variants, unsupported question, FD maturity, corrected account and zero/missing cells before treating this as organizer evidence.

## Stand-in rehearsal from the original XLSX

Start from reviewed Git revision `1ce5c4f58d6e8468d5462054e440b5ce039237c8`. Use a dedicated local database. Extract only the XLSX from the supplied loader archive to a private directory outside the checkout. The mapping in `judge/standin_mapping.json` describes the supplied columns. Both phone and desk dispatch use the same database and pairing. The archived Python loader and patch are unnecessary.

```powershell
$env:SWARSETU_STANDIN_XLSX = (Resolve-Path ../private-standin/standin.xlsx).Path
python judge_demo.py --db ../private-standin/accept-standin.sqlite3 --mode standin import-data --workbook $env:SWARSETU_STANDIN_XLSX
python -m unittest test_standin_journeys
python -m unittest discover
python judge_demo.py --db ../private-standin/accept-standin.sqlite3 --mode standin serve --port 8807
```

Create a local login at /account. In a second terminal use `python judge_demo.py --db ../private-standin/accept-standin.sqlite3 --mode standin pair USERNAME CIF_FROM_ROW_2` as the local administrator. Read the CIF privately. An unpaired session cannot retrieve the loan. For standalone dial-in, enroll the consenting test mobile while signed in to this same rehearsal account so its mobile identity belongs to the paired owner. Enter OTP and MPIN on the phone keypad only.

Prepare a private six-call ledger with `python tools/live_call_score.py init ../private-standin/live-six.csv --standin`; report using `python tools/live_call_score.py report ../private-standin/live-six.csv`. Each row has space for what was actually heard, masked before/after states and receipt count. The first two tasks use row 2. The four corrected-card tasks need a separately supplied rehearsal customer with two linked cards. Use pristine snapshots for each attempt. Ask the speakers to use their own phrasing. Count a dial or call setup failure as an attempt, and leave the timing blank unless audible output is measured. The authorised HTTPS rehearsal service must have the dedicated stand-in database, the same pairings and the incoming and status callbacks described above.

## Five-minute finale rehearsal on two isolated desks

The tested checkout started at `5d369112fd206587c8ec90dcb0c74501230469d8`. The following commands exercise local implementation commit 531fa9b4991dd18eb94c513a8c39f244984c0bc6 on that base. Set the private paths to your own copies. Install the normal requirements first. The opt-in PDF acceptance test also requires PyMuPDF. On a clean checkout run `python setup_model.py` or set SWARSETU_MODEL_DIR to the previously downloaded model directory.

```powershell
python -m pip install -r requirements.txt
python -m pip install pymupdf
$env:SWARSETU_STANDIN_XLSX = (Resolve-Path ../private-standin/standin.xlsx).Path
$env:SWARSETU_REHEARSAL_KB = (Resolve-Path "$env:USERPROFILE/Downloads/SwarSetu-knowledge-base.zip").Path
python judge_demo.py --db ../private-standin/finale-standin.sqlite3 --mode standin import-data --workbook $env:SWARSETU_STANDIN_XLSX --rehearsal-pack $env:SWARSETU_REHEARSAL_KB
python judge_demo.py --db ../private-standin/finale-fixture.sqlite3 --mode fixture import-data
python -m unittest discover
python tools/live_call_score.py report judge/acceptance-ledger.csv
```

Start each server in its own terminal. Use `python judge_demo.py --db ../private-standin/finale-standin.sqlite3 --mode standin serve --port 8808` and `python judge_demo.py --db ../private-standin/finale-fixture.sqlite3 --mode fixture serve --port 8809`. Open the first on 127.0.0.1 and the second on localhost so their session cookies stay separate. Pair their local logins using the earlier pairing command with the row-2 CIF and fixture customer 0001 respectively. Use a fresh fixture database per approval/cancellation attempt. The held-out acoustic trials and Twilio callback simulations have separate benchmark entries.

| Time | Show | Independent evidence |
|---|---|---|
| 0:00–1:00 | Stand-in desk, Hindi. Ask about a 13-month monthly-payout FD. Compare general and senior rates. | Open the supplied December KB4 PDF at page 2. Point to amount ceiling, effective date and the 12-month-one-day to 15-month row. |
| 1:00–2:05 | Same desk, personalized EMI lookup and short follow-up. | In the private workbook inspect Customer_Master row 2, EMI_Due_Date and EMIs_Left. The reply cites this row and gives 15 January 2027 and 150. |
| 2:05–3:40 | Explicitly switch to the two-card practice desk. Request a temporary block, select Digital, correct to Value, review the new request and approve. | Show the invalidated first request, A active, B temporarily blocked, one receipt. The regression independently reads bank_card and audit. For cancellation use a pristine copy. |
| 3:40–5:00 | Ask an unsupported question, then request a representative. Open the matching local operator inbox. | Show language, verified-session event, clarifications, earlier lookups, action state and case stage. Case creation and operator claim are observable. A staffed voice bridge requires separate connected-call evidence. |

For the field run copy the blank [planned ledger](acceptance-ledger.csv) to private storage. Update build to the actual deployment SHA and dataset to the isolated snapshot used on that call. Assign three consenting speakers; give them the task in the scenario column. Record every dial including setup failures, with a separate row and unique alias for every rerun. If using one rehearsal number, switch between authorized isolated dataset deployments between call groups while the line is idle. Re-enroll/pair callers in each isolated environment. Never attach the two-card fixture to an organizer or stand-in customer. Record actual acoustic measurements only with consent and outside authentication.
