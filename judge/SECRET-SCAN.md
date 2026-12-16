# Secret scan of the git history (16 December 2026)

`python tools/secret_scan.py` reads every added line in every commit on every branch (138 commits). It prints masked
matches only. History was not rewritten.

| Check | Result |
|---|---|
| `.env` files ever committed | None (only `.env.example`) |
| Groq, Anthropic, OpenAI, Sarvam, AWS, Google and GitHub keys, Slack tokens, private keys | None |
| Postgres URLs with a password | None |
| Password/secret/token assignments | 7. All test fixtures ("correct-horse-battery", "temporary-password", "new-password-456", "fixture-signing-secret", "local-unit-test-token"), plus a false positive in the bundled speech SDK. |
| Indian mobile-number patterns | Placeholders (9000000001…, 9999999999, 9876543210 as a rejected MPIN pattern), toll-free-style test inputs and one hash fragment. One plausible-looking test number, +91 98111 22233 (an "unknown caller" in `tests/test_call_journeys.py`), was replaced with +91 90000 00098 in this branch. Older commits still contain it. |

Customer data is synthetic throughout (stand-in mobiles start with 5 and are not routable). The private workbook,
knowledge pack and recordings live in the git-ignored `private/` folder and were never committed.

**Action for the team.** During this pass a Groq API key from the local `.env` was echoed once into an assistant tool
log (not into any file or commit). Rotate that key in the Groq console.
