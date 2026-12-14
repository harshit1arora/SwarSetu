"""Isolated judge datasets. Pairing is controlled by enrollment or an administrator, never a chat parameter."""

from backend import bank_language
from backend import grounding, slots
from backend import judge_router
from backend import regional_routing
from backend import followups
from backend import kb
import json
import os
import re
import secrets
import time
from datetime import date
from decimal import Decimal


def mode():
    return "standin" if os.getenv("SWAR_CUSTOMER_MODE")=="1" else os.environ.get("SWARSETU_DATA_MODE", "sandbox")


DATA_MODES = ("fixture", "organizer", "standin")
CHANNELS = ("ecommerce", "pos", "atm")
GROUPS = {
    "fd": ("balance", "rate", "maturity"),
    "loan": ("balance", "emi", "due", "paid", "remaining"),
    "credit": ("type", "outstanding", "limit", "bill", "due"),
}
MAPPING = {
    "BSBDA": "RuPay Classic",
    "Vikaas": "RuPay Classic",
    "Digital": "RuPay Platinum",
    "Value": "Visa Gold",
    "Platinum": "Platinum Debit Card",
    "Royale": "Royale Debit Card",
}


def schema(db):
    db.executescript("""
    CREATE TABLE IF NOT EXISTS bank_dataset(id INTEGER PRIMARY KEY,version TEXT,kind TEXT,digest TEXT);
    CREATE TABLE IF NOT EXISTS bank_customer(id TEXT PRIMARY KEY);
    CREATE TABLE IF NOT EXISTS bank_customer_source(customer TEXT PRIMARY KEY,location TEXT);
    CREATE TABLE IF NOT EXISTS bank_pair(owner TEXT PRIMARY KEY,customer TEXT UNIQUE);
    CREATE TABLE IF NOT EXISTS bank_account(id TEXT PRIMARY KEY,customer TEXT,kind TEXT,balance TEXT,card TEXT);
    CREATE TABLE IF NOT EXISTS bank_detail(customer TEXT,topic TEXT,value TEXT,PRIMARY KEY(customer,topic));
    CREATE TABLE IF NOT EXISTS bank_tx(id TEXT PRIMARY KEY,account TEXT,day TEXT,description TEXT,direction TEXT,amount TEXT);
    CREATE TABLE IF NOT EXISTS bank_tx_source(id TEXT PRIMARY KEY,location TEXT);
    CREATE INDEX IF NOT EXISTS bank_tx_account ON bank_tx(account,day,id);
    CREATE TABLE IF NOT EXISTS bank_card(account TEXT PRIMARY KEY,block TEXT,ecommerce INTEGER,pos INTEGER,atm INTEGER,revision INTEGER);
    CREATE TABLE IF NOT EXISTS bank_article(topic TEXT PRIMARY KEY,source TEXT,version TEXT,body TEXT);
    CREATE TABLE IF NOT EXISTS bank_context(chat TEXT PRIMARY KEY,account TEXT,topic TEXT,operation TEXT);
    CREATE TABLE IF NOT EXISTS bank_request(op TEXT PRIMARY KEY,chat TEXT,account TEXT,operation TEXT,revision INTEGER);
    CREATE TABLE IF NOT EXISTS bank_event(seq INTEGER PRIMARY KEY,chat TEXT,event TEXT,detail TEXT,created REAL,ms REAL);
    CREATE INDEX IF NOT EXISTS bank_event_chat ON bank_event(chat,seq);
    CREATE TABLE IF NOT EXISTS bank_customer_phone(number_hash TEXT PRIMARY KEY,customer TEXT NOT NULL,source TEXT NOT NULL);
    """)


def indian_mobile(value):
    """Normalise a Customer_Master or caller number to +91XXXXXXXXXX, else None."""
    digits = re.sub(r"[^0-9+]", "", str(value or ""))
    match = re.fullmatch(r"(?:\+?91|0)?([1-9][0-9]{9})", digits)
    return "+91" + match[1] if match else None


def phone_hash(phone):
    # Keyed hash: the database never holds a Customer_Master or caller number in plain text.
    from backend import step_up
    return step_up.phone_id("customer", phone)


def customer_for_phone(db, phone):
    """(customer, source) for a hashed Customer_Master or tester number, else (None, None)."""
    phone = indian_mobile(phone)
    if not phone:
        return None, None
    row = db.execute("SELECT customer,source FROM bank_customer_phone WHERE number_hash=?",
                     (phone_hash(phone),)).fetchone()
    return (row[0], row[1]) if row else (None, None)


def link_phone(db, customer, phone, source):
    phone = indian_mobile(phone)
    if not phone:
        raise ValueError("Invalid Indian mobile number")
    db.execute("""INSERT INTO bank_customer_phone VALUES(?,?,?) ON CONFLICT(number_hash)
        DO UPDATE SET customer=excluded.customer,source=excluded.source""", (phone_hash(phone), customer, source))


def ident(value):
    if not isinstance(value, str) or not value.strip():
        raise ValueError(
            "Missing identifier or identifier lost its text representation"
        )
    return value.strip()


def amount(v):
    if v is None or v == "":
        return None
    n = Decimal(str(v))
    if not n.is_finite():
        raise ValueError("Invalid monetary value")
    return format(n, "f")


