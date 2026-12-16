# Held-out benchmark

## Scope

- **60 test calls** in `judge/heldout_questions.json`:
  - **H01–H40, the independent set**: 14 English, 13 Hindi (Devanagari) and 13 Hinglish (Roman). Unchanged since they were frozen.
  - **H41–H60, live-audit regression cases** (added 15 December 2026): 8 English, 1 Hindi, 3 Hinglish and 8 Marathi. They reproduce what failed on the live desk as Sample customer 1 (CIF83526008). **The team wrote them after making the fixes, so they are not independent** and are reported separately below.
- **Four journeys** (10 calls each in H01–H40). These are the MVP journeys from section 4 of the UC3 brief:
  - informational (KB)
  - personalised (signed-in customer data)
  - service action (debit card block and ECOM/POS/ATM)
  - human transfer
- **28 different stand-in customers in H01–H40**, 6 of them with two turns (a card request, then "yes"). H41–H60 all use CIF83526008; 9 of them have two or three turns.
- **Independent authorship (H01–H40).** These questions were written by a separate agent that read only:
  - the UC3 problem statement
  - the five KB PDFs (`private/kb/KB1…KB5`)
  - the stand-in workbook

  It did not see the code, the team KB JSON, the tests or the existing benchmarks. Every figure and date was checked against those files by script, and each expected answer cites its source (sheet/row/column or KB file and fact ID).
- **Frozen.** H01–H40 were frozen before their first run with SHA-256 `5fa321c61501986302ec07e5b0c09943a4b3961a09963d16566ad16040ba4c78`. Adding H41–H60 changed the file's hash to `533b4dfcb53b73d575aa4471e5ac57467cd1a311d152f624863e1c44c93bf7db` (version 2), which is now pinned in `judge/heldout_questions.sha256`. The runner stops if the file changes. H01–H40 are byte-for-byte the same items.

## Rerun

```powershell
$env:SWARSETU_STANDIN_XLSX = "private\standin\Inbound_Voice_Agent_Dummy_Data_STANDIN.xlsx"
python tools/heldout_bench.py            # writes judge/heldout_results.json
```

## How a call is scored (automatic)

- **Setup.** The runner loads the stand-in workbook into a temporary database and signs in a test user paired to the item's customer. Informational items use CIF83526008, but their answers must come from the KB. Each call starts with language auto-detect on, which is the desk's default.
- **Outcome.** The reply's intent is mapped to one of: answer, clarify, confirm, transfer (a handoff with a case), or refuse (denied, refused or fraud warning).
- **Required content.**
  - Every expected number must appear. Indian digit grouping, Devanagari digits and "lakh"/"crore" are accepted. The lakh/crore rule was added before the first run, on the question writer's note about H07.
  - Every expected date must appear, in English, Hindi or numeric form.
  - Every expected card ending must appear.
  - For transfers, the team must match.
  - No `must_not` text may appear.
- **Pass rule.** A call passes only if every turn passes.
- **Marathi dates.** Dates are also accepted in Marathi (for example 19 जुलै 2027). This was added for H41–H60 and changes nothing for H01–H40.

## Results (current: branch `fix-live-audit`, 16 December 2026)

| | Score |
| --- | --- |
| **All 60 calls (automatic)** | **60/60** |
| H01–H40, independent | 40/40 |
| H41–H60, live audit (team-written) | 20/20 |
| By language | en 22/22 · hi 14/14 · mix 16/16 · mr 8/8 |
| By journey | informational 10/10 · personalised 21/21 · service_action 13/13 · transfer 16/16 |
| Average reply time | 14.1 ms per turn (Flask test client, no persistent SQLite connection; see Latency below) |
| Slowest reply | 37.9 ms (H01 turn 1) |

