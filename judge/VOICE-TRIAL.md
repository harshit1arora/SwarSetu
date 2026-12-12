# Local voice rehearsal

Use a personal test account and synthetic bank data. The shared demo cannot request phone calls. Vercel previews keep calling disabled. Production requires explicit configuration.

## Local settings

Use the ignored .env.voice.local file in the project root. Keep both API keys and the bridge secret private. The application reads this file on startup. Supply SARVAM_API_KEY, BOLNA_API_KEY, BOLNA_AGENT_ID and BOLNA_INBOUND_NUMBER (international format). BOLNA_BRIDGE_SECRET must be a unique random value of at least 32 characters. Never use a provider key as the bridge secret. Enable VOICE_TRIAL_ENABLED=1 only after checking available credits, disabling paid top-ups, and configuring the agent. Keep a stable SWARSETU_PHONE_KEY and configure the existing MSG91 verification flow for the local test account.

Run the web app with a local SQLite database and run the relay in a second terminal.

~~~sh
python -m flask --app app run --host 127.0.0.1 --port 8831
python tools/bolna_relay.py
~~~

Expose only the relay on 8833 through a temporary HTTPS tunnel. Leave 8831 private. Stop the tunnel after testing. Bolna cannot call a loopback URL directly.

## Provider configuration

1. Follow [Bolna custom inference](https://www.bolna.ai/docs/custom-llm-inference). Register model swarsetu with the tunnel URL followed by /bolna/v1 and authenticate with BOLNA_BRIDGE_SECRET. Keep the full caller message history, with no summary, prefilled user messages or extra tools. The adapter expects consecutive turns in order, including the call link. Test that Bolna preserves these fields.
2. Choose the custom model in an isolated agent. Configure the desired speech languages and voices in Bolna. Set a short hard call duration limit in the provider dashboard and disable automatic redials. A suitable greeting is “Namaste, this is the SwarSetu demo. Ask a general question or read the eight digits of your call link. Never share an OTP or PIN.” Use a neutral synthetic-data demo. Check recording and retention settings before dialing.
3. Associate an existing inbound-capable number with the agent and check its actual cost. No number is provisioned by this code. Use the agent ID for [callbacks](https://www.bolna.ai/docs/quickstarts/api). Callbacks have no local timer or daily quota. A second active callback is refused. Monitor provider credit use. Incoming calls can incur charges independently.
4. For browser voice, Sarvam processes complete speech turns via Saaras v4 and Bulbul v4 Flash. Assamese uses the existing voice fallback. The local cap is 80 Sarvam requests per database per day, including recognition and synthesis. The browser path and the phone provider's audio configuration are independent.

## Production callbacks

Configure VOICE_TRIAL_ENABLED=1, BOLNA_AGENT_ID, BOLNA_API_KEY, BOLNA_BRIDGE_SECRET and SARVAM_API_KEY in Vercel Production only. Preserve DATABASE_URL and SWARSETU_PHONE_KEY. Point the swarsetu-vercel custom model at the HTTPS production origin with /bolna/v1 and use the same bridge secret as its bearer token. Include SWAR_LANG=hi (or the corresponding locale) and SWAR_REF={swar_ref} in each language prompt. No relay is needed on Vercel.

Sign in with a personal test account, verify the mobile number and choose Request a call. Call me now submits one outbound request. Bolna trial numbers also need provider verification. The provider chooses its outbound number and can report busy even after accepting a request. Production allows six requests per user per ten minutes. End the call on the handset to stop billing.

Only direct inbound pairing uses the spoken link and signed-in confirmation. With SWAR_VOICE_PERSONA=fixture in sandbox mode, the simulated Hindi, Hinglish and English profile supports per-call mock card changes. SWAR_PUBLIC_DEMO_LOAN accepts a sample ISO date and remaining count separated by a comma. No real card is changed. Actual linked wallet approvals remain separate.

Run python -m unittest tests.test_voice_providers for simulated provider coverage.