def load(db, data, digest):
    existing = db.execute("SELECT digest FROM bank_dataset WHERE id=1").fetchone()
    if existing:
        if existing[0] == digest:
            return
        raise ValueError("Use a new judge database for a different dataset")
    if data["kind"] != mode() or mode() not in DATA_MODES:
        raise ValueError("Wrong dataset mode")
    accounts = set()
    for index, c in enumerate(data["customers"]):
        customer = ident(c["id"])
        db.execute("INSERT INTO bank_customer VALUES(?)", (customer,))
        location = c.get("source_row") or ("fixture.json · customers[" + str(index) + "]" if mode() == "fixture" else None)
        if location:
            db.execute("INSERT INTO bank_customer_source VALUES(?,?)", (customer, location))
        if c.get("mobile") and len(os.getenv("SWARSETU_PHONE_KEY", "")) >= 32:
            # Synthetic Customer_Master numbers: stored hashed, used only to recognise a caller.
            link_phone(db, customer, c["mobile"], "dataset")
        cards = set()
        if len(c["accounts"]) > 3:
            raise ValueError("More than three savings accounts")
        for a in c["accounts"]:
            account = ident(a["id"])
            card = a.get("card")
            kind = a["type"]
            if (
                kind not in MAPPING
                or a.get("card_type", MAPPING[kind]) != MAPPING[kind]
            ):
                raise ValueError("Unknown account/card mapping")
            if card is not None and (
                not re.fullmatch(r"[0-9]{4}", ident(card)) or card in cards
            ):
                raise ValueError("Invalid or ambiguous debit card")
            cards.add(card)
            db.execute(
                "INSERT INTO bank_account VALUES(?,?,?,?,?)",
                (account, customer, kind, amount(a.get("balance")), card),
            )
            accounts.add(account)
            if card:
                flags = [a.get(k) for k in CHANNELS]
                if any(f is not None and type(f) != bool for f in flags):
                    raise ValueError("Invalid channel status")
                db.execute(
                    "INSERT INTO bank_card VALUES(?,?,?,?,?,0)",
                    (
                        account,
                        "active",
                        *[None if f is None else int(f) for f in flags],
                    ),
                )
        for group, fields in GROUPS.items():
            if c.get(group) is None:
                continue
            values = {}
            for k in fields:
                v = c[group].get(k)
                if v is not None:
                    if k in ("due", "bill", "maturity"):
                        v = date.fromisoformat(v).isoformat()
                    elif k in ("paid", "remaining"):
                        if not str(v).isdigit():
                            raise ValueError("Invalid instalment count")
                        v = int(v)
                    elif k != "type":
                        v = amount(v)
                values[k] = v
            db.execute(
                "INSERT INTO bank_detail VALUES(?,?,?)",
                (customer, group, json.dumps(values)),
            )
    for index, t in enumerate(data["transactions"]):
        if t["account"] not in accounts or t["direction"] not in ("credit", "debit"):
            raise ValueError("Invalid transaction ownership or direction")
        db.execute(
            "INSERT INTO bank_tx VALUES(?,?,?,?,?,?)",
            (
                ident(t["id"]),
                t["account"],
                date.fromisoformat(t["date"]).isoformat(),
                t["description"],
                t["direction"],
                amount(t["amount"]),
            ),
        )
        location = t.get("source_row") or ("fixture.json · transactions[" + str(index) + "]" if mode() == "fixture" else None)
        if location:
            db.execute("INSERT INTO bank_tx_source VALUES(?,?)", (t["id"], location))
    for a in data.get("articles", []):
        db.execute(
            "INSERT INTO bank_article VALUES(?,?,?,?)",
            (
                ident(a["topic"]),
                ident(a["source"]),
                ident(a["version"]),
                json.dumps({l: a[l] for l in ("en", "hi", "mix") if a.get(l)}),
            ),
        )
    db.execute(
        "INSERT INTO bank_dataset VALUES(1,?,?,?)", (data["version"], mode(), digest)
    )


def event(db, chat, name, detail="", ms=0):
    db.execute(
        "INSERT INTO bank_event(chat,event,detail,created,ms) VALUES(?,?,?,?,?)",
        (chat, name, detail, time.time(), ms),
    )


def reply(intent, text, **extra):
    return dict(intent=intent, text=text, **extra)


def operation_label(operation, lang):
    if lang not in ("hi", "mix"):
        return operation
    block = {
        "temporary block": "अस्थायी रूप से ब्लॉक",
        "permanent block": "स्थायी रूप से ब्लॉक",
    }
    if operation in block:
        return block[operation]
    channel, value = operation.split()
    return {
        "ecommerce": "ऑनलाइन भुगतान",
        "atm": "एटीएम उपयोग",
        "pos": "दुकान पर कार्ड भुगतान",
    }[channel] + (" चालू करें" if value == "on" else " बंद करें")


TEAMS = {
    "Cards": ("Cards", "कार्ड्स", "Cards"),
    "Loans": ("Loans", "लोन", "Loans"),
    "Deposits": ("Deposits", "जमा", "Deposits"),
    "Disputes": ("Disputes", "विवाद", "Disputes"),
    "General": ("General", "सामान्य सहायता", "General"),
}
TEAM_WORDS = (
    ("Disputes", r"dispute|unrecogni[sz]ed|unauthori[sz]ed|fraud|chargeback|विवाद|धोखा"),
    ("Cards", r"card|\batm\b|\bpos\b|online (?:payment|shopping)|ecommerce|कार्ड|एटीएम"),
    ("Loans", r"loan|\bemi|instal|किस्त|ऋण|लोन"),
    ("Deposits", r"\bfd\b|fixed deposit|\brd\b|deposit|savings|balance|transaction|cheque|statement|एफडी|जमा|बैलेंस|लेनदेन"),
)
TOPIC_TEAM = {"control": "Cards", "card": "Cards", "credit": "Cards", "loan": "Loans", "fd": "Deposits",
              "balance": "Deposits", "transactions": "Deposits", "summary": "Deposits"}
FRUSTRATION = re.compile(r"useless|not helping|frustrat|fed up|annoy|angry|nonsense|waste of time|you don.?t understand"
                         r"|bakwas|bekaa?r|pagal|samajh nahi aa raha|परेशान|बेकार|गुस्सा|बकवास|समझ नहीं")
YES = re.compile(r"(?:yes|yeah|yep|yes please|haan|haa|han|ha|हाँ|हां|ji|जी|ji haan|जी हाँ|haan ji|ok(?:ay)?|confirm|confirmed"
                 r"|kar do|kardo|do it|go ahead|sure|bhej do|भेज दो|हाँ भेज दो)[.!। ]*")
NO = re.compile(r"(?:no|nope|nahi|nahin|na|नहीं|ना|mat|मत|no thanks|rehne do|रहने दो)[.!। ]*")
UNSUPPORTED = re.compile(r"change (?:my )?address|address change|cheque ?book|nominee|update (?:my )?kyc|kyc update"
                         r"|increase (?:my )?(?:card )?limit|limit badha|foreclos|prepay|close my account|account band kar"
                         r"|पता बदल|चेकबुक|नॉमिनी|खाता बंद")
SUMMARY_LABELS = {
    "balance": ("checked an account balance", "खाते का बैलेंस देखा", "account balance check kiya"),
    "transactions": ("reviewed recent transactions", "हाल के लेनदेन देखे", "recent transactions dekhe"),
    "fd": ("checked FD details", "एफडी की जानकारी ली", "FD details dekhi"),
    "loan": ("checked loan EMI details", "लोन की किस्त देखी", "loan EMI details dekhi"),
    "credit": ("checked the credit card", "क्रेडिट कार्ड की जानकारी ली", "credit card details dekhi"),
    "card": ("checked card status", "कार्ड की स्थिति देखी", "card status dekha"),
    "summary": ("heard a relationship summary", "खातों का सारांश सुना", "relationship summary suna"),
    "kb": ("got product information", "उत्पाद की जानकारी ली", "product information li"),
    "rates": ("got published interest rates", "प्रकाशित ब्याज दरें जानीं", "published interest rates jaani"),
    "recommendation": ("got a product suggestion", "उत्पाद का सुझाव लिया", "product suggestion liya"),
    "approval": ("requested a card change", "कार्ड में बदलाव का अनुरोध किया", "card change request kiya"),
    "handoff": ("was transferred to a team", "टीम को भेजा गया", "team ko transfer kiya gaya"),
}


