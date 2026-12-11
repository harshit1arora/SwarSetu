# Challenge coverage

| Requirement | Implementation | Evidence and current status |
|---|---|---|
| Inbound call and authentication | inbound.py, phone_identity.py, mobile_auth.py | Signed webhook replay and simulated OTP/MPIN exercised. The phone menu offers English, Hindi and Hinglish. Real carrier connection, SMS and caller accents need a configured number and human callers. |
| Browser voice and corrections | app.js, cloud-voice.js, chats.dispatch | Mobile-sized browser harness runs the actual page, submits only a final result after interruption and reviews a corrected card. Low-confidence input cannot open approval. Echo handling, acoustic barge-in and device-specific TTS need live-speaker validation. |
| Customer-specific lookups | judge_demo.py, judge_bank.handle | Local authenticated fixture paths for balances, transactions, FD, EMI, credit and summary. Independent expected values in test_judge.py. Official reconciliation deferred until delivery of the source material. |
| Product QA | bank_article, judge_bank.handle | Complete reviewed answer, document location and version in desk and event log. Fixture examples cover eligibility and general/senior variants. Official pack indexing, coverage and span validation pending. |
| Safe operations | judge_bank.approve, separate /bank wallet | Temporary/permanent block, e-commerce, POS and ATM state overlays, expiry, cancellation, revision checks, retries and receipt rollback. Two calls racing on one card cannot both commit. All operations are simulated. |
| Handoff | cases, /operator, operator.js | A team-labelled case reaches a local operator with context and an event timeline. Operator can claim or resolve. Live agent bridge and connection to a staffed queue are unverified. |
| Audit and friction | chats.dispatch, bank_event, protected inbox | Operator can inspect recent interactions and repeated clarifications. Events exclude authentication values and the raw caller text. Separate authenticated chat history contains conversation content; credential filtering is heuristic. Production retention and external audit export are pending. |
| Grounded routing | Existing local classifier, judge_router.py | Judge mode reads from a paired dataset and approved fixture articles. Optional Claude classifier is read-only. Timeout, malformed output, unauthorized arguments and unwanted actions are regression tested. |
| Scale and reliability | mobile_auth.budget, storage.py, tools/bench_static.py | Public stylesheet no longer causes DB rate-limit writes. Concurrent localhost HTTP reads and overlapping controls measured. Postgres contention under production workloads, replica behavior and provider outages need a staging environment. |
| CI and demonstration | .github/workflows/regression.yml, tests/judge-browser.cjs | Local regression suite and judge browser test are reproducible. Remote CI execution, real phone audio and deployment are pending. |

## Architecture milestones

1. **Claude router — partial.** The optional classifier is restricted to read-only topics. Set `SWARSETU_ROUTER=claude`, `ANTHROPIC_API_KEY` and a model ID permitted for your account in `ANTHROPIC_MODEL`. Run `python tools/bench_judge_http.py --claude` against the same holdout as the local mode. The optional provider is used when local routing abstains. No live quality or latency advantage has been established. [Provider tool interface](https://platform.claude.com/docs/en/agents-and-tools/tool-use/define-tools)
2. **Verified cited answers — partial.** Fixture answers are rendered verbatim with their reviewed conditions and source. Model-generated paraphrasing and organizer-source numeric and citation fidelity have not been certified.
3. **Scale changes — partial.** The public-asset database optimization was measured locally. The shared PostgreSQL write lock still exists. Per-owner locking needs a concurrency test against PostgreSQL across both IVR and browser writers.
4. **CI and judge evidence — partial.** The workflow runs the regression suite and JavaScript syntax checks. Benchmarks and interaction traces are available locally. Release qualification still requires organizer-backed assertions, a remote CI run and real call measurements.

## Official judging weights and acceptance evidence

| Area | Weight | Evidence level | Outstanding acceptance |
|---|---:|---|---|
| Customer experience | 30% | Simulated signed correction and clarification | Human task completion, interruption, effort |
| Multilingual understanding | 20% | Verified locally on synthetic audio, see HINDI-MIC | Six Hindi and six Hinglish carrier calls |
| Banking outcomes | 20% | Verified locally with fixture and independent state reads | Reconcile the originals and verify answer key |
| Security and audit | 15% | Verified locally with ownership, replay, race, receipt and rollback tests | Live masked trace review |
| Latency and operations | 10% | Verified locally for recorded backend/PCM boundaries | Audible carrier latency and actual cost |
| Innovation and demo | 5% | Simulated four-journey walkthrough and contextual inbox | Live demonstration with a consenting caller |

Official UC3 brief SHA-256: 9e9e9dbfe944ef374e6cfa35f519523bcff90bfd5512cadf6c26e0a52e1a6477. No organizer customer or transaction counts have been observed. The expected 100 and 1,742 come from the brief. Original workbook and approved source answer key are pending delivery.

## Evidence-weighted rehearsal estimate

| Official area | Estimated points | Evidence and channel | Outstanding evidence |
|---|---:|---|---|
| Customer experience | 22/30 | Verified locally: clarification, corrected target, cancellation, accurate follow-up, receiving-side case context | Natural caller effort, interruptions and successful human transfer |
| Multilingual performance | 13/20 | Simulated Hindi/Hinglish signed turns, separate synthetic speech measurements and actual localized text | Human recognition, pronunciation and conversation completion |
| Banking outcomes | 16/20 | Authenticated stand-in lookups independently compared with private workbook/PDF; two-card fixture state and receipt verified | Organizer provenance and spoken banking outcomes |
| Security and audit | 13/15 | Local ownership, stale and duplicate approval checks, concurrent update, rollback, secure keypad simulation and trace inspection | Deployed provider logging and live identity/consent evidence |
| Latency and operations | 7/10 | Measured localhost HTTP and historical first-PCM samples, isolated setup and reproducible regression suite | Carrier first-audible latency, deployment revision, field reliability and cost |
| Innovation and demo | 4/5 | Four-outcome local walkthrough with evidence beside the answer, separate wallet and traceable correction | Completed live demonstration |
| **Total** | **75/100** | Engineering estimate based on observed evidence | Actual marks belong to the judges |

The live goals are five of six in each target language and ten of twelve overall. No observed denominator yet permits estimating either rate. The locally passing tests do not qualify as live passes.
