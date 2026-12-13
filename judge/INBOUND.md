# Inbound calls through Bolna

These are setup notes only. Nothing here has been run against a live Bolna account, phone
number or SMS template. Do the steps yourself when you are ready to go live.

## How a call works

1. A caller rings SwarSetu's own Bolna number. The Bolna agent calls `POST /bolna/session` with the
   call ID, the caller's number and the language.
2. SwarSetu hashes the number and looks it up among **registered** customers (the mobile bound at
   registration). Caller ID alone never unlocks data. It only decides whose MPIN to ask for.
3. A registered caller is asked to type their 6-digit **MPIN on the keypad** and press `#`. The
   agent passes the digits to `POST /bolna/mpin`. Five wrong MPINs lock account help for 10 minutes.
   A caller who prefers can ask for a **one-time SMS link** (`POST /bolna/sms-link`); opening it on
   the registered phone confirms the call.
4. After verification, every caller sentence goes to `POST /bolna/turn` and runs through the same
   call desk as the website: KB answers with source IDs, account lookups scoped to that customer,
   clarifications, transfers to named teams, and the closing summary (`end: true` means hang up).
5. Card changes (block, ECOM/POS/ATM on or off) are only *requested* on the call. They complete in
   the SwarSetu wallet with the MPIN (and SMS OTP where enabled). Saying "yes" on the call never
   changes a card.
6. Unknown or unverified callers only get general product answers from the team KB. Any account
   question gets "please verify with your MPIN" or "please register first".

The caller is never asked to *say* a PIN or OTP. If they do, the words are withheld from the
transcript and audit log, and the agent warns them.

## Environment variables

| Variable | Purpose |
| --- | --- |
| `BOLNA_WEBHOOK_SECRET` | At least 32 random characters. Bolna sends it as `Authorization: Bearer <secret>`. Without it every `/bolna/*` call returns 503. |
| `SWARSETU_PHONE_KEY` | Already required for registration. Keys the phone-number hashes. |
| `BOLNA_INBOUND_NUMBER` | SwarSetu's own Bolna number in `+91…` form. The home page shows **Call us directly** only when this is set. Never put AU Bank's real helpline here. |
| `PUBLIC_ORIGIN` | Needed for the SMS link (`https://…/verify-call#token`). |
| `MSG91_AUTH_KEY`, `MSG91_LINK_TEMPLATE_ID` | Optional. A DLT-approved MSG91 Flow template with a `link` variable for the one-time link. Without it, callers use the MPIN only. |

## Bolna setup steps

1. In Bolna, create (or open) the SwarSetu agent. Set its languages to English and Hindi.
2. Add four **custom functions** (API tools) that POST JSON with the header
   `Authorization: Bearer <BOLNA_WEBHOOK_SECRET>`:
   - `start_session` → `https://<your-site>/bolna/session` with `call_id`, `from_number` (the caller
     number Bolna provides for inbound calls) and `language`. Call it once at the start; say the
     returned `text`.
   - `verify_mpin` → `/bolna/mpin` with `call_id` and `digits`.
   - `send_link` → `/bolna/sms-link` with `call_id` and `from_number`.
   - `answer` → `/bolna/turn` with `call_id`, `text` (the caller's words) and `language`. Say the
     returned `text` exactly. If `end` is true, thank the caller and hang up. If `transfer` is set,
     say the reply and end the call; the case is in the operator inbox.
   - (optional) `end_call` → `/bolna/end` with `call_id` when the call ends.
3. Turn on **keypad (DTMF) input**. Bolna gathers the digits until `#` and passes them to the agent as
   a `dtmf_number:` message. Tell the agent: when a `dtmf_number:` message arrives after an MPIN
   prompt, call `verify_mpin` with those digits and never repeat them aloud.
4. Prompt rules for the agent: never ask the caller to speak a PIN, OTP, password or CVV; never
   answer banking questions yourself, always call `answer` and read its text; never invent rates.
5. Buy or connect a number in Bolna. In **Calling → Inbound**, turn on inbound calling, then use
   **Assign inbound agent**, pick the number and the SwarSetu agent, and save. (By API:
   `POST /inbound/setup` with `agent_id` and `phone_number_id`.)
6. Set `BOLNA_INBOUND_NUMBER` to that number on the server so the website shows **Call us directly**.
7. Test with a registered tester phone: call, enter the MPIN, ask *"Mere Value account mein kitna
   balance hai?"*, then *"that's all"*.

## Known limits and assumptions

- Keypad digits pass through Bolna's agent before reaching SwarSetu. Use the SMS link if that is not
  acceptable for your demo, and check Bolna's data-retention settings.
- The caller number comes from Bolna. SwarSetu trusts it only to pick whose MPIN to ask for.
- Dataset (Customer_Master) numbers are synthetic and are never sent SMS. Link a team member's real
  number to a synthetic customer with
  `python judge_demo.py --db judge-standin.sqlite3 --mode standin tester-phone CIF83526008 +91XXXXXXXXXX`.
- This bridge was tested with the Flask test client only (tests/test_call_journeys.py), not with a
  live Bolna call.