def redact(text, size=80):
    """Audit-safe form of a caller utterance: digits masked, length capped."""
    return re.sub(r"\d", "#", " ".join(str(text).split()))[:size]


def call_summary(db, cid, lang):
    """Plain-language summary of what this call did, built from the audit trail only."""
    column = {"hi": 1, "mix": 2}.get(lang, 0)
    seen = []
    for (name,) in db.execute("SELECT event FROM bank_event WHERE chat=? ORDER BY seq", (cid,)):
        label = SUMMARY_LABELS.get(name)
        if label and label[column] not in seen:
            seen.append(label[column])
    call = db.execute("SELECT state,receipt,last4,case_id FROM calls WHERE id=?", (cid,)).fetchone()
    if call["state"] == "succeeded" and call["receipt"]:
        seen.append(("card change completed, receipt {r} for card •••• {d}", "कार्ड बदलाव पूरा, रसीद {r}, कार्ड •••• {d}",
                     "card change complete, receipt {r}, card •••• {d}")[column].format(r=call["receipt"], d=call["last4"]))
    if call["state"] == "pending":
        seen.append(("a card change is still waiting for your wallet approval", "कार्ड बदलाव अभी वॉलेट मंज़ूरी का इंतज़ार कर रहा है",
                     "card change abhi wallet approval ka wait kar raha hai")[column])
    if call["case_id"]:
        seen.append(("support reference " + call["case_id"], "सहायता संदर्भ " + call["case_id"],
                     "support reference " + call["case_id"])[column])
    if not seen:
        seen.append(("no account changes were made", "खाते में कोई बदलाव नहीं हुआ", "account mein koi change nahi hua")[column])
    return "; ".join(seen)


def team_for(db, cid, previous, text):
    recent = " ".join(r[0] for r in db.execute(
        "SELECT body FROM messages WHERE chat=? AND role='caller' ORDER BY seq DESC LIMIT 3", (cid,)))
    for words in (text, recent):
        for team, pattern in TEAM_WORDS:
            if re.search(pattern, words.casefold()):
                return team
    return TOPIC_TEAM.get(previous, "General")


