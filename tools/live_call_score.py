"""Initialize a private live-call ledger or summarize every attempted call by language."""
import argparse
import csv
from pathlib import Path
from statistics import median

FIELDS = "call_alias speaker_alias run language channel scenario expected actual completed clarifications source failure first_audible_ms".split()
SCENARIOS = ("approved variant", "EMI and follow-up", "correct card before approval", "cancel request", "contextual handoff", "FD under ordinary noise")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=["init", "report"])
    parser.add_argument("ledger", type=Path)
    parser.add_argument("--standin", action="store_true", help="Plan three paired EMI/card scenarios per language")
    args = parser.parse_args()
    if args.command == "init":
        with args.ledger.open("x", encoding="utf-8", newline="") as target:
            extras = ["card_before", "card_after", "receipts", "heard_date", "heard_remaining"] if args.standin else []
            writer = csv.DictWriter(target, fieldnames=FIELDS + extras)
            writer.writeheader()
            if args.standin:
                for index, scenario in enumerate(("EMI", "correct card and approve", "correct card and cancel")):
                    for lang in ("hi", "mix"):
                        writer.writerow(dict(call_alias=f"{lang}-{index+1}", language=lang, channel="PSTN", run="first",
                                             scenario=scenario, expected="15 January 2027 and 150 remaining" if index == 0 else "Requires two authorized linked debit cards"))
                return
            for lang in ("hi", "mix", "en"):
                for index, scenario in enumerate(SCENARIOS if lang != "en" else ("EMI smoke",), 1):
                    writer.writerow(dict(call_alias=f"{lang}-{index}", language=lang, channel="PSTN", scenario=scenario, run="first"))
        return
    with args.ledger.open(encoding="utf-8-sig", newline="") as source:
        reader = csv.DictReader(source)
        if reader.fieldnames not in (FIELDS, FIELDS + ["card_before", "card_after", "receipts", "heard_date", "heard_remaining"]):
            parser.error("Unexpected ledger columns")
        rows = list(reader)
    seen = set()
    for row in rows:
        if row["call_alias"] in seen or row["channel"] != "PSTN" or row["language"] not in ("hi","mix","en"):
            parser.error("Invalid call alias, channel or language")
        seen.add(row["call_alias"])
        if not row["actual"] and not row["completed"]:
            continue
        if row["completed"] not in ("yes","no") or not all(row[x] for x in ("speaker_alias","actual","expected","clarifications","run")):
            parser.error("Every attempted call needs a speaker alias, expected and actual outcomes, clarification count and yes/no completion")
        if row["completed"] == "no" and not row["failure"]:
            parser.error("Record the failure for every incomplete call")
    for run in sorted({r["run"] for r in rows}):
        for lang in ("hi","mix","en"):
            attempts = [r for r in rows if r["language"] == lang and r["run"] == run and r["completed"]]
            latency = [int(r["first_audible_ms"]) for r in attempts if r["first_audible_ms"]]
            print(f"{run} {lang}: {sum(r['completed']=='yes' for r in attempts)}/{len(attempts)} completed, "
                  f"{len(set(r['speaker_alias'] for r in attempts))} speakers, audible latency n={len(latency)}, "
                  f"median ms={median(latency) if latency else 'unmeasured'}")


if __name__ == "__main__":
    main()
