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