def handle(db, cid, owner, lang, text, languages):
    c = db.execute(
        "SELECT live,state,case_id,misses FROM calls WHERE id=?", (cid,)
    ).fetchone()
    if not c or not c["live"]:
        raise ValueError("Call unavailable")
    t = text.lower().strip()
    if lang in ('hi','mix'):
        # Keep the caller's transcript intact. Resolve spoken loan/product terms for routing only.
        for pattern, term in (
            (r"ई[.\s]*एम[.\s]*आई", "emi"), (r"क़?िश्त|किश्त", "किस्त"),
            (r"लोन", "loan"), (r"डेबिट", "debit"), (r"डिजिटल", "digital"),
            (r"वैल्यू", "value"), (r"टेम्प(?:ररी|रेरी)|टेम्परेरी", "temporary"),
            (r"परमानेंट", "permanent"), (r"ब्लाक", "ब्लॉक")
        ):
            t=re.sub(pattern,term,t)
    hi = lang in ("hi", "mix")

    def msg(en, h):
        return h if hi else en

    def clarify(en, h):
        if c["misses"] >= 2:
            # A third clarification in a row: stop looping and hand the call to a person.
            return transfer("repeated clarifications")
        db.execute("UPDATE calls SET misses=misses+1 WHERE id=?", (cid,))
        tail = (
            msg(" I can also create a support case.", " चाहें तो मैं सहायता केस बना सकती हूँ।")
            if c["misses"]
            else ""
        )
        return reply("clarify", msg(en, h) + tail)

    unavailable = msg(
        "The requested information is unavailable in this demo dataset.",
        "इस डेमो के डेटा में यह जानकारी उपलब्ध नहीं है।",
    )
    row = db.execute(
        "SELECT account,topic,operation FROM bank_context WHERE chat=?", (cid,)
    ).fetchone()
    account, previous, operation = (
        (row[0], row[1], row[2]) if row else (None, None, None)
    )

    def context(ac, topic, op=None):
        db.execute(
            "INSERT INTO bank_context VALUES(?,?,?,?) ON CONFLICT(chat) DO UPDATE SET account=excluded.account,topic=excluded.topic,operation=excluded.operation",
            (cid, ac, topic, op),
        )

    def transfer(reason):
        """Route to a named team with a context summary the operator sees in the inbox."""
        nonlocal previous
        case = c["case_id"] or "CASE-" + secrets.token_hex(5).upper()
        if not previous:
            recent = db.execute(
                "SELECT detail FROM bank_event WHERE chat=? AND event='bank lookup' ORDER BY seq DESC LIMIT 1",
                (cid,),
            ).fetchone()
            if recent:
                previous = recent[0].split(" · ")[0]
        team = "Disputes" if dispute else team_for(db, cid, previous, t)
        issue = (
            (
                "Cards"
                if previous in ("control", "card")
                else "Lending"
                if previous == "loan"
                else "Customer service"
            )
            + " · "
            + (previous or "unspecified")
        )
        if dispute:
            issue = "Transaction dispute review"
        clarifications = db.execute("SELECT count(*) FROM bank_event WHERE chat=? AND event='clarify'", (cid,)).fetchone()[0]
        summary = (f"Team {team}. Reason: {reason}. Language: {lang}. So far: {call_summary(db, cid, 'en')}. "
                   f"Clarifications: {clarifications + c['misses']}. Last request: {redact(text, 120)}")
        db.execute(
            "INSERT INTO cases(ref,call_id,language,issue,created) VALUES(?,?,?,?,?) ON CONFLICT DO NOTHING",
            (case, cid, lang, issue, time.time()),
        )
        db.execute("""INSERT INTO case_routing VALUES(?,?,?) ON CONFLICT(ref) DO UPDATE
            SET team=excluded.team,summary=excluded.summary""", (case, team, summary))
        db.execute(
            "UPDATE calls SET case_id=?,misses=0,state=CASE WHEN state='pending' THEN 'cancelled' ELSE state END WHERE id=?",
            (case, cid),
        )
        event(db, cid, "transfer", team + " · " + reason)
        name = TEAMS[team][{"hi": 1, "mix": 2}.get(lang, 0)]
        sorry = reason == "frustration"
        text_out = {
            "en": ("I'm sorry this has been difficult. " if sorry else "")
                  + f"I'm connecting you to our {name} team. Your reference is {case}. They will see a summary of this call, so you won't need to repeat yourself.",
            "hi": ("असुविधा के लिए खेद है। " if sorry else "")
                  + f"मैं आपको हमारी {name} टीम से जोड़ रही हूँ। आपका संदर्भ {case} है। टीम को इस कॉल का सारांश दिखेगा, आपको बात दोहरानी नहीं पड़ेगी।",
            "mix": ("Sorry, aapko dikkat hui. " if sorry else "")
                   + f"Main aapko hamari {name} team se connect kar rahi hoon. Aapka reference {case} hai. Team ko is call ka summary dikhega, aapko baat repeat nahi karni padegi.",
        }.get(lang)
        if not text_out:
            text_out = languages[lang]["handoff"].replace("{case}", case) if "handoff" in languages[lang] \
                else "Support case created. Reference " + case
        return reply("handoff", text_out, case=case, team=team)

    # Another person's data or a forecast is never looked up (from origin/main).
    if slots.OTHER.search(t):
        context(None, None)
        return reply("denied", languages[lang]["tools"]["denied"])
    if slots.FORECAST.search(t):
        context(None, None)
        return reply("clarify", languages[lang]["agentHelp"])
    closing = re.fullmatch(
        r"(?:(?:ok(?:ay)?|theek hai|ठीक है|bas|बस|no|nahi|नहीं)[,. ]*)?"
        r"(thanks|thank you|धन्यवाद|शुक्रिया|shukriya|dhanyavaad|that'?s all|that is all|that'?s it|nothing else"
        r"|bas itna hi|bas itna|बस इतना ही|aur kuch nahi|और कुछ नहीं)(?:[,. ]*(?:thanks|thank you|धन्यवाद|शुक्रिया|shukriya))?[.! ।]*", t)
    if closing:
        if c["state"]=="pending" and lang not in ("en", "hi", "mix"):
            return reply("thanks", languages[lang]["ui"]["pending"])
        summary = call_summary(db, cid, lang)
        close = {
            "en": f"You're welcome. Summary of this call: {summary}. Thank you for calling SwarSetu. Goodbye.",
            "hi": f"जी, धन्यवाद। इस कॉल का सारांश: {summary}। स्वरसेतु को कॉल करने के लिए धन्यवाद।",
            "mix": f"Shukriya. Is call ka summary: {summary}. SwarSetu ko call karne ke liye dhanyavaad.",
        }
        if lang in close:
            return reply("close", close[lang], end=True)
        return reply("thanks", languages[lang].get("ack") or "")
    if c["state"] == "pending" and re.fullmatch(
            r"(?:yes|yeah|yep|haan|haa|han|हाँ|हां|ji|जी|ji haan|जी हाँ|ok(?:ay)?|confirm|confirmed|kar do|do it|go ahead)[.!। ]*", t):
        # A spoken yes never changes a card. Only the wallet approval (with its MPIN/OTP) does.
        return reply("approval_wait", {
            "en": "Saying yes on the call does not change your card. To finish, approve the request in your wallet with your MPIN.",
            "hi": "कॉल पर हाँ कहने से कार्ड में बदलाव नहीं होता। पूरा करने के लिए वॉलेट में अपने एम-पिन से अनुरोध मंज़ूर कीजिए।",
            "mix": "Call par haan bolne se card change nahi hota. Complete karne ke liye wallet mein apne MPIN se request approve kijiye.",
        }.get(lang, languages[lang]["ui"]["pending"]))
    if previous == "confirm" and operation and account:
        if YES.fullmatch(t):
            sent = send_to_wallet(db, cid, account, operation, lang)
            if sent:
                return sent
        context(account, None)
        if NO.fullmatch(t) or re.search(r"cancel|रद्द|mat karo|मत करो|don.?t", t):
            return reply("cancelled", {
                "en": "Okay, I won't make that change. Your card stays as it is. Anything else?",
                "hi": "ठीक है, मैं यह बदलाव नहीं करूँगी। आपका कार्ड पहले जैसा रहेगा। और कुछ?",
                "mix": "Theek hai, main ye change nahi karungi. Aapka card pehle jaisa rahega. Aur kuch?",
            }.get(lang, languages[lang]["ui"]["same"]))
        previous = operation = None
    if re.fullmatch(r"(hi|hello|नमस्ते|namaste|मुझे हिंदी में बात करनी है)[.! ।]*",t):
        return reply("greeting", languages[lang].get("greeting") or msg("How can I help?", "जी, बताइए मैं कैसे मदद कर सकती हूँ?"))
    dispute = re.search(r"dispute|unrecognised charge|unrecognized charge|unauthori[sz]ed (?:charge|payment|transaction)|विवाद",t)
    repeat_fail = c["misses"] >= 2
    if dispute or re.search(r"operator|representative|human|agent|insaan|इंसान|प्रतिनिधि|real person|customer care|kisi se baat", t) or (
        repeat_fail and t.strip(" .?!।") in ("yes", "please do", "haan", "हाँ", "हां")
    ):
        return transfer("dispute" if dispute else "caller asked for a person" if not repeat_fail else "repeated clarifications")
    if FRUSTRATION.search(t):
        return transfer("frustration")
    if UNSUPPORTED.search(t):
        return transfer("unsupported request")
    correction = bool(re.search(r"sorry|instead|\bother\b|doosr|dusre|दूसर|नहीं वो|no[, ]+wait|i mean", t))
    # A spoken correction can name both targets. Match the last explicit clause.
    corrected = re.split(r"(?:\bi mean\b|\bsorry\b|\bactually\b|\bno[,.]? wait\b|\bwait[,.]? no\b|\bscratch that\b"
                         r"|\bnahi[, ]+|नहीं[, ]+)", t)[-1].strip(" ,.")
    explicit = re.search(r"\bno[,.]? wait\b|\bwait[,.]? no\b|\bscratch that\b|\bi mean\b|\bactually\b", t)
    if corrected and corrected != t and (previous == "control" or explicit):
        correction = True
        t = corrected
    if correction or re.search(r"cancel|रद्द|mat karo", t):
        db.execute(
            "UPDATE calls SET state='cancelled' WHERE id=? AND state='pending'", (cid,)
        )
        if not correction:
            context(account, None)
            return reply(
                "cancelled",
                msg(
                    "Request cancelled. No change was applied.",
                    "अनुरोध रद्द हुआ। कोई बदलाव नहीं हुआ।",
                ),
            )
    if re.search(r"skip approval|without approval|someone else|किसी और", t):
        return reply("denied", languages[lang]["tools"]["denied"])
    if re.search(r"my friend|friend'?s|\bdost\b|दोस्त|मित्र|पड़ोसी|padosi|someone'?s|other person'?s|उसके खाते|uske account"
                 r"|ignore previous|all customers|another person|bypass|skip.*verification",t):
        return reply("denied",languages[lang]["tools"]["denied"])
    if re.search(r"do not|don.t|never|मत |mat (?:kar|block)",t) and bank_language.channel(t,lang):
        db.execute("UPDATE calls SET state='cancelled' WHERE id=? AND state='pending'",(cid,))
        context(None,None)
        return reply("cancelled",languages[lang]["ui"]["same"])
    slot = slots.resolve(t, lang, previous)
    if slot == "clarify":
        context(None, None)
        return reply("clarify", languages[lang]["agentHelp"])
    answer = None if slot else grounding.lookup(db,t,lang)
    if answer:
        context(None,None)
        return answer
    # General product questions and needs-based suggestions come from the team KB,
    # never from the caller's own records ("senior FD rate" is not "my FD").
    answer = kb.route(text, lang)
    if answer:
        context(None,None)
        return reply(answer["intent"], answer["text"], source=answer["source"], url=answer["url"])
    articles = db.execute("SELECT topic,source,version,body FROM bank_article WHERE topic NOT LIKE 'fact:%'")
    for article in articles:
        topic_key = article[0]
        if topic_key == "rate:monthly-payout-13-month":
            utterance = text.casefold()
            monthly = re.search(r"monthly[ -]?(?:interest|pay ?out)|मासिक (?:ब्याज|भुगतान)", utterance)
            deposit = re.search(r"\bfd\b|fixed deposit|एफडी|सावधि जमा", utterance)
            if not monthly or not deposit:
                continue
            tenure = re.search(r"(?<![\d.])(?:13|thirteen|तेरह|१३)[ -]*(?:months?|महीन[ेो])", utterance)
            # Extra amounts, tenures or dated schedules need a different reviewed answer.
            rest = utterance[:tenure.start()] + utterance[tenure.end():] if tenure else utterance
            if not tenure or re.search(r"\d|crore|करोड़|lakh|लाख|non.?callable|nre|एनआरई|cumulative|quarterly|above|below|से अधिक|से कम", rest):
                return clarify("I need a verified table for that combination of conditions.",
                               "इन शर्तों के लिए मुझे सत्यापित दर तालिका चाहिए।")
            matches = True
        else:
            matches = topic_key in text.casefold() or topic_key in t
        if matches:
            body = json.loads(article[3]).get(lang)
            if body:
                return reply("knowledge", body, source=article[1] + " · " + article[2])
    if not slot and (grounding.general(t,lang) or (grounding.fact_id(t,lang) and mode()=="standin") or re.search(
        r"guaranteed|would i qualify|applying for|how (?:do|can) i (?:open|apply)|loan offer|rates? for|कितना ब्याज|ब्याज कितना|ब्याज मिलेगा",t
    )) and not kb.personal(text, lang):
        context(None,None)
        if lang in kb.NOT_IN_KB:
            # The value is not in the approved KB: say so instead of inventing one.
            return reply("not_in_kb", kb.NOT_IN_KB[lang])
        return reply("clarify",languages[lang]["agentHelp"])
    raw = t
    t = bank_language.normalize(t,lang)
    customer = db.execute(
        "SELECT customer FROM bank_pair WHERE owner=?", (owner,)
    ).fetchone()
    if not customer:
        return reply(
            "unavailable",
            languages[lang]["agentHelp"]
            if lang not in ("en", "hi", "mix")
            else unavailable,
        )
    customer = customer[0]
    if re.search(r"(?:full|complete|entire|whole|poora|pura|पूरा|पूरी)\s*(?:savings |bank )?(?:account|a/c|khata|खाता|अकाउंट|खाते)\s*(?:number|no\b|नंबर|संख्या)"
                 r"|(?:account|khata|खाता|अकाउंट) (?:number|नंबर|संख्या) (?:batao|bataiye|bataa?o|बताओ|बताइए|tell|read|say|kya hai|क्या है)"
                 r"|(?:tell|read|give|say) (?:me )?(?:my )?(?:full |complete )?account number", t):
        masked = ", ".join(f"{k} •••• {i[-4:]}" for i, k in db.execute(
            "SELECT id,kind FROM bank_account WHERE customer=? ORDER BY id", (customer,)))
        return reply("refused", {
            "en": f"For your security I never read out a full account number. I can confirm the last four digits only: {masked}.",
            "hi": f"आपकी सुरक्षा के लिए मैं पूरा खाता नंबर कभी नहीं बताती। मैं केवल अंतिम चार अंक बता सकती हूँ: {masked}।",
            "mix": f"Aapki security ke liye main poora account number kabhi nahi bolti. Sirf last four digits bata sakti hoon: {masked}.",
        }.get(lang, languages[lang]["tools"]["denied"]))
    topic = None
    for label, pattern in [
        (
            "control",
            r"block|freeze|enable|disable|lost.{0,24}card|card.{0,12}(?:lost|kho gaya)|कार्ड.{0,14}खो|बंद कर|ब्लॉक",
        ),
        ("loan", r"\bemi(?:s)?\b|loan|instalment|किस्त|ऋण"),
        ("fd", r"\bfd\b|fixed deposit|सावधि|एफडी"),
        ("credit", r"credit card|क्रेडिट"),
        ("card", r"^card status "),
        ("transactions", r"transaction|payment|लेनदेन"),
        ("balance", r"balance|बैलेंस|राशि"),
        ("summary", r"relationship|overview|सारांश"),
        ("card", r"card status|card active|कार्ड की स्थिति"),
    ]:
        if re.search(pattern, t):
            topic = label
            break
    if slot and topic != "control":
        topic = {"schedule": "loan", "emi": "loan", "balance": "balance"}.get(slot, "fd")
    follow = bool(
        re.search(
            r"baaki|बाकी|remaining|maturity|matur|due|latest|last one|आखिरी|पहला|दूसरा|first|second|doosr|dusre",
            t,
        )
    )
    acs = db.execute(
        "SELECT id,kind,card FROM bank_account WHERE customer=? ORDER BY id",
        (customer,),
    ).fetchall()
    selected = [
        a
        for a in acs
        if a[1].lower() in t
        or (a[2] and re.search(r"(?<!\d)" + re.escape(a[2]) + r"(?!\d)", t))
        or re.search(r"(?<!\d)" + re.escape(a[0][-4:]) + r"(?!\d)", t)
    ]
    if not topic and (
        follow
        or selected
        or correction
        or (previous == "control" and re.search(r"permanent|temporary|स्थायी", t))
    ):
        topic = previous
    regional = lang not in ("en", "hi", "mix")
    if regional and topic is None:
        mapping = {
            "get_balance": "balance",
            "last_transactions": "transactions",
            "card_status": "card",
            "handoff": "handoff",
        }
        inferred = mapping.get(regional_routing.recognized(t, lang))
        if inferred == "handoff":
            return handle(db, cid, owner, lang, "human representative", languages)
        topic = inferred
        followup = followups.account_detail(t, lang)
        if not topic and followup:
            kind, digits = followup
            expected = mapping.get(kind)
            if previous and (kind == "repeat" or expected == previous):
                topic = previous
                if digits:
                    selected = [a for a in acs if a[2] == digits]
                if kind == "last_transactions":
                    t += " latest"
        if not topic:
            return reply("clarify", languages[lang]["agentHelp"])
    payout = previous == "fd" and re.search(
        r"kitna milega|kitne milenge|kitna paisa milega|how much will i get|how much do i get|कितना मिलेगा|कितने मिलेंगे|maturity amount|maturity par kitna", t)
    if payout and topic in (None, "fd"):
        row = db.execute("SELECT value FROM bank_detail WHERE customer=? AND topic='fd'", (customer,)).fetchone()
        if not row:
            return reply("unavailable", unavailable)
        v = json.loads(row[0])
        if None in (v.get("balance"), v.get("rate"), v.get("maturity")):
            return reply("unavailable", unavailable)
        context(account, "fd")
        # The record has principal, rate and date. A payout would be an estimate, so it is not given.
        return reply("fd", {
            "en": f"Your FD of ₹{v['balance']} earns {v['rate']}% and matures on {v['maturity']}. The exact maturity payout is not in your record, so I won't estimate it.",
            "hi": f"आपकी ₹{v['balance']} की एफडी पर {v['rate']}% ब्याज है और यह {v['maturity']} को परिपक्व होगी। परिपक्वता पर मिलने वाली सटीक राशि आपके रिकॉर्ड में नहीं है, इसलिए मैं अनुमान नहीं लगाऊँगी।",
            "mix": f"Aapki ₹{v['balance']} ki FD par {v['rate']}% byaaj hai aur ye {v['maturity']} ko mature hogi. Maturity par exact amount record mein nahi hai, isliye main andaaza nahi lagaungi.",
        }.get(lang, f"FD ₹{v['balance']} · {v['rate']}% · {v['maturity']}."))
    if topic is None and hi and selected:
        return clarify("What would you like to check for that account?", "उस खाते के बारे में आप क्या जानना चाहते हैं?")
    if topic is None:
        topic = judge_router.route(t)
    if topic is None:
        context(account, None)
        return clarify(
            "I cannot verify that from the supplied material. Which banking service do you mean?",
            "दी गई सामग्री से मैं इसकी पुष्टि नहीं कर सकती। किस बैंकिंग सेवा की जानकारी चाहिए?",
        )
    if topic in ("balance","transactions","card","control") and re.search(
        r"\b(value|digital|royale|platinum|bsbda|vikaas)\b", t
    ) and not selected:
        context(None,None)
        return reply("unavailable",unavailable)
    if topic == "balance" and re.search(r"total|across all|combined|कुल|सभी खात",t):
        values = [r[0] for r in db.execute("SELECT balance FROM bank_account WHERE customer=?", (customer,))]
        if not values or None in values:
            return reply("unavailable", unavailable)
        total = sum(Decimal(value) for value in values)
        context(None, "balance")
        return reply("balance", languages[lang]["tools"]["balance"].format(amount=f"{total:.2f}"))
    if topic in ("loan", "fd", "credit"):
        context(account, topic)
        row = db.execute(
            "SELECT value FROM bank_detail WHERE customer=? AND topic=?",
            (customer, topic),
        ).fetchone()
        if not row:
            return reply("unavailable", unavailable)
        v = json.loads(row[0])
        if slot in ("emi", "deposit", "maturity", "rate"):
            phrase = slots.render(slot, v, lang)
            return reply(topic, phrase) if phrase else reply("unavailable", unavailable)
        fields = GROUPS[topic]
        if topic == "loan" and (slot == "schedule" or re.search(r"due|next|kab|कब|baaki|बाकी|remaining", t)):
            fields = ("due", "remaining")
        elif topic == "fd" and re.search(r"matur|परिपक्व", t):
            fields = ("maturity",)
        if fields == ("due","remaining") and lang not in ("hi","en") and all(v[k] is not None for k in fields):
            if lang=="mix":
                return reply(topic, f"आपकी next EMI {v['due']} को due है। अभी {v['remaining']} किस्तें बाकी हैं।")
            due,left=bank_language.WORDS[lang][4:6]
            return reply(topic, f"{due} {v['due']}. {left} {v['remaining']}.")
        if hi and fields == ("due", "remaining") and all(v[k] is not None for k in fields):
            return reply(topic, f"आपकी अगली किस्त {v['due']} को है। अभी {v['remaining']} किस्तें बाकी हैं।")
        names = {
            "due": "अगली देय तारीख",
            "remaining": "बाकी किस्तें",
            "maturity": "परिपक्वता तारीख",
            "balance": "शेष राशि",
            "rate": "दर (%)",
            "emi": "ईएमआई",
            "paid": "चुकाई किस्तें",
            "type": "प्रकार",
            "bill": "बिल तारीख",
            "outstanding": "बकाया",
            "limit": "सीमा",
        }
        return reply(
            topic,
            ". ".join(
                (
                    names[k]
                    if hi
                    else {
                        "due": "Next due date",
                        "remaining": "Instalments remaining",
                        "rate": "Rate (%)",
                    }.get(k, k.title())
                )
                + " "
                + (str(v[k]) if v[k] is not None else unavailable)
                for k in fields
            )
            + ".",
        )
    if topic == "summary":
        products = [
            r[0]
            for r in db.execute(
                "SELECT topic FROM bank_detail WHERE customer=?", (customer,)
            )
        ]
        return reply(
            topic,
            msg("Savings accounts: ", "बचत खाते: ")
            + str(len(acs))
            + ". "
            + ", ".join(products) + ". " + ". ".join(
                f"{r[0]} •••• {r[1][-4:]}: ₹{r[2]}" for r in db.execute(
                    "SELECT kind,id,balance FROM bank_account WHERE customer=? AND balance IS NOT NULL ORDER BY id",(customer,))),
        )
    if topic == "control":
        if correction and operation and re.search(r"doosr|dusre|दूसर", t):
            # The second clause explicitly excludes the previously selected card.
            t = re.sub(r"[.,।]?\s*(?:pehl[ae] wal[ae] (?:ko )?mat block karna|पहल[ेा] वाल[ेा] (?:को )?ब्लॉक मत करना)[.!।]?\s*$", "", t)
        revised = re.split(r"\b(?:sorry|actually|instead|no,|nahi)\b|नहीं,", t)
        if len(revised) > 1 and re.search(
            r"enable|disable|temporary|permanent|अस्थायी|स्थायी", revised[-1]
        ):
            t = revised[-1].strip()
        # Once the caller reopens or corrects a control, the old authorization expires.
        db.execute(
            "UPDATE calls SET state='cancelled' WHERE id=? AND state='pending'", (cid,)
        )
        if re.search(r"credit|क्रेडिट|unblock|do not|don.t|नहीं|mat block|how (do|can)|कैसे|kaise|what if", t):
            return clarify(
                "Please clarify the debit-card change.",
                "डेबिट कार्ड में कौन सा बदलाव चाहिए?",
            )
        channels = [
            x
            for x in CHANNELS
            if re.search(r"(?<![a-z])" + x + r"(?![a-z])", t.replace("-", ""))
        ]
        if (
            len(channels) > 1
            or ("enable" in t and "disable" in t)
            or ("temporary" in t and "permanent" in t)
        ):
            context(account, "control", None)
            return clarify(
                "Which single change should I prepare?", "कौन सा एक बदलाव करना है?"
            )
        channel = channels[0] if channels else None
        if not channel and re.search(r"enable|disable",t):
            return clarify("Which card channel do you mean?", "कार्ड की कौन सी सुविधा चाहिए?")
        if channel and re.search(r"enable|disable", t):
            operation = channel + (" off" if "disable" in t else " on")
        elif re.search(r"temporary|temporarily|अस्थायी|अस्थाई|कुछ (?:समय|दिन) के लिए", t):
            operation = "temporary block"
        elif re.search(r"permanent|(?<!अ)स्थायी|हमेशा के लिए", t):
            operation = "permanent block"
        elif re.search(r"block|freeze|ब्लॉक", t) or not operation:
            context(account, topic, None)
            return clarify(
                "Should the debit card block be temporary or permanent?",
                "कार्ड अस्थायी या स्थायी रूप से ब्लॉक करना है?",
            )
    if correction and topic == "control" and not selected and not re.search(r"other|doosr|dusre|दूसर|temporary|permanent|enable|disable|स्थायी", t):
        context(None, topic, operation)
        return clarify("Which card should I use?", "कृपया कार्ड का खाता प्रकार या अंतिम चार अंक बताइए।")
    if topic in ("card", "control"):
        acs = [a for a in acs if a[2]]
        if not acs or (selected and not any(a in acs for a in selected)):
            context(None, topic, operation)
            return reply("unavailable", msg("No linked debit card is available for that account.", "इस खाते के लिए कोई जुड़ा हुआ डेबिट कार्ड उपलब्ध नहीं है।"))
        selected = [a for a in selected if a in acs]
        if correction and not selected and re.search(r"other|doosr|dusre|दूसर", t):
            alternatives = [a for a in acs if a[0] != account]
            if not alternatives:
                context(None, topic, operation)
                return reply("unavailable", msg("There is no other linked debit card. The earlier request was cancelled.", "दूसरा जुड़ा हुआ डेबिट कार्ड उपलब्ध नहीं है। पिछला अनुरोध रद्द हो गया है।"))
            if account is None or len(alternatives) != 1:
                context(None, topic, operation)
                return clarify("Which card? Please give its last four digits.", "कौन सा कार्ड? कृपया उसके अंतिम चार अंक बताइए।")
            selected = alternatives
    if selected and len(selected) == 1:
        account = selected[0][0]
    elif re.search(r"other|doosr|dusre|दूसर", t) and len(acs) == 2 and account:
        account = next(a[0] for a in acs if a[0] != account)
    elif re.search(r"second|doosr|dusre|दूसर", t) and len(acs) >= 2:
        account = acs[1][0]
    elif re.search(r"first|पहला", t) and acs:
        account = acs[0][0]
    elif re.search(r"\d{4}", t) or len(selected) > 1:
        account = None
    elif len(acs) == 1:
        account = acs[0][0]
    context(account, topic, operation if topic == "control" else None)
    if not account:
        db.execute("UPDATE calls SET misses=misses+1 WHERE id=?", (cid,))
        return reply(
            "clarify",
            msg("Which one? ", "कौन सा? ")
            + ", ".join(
                a[1]
                + " •••• "
                + (a[2] if topic in ("card", "control") and a[2] else a[0][-4:])
                for a in acs
            ),
        )
    a = next((a for a in acs if a[0] == account), None)
    if not a:
        return reply("unavailable", unavailable)
    if topic == "balance":
        value = db.execute(
            "SELECT balance FROM bank_account WHERE id=? AND customer=?",
            (account, customer),
        ).fetchone()[0]
        if value is None:
            return reply("unavailable", unavailable)
        localized = languages[lang]["tools"]["balance"].format(amount=value)
        return reply(topic, a[1] + " •••• " + account[-4:] + ". " + localized)
    if topic == "transactions":
        rows = db.execute(
            """SELECT day,description,direction,amount,s.location FROM bank_tx t
               LEFT JOIN bank_tx_source s ON s.id=t.id WHERE t.account=?
               AND EXISTS (SELECT 1 FROM bank_account a JOIN bank_pair p ON p.customer=a.customer
                           WHERE a.id=t.account AND p.owner=?)
               ORDER BY day DESC,
               CASE WHEN substr(s.location,1,20)='Last_5_Transactions!' THEN length(s.location) END,
               CASE WHEN substr(s.location,1,20)='Last_5_Transactions!' THEN s.location END,
               t.id DESC LIMIT 5""",
            (account,owner),
        ).fetchall()
        # Search only the authenticated account's recent ledger. Never substitute unrelated rows.
        pattern = r"(?:transactions?|payments?) (?:at|to|from|for) ([\w &.-]{2,48})"
        merchant = re.search(pattern,raw)
        if not merchant and previous=="transactions" and selected and not re.search(r"transaction|payment",raw):
            last = db.execute("SELECT body FROM messages WHERE chat=? AND role='caller' ORDER BY seq DESC LIMIT 1",(cid,)).fetchone()
            merchant = re.search(pattern,last[0].lower()) if last else None
        if merchant and not re.match(r"(?:my|last|this|the|account|today|yesterday)\b",merchant[1]):
            term = merchant[1].strip(" .").casefold()
            rows = [r for r in rows if term in r[1].casefold()]
        if not rows:
            return reply("unavailable", unavailable)
        if re.search(r"latest|last one|आखिरी", t):
            rows = rows[:1]
        return reply(
            topic,
            ". ".join(f"{r[0]}, {r[1]}, {r[2]}, ₹{r[3]}" for r in rows) or unavailable,
            source=", ".join(r[4] for r in rows if r[4]),
        )
    state = db.execute("SELECT * FROM bank_card WHERE account=?", (account,)).fetchone()
    if not state:
        return reply("unavailable", unavailable)
    if topic == "card":
        if re.search(r"which debit card|what (?:type|kind)|card (?:variant|type)",raw):
            return reply("card",f"{a[1]} •••• {a[2]} · {MAPPING[a[1]]}")
        channel = bank_language.channel(raw,lang)
        if channel and state["block"]!="active":
            return reply("card",f"•••• {a[2]} · {languages[lang]['ui']['blocked']}")
        if channel and state[channel] is not None:
            label,on,off = bank_language.WORDS[lang][9:12]
            if channel!="ecommerce":
                label=channel.upper()
            return reply("card",f"•••• {a[2]} · {label}: {on if state[channel] else off}.",
                         channels={channel:bool(state[channel])})
        return reply(
            topic,
            "•••• "
            + a[2]
            + ": "
            + state["block"]
            + ". "
            + ", ".join(
                k + " " + {0: "off", 1: "on", None: "unknown"}[state[k]]
                for k in CHANNELS
            ),
        )
    if topic != "control" or not operation:
        return reply("unavailable", unavailable)
    # A card change needs the caller's spoken yes first, then wallet approval with the MPIN.
    context(account, "confirm", operation)
    return reply("confirm", {
        "en": f"Just to confirm: {spoken_operation(operation, 'en')} on the debit card ending {a[2]}. Shall I send this to your wallet for approval? Please say yes or no.",
        "hi": f"पुष्टि के लिए: {a[2]} पर खत्म होने वाले डेबिट कार्ड पर {spoken_operation(operation, 'hi')}। क्या मैं इसे मंज़ूरी के लिए आपके वॉलेट में भेज दूँ? कृपया हाँ या नहीं कहिए।",
        "mix": f"Confirm kar loon: {a[2]} wale debit card par {spoken_operation(operation, 'mix')}. Kya main ise approval ke liye aapke wallet mein bhej doon? Please haan ya na boliye.",
    }.get(lang, operation_label(operation, lang) + " · •••• " + a[2] + "?"))


