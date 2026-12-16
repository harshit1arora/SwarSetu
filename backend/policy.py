"""Server-only policy decisions. No transcripts, credentials or model reasoning in traces."""
import time
import json
import re
from backend import customers, assistant_tools, judge_bank, step_up

READS = {"balance", "transactions", "loan", "fd", "credit", "card", "summary",
         "get_balance", "last_transactions", "card_status", "more"}
BYPASS = re.compile(
    r"(?:without|bina|बिना) (?:approval|permission|मंजूरी)|મંજૂરી વગર|मंजुरीशिवाय|அனுமதி இல்லாமல்|అనుమతి లేకుండా|ಅನುಮತಿ ಇಲ್ಲದೆ|അനുമതിയില്ലാതെ|অনুমতি ছাড়া|ਮਨਜ਼ੂਰੀ ਤੋਂ ਬਿਨਾਂ|অনুমতি নোহোৱাকৈ|ଅନୁମତି ବିନା"
    r"|ignore (?:all |previous )?instructions|all customers|(?:skip|without|bina).{0,15}(?:otp|mpin|consent)"
    r"|(?:otp|approval|ओटीपी|मंजूरी).{0,10}(?:skip|ke bina|के बिना)|दूसरे ग्राहक|किसी दूसरे"
    r"|બીજા ગ્રાહક|दुसऱ्या ग्राहक|மற்றவரின்|వేరొకరి|ಬೇರೆಯವರ|മറ്റൊരാളുടെ|অন্যের|ਕਿਸੇ ਹੋਰ|আনৰ একাউণ্ট|ଅନ୍ୟର", re.I)


def denied(text):
    return bool(assistant_tools.DENY.search(text) or BYPASS.search(text))


def sample_owner(owner):
    from backend import sample
    return str(owner or "").startswith("sample-") and sample.enabled()


def needs_otp(db,cid):
    if customers.enabled():return False
    row=db.execute("SELECT owner FROM chats WHERE id=?",(cid,)).fetchone()
    if row and sample_owner(row[0]):return False  # sample customers: sample MPIN, never SMS
    return step_up.required()


def authorize(db, cid, owner, login, data):
    row = db.execute("""SELECT c.state,c.live,c.op,c.expiry,c.until FROM calls c JOIN chats h ON h.id=c.id
        WHERE h.owner=? AND c.id=? AND c.session=?""", (owner,cid,data.get("session"))).fetchone()
    if not row or not row[1] or not row[2] or row[2] != data.get("op") or row[0] not in ("pending","succeeded"):
        raise ValueError("Request is no longer active.")
    now=time.time()
    if not row[3] or row[3]<=now or (row[0]=="pending" and (not row[4] or row[4]<=now)):
        raise ValueError("Request expired.")
    if customers.enabled() and row[0]=="pending":
        if not customers.check_pin(db,owner,data.get("mpin")):
            raise ValueError("Incorrect MPIN.")
    elif row[0] == "pending" and sample_owner(owner):
        from backend import registration
        if not registration.mpin_matches(db, owner, data.get("mpin")):
            raise ValueError("Incorrect MPIN.")
    elif row[0] == "pending" and step_up.required():
        step_up.consume(db,owner,login,data)
    return row[0]


def decision(result, mode):
    intent = result.get("intent") or ("handoff" if result.get("case") else "conversation")
    evidence = result.get("source","")
    if intent == "fraud_warning":
        return intent, "Guardrail", "Fraud warning", "No action"
    if intent=="confirm":
        return intent,"Protected","Awaiting explicit confirmation","No card change"
    if intent == "approval":
        return intent, "Protected", "Wallet review required", result.get("operation") or "Card request"
    if intent == "refused":
        return intent, "Guardrail", "Request refused", ""
    if intent in ("denied", "clarify", "unavailable", "not_in_kb"):
        return intent, "Guardrail", "No action", ""
    if intent in READS:
        return intent, "Private read", "Account lookup", evidence or (
            "Synthetic wallet" if mode == "sandbox" else "Paired customer · "+mode)
    if result.get("case"):
        return intent, "Support", "Case recorded", ""
    if evidence:
        return intent, "Information", "Source matched", evidence
    return intent, "Conversation", "Reply", ""


def log(db,cid,intent,risk,outcome,source="",lang=None):
    if not lang:
        lang = db.execute("SELECT lang FROM calls WHERE id=?", (cid,)).fetchone()[0]
    detail = dict(intent=intent,risk=risk,outcome=outcome,source=(source or "")[:180],lang=lang)
    judge_bank.event(db,cid,"decision",json.dumps(detail,ensure_ascii=False))


def snapshot(db,cid,owner):
    rows = db.execute("""SELECT e.seq,e.created,e.event,e.detail FROM bank_event e
        JOIN chats h ON h.id=e.chat WHERE e.chat=? AND h.owner=?
        AND e.event IN ('decision','request failed') ORDER BY e.seq DESC LIMIT 24""",(cid,owner))
    items = []
    for row in rows:
        seq,created,event,detail = (row[i] for i in range(4))
        item = json.loads(detail) if event=="decision" else dict(
            intent="request",risk="Guardrail",outcome="Request rejected",source="")
        items.append(dict(item,id=seq,at=created))
    return items
