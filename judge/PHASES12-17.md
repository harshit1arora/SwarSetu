# SwarSetu · Voice and operations

## Local review

Run the existing stand-in demo, sign in with a sample customer and open /desk. Expand **Your financial insights** for a dated account view. Recorded debits are bounded to 1,000 per account in 120 days. Category names come from merchant keywords. Duplicate and recurring patterns are review prompts only. Month comparisons require recorded debits in both comparable periods. Low funds compare each account independently against an upcoming EMI, without assuming which funds the loan.

Use **Data saver** to prefer installed speech and native recognition. When recording with the cloud fallback, it omits speculative previews and trims trailing silence. Streaming requires a compatible browser or the configured streaming SDK. The single-recording recognisers still require a final upload. Timing starts at estimated end of speech and uses browser output events. A barge-in can be intentional. Measure recognition against human-labelled audio before claiming an accuracy or accidental interruption rate.

Ask about screen sharing or a lost phone. A second warning in a call requires signing back in and disables approvals for that call. For an unexpected debit, describe the payment and check the retrieved matches before asking for a dispute. Do not enter real credentials in chat.

## Dedicated inbound line

The signed Twilio adapter is opt-in. Supply a voice-enabled number, HTTPS PUBLIC_ORIGIN, TWILIO_PHONE_NUMBER in E.164, TWILIO_AUTH_TOKEN and SWARSETU_INBOUND=1 to the server environment. Disable call recording and redact keypad input in provider logs. Configure POST /phone/incoming as the voice URL and POST /phone/status for terminal call events. Never commit tokens. No number is included.

* With customer mode and SWARSETU_PHONE_AUTH=otp, configure the existing server SMS provider and phone binding secret. A widget alone is insufficient. Use a verified, enrolled customer with a stored MPIN. Dial directly, choose English, Hindi or Hinglish by speech or keypad, enter SMS code, then MPIN followed by #. Ask for the EMI. Request a card change, review the card suffix and operation on the keypad and approve with MPIN. End with goodbye. Check final provider status and the receipt. No browser is required in this mode.
* In customer mode without OTP phone configuration, the signed-in browser offers a five-minute pairing code when a line is configured. Enter it by keypad. The wallet stays separate. Browser and QR calling remain available without a line. Other languages are browser-only.

## Operations

Open /operator using the operator key for this database. The report covers up to 1,000 recent calls and 50,000 events over seven days. No raw customer conversations are in the report. A reviewed intent is customer feedback, not independently scored accuracy. Resolution is an outcome proxy. Browser audio samples are client-reported and should not be used for billing. Active counts use the last included event within 15 minutes.

Postgres uses the existing connection pool, shared SQL quotas and per-owner transaction locks. Card approval retries use the existing operation and audit receipt. Only aggregate reports are Redis-cacheable. Set SWARSETU_REDIS_URL to a dedicated rediss:// endpoint or loopback Redis and install requirements. Optional background rollup command is python -m backend.operations in a persistent worker with the same DB configuration. On a serverless host without a worker, reports refresh on demand. Speech circuit state is per process. The report shows the reporting process only. Set SWARSETU_COST_PER_CALL_INR for a flat-rate estimate. Without configured pricing, cost is unknown.

## Measured local burst results

Run python -m evaluation.session_burst from the repository root. These are single-run application benchmarks with Flask's WSGI test client, synthetic data, 16 workers, one customer and independent call IDs in a burst. Elapsed time includes queueing from burst start through verified EMI lookup. Each burst used a fresh database. Runs overlapped other local tests. There was no network, real speech, telephony or production database in this benchmark.

| Calls | Before journeys/s | After journeys/s | Before P95 | After P95 | Errors before / after |
|---:|---:|---:|---:|---:|---:|
|100|13.10|31.21|7.494 s|3.072 s|0 / 0|
|500|12.66|32.03|38.035 s|14.932 s|0 / 0|
|1,000|10.70|29.17|89.632 s|32.637 s|0 / 0|

The change reused a warm SQLite connection under the existing writer lock. These results cannot establish simultaneous live voice capacity. Repeat on isolated staging Postgres, real Redis and provisioned speech channels before making capacity claims.