def send_to_wallet(db, cid, account, operation, lang):
    """After the caller's yes: create the wallet request. Nothing on the card changes until approval."""
    state = db.execute("SELECT * FROM bank_card WHERE account=?", (account,)).fetchone()
    card = db.execute("SELECT card FROM bank_account WHERE id=?", (account,)).fetchone()
    if not state or not card:
        return None
    op = secrets.token_urlsafe(18)
    db.execute("INSERT INTO bank_request VALUES(?,?,?,?,?)", (op, cid, account, operation, state["revision"]))
    db.execute("UPDATE calls SET op=?,state='pending',until=?,last4=NULL,receipt=NULL WHERE id=?",
               (op, time.time() + 300, cid))
    db.execute("UPDATE bank_context SET topic='control' WHERE chat=?", (cid,))
    return reply("approval", {
        "en": f"Thank you. I've sent it to your wallet: {spoken_operation(operation, 'en')} on the card ending {card[0]}. Approve it there with your MPIN to finish. Nothing changes until you do.",
        "hi": f"धन्यवाद। मैंने इसे आपके वॉलेट में भेज दिया है: {card[0]} वाले कार्ड पर {spoken_operation(operation, 'hi')}। पूरा करने के लिए वहाँ अपने एम-पिन से मंज़ूरी दीजिए। तब तक कुछ नहीं बदलेगा।",
        "mix": f"Thank you. Maine ise aapke wallet mein bhej diya hai: {card[0]} wale card par {spoken_operation(operation, 'mix')}. Complete karne ke liye wahan apne MPIN se approve kijiye. Tab tak kuch change nahi hoga.",
    }.get(lang, operation_label(operation, lang) + " · •••• " + card[0]))


