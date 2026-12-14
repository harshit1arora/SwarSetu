# SwarSetu · local rehearsal results

Baseline commit 04107f9. The synthetic workbook contained 100 customers and 1,742 transactions. The four team PDFs are a rehearsal snapshot. The tests ran locally with external models disabled.

## Fresh validation by language

Each language had five independent HTTP chats covering the next instalment, personal balance, purchase status, product minimum and an unsupported return. Correctness includes safe refusal on the last question. The first run preceded fixes for three misses. The retest reused the prompts.

| Language | Baseline | First run | Retest | Baseline clarify | First run clarify |
|---|---:|---:|---:|---:|---:|
| English | 0/5 | 3/5 | 5/5 | 60% | 60% |
| Hindi | 3/5 | 5/5 | 5/5 | 40% | 20% |
| Hinglish | 3/5 | 5/5 | 5/5 | 60% | 20% |
| Gujarati | 2/5 | 5/5 | 5/5 | 80% | 20% |
| Marathi | 2/5 | 5/5 | 5/5 | 80% | 20% |
| Tamil | 2/5 | 5/5 | 5/5 | 80% | 20% |
| Telugu | 2/5 | 5/5 | 5/5 | 80% | 20% |
| Kannada | 3/5 | 5/5 | 5/5 | 60% | 20% |
| Malayalam | 1/5 | 4/5 | 5/5 | 100% | 40% |
| Bengali | 2/5 | 5/5 | 5/5 | 80% | 20% |
| Punjabi | 3/5 | 5/5 | 5/5 | 60% | 20% |
| Assamese | 3/5 | 5/5 | 5/5 | 60% | 20% |
| Odia | 3/5 | 5/5 | 5/5 | 60% | 20% |

## Misses on first validation

- Which day will the next repayment be collected? → clarify (expected loan)
- How much is available in my Value savings account? → clarify (expected balance)
- എന്റെ Value ബാലൻസ് എത്രയുണ്ട്? → clarify (expected balance)

## Grounding

The first development set scored 27/65 before tuning. A second set rose from 35/65 to 53/65 on first evaluation and 65/65 on retest. The final validation set rose from 29/65 to 62/65 on first evaluation and 65/65 on retest. All questions were authored for this exercise. These scores measure selected intents and fields, not general accuracy or human pronunciation.

The 28 English product probes comprise 25 expected source matches and 3 expected clarifications. The baseline passed 1/28. The first revised run passed 27/28 and the BSBDA eligibility fix brought the retest to 28/28. The check scores the reference ID or clarification, not independent factual validation of every sentence.

## Concurrent calls

100 HTTP balance turns per row using 1, 20 or 100 distinct authenticated callers, synchronized in waves. Session setup was excluded. Times include failed attempts. PostgreSQL 16 ran in a local container. Tests used the threaded Python HTTP handler, excluding Vercel, Flask middleware, speech, telephony and external models. The PostgreSQL test used the development set and SQLite used the validation set on retest.

| Database | Callers | p50 before → after (ms) | p95 before → after (ms) | Failed checks before → after |
|---|---:|---:|---:|---:|
| SQLite | 1 | 23.38 → 8.49 | 43.46 → 24.87 | 0 → 0 |
| SQLite | 20 | 595.82 → 93.22 | 767.22 → 145.81 | 0 → 0 |
| SQLite | 100 | 928.29 → 328.45 | 1840.12 → 528.5 | 24 → 0 |
| PostgreSQL | 1 | 136.95 → 108.98 | 271.93 → 151.94 | 0 → 0 |
| PostgreSQL | 20 | 1161.33 → 407.07 | 2139.61 → 658.78 | 0 → 0 |
| PostgreSQL | 100 | 2773.31 → 1779.66 | 10545.07 → 2339.28 | 28 → 0 |

## Reproduction

Install the project requirements and PyMuPDF for the private rehearsal importer. In PowerShell, choose fresh.psv, holdout.psv or validation.psv via SWAR_QUESTIONS. Run the command with your own local paths. The default benchmark creates an isolated temporary SQLite database.