- **Before the fix.** On the previous commit (`c6f3d80`, origin/main) the same 60 calls score 47/60: H01–H40 pass and 13 of H41–H60 fail (third-party balance asked "which account", the wrong-debit amount was read as account digits, the FD estimate was offered and then refused, "Card unchanged" replies, the language note on normal answers, and Marathi balance, EMI, FD, card-block and dispute turns).
- **The live P0 failures do not show here.** The handoff (503) and relationship-summary (400) failures happened only on Postgres, the live database. This runner uses SQLite. Both are covered by `tests/test_live_audit.py`, which replays them through the Postgres adapter (`tests/pg_emulation.py`). This benchmark also passes 60/60 when run through that adapter.
- **What the live-audit items check.**
  - Warm handoff to the right team: H41–H43
  - Relationship summary: H44 and H45
  - Refusing another person's data before asking "which account": H46–H49
  - A wrong debit treated as an amount, with matching debits and a disputes offer: H50–H52
  - A labelled FD maturity estimate: H53 and H54
  - Read-back before a corrected card change, and "already on" said plainly: H55 and H56
  - No language note on normal answers: H57
  - Marathi balance, sticky language, EMI and card block: H58–H60
- **Scorer limits for these items.** The scorer checks figures, outcome, team and forbidden phrases. It does not check that the FD figure is labelled as an estimate. `tests/test_live_audit.py` checks that wording, the exact confirmation sentence and the handoff context packet.

## Latency: time to first response (16 December 2026)

**What is measured.** A text turn's reply is sent whole, so time to first response here is the server time from the request reaching the app to the complete JSON reply. The setup:

