# Regional routing comparison

Both routers received the same 312 newly authored text prompts (24 per language), one per fresh authenticated sandbox chat. The first 16 per language were frozen before implementation. Eight additional challenge prompts were written after the initial router commit. An existing English regression test led to removing an overbroad replacement rule; both new sets were rerun. Four of the 24 prompts per language were outside scope. Neither evaluation file is loaded by the app. The author of the evaluation also worked on the router; these are synthetic caller questions without native-speaker or microphone validation.

Accuracy includes a correctly declined out-of-scope request. Abstention counts all unanswered first turns, including appropriate refusals. Routing uses the production fallback configuration without an external LLM.

| Language | Correct before → after | Accuracy before → after | Abstained before → after | Abstention before → after |
|---|---:|---:|---:|---:|
| en | 18 → 18 | 75.0% → 75.0% | 8 → 8 | 33.3% → 33.3% |
| hi | 15 → 18 | 62.5% → 75.0% | 9 → 8 | 37.5% → 33.3% |
| mix | 9 → 14 | 37.5% → 58.3% | 11 → 7 | 45.8% → 29.2% |
| gu | 9 → 14 | 37.5% → 58.3% | 16 → 12 | 66.7% → 50.0% |
| mr | 16 → 20 | 66.7% → 83.3% | 9 → 7 | 37.5% → 29.2% |
| ta | 7 → 13 | 29.2% → 54.2% | 20 → 14 | 83.3% → 58.3% |
| te | 8 → 16 | 33.3% → 66.7% | 20 → 12 | 83.3% → 50.0% |
| kn | 6 → 14 | 25.0% → 58.3% | 21 → 13 | 87.5% → 54.2% |
| ml | 6 → 16 | 25.0% → 66.7% | 20 → 9 | 83.3% → 37.5% |
| bn | 6 → 13 | 25.0% → 54.2% | 19 → 12 | 79.2% → 50.0% |
| pa | 5 → 12 | 20.8% → 50.0% | 22 → 15 | 91.7% → 62.5% |
| as | 4 → 13 | 16.7% → 54.2% | 22 → 13 | 91.7% → 54.2% |
| or | 6 → 14 | 25.0% → 58.3% | 20 → 12 | 83.3% → 50.0% |
| Overall | 115 → 195 | 36.9% → 62.5% | 217 → 142 | 69.6% → 45.5% |