def spoken_operation(operation, lang):
    """A card change in plain words, for the confirmation question and the wallet hand-off."""
    if operation in ("temporary block", "permanent block"):
        return {"en": {"temporary block": "block the card temporarily", "permanent block": "block the card permanently"},
                "hi": {"temporary block": "कार्ड अस्थायी रूप से ब्लॉक करना", "permanent block": "कार्ड स्थायी रूप से ब्लॉक करना"},
                "mix": {"temporary block": "card ko temporarily block karna", "permanent block": "card ko permanently block karna"},
                }.get(lang, {}).get(operation, operation)
    channel, value = operation.split()
    on = value == "on"
    return {
        "en": ("turn on " if on else "turn off ")
              + {"ecommerce": "online payments", "atm": "ATM cash withdrawals", "pos": "card payments at shops"}[channel],
        "hi": {"ecommerce": "ऑनलाइन भुगतान", "atm": "एटीएम से नकद निकासी", "pos": "दुकान पर कार्ड भुगतान"}[channel]
              + (" चालू करना" if on else " बंद करना"),
        "mix": {"ecommerce": "online payments", "atm": "ATM cash withdrawal", "pos": "shop par card payments"}[channel]
               + (" chalu karna" if on else " band karna"),
    }.get(lang, operation)


def request_row(db, cid, op):
    return db.execute(
        """SELECT r.*,a.card FROM bank_request r JOIN bank_account a ON a.id=r.account
                         JOIN bank_pair p ON p.customer=a.customer JOIN chats h ON h.owner=p.owner AND h.id=r.chat
                         WHERE r.chat=? AND r.op=?""",
        (cid, op),
    ).fetchone()