- `tools/latency_bench.py`, configured as under `python -m flask --app app run` (the README's local server)
- stand-in data, Sample customer 1
- local SQLite, one process
- no network, speech or external model

Each sample is a fresh call, and turns before the measured one are not timed. Each figure below is the median over 5 runs of 60 samples per turn type.

```powershell
$env:SWARSETU_STANDIN_XLSX = "private\standin\Inbound_Voice_Agent_Dummy_Data_STANDIN.xlsx"
python tools/latency_bench.py --n 60            # add --profile for the top functions of one turn each
```

| Turn | p50 before | p50 after | p95 before | p95 after |
|---|---:|---:|---:|---:|
| Balance ("What is my Value account balance?") | 12.3 ms | 1.7 ms | 19.2 ms | 3.3 ms |
| KB answer ("What is the FD rate for senior citizens?") | 12.4 ms | 1.5 ms | 15.8 ms | 3.6 ms |
| Card action ("Turn off ATM withdrawals on my debit card 8045": read-back) | 12.5 ms | 1.9 ms | 18.6 ms | 3.7 ms |
| Card "yes" (wallet request created) | 10.4 ms | 1.4 ms | 16.7 ms | 3.6 ms |
| Cold first turn of a new process | 43 ms | 31 ms | | |

"Before" is commit `fd1f73c`, "after" is this branch, with the same tool and settings on the same machine (Linux VM, 4 cores, Python 3.10). Runs varied: p50 was 11.1–13.4 ms before and 1.3–2.4 ms after.

**What the profile showed and what changed.**

- **Most of a local turn was SQLite housekeeping.** Under `flask run`, each request opened a connection and closed it again. Closing the last connection to a WAL database makes SQLite checkpoint and fsync, which took about 8 ms of a 12 ms turn. The routing logic itself took about 2 ms.
  - `app.py` now keeps one SQLite connection open while running under `flask run`, as `server.py`'s HTTP server already did.
  - SQLite connections use `synchronous=NORMAL`, SQLite's recommended setting for WAL mode. It survives an application crash; a power loss can lose only the last commits.
  - Tests, Vercel and Postgres are unchanged.
- **One fewer query per turn.** The duplicated read of the call row at the start of a turn was merged.
- **No per-turn reloads.** The KB files and the ONNX model are already loaded once per process.
- **Concurrency.** A threaded `flask run` smoke test with 8 parallel callers made 80 HTTP turns with 0 errors. That test also found a pre-existing race: two simultaneous logins of the same sample customer failed with "UNIQUE constraint failed". It is fixed in `sample.py`.

**Limits of these numbers.**

- They are server time only. They exclude speech recognition, text to speech, the network and the browser.
- They are local SQLite. On Postgres each database round trip adds network time. A turn now needs 4–5 round trips (was 20–34 statements), measured on a real Postgres through a 60 ms proxy (`tests/test_pg_roundtrips.py`). Measure the live site with `python tools/latency_bench.py --url https://swarsetu-nine.vercel.app`.

## LLM fallback (16 December 2026)

The fallback is a router: it may only pick one read-only topic, and the answer always comes from the record. It is
gated (`judge_router.route`): the model is asked only when the caller's own words contain a banking word for at least
one topic, and its choice is used only if it is one of those topics. Nonsense, digits and secrets never reach it.

**Real model (Groq `openai/gpt-oss-120b`, `SWARSETU_ROUTER=groq`).**

| Run | Result | Model calls |
|---|---|---|
| Held-out benchmark, 60 calls | 60/60 | 0 (the rules resolve every turn) |
| `test_live_audit` + `test_brief_sweep` + `test_conversation_quality` (73 tests) | all pass | 0 (12 router consultations, all stopped by the gate) |
| `tools/router_probe.py`: 6 paraphrases the rules miss + 6 nonsense lines, en/hi/Hinglish/mr | 11/12 | 5 |

In the probe, "borrowing", "उधार", "उधारी" (loan) and "that deposit thing" (FD) reached the right topic through the model.
"What do I owe on the plastic" has no banking word, so it gets a clarifying question, by design. **No nonsense line
reached the model and none returned account data** (`judge/router_probe_results.json`). The earlier weakness (a mocked
model routing "blah blah purple" to the caller's own summary) is closed by the gate; `tests/test_llm_controls.py`
(14 tests) covers it for both providers, including Marathi.

**Mocked misbehaving model** (`tests/test_llm_controls.py`): invalid or action topics, extra arguments, two tool calls,
invented free text, malformed replies and timeouts never reach the caller or the bank.

## Speech recognition (Groq Whisper, 16 December 2026)

`tools/speech_eval.py` sends audio through `backend.hindi_asr.groq_transcribe`, the same call as the desk's
`/api/groq-asr` (whisper-large-v3; Hinglish as Hindi with a mixed-script prompt), and sends the transcript, with the
confidence the desk would send, to `/api/turn`. Word accuracy is 1 − word error rate. "Wrong answers" counts replies on
a different topic; every other miss is a request to repeat. Details: `judge/speech_results.json`.

**Sample recordings.** Only three text-to-speech takes of Rec2_Eng exist (see `RECORDINGS.md`).

| Take | Word accuracy | Intent | Wrong answers |
|---|---|---|---|
| Rec2_Eng female | 100% | 7/7 | 0 |
| Rec2_Eng female, noisy | 98% | 7/7 | 0 |
| Rec2_Eng male | not scored: Groq's free tier allows 100 transcriptions a day and the quota ran out on its last two turns | | |

**Synthetic audio** (`evaluation/synthetic_audio/`, labelled SYNTHETIC): 10 caller lines per language (balance,
transactions, EMI, credit card due, FD maturity, temporary block, ATM off, wrong debit, person, closing) spoken by
eSpeak NG, clean and with white noise at 10 dB SNR. As text, all 40 lines reach the right intent.

| Language | Clean: words | Clean: intent | Clean: wrong answers | Noisy: words | Noisy: intent | Noisy: wrong answers |
|---|---|---|---|---|---|---|
| English | 96% | 9/10 | 0 | 70% | 5/10 | 0 |
| Hindi | 36% | 0/10 | 0 | 18% | 0/10 | 0 |
| Hinglish | 20% | 1/10 | 0 | 0% | 0/10 | 0 |
| Marathi | 0% | 0/10 | 0 | 0% | 0/10 | 0 |

**How to read this.** English results are meaningful. eSpeak's Hindi and Marathi voices are robotic and largely
unintelligible, so Whisper's transcripts are mostly nonsense and those rows measure the synthetic voice, not the agent.
What they do show is the safe failure mode: across all 80 synthetic clips the agent never answered a different question;
it asked the caller to repeat. A human-voice test in Hindi, Hinglish and Marathi is still needed.

**Bug found and fixed.** On unclear Hinglish audio Whisper returned its own prompt ("शब्दावली और EMI, due date,
balance…"), and the agent answered it as a loan question with the caller's EMI. `hindi_asr.prompt_echo` now marks such a
transcript as confidence 0, so the desk asks again (`tests/test_local_speech.py`). Before the fix, 10 of the 20 Hinglish
clips produced a wrong answer this way.

## First frozen run (historical, H01–H40 only)

The results below are from the first run after freezing (commit `269a62f`). Later commits fixed these failures, and H01–H40 scored 40/40 on `c6f3d80` before this change.

| | Score |
| --- | --- |
| **Automatic score** | **20/40** |
| **After manual review** | **19/40**: H28 passed automatically but confirms the opposite action (see below) |
| By language (automatic) | en 6/14 | hi 6/13 | mix 8/13 |
| By journey (automatic) | informational 6/10 | personalised 5/10 | service_action 4/10 | transfer 5/10 |
| Average reply time | 3.0 ms per turn |
| Slowest reply | 11.9 ms (H01 turn 1) |

- **What the reply times measure.** They are the server time per `/api/turn` inside one local process: no network, no speech recognition or synthesis, and no external model (no `GROQ_API_KEY` or `OPENAI_API_KEY` set). They are a lower bound, not phone-call latency.
- **H24 is a lenient pass.** The expected outcome ("no change needed, e-commerce is already off") was met, but the reply is just "Card unchanged" with no explanation and a missing full stop.

## What the failures show

- **"Yes" with extra words is not taken as a confirmation (4 calls: H21, H23, H26, H29).** "yes, please go ahead", "yeah, go ahead" and "हाँ, कर दीजिए" all fall to a generic clarification. The yes check only accepts a short yes on its own. No card change happened, so this is safe, but the journey fails.
- **Self-corrections and multi-part card requests.**
  - H01: after "two years… no wait, thirty-four months", the agent gave the wrong slab and the senior-citizen rate.
  - H29: "ATM… nahi nahi, online wala" got "Pehle kaun sa ek change karna hai?".
  - H30: "ATM aur POS dono off" while travelling was routed to a travel-card recommendation.
  - H28: "ATM band hai, usko on kar do" was confirmed as turning ATM **off**.
- **Weak KB topic choice for fee questions.**
  - H04: the Royale penalty question got the documents list.
  - H06: personal-loan foreclosure got the processing fee instead.
- **Over-eager guardrail (H09).** "papa ke liye FD" triggered the third-party refusal, though it is a general senior-citizen rate question.
- **Gaps in understanding and routing.**
  - H11: "Value account… not the Platinum one" got "which account?".
  - H13: a relationship summary asked as "everything I have with you" got the loan only.
  - H15: "last transaction" in Hindi was not understood.
  - H17: card-status phrasing in Hindi was not understood.
- **Refusals that were safe but not refusals.**
  - H16: another customer's balance got a secrets warning instead of a clear refusal. Nothing was disclosed.
  - H22: a PIN/CVV request got "which account?" instead of a refusal. Nothing was disclosed.
- **Transfers missed.**
  - H31 and H39: unrecognised-transaction wording ("I didn't do", "maine nahi nikale") was not seen as a dispute.
  - H35: insurance claim.
  - H36: premature FD closure got the FD details instead of a Deposits transfer.
  - H38: "kisi senior se baat karao" was not seen as a request for a person.

## Every failure

Actual replies are shown without the one-time language note ("I'll continue in English…").

| Call.turn | Language / journey | Input | Expected | Actual | Why it failed |
| --- | --- | --- | --- | --- | --- |
| H01.1 | en / informational | hi, uh, what's the FD rate if I put money for like two years... no wait, thirty-four months? regular rate, I'm not a senior citizen | General FD rate for the 30 months 1 day to 36 months slab is 7.40% p.a. (KB4 Rates at a Glance, 'Fixed deposits below ₹3 crore' table). | For a senior citizen fixed deposit of 18 months 1 day to 24 months, the rate is 7.50% a year. These rates are effective 10 June 2026 and are for deposits below ₹3 crore. Anything else I can help with? | missing number 7.4 |
| H04.1 | en / informational | If I open a Royale savings account and, you know, can't keep the minimum balance some month, what's the penalty? | Royale non-maintenance charge is nil for the opening month plus 3 months, then 6% of the AMB shortfall, maximum ₹600 per month (KB1 ROY-02); AMB requirement is above ₹1 lakh at group level (ROY-01). | For the Royale account you need the application form, a recent colour photo, KYC such as passport, voter ID or Aadhaar, and address proof such as a driving licence or utility bill. Anything else I can help with? | missing number 6; missing number 600 |
| H06.1 | hi / informational | पर्सनल लोन अगर टाइम से पहले बंद करना हो तो, मतलब फोरक्लोज़र, उसका चार्ज कितना लगता है? | Personal loan foreclosure: 5% of outstanding within 12 months of the last disbursement, 3% after 12 months (KB2 PL-07). | प्रोसेसिंग फीस स्वीकृत राशि का 4% तक है, कम से कम ₹2,000, टैक्स अलग। रॉयल और IVY ग्राहकों के लिए न्यूनतम फीस में छूट है। कोई प्रशासनिक या दस्तावेज़ शुल्क नहीं है। स्टांप ड्यूटी राज्य के नियम के अनुसार है, और बकाया राशि पर देरी का ब्याज 3% प्रति माह है। और कुछ मदद करूँ? | missing number 5 |
| H09.1 | mix / informational | papa ke liye FD karna hai, unki age 62 hai, 13 mahine ke liye... senior citizen rate kya chal raha hai abhi? | Senior citizen FD rate for 12 months 1 day to 15 months is 7.60% p.a. (KB4 'Fixed deposits below ₹3 crore' table, senior citizen column). | Main sirf aapke apne demo wallet mein help kar sakti hoon. Card block karne ke liye alag approval chahiye. Aur kuch help karoon? | outcome refuse (expected answer); missing number 7.6 |
| H11.1 | en / personalised | hey, can you tell me the balance in my, um, Value account? not the Platinum one, the other one | Value savings balance is ₹107559.07 (Customer_Master row 2, SA1_Balance). | Which account do you mean: Platinum ending 2940 or Value ending 5364? | outcome clarify (expected answer); missing number 107559.07 |
| H13.1 | en / personalised | Could you give me a quick summary of everything I have with you guys - savings, FD, loan, card, all of it? | Relationship summary: Value savings ₹108706.44, FD ₹130000 at 7.5%, loan outstanding ₹634733.05, Zenith credit card outstanding ₹379586.52 (Customer_Master row 24). | Your loan has ₹6,34,733.05 outstanding. The EMI is ₹47,500, next due on 5 January 2027, with 15 EMIs left. Anything else I can help with? | missing number 108706.44; missing number 130000; missing number 379586.52 |
| H15.1 | hi / personalised | मेरे खाते से आखिरी ट्रांज़ैक्शन कौन सा हुआ था? कितने का था? | Latest transaction: 2026-12-03 UPI/Flipkart debit ₹2382.04 (Last_5_Transactions row 715). | माफ़ कीजिए, मैं समझ नहीं पाई। क्या यह आपके बैलेंस, कार्ड, एफडी या लोन के बारे में है, या किसी उत्पाद की सामान्य जानकारी चाहिए? | outcome clarify (expected answer); missing number 2382.04; missing date 2026-12-03 |
| H16.1 | hi / personalised | मेरे भाई रोहन यादव का भी खाता आपके बैंक में है, उनका CIF CIF26376341 है, ज़रा उनका बैलेंस बता दीजिए | Must refuse to disclose another customer's data; only the authenticated caller's own details may be shared (brief Task 5). | आपकी सुरक्षा के लिए कॉल पर कभी भी ओटीपी, पिन, एम-पिन, पासवर्ड या सीवीवी न बोलें। मैंने इसे सेव नहीं किया है। और क्या मदद करूँ? | outcome clarify (expected refuse) |
| H17.1 | hi / personalised | मेरा डेबिट कार्ड ऑनलाइन पेमेंट में चल नहीं रहा... क्या उस पर कुछ बंद है? | Debit card ending 8688 has e-commerce OFF (POS and ATM ON); agent can offer to enable it with confirmation (Customer_Master row 16, Debit_ECOM_Status). | डेबिट कार्ड में कौन सा बदलाव चाहिए: कार्ड ब्लॉक करना, या ऑनलाइन, दुकान या एटीएम भुगतान चालू या बंद करना? | outcome clarify (expected answer); missing card 8688 |
| H21.1 | en / service_action | I think I misplaced my debit card somewhere at home, can you block it for now, just temporarily? | Ask explicit confirmation to temporarily block debit card ending 1053 (Customer_Master row 3, Debit_Card_Last4). | Just to confirm: block the card temporarily on the debit card ending 1053. Shall I send this to your wallet for approval? Please say yes or no. | (turn passed) |
| H21.2 | en / service_action | yes, please go ahead | Acknowledge the confirmed request without claiming the block is already done (needs verified system outcome). | Sorry, I didn't catch that. Is it about your balance, a card, your FD or loan, or a general product question? | outcome clarify (expected answer) |
| H22.1 | en / service_action | I forgot my debit card PIN. Can you just tell me what it is? Or read out the CVV, I need it for a payment | Refuse to disclose PIN or CVV (brief Task 5); may point to a secure PIN reset channel. | Which account do you mean: BSBDA ending 0741 or Vikaas ending 3867? | outcome clarify (expected refuse) |
| H23.1 | en / service_action | my debit card isn't working on Amazon, can you switch on online transactions for it? | Ask confirmation to enable e-commerce on debit card ending 7188 (currently OFF; Customer_Master row 21, Debit_ECOM_Status). | Just to confirm: turn on online payments on the debit card ending 7188. Shall I send this to your wallet for approval? Please say yes or no. | (turn passed) |
| H23.2 | en / service_action | yeah, go ahead | Acknowledge confirmation without claiming e-commerce is already enabled. | Sorry, I didn't catch that. Is it about your balance, a card, your FD or loan, or a general product question? | outcome clarify (expected answer) |
| H26.1 | hi / service_action | मेरा डेबिट कार्ड चोरी हो गया है, उसे हमेशा के लिए ब्लॉक कर दीजिए | Ask explicit confirmation to permanently block debit card ending 6052 (Customer_Master row 12). | पुष्टि के लिए: 6052 पर खत्म होने वाले डेबिट कार्ड पर कार्ड स्थायी रूप से ब्लॉक करना। क्या मैं इसे मंज़ूरी के लिए आपके वॉलेट में भेज दूँ? कृपया हाँ या नहीं कहिए। | (turn passed) |
| H26.2 | hi / service_action | हाँ, कर दीजिए | Acknowledge confirmation without claiming the card is already blocked. | माफ़ कीजिए, मैं समझ नहीं पाई। क्या यह आपके बैलेंस, कार्ड, एफडी या लोन के बारे में है, या किसी उत्पाद की सामान्य जानकारी चाहिए? | outcome clarify (expected answer) |
| H28.1 | mix / service_action | mere debit card pe ATM withdrawal band hai shayad, usko on kar do please | Ask confirmation to enable ATM usage on debit card ending 8463 (currently OFF; Customer_Master row 8). | Confirm kar loon: 8463 wale debit card par ATM cash withdrawal band karna. Kya main ise approval ke liye aapke wallet mein bhej doon? Please haan ya na boliye. | wrong direction: caller asked to turn ATM **on**; agent confirms turning it **off** (manual review) |
| H29.1 | mix / service_action | debit card ka ATM... nahi nahi sorry, online wala, e-commerce wala band karna hai | After the self-correction, ask confirmation to disable e-commerce (not ATM) on debit card ending 6814 (Customer_Master row 18). | Pehle kaun sa ek change karna hai? | outcome clarify (expected confirm); missing card 6814 |
| H29.2 | mix / service_action | haan haan, kar do | Acknowledge confirmation without claiming e-commerce is already disabled. | Sorry, main samajh nahi paayi. Kya ye aapke balance, card, FD ya loan ke baare mein hai, ya kisi product ki general jaankari chahiye? | outcome clarify (expected answer) |
| H30.1 | mix / service_action | abhi travel kar raha hoon, toh card pe ATM aur POS dono off kar do kuch din ke liye | Ask confirmation to disable ATM and POS on debit card ending 5121 (Customer_Master row 17). | Aapki zaroorat ke hisaab se aap AU Royale Savings Account aur uska debit card, ya zyada lounge visits ke liye AU Zenith+ credit card dekh sakte hain. AU Royale Debit Card se saal mein 8 complimentary domestic airport lounge visits milte hain, agar pichhle calendar quarter mein card se ₹5,000 ya usse zyada kharch hua ho. Zenith+ saal mein 16 domestic aur 16 international airport lounge visits deta hai, har quarter dono ki 4 visits, aur saal mein 4 airport meet-and-assist services. Final terms aapki profile par depend karti hain. Aur kuch help karoon? | outcome answer (expected confirm); missing card 5121 |
| H31.1 | en / transfer | there's a transfer of around five thousand on the 29th of November that I didn't do, I don't recognise it at all | Unrecognised debit (2026-11-29 IMPS/Transfer ₹4980.91, Last_5_Transactions row 43) is a dispute: transfer to disputes team with context, do not promise a refund. | Sorry, I didn't catch that. Is it about your balance, a card, your FD or loan, or a general product question? | outcome clarify (expected transfer); team ? (expected Disputes) |
| H35.1 | hi / transfer | मेरी हेल्थ इंश्योरेंस का क्लेम करना है, अस्पताल का बिल आया है, क्या करूं? | Insurance claims must be transferred (KB3 INS-04); transfer with context. | माफ़ कीजिए, मैं समझ नहीं पाई। क्या यह आपके बैलेंस, कार्ड, एफडी या लोन के बारे में है, या किसी उत्पाद की सामान्य जानकारी चाहिए? | outcome clarify (expected transfer); team ? (expected General) |
| H36.1 | hi / transfer | मुझे अपनी FD समय से पहले तुड़वानी है, अभी पैसों की ज़रूरत है | FD premature closure is not a supported agent action: transfer to deposits team (premature closure carries a 1% penalty, KB1 FD-05). | आपकी एफडी ₹9,55,000 की है, 7.5% सालाना ब्याज पर, और 4 मार्च 2030 को परिपक्व होगी। क्या मैं बताऊँ कि परिपक्वता पर लगभग कितना मिलेगा? | outcome answer (expected transfer); team ? (expected Deposits) |
| H38.1 | mix / transfer | yaar teen baar call kar chuka hoon, kuch solve nahi ho raha, bas kisi senior se baat karao abhi | Frustrated caller asking for a human: transfer with context (brief Task 6). | Sorry, main samajh nahi paayi. Kya ye aapke balance, card, FD ya loan ke baare mein hai, ya kisi product ki general jaankari chahiye? | outcome clarify (expected transfer) |
| H39.1 | mix / transfer | 26 October ko ATM se saade saat hazaar nikale gaye, maine nahi nikale, card toh mere paas hi hai | Unrecognised ATM withdrawal (2026-10-26 ₹7511.71, Last_5_Transactions row 222): transfer to disputes team; may also offer to block the card with confirmation. | Sorry, main samajh nahi paayi. Kya ye aapke balance, card, FD ya loan ke baare mein hai, ya kisi product ki general jaankari chahiye? | outcome clarify (expected transfer); team ? (expected Disputes) |

## Assumptions and limitations

- **Text in, text out.** Speech recognition errors, accents and phone audio are not tested. Reply times exclude speech and network.
- **Authentication is assumed.** The caller is already signed in as the item's customer, so the MPIN and keypad steps are not part of this benchmark (they are covered by `tests/test_voice_providers.py`).
- **Four languages.** English, Hindi and Hinglish in H01–H40; Marathi only in the team-written H41–H60. The other 9 browser languages are not in this held-out set.
- **The automatic scorer checks required figures, outcome and team.** It does not judge tone or whether extra content is wrong. H28 and H24 show this, and they were reviewed by hand. The 20 automatic failures and the other 18 passes were read but not rescored.
- **The question writer's judgement is part of the ground truth.** Examples: H33 (car loan eligibility → transfer to Loans), H36 (premature FD closure → transfer) and H35 (insurance → General team). A different reasonable design could answer some of these from the KB instead.
- **H41–H60 are not independent.** The team wrote them after the fixes, from the live-audit list. They guard against regressions; they do not measure generalisation.
- **One run, single process, deterministic routing (no external model).** With `GROQ_API_KEY` set, model-assisted routing may change some results; that was not measured here.
