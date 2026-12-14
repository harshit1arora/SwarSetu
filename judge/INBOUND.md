# Inbound calls through Bolna

Telephone calls are inbound only. The separate browser desk can use Bolna without a phone number.

The hosted **SwarSetu Inbound India** agent uses the **swarsetu-vercel** custom model at
`https://swarsetu-nine.vercel.app/bolna/v1`. Keep it separate from the browser agent, which
uses a short-lived desk reference. Never assign the browser agent to a telephone line.

Run `python tools/check_inbound_ready.py` with `BOLNA_INBOUND_AGENT_ID`, `BOLNA_API_KEY` and
`BOLNA_BRIDGE_SECRET` in the environment or ignored `.env.voice.local`. The check compares the
assigned Indian number with the published website number. It places no calls. Complete the
first-call checklist below to validate actual audio. Use only synthetic accounts and test MPINs.
For a new Indian Plivo rental, complete Bolna Compliance Settings before searching for numbers.
Publish the line only after assignment. Never substitute the caller's personal mobile.

## How a call works

1. The caller rings SwarSetu's Bolna number. Bolna answers with its welcome message, transcribes each
   caller turn and sends the whole conversation to SwarSetu as its **custom LLM**
   (`POST /bolna/v1/chat/completions`, OpenAI-compatible, bearer `BOLNA_BRIDGE_SECRET`).
2. Bolna fills two system variables into the agent prompt on every turn: `SWAR_CALL={call_sid}` and
   `SWAR_FROM={from_number}` (for inbound calls `from_number` is the caller). SwarSetu keys its call
   state on the call SID and hashes the caller's number.
3. **Caller ID** is matched against the keyed hashes of *registered* mobiles (the number bound at
   SwarSetu registration). A match only decides whose MPIN to ask for; it never unlocks data alone.
4. **Keypad MPIN before personal data.** When a registered caller asks about their account, SwarSetu
   asks them to type their 6-digit MPIN on the keypad and press `#`. Bolna delivers it as a
   `dtmf_number: <digits>` turn; SwarSetu checks it and never repeats, logs or stores it. Five wrong
   MPINs pause account help for 10 minutes. (Optional: "send me a link" texts a one-time link to the
   registered mobile via an MSG91 Flow template, when `MSG91_LINK_TEMPLATE_ID` is set.)
5. **Unknown or unverified callers** get general product answers from the team KB only. Any account
   question gets "please type your MPIN" (registered number) or "please register first" (unknown).
6. After verification every caller sentence runs through the same call desk as the website: KB answers
   with source IDs, account lookups scoped to that customer, clarifications, transfers to named teams,
   and the closing summary.
7. **Sensitive actions need a spoken yes, then wallet approval.** For a card block or an
   online/shop/ATM switch the agent reads back the change and asks "Shall I send this to your wallet?".
   Only after "yes" is a wallet request created, and the card changes only when the customer approves
   it in the SwarSetu wallet with their MPIN. A spoken yes alone never changes a card.
8. **Language** is detected from the caller's first words (English, Hindi or Hinglish on the phone),
   confirmed once ("I'll continue in Hindi…"), and switched automatically if the caller changes
   language later. Saying a language's name ("English please") fixes it for the rest of the call.

The caller is never asked to *say* a PIN or OTP. If they do, the words are withheld from the transcript
and audit log and the agent warns them.

Bolna retries are safe: a repeated request with the same history gets the same answer and runs nothing
twice. Why one bridge: the earlier function-call webhook (`/bolna/session|mpin|turn`) duplicated this
endpoint and relied on Bolna's own LLM to call the right function and never read digits aloud. With the
custom-LLM bridge every reply is decided by SwarSetu's control layer, so there is one path to test.

## Server settings (your hosting provider's secret settings, never Git)

| Variable | Purpose |
| --- | --- |
| `BOLNA_BRIDGE_SECRET` | At least 32 random characters (`python -c "import secrets;print(secrets.token_hex(32))"`). Bolna sends it as `Authorization: Bearer <secret>`. Without it every `/bolna/*` call returns 401. |
| `SWARSETU_PHONE_KEY` | Already required for registration. Keys the phone-number hashes; must stay stable. |
| `DATABASE_URL` | Required on Vercel so call state is shared across serverless instances. |
| `BOLNA_INBOUND_NUMBER` | SwarSetu's own Bolna number in `+91…` form. The home page's **Call us directly** shows it; when unset the dialog says **AI phone line coming soon**. 1800 numbers are rejected: never put AU Bank's helpline here. |
| `PUBLIC_ORIGIN`, `MSG91_AUTH_KEY`, `MSG91_LINK_TEMPLATE_ID` | Optional SMS-link route. Needs a DLT-approved MSG91 Flow template with a `link` variable. |

The inbound bridge uses BOLNA_BRIDGE_SECRET. Browser sessions separately require SWAR_WEB_VOICE=bolna, VOICE_TRIAL_ENABLED=1, BOLNA_API_KEY and BOLNA_WEB_AGENT_ID (or BOLNA_AGENT_ID).

## Bolna setup, step by step

