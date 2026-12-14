"""Friction report for the operator page, built from the audit log (bank_event) only.

The audit log never holds credentials: spoken OTPs and PINs are withheld before a turn is
recorded, and caller questions are stored with every digit masked (judge_bank.redact).
"""
import json
import re
from collections import Counter, defaultdict

# Decision intents that are a caller turn rather than a system step.
SYSTEM = {"session", "approve", "decline", "retry", "end", "expiry", "otp", "mpin", "request"}
JOURNEYS = {
    "balance": "Balance", "get_balance": "Balance", "transactions": "Transactions", "last_transactions": "Transactions",
    "fd": "Fixed deposit", "loan": "Loan EMI", "credit": "Credit card", "card": "Card status", "card_status": "Card status",
    "approval": "Card control", "summary": "Relationship summary", "kb": "Product information",
    "rates": "Product information", "knowledge": "Product information", "recommendation": "Recommendation",
    "handoff": "Human transfer", "denied": "Refused request", "refused": "Refused request",
    "confirm": "Card control", "block_info": "Product information", "not_in_kb": "Product information", "close": "Closed without a request",
}


def normalise(question):
    return re.sub(r"[^\w#₹ ]+", "", question.casefold()).strip()


def report(db, limit=8):
    unresolved, prompts, teams, reasons = Counter(), Counter(), Counter(), Counter()
    calls = defaultdict(list)
    misses = Counter()  # failed clarifications per call
    for chat, event, detail in db.execute("SELECT chat,event,detail FROM bank_event WHERE event IN ('unresolved','clarify','transfer','decision') ORDER BY seq"):
        detail = detail or ""
        if event == "unresolved":
            question = normalise(detail.partition(" · ")[2])
            if question:
                unresolved[question] += 1
        elif event == "clarify" and detail.startswith("asked · "):
            prompts[detail[len("asked · "):]] += 1
            misses[chat] += 1
        elif event == "transfer":
            team, _, reason = detail.partition(" · ")
            teams[team] += 1
            reasons[reason] += 1
        elif event == "decision":
            try:
                intent = json.loads(detail).get("intent")
            except ValueError:
                continue
            if intent and intent not in SYSTEM:
                calls[chat].append(intent)
    journeys = defaultdict(list)
    for intents in calls.values():
        # A journey is named after the first turn that reached an answer, an action or a transfer.
        main = next((JOURNEYS[i] for i in intents if i in JOURNEYS), "Unresolved")
        journeys[main].append(len(intents))
    repeated = sum(1 for n in misses.values() if n >= 2)
    return dict(
        repeatedClarifications=dict(calls=repeated, of=len(calls),
                                    share=round(100 * repeated / len(calls)) if calls else 0),
        unresolved=[dict(question=q, count=n) for q, n in unresolved.most_common(limit)],
        clarifications=[dict(prompt=p, count=n) for p, n in prompts.most_common(limit)],
        transfers=[dict(team=t, count=n) for t, n in teams.most_common()],
        transferReasons=[dict(reason=r, count=n) for r, n in reasons.most_common()],
        journeys=sorted((dict(journey=j, calls=len(v), averageTurns=round(sum(v) / len(v), 1))
                         for j, v in journeys.items()), key=lambda x: -x["calls"]),
    )