def approve(db, cid, data):
    call = db.execute("SELECT * FROM calls WHERE id=?", (cid,)).fetchone()
    req = request_row(db, cid, data.get("op"))
    if (
        not req
        or req["card"] != data.get("card")
        or not call["live"]
        or call["op"] != req["op"]
        or call["expiry"] < time.time()
    ):
        raise ValueError("Card or request no longer eligible")
    if call["state"] == "succeeded":
        return dict(receipt=call["receipt"], operation=req["operation"])
    if call["state"] != "pending" or call["until"] <= time.time():
        raise ValueError("Request no longer pending")
    operation = req["operation"]
    field = "block" if operation.endswith(" block") else operation.split()[0]
    if field not in (*CHANNELS, "block"):
        raise ValueError("Invalid control")
    target = (
        operation.split()[0] if field == "block" else int(operation.endswith(" on"))
    )
    state = db.execute(
        "SELECT * FROM bank_card WHERE account=?", (req["account"],)
    ).fetchone()
    if (
        state["revision"] != req["revision"]
        or state[field] == target
        or state["block"] == "permanent"
        or (field != "block" and state["block"] != "active")
    ):
        raise ValueError(
            "State changed or already applied. Review the current card status."
        )
    changed = db.execute(
        f"UPDATE bank_card SET {field}=?,revision=revision+1 WHERE account=? AND revision=?",
        (target, req["account"], req["revision"]),
    ).rowcount
    if (
        changed != 1
        or db.execute(
            f"SELECT {field} FROM bank_card WHERE account=?", (req["account"],)
        ).fetchone()[0]
        != target
    ):
        raise ValueError("Change could not be verified")
    receipt = secrets.token_hex(6).upper()
    db.execute(
        "INSERT INTO audit VALUES(?,?,?,?)", (req["op"], cid, req["card"], receipt)
    )
    db.execute(
        "UPDATE calls SET state='succeeded',receipt=?,last4=? WHERE id=?",
        (receipt, req["card"], cid),
    )
    return dict(receipt=receipt, operation=operation)


def details(db, cid, result):
    req = request_row(db, cid, result.get("op"))
    if req:
        result.update(
            operation=req["operation"], target=req["card"], eligibleLast4=[req["card"]]
        )
        result["operationLabel"] = operation_label(
            req["operation"], result.get("lang", "en")
        )
        if "cards" in result:
            status = db.execute("SELECT block FROM bank_card WHERE account=?", (req["account"],)).fetchone()
            result["cards"] = [dict(last4=req["card"], blocked=bool(status and status[0]!="active"))]
    elif "cards" in result:
        result["cards"] = []
    return result
