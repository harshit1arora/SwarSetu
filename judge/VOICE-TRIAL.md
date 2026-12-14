# Voice providers

SwarSetu is inbound only. There is no "request a call" button, no outbound dialling and no Bolna API key
on the server. Phone setup, the custom-model bridge, keypad MPIN and the first-call checklist are in
[INBOUND.md](INBOUND.md).

## Browser voice (Sarvam)

Set `SARVAM_API_KEY` and `VOICE_TRIAL_ENABLED=1` on the server. The browser desk then sends complete
speech turns to Sarvam Saaras v4 (code-mix mode for Hinglish) and plays Bulbul v4 Flash replies.
Assamese uses the browser's own voice. The local cap is 80 Sarvam requests per database per day,
including recognition and synthesis. On Vercel, voice needs Production with `DATABASE_URL` and a stable
`SWARSETU_PHONE_KEY`; previews keep it off.

For a local phone rehearsal, keep secrets in the ignored `.env.voice.local`, run the app on 8831 and
`python tools/bolna_relay.py`, and expose only the relay through a temporary HTTPS tunnel.

Run `python -m unittest tests.test_voice_providers` for the mocked provider and bridge checks.
