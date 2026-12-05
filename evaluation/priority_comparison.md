# Priority language routing evaluation

20 new first-turn questions per language (260 total), including four outside scope. Both revisions used the same fallback model and the same private test chats, reset for each utterance. Baseline code: 17bede5. Updated router: 30b9b5e. These typed, authored questions were created after implementing the routing changes; they are not recorded customer calls or independently validated translations. Accuracy credits correct abstentions. Abstention measures all unanswered turns, whether appropriate or not.

| Language | Correct before → after | Accuracy | Abstained before → after | Abstention |
|---|---:|---:|---:|---:|
| pa | 7 → 18 | 35.0% → 90.0% | 13 → 4 | 65.0% → 20.0% |
| ta | 12 → 20 | 60.0% → 100.0% | 9 → 4 | 45.0% → 20.0% |
| bn | 10 → 18 | 50.0% → 90.0% | 11 → 4 | 55.0% → 20.0% |
| as | 7 → 18 | 35.0% → 90.0% | 13 → 4 | 65.0% → 20.0% |
| en | 13 → 13 | 65.0% → 65.0% | 8 → 8 | 40.0% → 40.0% |
| hi | 14 → 14 | 70.0% → 70.0% | 7 → 7 | 35.0% → 35.0% |
| mix | 14 → 14 | 70.0% → 70.0% | 4 → 4 | 20.0% → 20.0% |
| gu | 10 → 10 | 50.0% → 50.0% | 10 → 10 | 50.0% → 50.0% |
| mr | 15 → 15 | 75.0% → 75.0% | 6 → 6 | 30.0% → 30.0% |
| te | 8 → 8 | 40.0% → 40.0% | 8 → 8 | 40.0% → 40.0% |
| kn | 12 → 12 | 60.0% → 60.0% | 11 → 11 | 55.0% → 55.0% |
| ml | 12 → 12 | 60.0% → 60.0% | 12 → 12 | 60.0% → 60.0% |
| or | 10 → 10 | 50.0% → 50.0% | 9 → 9 | 45.0% → 45.0% |
| Overall | 144 → 182 | 55.4% → 70.0% | 121 → 91 | 46.5% → 35.0% |
