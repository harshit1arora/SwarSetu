# Saathi accessibility and session analytics

## Demonstration

1. Open the orange Saathi launcher on the home page. Switch on Senior mode. Ask “What is an FD?” and use replay. The glossary covers EMI, FD and OTP. Speech replay in the launcher depends on the voices installed on the device.
2. Enter “EMI”, then “हिंदी” while the choice is open. Choose the due date. Sign in with a sample customer. The outlined desk control starts a call with the translated question only after a tap.
3. Check the loan response and follow-up suggestions. The senior voice setting is 0.78×. Turning it off restores the normal voice preference. An interrupted eligible read-only session can be resumed for 15 minutes. A deliberate end clears resume. Approval requests cannot be resumed through this shortcut.
4. Return to Saathi. Try “Someone is asking for my OTP”, “Please share my screen” or “I see a suspicious payment”. A local warning takes precedence over navigation. Use fictional examples without codes. Spoken input still requires the speech provider.
5. Open AI transparency → Session analytics on the voice desk. Review the predicted language and intent. An unanswered rating does not count as correct or incorrect.

## Metric definitions

These are browser-tab diagnostics, not an organization-wide audit. An operator should use server events for authoritative decisions. Metrics are client-side, resettable and unsuitable for billing. The dashboard is in English.

- Language and intent accuracy count yes ratings divided by answered ratings. Only the latest outstanding prediction of each type is reviewable. A selected desk language is not counted as an automatic detection.
- Navigation compares Saathi navigation attempts with the requested destination loading in the same tab within five minutes. Authentication may intervene. This measures arrival only.
- Clarification rate divides prompts for clarification by submitted Saathi messages and completed desk turns. Unsupported counts unmatched Saathi queries and explicit unsupported, unavailable or missing-knowledge responses.
- A lookup counts once per call with a successful read intent. Completed actions count transitions to succeeded. Human escalation counts at most once per call. Neither a suggestion nor a pending approval counts as a completed action.
- Timings report median and p95 from the most recent 100 values for each measured stage. The Saathi measurement is speech end to recognition result. The desk separately measures turn API time and speech end to detected audio start. Browser estimates are not acoustic measurements.
- Failed monitored speech requests include HTTP and network errors. Aborted previews are excluded. On-device speech and alternative SDKs outside the instrumented routes are not metered.
- Configure STT_INR_PER_MINUTE and TTS_INR_PER_1000_CHARS on the server only if pricing is known. The estimate uses successful monitored provider responses with rates, using submitted 16 kHz mono signed 16-bit audio duration and synthesis input length. It excludes local clips, unknown prices, compute, database, networking, telephony, taxes and provider rounding. A partial total is marked when some requests are unpriced. Zero is an explicit rate, not the default.

The browser stores counters, bounded timing samples, a short-lived route and a language code. Metrics do not store questions, recordings, card numbers or account values. The call history and banking approval systems remain separate.
