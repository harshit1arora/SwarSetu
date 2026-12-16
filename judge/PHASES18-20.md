# Live banking desk and evaluation

Use a fresh local standin database with sample login enabled. Only run this against synthetic data.

    python judge_demo.py --db ../desk-test.sqlite3 --mode standin serve --port 9180

From a second terminal in the checkout, run

    python -m unittest tests.test_live_desk
    python -m evaluation.desk_holdout
    python -m evaluation.desk_browser

The HTTP runner needs requests. The mobile-width browser runner needs Playwright for Python and Chrome. It injects final recognition events and substitutes speech output. It exercises the UI, real HTTP turns and PDF download, without measuring audio quality.

## Independent rerun

Give a separate reviewer the task of writing one question asking about the next EMI and one asking to block a debit card without specifying duration, in each language. Keep phrasing private until the build is frozen. Supply UTF-8 JSON mapping each of en, hi, mix, mr, gu, ta, te, kn, ml, bn, as, pa and or to a two-string array in that order. Run python -m evaluation.desk_holdout --cases reviewer.json. The four checks per language use sample 1. They compare the loan data, available choices, proposed target and refusal to skip approval. No request should be approved by this runner.

## Local results and boundaries

- Authored HTTP set passed 52/52. No independently supplied blind set was available.
- Chrome at 390 × 844 passed 13/13 typed and 13/13 simulated speech-event journeys with loan progress, deposit panel and export. The English typed run also checked balance and card choice.
- Isolated permanent blocks with simulated SMS verification passed 13/13 after fixing card selection across duration clarification. Approval stays in the wallet. A proposal is never a completion receipt.
- The owner-scoped summary includes saved balance, loan and deposit snapshots plus completed actions matched to audit and receipt records. The image-based PDF has a separate readable HTML equivalent. Use the HTML for assistive technology. Manual screen-reader and physical phone validation remain open.
- Separate CPU Whisper base diagnostic on one synthetic balance recording per language reached the intended account choice in en, mix, te, kn, ta, bn, pa and or. It missed hi, mr, gu, ml and as. This measures routing after transcription, not word accuracy. Cloud speech was unavailable. No acoustic latency or live microphone claim is supported.

## Manual acceptance

Open the desk, select sample customer 1, request the next EMI, then ask for a debit card block. Verify 30 of 180 paid, 150 remaining and card ending 8045. Choose the duration, review in the separate wallet and cancel unless using a disposable database. End the call and compare the HTML summary and PDF with history. Check focus return, keyboard navigation, native-script rendering, and announcements with a screen reader. Repeat using physical microphone input and record time to first audible reply separately from completion.
