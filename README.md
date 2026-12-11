# SwarSetu

[Open the live voice banking sandbox](https://swarsetu-nine.vercel.app). All balances, transactions, card actions and disputes use synthetic data.

## Five-step demo

1. Sign in and start a chat. For phone enrollment, open **Account → Mobile sign-in or enrollment**, verify the mobile by SMS and set a six-digit MPIN. Enrolling while signed in links the existing account and its history. Mobile enrollment requires the configured Twilio Verify service.
2. Ask “What’s my available balance?” and “Read my last five transactions.” Ask a general banking question and open its AU source. The call desk shows reply latency.
3. Open **Test approval safeguards** and submit each challenge. Check the wallet status before and after. Start a genuine request by saying “My debit card was stolen.”
4. Open **Open banking app**, review the wallet, select a card and approve. On a configured phone line, dial from the enrolled number, choose English, Hindi or Hinglish, enter the SMS code and MPIN on the keypad, then request the block. Press 2 to review, enter the last four digits and re-enter the MPIN to approve. Hang up to cancel a pending request.
5. Listen for the receipt, ask for replacement guidance, then sign back in and reopen the chat. Request a representative or raise a disputed transaction for operator review.

## Architecture

```mermaid
flowchart TD
  Browser[Signed-in browser] --> API[Flask on Vercel]
  Browser <--> Speech[Azure streaming speech SDK]
  API --> Token[Short-lived speech token]
  Dialer[Registered mobile] --> Twilio[Twilio Voice and Verify]
  Twilio --> IVR[Signed webhook and OTP / MPIN checks]
  IVR --> Tools[Owner-scoped banking tools]
  API --> Tools
  Tools --> Router[Allowlisted LLM tool selection]
  Router --> Policy[Backend ownership and approval checks]
  Router --> FAQ[Local multilingual FAQ retrieval]
  FAQ --> Reply[Source-grounded paraphrase]
  Policy --> DB[(Neon Postgres)]
  API --> DB
```

The model proposes zero-argument tools. The server supplies the account, chat and wallet from the authenticated session. Only the separate approval endpoint or explicit, signed IVR confirmation commits a block. The operator inbox tracks dispute reviews. Password and Google sign-in remain available for accounts without mobile enrollment. Enrolled accounts use OTP and MPIN. The production Flask transport applies shared database-backed request budgets, with additional limits for verification, MPIN attempts and speech tokens.

### Configuration and verification

| Capability | Production environment |
|---|---|
| Core app | `DATABASE_URL`, `PUBLIC_ORIGIN` |
| LLM routing and paraphrasing | `GROQ_API_KEY`, optional `GROQ_MODEL` |
| Azure streamed mic input and speech output | `AZURE_SPEECH_KEY`, `AZURE_SPEECH_REGION` |
| Standalone dial-in and SMS verification | `TWILIO_PHONE_NUMBER`, `TWILIO_ACCOUNT_SID`, `TWILIO_AUTH_TOKEN`, `TWILIO_VERIFY_SERVICE_SID` |
| Google sign-in | `GOOGLE_CLIENT_ID` |

Configure the number’s incoming voice webhook as POST `/phone/incoming` and completed-call status callback as POST `/phone/status` on the public origin. Redeploy after changing credentials. Provider keys belong in server environment settings. Use an SMS-capable enrolled mobile and a voice-capable inbound number.

Install with `python -m pip install -r requirements.txt` and `python setup_model.py`. Run `flask --app app run` with PUBLIC_ORIGIN set to the exact local HTTP origin for the Flask transport. Run `python -m unittest discover` for regressions and `python evaluation/run.py` for the [per-language evaluation](evaluation/results.md). The loopback-only `python server.py` entry point supports core API development; use Flask for provider routes and request budgets.

## Limitations

- The 312-question benchmark measures text routing in fallback mode. It uses authored translations and four out-of-scope prompts per language. Speech accuracy, accent coverage, provider latency and live LLM quality require separate measurements.
- Browser and provider language coverage differ. Hinglish uses Hindi recognition. Check region-specific recognition and voice availability before a phone demo. If Azure is unavailable the desk can use browser recognition, prerecorded speech and device voices. Previously played public FAQ recordings can replay from browser cache. New conversational turns need network access.
- The phone path supports English, Hindi and Hinglish. Live SMS and calls require active provider credentials, a configured number and carrier delivery. Local IVR tests simulate SMS and signed provider events.
- Demo balances and transaction entries are stable per account; cards are issued per demo chat. A dispute creates a support case for review. No real funds move or bank cards change.
- LLM paraphrases may introduce errors. The app retains the official source link and falls back to reviewed text on provider failures. The finite AU source snapshot, similarity threshold of 0.52 and minimum score margin of 0.035 limit coverage.

See the [regional routing comparison](evaluation/regional_comparison.md) for the before-and-after results on 312 fresh questions.

[Punjabi, Tamil, Bengali and Assamese update: fresh evaluation across all 13 languages](evaluation/priority_comparison.md).

## Local judge demonstration

Use the [five-minute walkthrough](judge/DEMO.md), [coverage matrix](judge/COVERAGE.md) and [benchmark report](judge/BENCHMARK.md) to run the separate practice dataset and inspect its evidence.