1. **Add the custom model.** In Bolna open **Settings → Integrations**, filter by **LLM**, and on the
   **Custom LLM** card click **Add model** (or, in the agent, **Intelligence → LLM Provider →
   + Add custom LLM**). Fill in:
   - Provider: **Other (OpenAI-compatible)**
   - Model name: `swarsetu-vercel` (the hosted site) or `swarsetu` (a local tunnel)
   - Endpoint URL: `https://<your-site>/bolna/v1` (no trailing slash; the host must be public HTTPS)
   - API key: the value of `BOLNA_BRIDGE_SECRET`
   Save, then choose **custom** and this model on the agent's **Intelligence** tab.
2. **Prompt.** The prompt is not used to write replies (SwarSetu writes them), but it must carry the call
   variables. Put this line in the agent prompt, exactly, using Bolna's `{…}` system variables:
   ~~~text
   SWAR_CALL={call_sid} SWAR_FROM={from_number}
   ~~~
   Do not add tools/functions or a summariser; keep the full conversation history.
3. **Welcome message** (inbound style): *"Namaste, this is SwarSetu, AU Bank's demo voice assistant.
   You can speak in English, Hindi or Hinglish. Please never say a PIN or OTP aloud."*
4. **Keypad input.** On the agent's **Call/Calling** tab turn on **Keypad Input (DTMF)**. Keypad digits
   work on Twilio and Plivo numbers (and SIP trunks sending RFC 2833 events). They are **not supported
   on Exotel or Vobiz numbers**, so pick a number on a supported provider.
5. **Speech.** Choose a transcriber and voice that handle English, Hindi and code-mixed Hinglish
   (for example Sarvam Saaras with code-mix, and a Bulbul voice). Enable interruptions (barge-in).
6. **Hang-up.** Add a hang-up condition for when the agent has said goodbye ("Thank you for calling
   SwarSetu" / "धन्यवाद" / "dhanyavaad"); SwarSetu ends its side of the call at the same moment. Set a
   short maximum call duration while testing.
7. **Number.** Buy or connect a number, then use **Assign inbound agent**, pick the number and this agent,
   and confirm. (API: `POST https://api.bolna.ai/inbound/setup` with `agent_id` and `phone_number_id`.)
8. **Publish the number on the site.** Set `BOLNA_INBOUND_NUMBER` to that number on the server and
   redeploy. The home page's **Call us directly** now shows it.
9. **Register a tester.** Workbook mobiles are synthetic and can't receive calls or SMS. Link a team
   member's real mobile to a stand-in customer, register on the site with that mobile and set the MPIN:
   ~~~powershell
   python judge_demo.py --db judge-standin.sqlite3 --mode standin tester-phone CIF83526008 +91XXXXXXXXXX
   ~~~
   (On the hosted site use the equivalent tester link, then complete registration on `/account`.)

For a local rehearsal, run the app and `python tools/bolna_relay.py`, expose only the relay port through
a temporary HTTPS tunnel, and use that tunnel URL + `/bolna/v1` as the endpoint. Bolna refuses loopback
and private addresses.

## First real test call checklist

Tick each line on the first live call and note anything that differs.

1. [ ] Bridge reachable: `curl -H "Authorization: Bearer $BOLNA_BRIDGE_SECRET" https://<site>/bolna/v1/models`
       returns the model; the same call with a wrong secret returns 401.
2. [ ] Home page **Call us directly** shows the Bolna number (and not 1800…). With the variable removed it
       says **AI phone line coming soon**.
3. [ ] From an **unregistered** phone: ask "What is the FD rate for senior citizens?" → a KB rate with
       its source. Ask "What is my balance?" → "please register first", no figures.
4. [ ] From the **registered tester** phone, in Hindi: "मेरा बैलेंस कितना है?" → the agent confirms
       Hindi once and asks for the keypad MPIN. No balance yet.
5. [ ] Type a wrong MPIN + `#` → "did not match". Type the right MPIN + `#` → "you are verified".
       The digits are never read back.
6. [ ] "Mere Value account mein kitna balance hai?" → the masked account and the balance in rupees.
7. [ ] Switch language mid-call: "When is my next EMI?" → the reply comes back in English.
8. [ ] "Turn off ATM on my card" → the agent reads the change back and asks for yes. Say "yes" → "sent to
       your wallet". Check the card is **unchanged** until you approve in the wallet with the MPIN.
9. [ ] "My OTP is 123456" → safety warning; the operator inbox and transcript show no digits.
10. [ ] "I want to talk to a person" → a reference number and the right team; the operator inbox shows
        the case with a context summary.
11. [ ] "That's all, thanks" → closing summary, then the call hangs up.
12. [ ] Afterwards: the call appears in the customer's chat history and the operator friction report.
        Bolna's own call log keeps the transcript, including the `dtmf_number:` turn; check its
        retention settings.

## Known limits and assumptions

- Keypad digits pass through Bolna before reaching SwarSetu and appear in Bolna's call log. Use the SMS
  link if that is not acceptable, and review Bolna's data-retention settings.
- Caller ID can be spoofed, which is why it only selects whose MPIN to ask for.
- The phone line answers in English, Hindi and Hinglish. Other detected languages get English replies;
  the browser desk covers 13 languages.
- Tested with the Flask test client only (tests/test_call_journeys.py, tests/test_voice_providers.py),
  not with a live Bolna call.
