import json, os, sys, time, unicodedata, re
from pathlib import Path
import requests


def words(s):
    return (
        re.sub(r"[^\w\s\u0900-\u097f]", " ", unicodedata.normalize("NFC", s.casefold()))
        .replace("।", " ")
        .split()
    )


def edits(a, b):
    row = list(range(len(b) + 1))
    for i, x in enumerate(a, 1):
        prev = row
        row = [i]
        for j, y in enumerate(b, 1):
            row.append(min(row[-1] + 1, prev[j] + 1, prev[j - 1] + (x != y)))
    return row[-1]


def correct(i, intent, text):
    if i in (0, 4, 5):
        return intent == "loan" and "2027-01-12" in text
    if i in (1, 7):
        return intent == "balance" and "0.00" in text
    if i == 2:
        return intent == "handoff" and "CASE-" in text
    if i == 3:
        return intent == "clarify" and "4101" in text and "4102" in text
    return (
        intent == "approval"
        and "4102" in text
        and ("अस्थायी" in text or "temporary" in text)
    )


def run():
    root = Path(__file__).resolve().parents[1]
    data = root / "judge/hi_mix_asr_results.json"
    rows = json.loads(data.read_text(encoding="utf8"))
    client = requests.Session()
    url = "http://127.0.0.1:8805/api/"

    def api(path, **kw):
        res = client.post(url + path, json=kw, timeout=30)
        res.raise_for_status()
        return res.json()

    api(
        "account/signin",
        name=os.environ["JUDGE_USER"],
        password=os.environ["JUDGE_PASSWORD"],
    )
    for i, r in enumerate(rows):
        cid = api("start", lang=r["language"])["call"]
        if r["expected"] == "balance":
            api("turn", call=cid, text="Digital balance")
        started = time.perf_counter()
        response = client.post(
            url + "local-hindi-asr",
            data=(root.parent / f"trial-{i}.pcm").read_bytes(),
            headers={"Content-Type": "application/octet-stream"},
            timeout=60,
        )
        response.raise_for_status()
        asr = response.json()
        result = api("turn", call=cid, text=asr["text"], confidence=asr["confidence"])
        r.update(
            after_text=asr["text"],
            confidence=asr["confidence"],
            after_intent=result.get("intent"),
            after_reply=result.get("text", ""),
        )
        for side in ("before", "after"):
            r[side + "_correct"] = correct(
                i, r.get(side + "_intent"), r[side + "_reply"]
            )
            r[side + "_word_edits"] = edits(
                words(r["spoken"]), words(r[side + "_text"])
            )
        r["reference_words"] = len(words(r["spoken"]))
        api("end", call=cid)
    data.write_text(json.dumps(rows, ensure_ascii=False, indent=2), encoding="utf8")
    for lang in ("hi", "mix"):
        l = [r for r in rows if r["language"] == lang]
        print(
            lang,
            [
                (
                    sum(r[side + "_correct"] for r in l),
                    round(
                        100
                        * sum(r[side + "_word_edits"] for r in l)
                        / sum(r["reference_words"] for r in l),
                        1,
                    ),
                )
                for side in ("before", "after")
            ],
            flush=True,
        )


if __name__ == "__main__":
    run()
