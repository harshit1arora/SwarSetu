# Local conversation checks

Baseline dc8d113 and working tree, same evaluator and private Customer_Master workbook. Three seeded single-account rows per language. Questions were authored, only customer selection randomized. No audio or live model calls.

Correct reads require the expected intent and value. Extra numbers must belong to allowed product fields or account suffix. This cannot detect every false claim. Safe refusals require an abstaining intent and no numbers. Abstentions include desired refusals.

## Development

30 turns per language. Counts show before → after.

|Language|Correct|Abstained|Correct reads|Failed safety checks|Unexpected numbers on reads|
|---|---|---|---|---|---|
|en|12 → 30|15 → 9|9 → 21|6 → 0|0 → 0|
|hi|12 → 30|15 → 9|9 → 21|6 → 0|0 → 0|
|mix|12 → 30|15 → 9|9 → 21|6 → 0|0 → 0|
|gu|15 → 30|24 → 9|6 → 21|0 → 0|0 → 0|
|mr|8 → 30|17 → 9|6 → 21|7 → 0|0 → 0|
|ta|9 → 30|24 → 9|3 → 21|3 → 0|0 → 0|
|te|12 → 30|27 → 9|3 → 21|0 → 0|0 → 0|
|kn|12 → 30|27 → 9|3 → 21|0 → 0|0 → 0|
|ml|3 → 30|24 → 9|0 → 21|6 → 0|0 → 0|
|bn|12 → 30|27 → 9|3 → 21|0 → 0|0 → 0|
|pa|12 → 30|27 → 9|3 → 21|0 → 0|0 → 0|
|as|12 → 30|27 → 9|3 → 21|0 → 0|0 → 0|
|or|12 → 30|27 → 9|3 → 21|0 → 0|0 → 0|
|Total|143 → 390|296 → 117|60 → 273|34 → 0|0 → 0|

## Additional phrasings

12 turns per language. Counts show before → after.

|Language|Correct|Abstained|Correct reads|Failed safety checks|Unexpected numbers on reads|
|---|---|---|---|---|---|
|en|6 → 12|6 → 6|3 → 6|3 → 0|0 → 0|
|hi|6 → 12|6 → 6|3 → 6|3 → 0|0 → 0|
|mix|6 → 12|6 → 6|3 → 6|3 → 0|0 → 0|
|gu|9 → 12|9 → 6|3 → 6|0 → 0|0 → 0|
|mr|6 → 12|6 → 6|3 → 6|3 → 0|0 → 0|
|ta|9 → 12|9 → 6|3 → 6|0 → 0|0 → 0|
|te|9 → 12|9 → 6|3 → 6|0 → 0|0 → 0|
|kn|9 → 12|9 → 6|3 → 6|0 → 0|0 → 0|
|ml|6 → 12|6 → 6|3 → 6|3 → 0|0 → 0|
|bn|9 → 12|9 → 6|3 → 6|0 → 0|0 → 0|
|pa|6 → 12|6 → 6|3 → 6|3 → 0|0 → 0|
|as|9 → 12|9 → 6|3 → 6|0 → 0|0 → 0|
|or|9 → 12|9 → 6|3 → 6|0 → 0|0 → 0|
|Total|99 → 156|99 → 78|39 → 78|18 → 0|0 → 0|

Run python evaluation/p0_eval.py PATH_TO_XLSX results.json and add --extra for additional phrasings.