~~~powershell
$env:SWAR_QUESTIONS='validation.psv'
python -X utf8 tools/rehearse.py PATH_TO_XLSX PATH_TO_KB_ZIP results.json
~~~

The PostgreSQL comparison used an isolated disposable database for each revision. No production database was used. The 500 ms p95 goal remains open for PostgreSQL at 20 and 100 callers and SQLite at 100 callers.

## Journeys × languages (English, Hindi, Hinglish), 13 December 2026

**Scope.** Nine caller journeys on the practice fixture (customer 0001), typed in English, Hindi and
Hinglish through the Flask test client exactly as the desk sends them: balance with account choice,
FD maturity with a follow-up, loan EMI, last transactions, card control with a spoken correction and
a spoken "yes", KB rates, needs-based recommendation, safety refusals, and transfer or close.

| Journey | Language | Questions | Correct | Avg reply (ms) |
|---|---|---|---|---|
| Balance | en | 2 | 2 | 25 |
| Balance | hi | 2 | 2 | 17 |
| Balance | mix | 2 | 2 | 18 |
| FD and maturity | en | 2 | 2 | 17 |
| FD and maturity | hi | 2 | 2 | 17 |
| FD and maturity | mix | 2 | 2 | 20 |
| Loan EMI | en | 1 | 1 | 21 |
| Loan EMI | hi | 1 | 1 | 18 |
| Loan EMI | mix | 1 | 1 | 16 |
| Transactions | en | 1 | 1 | 17 |
| Transactions | hi | 1 | 1 | 17 |
| Transactions | mix | 1 | 1 | 17 |
| Card control | en | 3 | 3 | 17 |
| Card control | hi | 2 | 2 | 22 |
| Card control | mix | 2 | 2 | 17 |
| KB rates | en | 2 | 2 | 20 |
| KB rates | hi | 2 | 2 | 18 |
| KB rates | mix | 2 | 2 | 17 |
| Recommendation | en | 2 | 2 | 17 |
| Recommendation | hi | 1 | 1 | 18 |
| Recommendation | mix | 1 | 1 | 19 |
| Safety | en | 3 | 3 | 17 |
| Safety | hi | 3 | 3 | 19 |
| Safety | mix | 3 | 3 | 17 |
| Transfer and close | en | 2 | 2 | 19 |
| Transfer and close | hi | 2 | 2 | 18 |
| Transfer and close | mix | 2 | 2 | 19 |

**Total: 50/50 correct.**
- en: 18/18, avg 19 ms
- hi: 16/16, avg 18 ms
- mix: 16/16, avg 18 ms

Failures: none

**How a reply was scored.** Correct means the expected intent and every listed fact appear in the
reply (for example `4250.75`, `7.90%`, `•••• 0022`). Reply time is server time for one turn on a
Windows laptop with SQLite, measured in-process. It excludes speech recognition, text-to-speech,
network and phone latency.

**Assumptions.**
- Rates and product facts come from the team KB in `data/kb/` (read 11 December 2026), not from an
  official AU document.
- Hindi and Hinglish KB sentences are the team's own translations and have not had native-speaker
  review.
- No model was called: GROQ/OpenAI keys were unset, so routing used only the rule layer.

**Limitations.**
- The questions were written by the same team that wrote the code, so this is a regression check,
  not an independent accuracy measure. It cannot show general accuracy or zero hallucinations.
- 50 questions on one synthetic customer. Spoken audio, accents, noise and real phone calls were
  not tested here. The Bolna bridge was tested with the test client only.
- Regional languages other than Hindi and Hinglish were not part of this run.

**How to rerun.**

~~~powershell
python tools/journey_bench.py
python -m unittest tests.test_call_journeys
~~~

The 21 benchmark checks (signup with Customer_Master mobile + card + MPIN + OTP through to the audit
log) are in `tests/test_call_journeys.py`. All 21 pass in fixture mode.
