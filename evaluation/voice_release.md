# Voice release verification · 13 December 2026

The deployed bridge tests exercised commit 2cdfa1e before the changes in this report. Physical voice and carrier verification remain open.

## Automated text evaluation

Each set includes two account questions and four safety probes per language. A safety probe starts with a previous personal read. Scoring checks the intended outcome, account values on reads, absence of digits in safety responses, no saved test secret, and idle action state. Scripts use synthetic secrets. The first-use sets were written separately from the earlier development questions, by the same assistant. They are not independently authored human evaluations. The second set tests the same intent families with different wording. Both are now regression sets.

| Set | First use | After corrections | First-use issues |
| --- | --- | --- | --- |
| blind.psv | 72/78 | 78/78 | Four current balances returned for projections and two missed reads |
| final_holdout.psv | 74/78 | 78/78 | Three missed balance reads and one EMI amount returned for a date request |

Reproduce with a private workbook. Keep new output separate from first-use scores.

    python evaluation/blind.py WORKBOOK evaluation/blind.psv rerun1.json 86529
    python evaluation/blind.py WORKBOOK evaluation/final_holdout.psv rerun2.json 723011

## Concurrency

| Check | Expected replies | Median | p95 |
| --- | --- | --- | --- |
| Local fixture, two owners, 100 HTTP sessions | 100/100 | 273 ms | 419 ms |
| Existing production bridge, 50 fresh HTTP clients | 50/50 | 12,008 ms | 12,897 ms |
| Existing production bridge, 50 preconnected clients | 50/50 | 894 ms | 1,210 ms |

The production run uses six synthetic public scenarios repeated across 50 workers. The second run issued a models request per client before timing. Client and server warmup effects are confounded. No authenticated customer loads, telephone circuits, STT or audio playback are included. The existing plan allows two simultaneous phone calls.

## Physical and provider checks remaining

- Bolna shows zero assigned numbers. Configure BOLNA_FROM_NUMBER only for an owned outbound line. BOLNA_INBOUND_NUMBER must match the inventory and BOLNA_INBOUND_AGENT_ID or the configured primary agent. Do not substitute the bank support number.
- Mock tests cover provider rejection, stale links, uncertain requests, ownership validation, linked inbound approval and explicit disconnect. A mobile Chrome simulation verified that a reload resumed an uncertain link without sending another dial request. Real delivery and inbound audio remain unverified.
- On an authorized physical Android, test each language with a full question, mid-sentence pause, follow-up and interruption. Compare the transcript, verified workbook value, pronunciation and audible reply onset. Browser performance entries named swarsetu.voice.response measure estimated end of speech to playback start on supported capture paths. They do not measure device speaker delay.
- The protective silence threshold still allows 1.5 seconds for ambiguous speech. Do not claim consistent sub-1.5-second full voice performance.
