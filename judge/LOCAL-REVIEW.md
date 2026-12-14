# Local evaluation

The baseline is Git revision 815f644. This comparison uses the synthetic stand-in workbook and the team's product and rate snapshot. It does not certify organizer approval or country-wide telephone coverage.

## Reproduce

Run in a separate test environment without production secrets. Set SWARSETU_STANDIN_XLSX to the private workbook. From the repository root:

~~~powershell
$env:PYTHON_DOTENV_DISABLED='1'
python -X utf8 tools/heldout_bench.py --out judge/graded-after.json
python -X utf8 tools/field.py judge/field-after.json --wallet
python -X utf8 tools/field.py judge/unseen-after.json --unseen
python tools/review.py
python -X utf8 -m unittest discover -s tests -t .
python tools/bench_sessions.py
node tests/voice_endpoint.cjs
node tests/mic-routing.cjs
node --test tests/voice-stream.test.cjs
~~~

Open review.html locally. The baseline and revision use the same checks, including workbook-derived dates for H12/H20 and FD interest for H18. The prior grade of 17/40 used stale expectations and missed an incorrect direction. H30 requests two settings at once. The desk asks which setting to handle first. No combined authorization is created.

The 78 development turns include six checks per language, one paired EMI follow-up and one adversarial rate prompt. The additional 39 were written separately after tuning by the same author. No cloud model was required. These tests do not check every word, every field, all customer combinations, or microphone recognition.

## Browser audio handoff

Start a localhost stand-in server on a disposable database. With Playwright available, set JUDGE_ORIGIN to its 127.0.0.1 origin and TEST_OPERATOR privately to that database's operator key. Run node tests/relay.cjs and node tests/farewell.cjs. A caller requests a person. In /operator claim the case, invite the caller and wait for their consent. Direct WebRTC audio needs compatible networks. If the connection fails the support case remains available. Signalling data expires and is cleaned during later signalling or call end. No call audio is stored by the relay.

## Operational limits

- The 100-session HTTP benchmark uses two synthetic accounts and 100 distinct chats. The baseline runner needed direct fixture session creation because free signup is disabled, and rupee formatting no longer prints zero paise. Both versions used the same updated runner. Local p50/p95 was 325.80/507.20 ms before and 347.67/517.99 ms after. This is a single run, without audio.
- The optional SWARSETU_ROUTER=followup classifier can repeat an already selected read only. Leave it unset for offline evaluation. If explicitly enabled with provider credentials, eligible short utterances can be sent to the configured model. Only a no-argument repeat request is accepted. Provider calls were mocked during tests.
- The numeric guard checks rendered primary-language loan, FD and credit detail amounts, percentages, dates and counts against the selected record. Other responses use the existing templates and sourced facts. Cross-language hallucination freedom is not guaranteed.
- The approved challenge files, physical Android trials, relay traversal across mobile networks, and deployed load and cost tests require separate evidence.
