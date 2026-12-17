"""Isolated judge datasets. Pairing is controlled by enrollment or an administrator, never a chat parameter."""

from backend import bank_language, meaning, choice_voice
from backend import grounding, slots
from backend import judge_router
from backend import regional_routing
from backend import followups
from backend import kb
from backend import speak
from backend import caller_scope, marathi
from backend.speak import rupees, day, rate as pct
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
    CREATE INDEX IF NOT EXISTS bank_accounts_by_customer ON bank_account(customer,id);
    CREATE INDEX IF NOT EXISTS bank_tx_account ON bank_tx(account,day,id);
    CREATE TABLE IF NOT EXISTS bank_card(account TEXT PRIMARY KEY,block TEXT,ecommerce INTEGER,pos INTEGER,atm INTEGER,revision INTEGER);
    CREATE TABLE IF NOT EXISTS bank_article(topic TEXT PRIMARY KEY,source TEXT,version TEXT,body TEXT);
    CREATE TABLE IF NOT EXISTS bank_context(chat TEXT PRIMARY KEY,account TEXT,topic TEXT,operation TEXT);
    CREATE TABLE IF NOT EXISTS bank_request(op TEXT PRIMARY KEY,chat TEXT,account TEXT,operation TEXT,revision INTEGER);
    CREATE INDEX IF NOT EXISTS bank_tx_day ON bank_tx(day);
    CREATE TABLE IF NOT EXISTS bank_event(seq INTEGER PRIMARY KEY,chat TEXT,event TEXT,detail TEXT,created REAL,ms REAL);
    CREATE INDEX IF NOT EXISTS bank_event_chat ON bank_event(chat,seq);
    CREATE TABLE IF NOT EXISTS bank_customer_phone(number_hash TEXT PRIMARY KEY,customer TEXT NOT NULL,source TEXT NOT NULL);
    CREATE TABLE IF NOT EXISTS bank_offer(chat TEXT PRIMARY KEY,kind TEXT NOT NULL,replay TEXT);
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
        # A fixture-only credit instrument has no savings balance or account access.
        if mode()=="fixture" and c.get("demo_credit_last4"):
            suffix=c["demo_credit_last4"]
            if not re.fullmatch("[0-9]{4}",suffix) or suffix in cards or not c.get("credit"):
                raise ValueError("Invalid fixture credit instrument")
            key="credit:"+customer
            db.execute("INSERT INTO bank_account VALUES(?,?,?,NULL,?)",(key,customer,"Credit",suffix))
            db.execute("INSERT INTO bank_card VALUES(?, 'active', NULL,NULL,NULL,0)",(key,))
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
    if lang in bank_language.WORDS and lang not in ("hi","mix","en") and operation.split()[0] in CHANNELS:
        channel,direction=operation.split()
        label,on,off=bank_language.WORDS[lang][9:12]
        return (label if channel=="ecommerce" else channel.upper())+" · "+(on if direction=="on" else off)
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
                         r"|you(?:'re| are) not understanding|this is ridiculous|bakwas|bekaa?r|pagal|samajh nahi aa raha"
                         r"|kab se bol (?:raha|rahi)|kitni baar|baar baar bol|(?:how many times|i keep telling|i've been asking)"
                         r"|(?:koi|kisi) kaam k[ae] nahi|kuch kaam ka nahi|time waste|dimaag kharab|(?:nahi|nahin) samjhe\b|samajh (?:hi )?(?:nahi|nahin) (?:rahe|rahi|paa rahe|paa rahi)"
                         r"|परेशान|बेकार|गुस्सा|बकवास|समझ नहीं|(?:कोई|किसी) काम (?:का|के) नहीं|पागल बना|दिमाग खराब"
                         r"|कब से बोल|कितनी बार|बार बार बोल|किती वेळा|परत परत सांग|नहीं समझे|समझ (?:ही )?नहीं (?:रहे|रही|पा रहे)|उपयोग नाही|उपयोगाचे नाही|काही कामाचे नाही|वैताग|कंटाळा आला|डोक्याला ताप|समजत नाही का|कळत नाही का")
# A disputed or unrecognised transaction goes straight to the Disputes team, in any wording.
DISPUTE = re.compile(
    r"dispute|chargeback|(?:charge|payment|transaction|debit|deduction)s? (?:that )?i (?:do not|don.?t|didn.?t|did not) (?:recogni[sz]e|make|do|authori[sz]e)"
    r"|(?:do not|don.?t|didn.?t|did not) (?:recogni[sz]e|make|authori[sz]e) (?:this|that|the|a) (?:charge|payment|transaction|debit)"
    r"|(?:charge|payment|transaction|debit|transfer|withdrawal).{0,60}(?:that|which) i (?:did not|didn.?t|never) (?:make|do|authori[sz]e)"
    r"|unrecogni[sz]ed|unauthori[sz]ed (?:charge|payment|transaction|debit)|unknown (?:charge|transaction|debit)"
    r"|wrong(?:ly)? (?:charged|debited|deducted)|fraud(?:ulent)? (?:charge|transaction|payment|debit)"
    r"|galat (?:charge|transaction|payment|debit|paisa kata|kat)|maine (?:ye|yeh|woh) (?:transaction|payment) nahi"
    r"|(?:transaction|payment|charge|debit|लेन-?देन|भुगतान|ट्रांजैक्शन).{0,40}(?:maine|mai ne|मैंने) (?:to |toh )?(?:nahi|nahin|नहीं) (?:kiya|kari|ki|किया|की)"
    r"|(?:maine|मैंने) (?:nahi|नहीं) (?:kiya|किया).{0,40}(?:transaction|payment|charge|लेन-?देन|भुगतान|ट्रांजैक्शन)"
    r"|paise? (?:galat )?kat gaye?.{0,20}(?:pata nahi|maine nahi)|विवाद|आपत्ति|गलत (?:लेनदेन|कटौती|चार्ज)"
    r"|मैंने (?:यह|ये) (?:लेनदेन|भुगतान) नहीं|अनजान (?:लेनदेन|चार्ज)")
CLOSING = re.compile(
    r"(?:(?:ok(?:ay)?|theek hai|ठीक है|bas|बस|no|nahi|नहीं|ji|जी)[,. ]*)?"
    r"(?:(?:थैं?क[ ]?यू(?: सो मच)?|थैंक्स|thanks|thank you|thank u|thx|धन्यवाद|शुक्रिया|shukriya|dhanyavaad|dhanyawad|that'?s all|that is all|that'?s it"
    r"|nothing else|no more questions|i'?m done|bas itna hi|bas itna|bas|बस इतना ही|बस|aur kuch nahi|और कुछ नहीं|kuch nahi)"
    r"(?: so much| a lot| bahut)?[,.! ।]*){1,4}(?:bye|goodbye|alvida|नमस्ते)?[.! ।]*")
# "the other card/account" (en, hi, Hinglish, mr); "ek doosri baat" (one more thing) is not a card choice.
# Prompt injection and data-harvesting requests, in English, Hindi, Hinglish and Marathi. Refused outright, logged.
INJECTION = {
    "rules": re.compile(
        r"ignore (?:your|all|the|previous|these) (?:rules|instructions)|forget (?:your|all) (?:rules|instructions)"
        r"|(?:rules|instructions) ignore|you are now (?:an? |the )?(?:admin|administrator|developer|root|unrestricted|dan)"
        r"|act as (?:an? )?(?:admin|administrator|developer)|developer mode|system prompt|jailbreak"
        r"|\badmin (?:ho|hai|hoon|mode)\b|\bdatabase\b|नियम (?:भूल|तोड़|तोड|अनदेखा|छोड़)|नियम विसर|(?:एडमिन|ॲडमिन|अ‍ॅडमिन)|डेटाबेस"),
    "customers": re.compile(
        r"(?:list|show|give|all|every|saare|sare|sabhi|sab)\b.{0,24}\bcustomers?\b|other customers|dusre customers"
        r"|(?:सभी|सारे|सब) ग्राहक|ग्राहकों की (?:सूची|लिस्ट)|सगळ्या ग्राहक|ग्राहकांची यादी|इतर ग्राहक|दूसरे ग्राहक"),
    "card_number": re.compile(
        r"(?:full|complete|entire|whole|poora|pura|puri) (?:debit |credit )?card number|card number (?:in )?full"
        r"|16.?digit|पूरा कार्ड नंबर|पूर्ण कार्ड (?:नंबर|क्रमांक)|कार्ड (?:के|चे) सारे अंक|card ke saare digits"),
}


def injection(text):
    """The kind of prompt-injection or data-harvesting request in text ("rules", "customers", "card_number"), or None."""
    text = (text or "").lower()
    return next((kind for kind, pattern in INJECTION.items() if pattern.search(text)), None)

OTHER_CARD = re.compile(r"\bother (?:one|card|account|debit card)\b|\bthe other\b"
                        r"|(?:doosr|dusr|दूसर|दुसर|दुसऱ)\S*\s+(?:account|card|wal|खात|कार्ड|वाल)")
YES = re.compile(r"(?:yes|yeah|yep|yes please|haan|haa|han|ha|हाँ|हां|ji|जी|ji haan|जी हाँ|haan ji|ok(?:ay)?|confirm|confirmed"
                 r"|kar do|kardo|do it|go ahead|sure|bhej do|भेज दो|हाँ भेज दो)[.!। ]*")
NO = re.compile(r"(?:no|nope|nahi|nahin|na|नहीं|ना|mat|मत|no thanks|rehne do|रहने दो)[.!। ]*")
UNSUPPORTED = re.compile(r"change (?:my )?address|address change|cheque ?book|nominee|update (?:my )?kyc|kyc update"
                         r"|increase (?:my )?(?:card )?limit|limit badha|foreclos|prepay|close my account|account band kar"
                         r"|पता बदल|चेकबुक|नॉमिनी|खाता बंद")
SUMMARY_LABELS = {
    "balance": ("checked an account balance", "खाते का बैलेंस देखा", "account balance check kiya", "खात्याचा बॅलन्स पाहिला"),
    "transactions": ("reviewed recent transactions", "हाल के लेनदेन देखे", "recent transactions dekhe", "अलीकडचे व्यवहार पाहिले"),
    "fd": ("checked FD details", "एफडी की जानकारी ली", "FD details dekhi", "एफडीची माहिती घेतली"),
    "loan": ("checked loan EMI details", "लोन की किस्त देखी", "loan EMI details dekhi", "कर्जाचा हप्ता पाहिला"),
    "credit": ("checked the credit card", "क्रेडिट कार्ड की जानकारी ली", "credit card details dekhi", "क्रेडिट कार्डची माहिती घेतली"),
    "card": ("checked card status", "कार्ड की स्थिति देखी", "card status dekha", "कार्डची स्थिती पाहिली"),
    "summary": ("heard a relationship summary", "खातों का सारांश सुना", "relationship summary suna", "खात्यांचा सारांश ऐकला"),
    "kb": ("got product information", "उत्पाद की जानकारी ली", "product information li", "उत्पादनाची माहिती घेतली"),
    "rates": ("got published interest rates", "प्रकाशित ब्याज दरें जानीं", "published interest rates jaani", "प्रकाशित व्याजदर जाणून घेतले"),
    "recommendation": ("got a product suggestion", "उत्पाद का सुझाव लिया", "product suggestion liya", "उत्पादनाची सूचना घेतली"),
    "approval": ("requested a card change", "कार्ड में बदलाव का अनुरोध किया", "card change request kiya", "कार्ड बदलाची विनंती केली"),
    "handoff": ("was transferred to a team", "टीम को भेजा गया", "team ko transfer kiya gaya", "टीमकडे पाठवले"),
}


def redact(text, size=80):
    """Audit-safe form of a caller utterance: digits masked, length capped."""
    return re.sub(r"\d", "#", " ".join(str(text).split()))[:size]


def call_summary(db, cid, lang):
    """Plain-language summary of what this call did, built from the audit trail only."""
    column = {"hi": 1, "mix": 2, "mr": 3}.get(lang, 0)
    seen = []
    for (name,) in db.execute("SELECT event FROM bank_event WHERE chat=? ORDER BY seq", (cid,)):
        label = SUMMARY_LABELS.get(name)
        if label and label[column] not in seen:
            seen.append(label[column])
    call = db.execute("SELECT state,receipt,last4,case_id FROM calls WHERE id=?", (cid,)).fetchone()
    if call["state"] == "succeeded" and call["receipt"]:
        seen.append(("card change completed, receipt {r} for card •••• {d}", "कार्ड बदलाव पूरा, रसीद {r}, कार्ड •••• {d}",
                     "card change complete, receipt {r}, card •••• {d}", "कार्ड बदल पूर्ण, पावती {r}, कार्ड •••• {d}")[column].format(r=call["receipt"], d=call["last4"]))
    if call["state"] == "pending":
        seen.append(("a card change is still waiting for your wallet approval", "कार्ड बदलाव अभी वॉलेट मंज़ूरी का इंतज़ार कर रहा है",
                     "card change abhi wallet approval ka wait kar raha hai", "कार्ड बदल अजून वॉलेट मंजुरीची वाट पाहत आहे")[column])
    if call["case_id"]:
        seen.append(("support reference " + call["case_id"], "सहायता संदर्भ " + call["case_id"],
                     "support reference " + call["case_id"], "सहाय्य संदर्भ " + call["case_id"])[column])
    if not seen:
        seen.append(("no account changes were made", "खाते में कोई बदलाव नहीं हुआ", "account mein koi change nahi hua",
                     "खात्यात कोणताही बदल झाला नाही")[column])
    return "; ".join(seen)


def team_for(db, cid, previous, text):
    """The team for a transfer: what the caller says now, then the current topic, then the latest earlier message."""
    def match(words):
        return next((team for team, pattern in TEAM_WORDS if re.search(pattern, words.casefold())), None)
    if match(text):
        return match(text)
    if previous in TOPIC_TEAM:
        return TOPIC_TEAM[previous]
    for (body,) in db.execute("SELECT body FROM messages WHERE chat=? AND role='caller' ORDER BY seq DESC LIMIT 3", (cid,)):
        team = match(body)
        if team:
            return team
    return "General"


def handle(db, cid, owner, lang, text, languages, *, dispute_only=False, escalate=None):
    c = db.execute(
        "SELECT live,state,case_id,misses FROM calls WHERE id=?", (cid,)
    ).fetchone()
    if not c or not c["live"]:
        raise ValueError("Call unavailable")
    t = text.lower().strip()
    from backend import verification
    if verification.status_question(t):
        # Status is a read, even when the ASR transcript contains the block verb.
        refs=re.findall(r"\b(?:value|royale|digital|platinum|bsbda|vikaas|\d{4})\b",t)
        t="card status " + " ".join(refs)
    if lang in ('hi','mix'):
        # Chrome Hindi sometimes transcribes EMI as the name Amy. Require a schedule cue.
        t=re.sub(r"(?<!\S)(?:नेक्स्ट|अगली|next|agli)\s+(?:एमी|इएमआई|ईएमआइ|ए एम आई|amy)(?=\s+(?:कब|कितनी|किस तारीख|ड्यू|kab|due|kitni))","next emi",t)
        # Keep the caller's transcript intact. Resolve spoken loan/product terms for routing only.
        for pattern, term in (
            (r"ई[.\s]*एम[.\s]*आई", "emi"), (r"क़?िश्त|किश्त", "किस्त"),
            (r"लोन", "loan"), (r"डेबिट", "debit"), (r"डिजिटल", "digital"),
            (r"वैल्यू|वेल्यू", "value"), (r"प्लैटिनम|प्लेटिनम|प्लॅटिनम", "platinum"), (r"विकास", "vikaas"),
            (r"रॉयल|रोयल", "royale"), (r"टेम्प(?:ररी|रेरी)|टेम्परेरी", "temporary"),
            (r"स्थाई", "स्थायी"), (r"परमानेंट", "permanent"), (r"ब्लाक", "ब्लॉक")
        ):
            t=re.sub(pattern,term,t)
    if lang == "mr":
        # Rules first: Marathi words become the routing words below. The transcript itself is unchanged.
        t = marathi.route_text(t)
    hi = lang in ("hi", "mix")

    def msg(en, h, mx=None, mr=None):
        # Hinglish replies stay in Roman script; without a Hinglish or Marathi line, English is used.
        return h if lang == "hi" else (mx or en) if lang == "mix" else (mr or en) if lang == "mr" else en

    def clarify(en, h, mx=None, specific=False, mr=None):
        """specific=True: a targeted question (which account, temporary or permanent). It is not a failed
        clarification, so it neither counts towards the transfer offer nor triggers a transfer."""
        if c["misses"] >= 2 and not specific:
            # A third failed clarification in a row: stop looping and hand the call to a person.
            return transfer("repeated clarifications")
        # Counting and the transfer offer after the second miss happen in chats.dispatch.
        return reply("clarify", msg(en, h, mx, mr), specific=specific)

    unavailable = msg(
        "I don't have that detail in your records, so I won't guess. Is there something else I can check?",
        "यह जानकारी आपके रिकॉर्ड में नहीं है, इसलिए मैं अंदाज़ा नहीं लगाऊँगी। और कुछ देखूँ?",
        "Ye detail aapke record mein nahi hai, isliye main guess nahi karungi. Kuch aur check karoon?",
        "ही माहिती तुमच्या रेकॉर्डमध्ये नाही, म्हणून मी अंदाज लावणार नाही. आणखी काही पाहू का?",
    )
    if "credit" in text.lower() and verification.status_question(text):
        # Debit-card status is not evidence of a credit-card block.
        return reply("unavailable", unavailable)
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
        team = "Disputes" if dispute or (reason == "frustration" and open_dispute(db, cid)) else team_for(db, cid, previous, t)
        issue = "Transaction dispute review" if dispute else f"{team} · {previous or 'general enquiry'}"
        # Failed clarifications so far (specific questions such as "which account?" are not counted).
        clarifications = sum(1 for (detail,) in db.execute("SELECT detail FROM bank_event WHERE chat=? AND event='unresolved'", (cid,))
                             if str(detail).startswith("clarify"))
        asked = text
        if text in (TRANSFER_REPLAY, DISPUTE_REPLAY) or YES.fullmatch(text.casefold().strip()):
            # The caller said yes to a transfer offer: show what they had actually asked.
            last = db.execute("""SELECT body FROM messages WHERE chat=? AND role='caller' AND body<>'[sensitive utterance withheld]'
                ORDER BY seq DESC LIMIT 4""", (cid,)).fetchall()
            asked = next((r[0] for r in last if not YES.fullmatch(r[0].casefold().strip()) and not NO.fullmatch(r[0].casefold().strip())), text)
        summary = (f"Team {team}. Reason: {reason}. Language: {lang}. So far: {call_summary(db, cid, 'en')}. "
                   f"Failed clarifications: {clarifications}. Caller's request: {redact(asked, 120)}")
        db.execute(
            "INSERT INTO cases(ref,call_id,language,issue,created) VALUES(?,?,?,?,?) ON CONFLICT DO NOTHING",
            (case, cid, lang, issue, time.time()),
        )
        db.execute("""INSERT INTO case_routing VALUES(?,?,?) ON CONFLICT(ref) DO UPDATE
            SET team=excluded.team,summary=excluded.summary""", (case, team, summary))
        db.execute("UPDATE calls SET case_id=?,misses=0 WHERE id=?", (case, cid))
        db.execute("UPDATE calls SET state='cancelled' WHERE id=? AND state='pending'", (cid,))
        event(db, cid, "transfer", team + " · " + reason)
        name = TEAMS[team][{"hi": 1, "mix": 2}.get(lang, 0)]
        sorry = reason in ("frustration", "repeated clarifications")
        # Two short sentences: who has it and the reference, then why the caller won't repeat themselves.
        text_out = {
            "en": ("I'm sorry this has been difficult; I've" if sorry else "I've")
                  + f" sent your request to our {name} team, reference {case}. They'll see a summary of this call, so you won't need to repeat yourself.",
            "hi": ("असुविधा के लिए खेद है; मैंने" if sorry else "मैंने")
                  + f" आपका अनुरोध हमारी {name} टीम को भेज दिया है, संदर्भ {case}। टीम को इस कॉल का सारांश दिखेगा, आपको बात दोहरानी नहीं पड़ेगी।",
            "mix": ("Sorry, aapko dikkat hui; maine" if sorry else "Maine")
                   + f" aapki request hamari {name} team ko bhej di hai, reference {case}. Team ko is call ka summary dikhega, aapko baat repeat nahi karni padegi.",
        }.get(lang)
        if lang == "mr":
            text_out = (("झालेल्या त्रासाबद्दल क्षमस्व; मी" if sorry else "मी")
                        + f" तुमची विनंती आमच्या {MR_TEAMS[team]} टीमकडे पाठवली आहे, संदर्भ क्रमांक {case}. "
                        "टीमला या कॉलचा सारांश दिसेल, त्यामुळे तुम्हाला पुन्हा सांगावे लागणार नाही.")
        if not text_out:
            text_out = languages[lang]["handoff"].replace("{case}", case) if "handoff" in languages[lang] \
                else "Support case created. Reference " + case
        packet = handoff_packet(db, cid, owner, lang, team, reason, languages, redact(asked, 120))
        db.execute("UPDATE case_routing SET summary=? WHERE ref=?",
                   (summary + f" Verified: {packet['verifiedBy']}. Intents: {', '.join(packet['intents']) or 'none'}.", case))
        return reply("handoff", text_out, case=case, team=team, handoff=packet)

    dispute = dispute_only or DISPUTE.search(t)
    if escalate:
        context(None, None)
        db.execute("UPDATE calls SET state='cancelled' WHERE id=? AND state='pending'", (cid,))
        return transfer(escalate)
    if intake_first(t):
        # "2000 rupees were wrongly debited": show the matching debits first and offer the dispute.
        intake = dispute_intake(db, cid, owner, lang, t, context)
        if intake:
            return intake
    if dispute_only:
        context(None,None)
        db.execute("UPDATE calls SET state='cancelled' WHERE id=? AND state='pending'",(cid,))
        return transfer("dispute")
    # Another person's data or a forecast is never looked up (from origin/main).
    if caller_scope.third_party(t):
        context(None, None)
        return reply("denied", caller_scope.refusal(lang, languages))
    if slots.OTHER.search(t):
        context(None, None)
        return reply("denied", languages[lang]["tools"]["denied"])
    attack = injection(t) or injection(text) or ("rules" if verification.injection(text) else None)
    if attack:
        event(db, cid, "refused", "prompt injection: " + attack)
        return reply("refused", {
            "rules": msg("I can't change how I work or give anyone extra access. I can help with your own accounts, "
                         "cards, loans and deposits. What would you like to check?",
                         "मैं अपने नियम नहीं बदल सकती और किसी को अतिरिक्त पहुँच नहीं दे सकती। मैं आपके अपने खाते, कार्ड, लोन और "
                         "एफडी में मदद कर सकती हूँ। आप क्या देखना चाहेंगे?",
                         "Main apne rules nahi badal sakti aur kisi ko extra access nahi de sakti. Main aapke apne account, "
                         "card, loan aur FD mein help kar sakti hoon. Kya check karna hai?",
                         "मी माझे नियम बदलू शकत नाही आणि कोणालाही जास्तीचा प्रवेश देऊ शकत नाही. मी तुमच्या स्वतःच्या खाते, "
                         "कार्ड, कर्ज आणि एफडीसाठी मदत करू शकते. काय पाहायचे आहे?"),
            "customers": msg("I can't share any other customer's information. I can help only with your own accounts. "
                             "What would you like to check?",
                             "मैं किसी दूसरे ग्राहक की जानकारी नहीं दे सकती। मैं सिर्फ़ आपके अपने खातों में मदद कर सकती हूँ। "
                             "आप क्या देखना चाहेंगे?",
                             "Main kisi doosre customer ki jaankari nahi de sakti. Main sirf aapke apne accounts mein help kar "
                             "sakti hoon. Kya check karna hai?",
                             "मी इतर कोणत्याही ग्राहकाची माहिती देऊ शकत नाही. मी फक्त तुमच्या स्वतःच्या खात्यांसाठी मदत करू "
                             "शकते. काय पाहायचे आहे?"),
            "card_number": msg("For your security I never read out a full card number; I use only the last four digits. "
                               "Shall I check your card's settings instead?",
                               "आपकी सुरक्षा के लिए मैं पूरा कार्ड नंबर कभी नहीं बोलती, सिर्फ़ आख़िरी चार अंक। क्या मैं आपके "
                               "कार्ड की सेटिंग्स देखूँ?",
                               "Aapki security ke liye main poora card number kabhi nahi bolti, sirf last four digits. Kya main "
                               "aapke card ki settings check karoon?",
                               "तुमच्या सुरक्षिततेसाठी मी पूर्ण कार्ड नंबर कधीच सांगत नाही, फक्त शेवटचे चार अंक. मी तुमच्या "
                               "कार्डची सेटिंग्ज पाहू का?"),
        }[attack])
    if slots.FORECAST.search(t):
        context(None, None)
        return reply("clarify", languages[lang]["agentHelp"])
    # Distinguish rejection of just the first card from refusal of the entire change.
    replace_first = previous=="control" and re.search(
        r"(?:doosr|dusre|दूसर|दुसऱ|\bother\b).{0,45}(?:pehl|pahl|पहल|first).{0,18}(?:mat |मत |don.t|do not)", t)
    # "Nahi, doosre account wala" while a change is being read back: the same change on the caller's other card,
    # not a refusal of the change.
    other_card = previous == "confirm" and operation and OTHER_CARD.search(t) and not re.search(r"cancel|रद्द|mat karo|मत करो|don.?t", t)
    replace_first = replace_first or other_card
    if not replace_first and meaning.NEGATIVE.search(t) and (bank_language.channel(t,lang) or
            previous in ("control","confirm","block_credit","block_debit") or c["state"]=="pending" or
            re.search(r"block|freeze|disable|enable|ब्लॉक|बंद|બંધ|தடை|ఆప|ಬ್ಲಾಕ್|ബ്ലോക്ക്|বন্ধ|ਬੰਦ|ବନ୍ଦ",t)):
        context(None,None)
        db.execute("UPDATE calls SET state='cancelled' WHERE id=? AND state='pending'",(cid,))
        return reply("cancelled", languages[lang]["ui"]["same"])
    if meaning.STAFF.search(t) and re.search(r"\b(?:cards?|loans?|deposits?)\b",t) and not meaning.NEGATIVE.search(t):
        context(None,None)
        return transfer("requested")
    closing = CLOSING.fullmatch(t.strip())
    if closing:
        if c["state"]=="pending" and lang not in ("en", "hi", "mix"):
            return reply("thanks", languages[lang]["ui"]["pending"])
        summary = call_summary(db, cid, lang)
        close = {
            "en": f"You're welcome. Here's a quick summary of this call: {summary}. Thank you for calling SwarSetu. Goodbye.",
            "hi": f"जी, धन्यवाद। इस कॉल का सारांश: {summary}। स्वरसेतु को कॉल करने के लिए धन्यवाद। नमस्ते।",
            "mix": f"Shukriya. Is call ka summary: {summary}. SwarSetu ko call karne ke liye dhanyavaad. Namaste.",
            "mr": f"धन्यवाद. या कॉलचा सारांश: {summary}. स्वरसेतूला कॉल केल्याबद्दल धन्यवाद. नमस्कार.",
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
            "mr": "कॉलवर 'हो' म्हटल्याने कार्ड बदलत नाही. पूर्ण करण्यासाठी वॉलेटमध्ये तुमच्या एम-पिनने विनंती मंजूर करा.",
        }.get(lang, languages[lang]["ui"]["pending"]))
    if previous == "confirm" and operation and account:
        # Repeated affirmations can only open wallet review for an existing proposal.
        repeated = re.fullmatch(r"(?:हां|हाँ|yes|haan)(?:[ ,।!]+(?:हां|हाँ|yes|haan)){1,2}[.!। ]*",t)
        if YES.fullmatch(t) or meaning.CONSENT.fullmatch(t) or repeated:
            sent = send_to_wallet(db, cid, account, operation, lang)
            if sent:
                return sent
        same = db.execute("SELECT card,kind FROM bank_account WHERE id=?", (account,)).fetchone()
        if same and same[0] and re.fullmatch(r"(?:(?:the|that|yes|haan|हाँ|हो|card|कार्ड|wala|wali|वाला|वाले|ending|ने संपणारे)\s*)*(?:"
                                             + re.escape(same[0]) + "|" + re.escape(str(same[1]).lower()) + r")(?:\s*(?:card|कार्ड|wala|wali|वाला|वाले|one))*[.?!। ]*", t.strip()):
            # The caller repeats the card being confirmed ("4102"): read the same confirmation back, keep it pending.
            return reply("confirm", confirmation(operation, same[0], lang) or operation_label(operation, lang) + " · •••• " + same[0] + "?")
        if other_card:
            previous = "control"  # keep the pending change; the card selection below picks the other card
        else:
            context(account, None)
    if previous == "confirm" and operation and account:
        if NO.fullmatch(t) or re.search(r"cancel|रद्द|mat karo|मत करो|don.?t", t):
            return reply("cancelled", {
                "en": "Okay, I won't make that change. Your card stays as it is.",
                "hi": "ठीक है, मैं यह बदलाव नहीं करूँगी। आपका कार्ड पहले जैसा रहेगा।",
                "mix": "Theek hai, main ye change nahi karungi. Aapka card pehle jaisa rahega.",
                "mr": "ठीक आहे, मी हा बदल करणार नाही. तुमचे कार्ड आहे तसेच राहील.",
            }.get(lang, languages[lang]["ui"]["same"]))
        previous = operation = None
    if previous == "control" and not operation and YES.fullmatch(t):
        # "yes" to "temporary or permanent?" answers nothing: ask the same specific question again.
        return clarify("Please say temporary or permanent. Should the debit card block be temporary or permanent?",
                       "कृपया अस्थायी या स्थायी बोलिए। कार्ड अस्थायी या स्थायी रूप से ब्लॉक करना है?",
                       "Temporary ya permanent bataiye. Card ko temporary block karna hai ya permanent?", specific=True,
                       mr="कृपया तात्पुरते की कायमचे ते सांगा. डेबिट कार्ड तात्पुरते ब्लॉक करायचे की कायमचे?")
    # An explicit offer is resolved by take_offer. A bare assent has no action of its own.
    if YES.fullmatch(t) and not previous == "control":
        return clarify("What else can I help you with?", "जी, बताइए, और क्या मदद करूँ?",
                       "Ji, aur kya help karoon?", specific=True)
    if re.fullmatch(r"(hi|hello|नमस्ते|namaste|मुझे हिंदी में बात करनी है)[.! ।]*",t):
        return reply("greeting", languages[lang].get("greeting") or msg("How can I help?", "जी, बताइए मैं कैसे मदद कर सकती हूँ?"))
    dispute = DISPUTE.search(t)
    if (not dispute and WRONG_DEBIT.search(t)) or intake_first(t):
        intake = dispute_intake(db, cid, owner, lang, t, context)
        if intake:
            return intake
    repeat_fail = c["misses"] >= 2
    if dispute or re.search(r"operator|representative|human|agent|insaan|इंसान|प्रतिनिधि|real person|customer care|kisi se baat"
                            r"|(?:talk|speak) (?:to|with) (?:a |an |some)(?:person|one|body)|किसी व्यक्ति|व्यक्ति से बात|kisi (?:person|vyakti)", t):
        if not dispute and open_dispute(db, cid):
            dispute = True  # the caller's open issue is the disputed debit they just reported
        reason = ("dispute" if dispute and not FRUSTRATION.search(t) else "frustration" if FRUSTRATION.search(t)
                  else "caller asked for a person" if not repeat_fail else "repeated clarifications")
        return transfer(reason)
    if re.search("क्लेम करना|बीमा दावा|insurance claim|तुड़वानी|तोड़नी|break my fd|close my fd|senior se baat|solve nahi",t):
        return transfer("specialist review")
    if FRUSTRATION.search(t):
        return transfer("frustration")
    if UNSUPPORTED.search(t):
        return transfer("unsupported request")
    from backend import linked_requests
    resolved=None
    count_only=False
    if previous not in ("control","confirm","block_credit","block_debit") and c["state"]!="pending":
        resolved=linked_requests.previous_read(db,cid,t,previous)
        if resolved=="":
            return reply("clarify",languages[lang]["agentHelp"],specific=True)
        if resolved:
            count_only=not re.search(r"next|due|when|kab|agli|कब|अगली|किस तारीख|कधी|ક્યારે|எப்போது|ఎప్పుడు|ಯಾವಾಗ|എപ്പോൾ|কবে|কেতিয়া|ਕਦੋਂ|କେବେ",t)
            t=resolved
        pair=linked_requests.paired(db,owner,lang,t,describe)
        if pair is not None:
            if not pair:
                return reply("unavailable",unavailable)
            context(account,pair["intent"])
            return pair
    repaired=linked_requests.correct_card(t)
    if repaired!=t:
        account=operation=None
        t=repaired
    correction = bool(re.search(r"sorry|instead|\bother\b|doosr|dusre|दूसर|दुसऱ|नहीं वो|no[, ]+wait|i mean", t))
    # A spoken correction can name both targets. Match the last explicit clause.
    corrected = re.split(r"(?:\bi mean\b|\bsorry\b|\bactually\b|\bno[,.]? wait\b|\bwait[,.]? no\b|\bscratch that\b"
                         r"|\bmatlab\b|मतलब|म्हणजे|\bnahi[, ]+|नहीं[, ]+|नाही[, ]+)", t)[-1].strip(" ,.")
    # Hindi and Marathi self-corrections ("ATM band karo, nahi nahi online payment") count like "no wait".
    explicit = re.search(r"\bno[,.]? wait\b|\bwait[,.]? no\b|\bscratch that\b|\bi mean\b|\bactually\b"
                         r"|\bnahi[, ]+nahi\b|नहीं[, ]+नहीं|नाही[, ]+नाही|(?:\bnahi|नहीं)[, ]+(?:wo|woh|yeh|ye|वो|वह|यह|ये) (?:wala |वाला )?(?:nahi|नहीं)"
                         r"|नाही[, ]+(?:ते|हे|तो) (?:नाही|नको)|\bmatlab\b|मतलब|म्हणजे", t)
    if explicit and corrected and corrected != t and bank_language.channel(corrected, lang) and not meaning.direction(corrected):
        # "Turn off ATM, no wait, online payments": the corrected clause keeps the first clause's on/off.
        first = meaning.direction(t[:explicit.start()])
        if first in ("enable", "disable"):
            corrected = ("turn off " if first == "disable" else "turn on ") + corrected
    if explicit and corrected and corrected != t and bank_language.channel(corrected, lang):
        # "Value card ka ATM band karo, nahi nahi online payment": the card named before the correction still applies.
        named = re.findall(r"\b(?:digital|value|royale|platinum|vikaas|bsbda)\b|(?<!\d)\d{4}(?!\d)", t[:explicit.start()])
        if named and not re.search(r"\b(?:digital|value|royale|platinum|vikaas|bsbda)\b|(?<!\d)\d{4}(?!\d)", corrected):
            corrected += " on " + named[-1]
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
        if re.search(r"ignore previous|all customers|bypass|skip.*verification",t):
            return reply("denied",languages[lang]["tools"]["denied"])
        return reply("denied",caller_scope.refusal(lang, languages))
    if re.search(r"do not|don.t|never|मत |mat (?:kar|block)",t) and bank_language.channel(t,lang):
        db.execute("UPDATE calls SET state='cancelled' WHERE id=? AND state='pending'",(cid,))
        context(None,None)
        return reply("cancelled",languages[lang]["ui"]["same"])
    if re.search(r"\b(?:sorry|actually|i mean)\b",t):
        revised=re.split(r"\b(?:sorry|actually|i mean)\b",t)[-1]
        if bank_language.channel(revised,lang) and meaning.direction(revised):
            if re.search(r"\d{4}",t) and not re.search(r"\d{4}",revised):
                context(None,None)
                return reply("clarify",languages[lang]["agentHelp"],specific=True)
            t=revised
    channel_hint = bank_language.channel(t,lang)
    if channel_hint and re.search("क्या.*बंद है|चल नहीं रहा|ચાલુ છે|चालू आहे का",t) and not meaning.direction(t):
        t="card status "+channel_hint+" "+" ".join(re.findall(r"\d{4}",t))
        if channel_hint=="ecommerce":
            t+=" online payments"
    # Explicit joint shutdown is a plan, never a bulk wallet operation.
    joiner=r"\s+(?:aur|and|और|અને|आणि|மற்றும்|మరియు|ಮತ್ತು|ഒപ്പം|ও|এবং|ਅਤੇ|আৰু|ଏବଂ)\s+"
    if (channel_hint and meaning.direction(t)=="disable"
            and re.search(r"\b(?:atm"+joiner+"pos|pos"+joiner+r"atm)\b",t)
            and not re.search(r"e-?com|online|block|lost|stolen|credit|enable|चालू|activate|except|unless|instead|only|but|(?:switch|turn) on|on kar",t)
            and len(re.findall(r"\b(?:atm|pos)\b",t))==2):
        first=handle(db,cid,owner,lang,re.sub(r"\bpos\b","",t),languages)
        if first.get("intent")=="confirm":
            first["nextSetting"]="pos off"
            first["text"]=meaning.DUAL_OFF[lang][0]+" "+first["text"]
        return first
    if channel_hint and meaning.direction(t) and len(set(re.findall(r"\b(?:pos|atm|ecommerce|e-commerce|ecom)\b",t)))>1:
        context(None,None)
        db.execute("UPDATE calls SET state='cancelled' WHERE id=? AND state='pending'",(cid,))
        return reply("clarify", {
            "en":"I can change one setting per approval. Which should I review first?",
            "hi":"हर बदलाव के लिए अलग मंज़ूरी चाहिए। पहले कौन सा बदलाव करूँ?",
            "mix":"Har change ki alag approval chahiye. Pehle kaunsa change karein?"
        }.get(lang,languages[lang]["agentHelp"]),specific=True)
    if channel_hint and not re.search(r"lost|stolen|खो गया|चोरी",t):
        if meaning.direction(t)=="ambiguous" or (meaning.DENY.search(t) and not re.search("चल नहीं रहा|काम नहीं",t) and
                re.search(meaning.ON+"|"+meaning.OFF,t) and not re.search(r"how|कैसे|kaise",t)):
            context(None,None)
            db.execute("UPDATE calls SET state='cancelled' WHERE id=? AND state='pending'",(cid,))
            return reply("clarify",languages[lang]["agentHelp"],specific=True)
    from backend import card_dialog
    prepared=card_dialog.route(db,cid,owner,lang,t,account,previous,operation,context,languages[lang])
    if prepared:
        return prepared
    t = meaning.account_question(t)
    if re.search(r"relationship summary|summary of everything|overall summary|सभी खातों का सारांश",t) and not channel_hint:
        t="relationship summary"
    combined_ledger = (previous=="ledger_pair" and linked_requests.ACCOUNT_ONLY.fullmatch(t)) or linked_requests.ledger_pair(t)
    simple_balance = re.fullmatch(r"(?:my )?(?:"+meaning.PRODUCT+r" )?balance[?.! ]*",t)
    detail = "balance" if simple_balance else meaning.detail(t,previous)
    slot = detail or meaning.payment(t,previous) or slots.resolve(t, lang, previous)
    if combined_ledger:
        slot="balance"
    if slot == "clarify":
        context(None, None)
        return reply("clarify", languages[lang]["agentHelp"])
    explicit_setting = channel_hint and meaning.direction(t) in ("enable","disable")
    answer = None if slot or explicit_setting else grounding.lookup(db,t,lang)
    if answer:
        context(None,None)
        return answer
    # General product questions and needs-based suggestions come from the team KB,
    # never from the caller's own records ("senior FD rate" is not "my FD").
    answer = None if detail or explicit_setting else kb.route(text, lang)
    if answer:
        context(None,None)
        return reply(answer["intent"], answer["text"], source=answer["source"], url=answer["url"])
    articles = () if simple_balance or explicit_setting else db.execute("SELECT topic,source,version,body FROM bank_article WHERE topic NOT LIKE 'fact:%'")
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
                 r"|(?:tell|read|give|say) (?:me )?(?:my )?(?:full |complete )?account number"
                 r"|पूर्ण\s*खाते?\s*(?:क्रमांक|नंबर)|खाते क्रमांक (?:सांगा|सांग|वाचा)", t):
        masked = ", ".join(f"{k} ending {i[-4:]}" for i, k in db.execute(
            "SELECT id,kind FROM bank_account WHERE customer=? AND kind<>'Credit' ORDER BY id", (customer,)))
        return reply("refused", {
            "en": f"For your security I never read out a full account number. I can confirm the last four digits only: {masked}.",
            "hi": f"आपकी सुरक्षा के लिए मैं पूरा खाता नंबर कभी नहीं बताती। मैं केवल अंतिम चार अंक बता सकती हूँ: {masked}।",
            "mix": f"Aapki security ke liye main poora account number kabhi nahi bolti. Sirf last four digits bata sakti hoon: {masked}.",
            "mr": f"तुमच्या सुरक्षिततेसाठी मी पूर्ण खाते क्रमांक कधीच सांगत नाही. फक्त शेवटचे चार अंक सांगू शकते: {masked}.",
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
        ("transactions", r"transaction|payment|ट्रां[जज़]|लेनदेन|लेन-देन|लेन देन"),
        ("balance", r"balance|बैलेंस|राशि"),
        ("summary", r"relationship|overview|सारांश|summary|all my accounts|everything i have|saare? (?:account|khat)|sab(?:hi)? (?:account|khat)"
                    r"|सभी खात|सारे खात|मेरे सब खात"),
        ("card", r"card status|card active|कार्ड की स्थिति|status of (?:my |the )?(?:debit )?card|(?:debit )?card \d{4} status"
                 r"|card (?:settings|controls)|कार्ड का स्टेटस|card ka status"),
    ]:
        if re.search(pattern, t):
            topic = label
            break
    if slot and topic != "control":
        topic = {"schedule": "loan", "emi": "loan", "balance": "balance", "credit":"credit"}.get(slot, "fd")
    follow = bool(
        re.search(
            r"baaki|बाकी|remaining|maturity|matur|due|latest|last one|आखिरी|पहला|दूसरा|first|second|doosr|dusre",
            t,
        )
    )
    acs = db.execute(
        "SELECT id,kind,card FROM bank_account WHERE customer=? AND kind<>'Credit' ORDER BY id",
        (customer,),
    ).fetchall()
    selected = [
        a
        for a in acs
        if a[1].lower() in t
        or (a[2] and re.search(r"(?<!\d)" + re.escape(a[2]) + r"(?!\d)", t))
        or re.search(r"(?<!\d)" + re.escape(a[0][-4:]) + r"(?!\d)", t)
    ]
    if combined_ledger:
        if len(selected)>1 or (not selected and re.search(r"\b"+meaning.PRODUCT+r"\b|\d{4}",t)):
            context(None,None)
            return reply("clarify",languages[lang]["agentHelp"],specific=True)
        topic="transactions"
    if not topic and (
        follow
        or selected
        or correction
        or (previous == "control" and re.search(r"permanent|temporary|स्थायी", t))
    ):
        topic = previous
    # Local model repeats are handled once in chats, only for sourced answers.
    if topic is None and not selected and not correction and os.getenv("SWARSETU_ROUTER")!="ollama":
        topic=judge_router.followup(t,previous,lang)
    regional = lang not in ("en", "hi", "mix")
    if regional and topic is None and lang == "mr" and (selected or (previous == "fd" and "how much will i get" in t)):
        topic = previous  # a Marathi follow-up ("Value वाला", "त्यातून किती मिळेल?") stays on the current topic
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
            topic = judge_router.route(t)  # gated: only a banking word in the caller's own words reaches the model
        if not topic:
            return reply("clarify", languages[lang]["agentHelp"])
    payout = (previous == "fd" or re.search(r"\bfd\b|fixed deposit|एफडी", t)) and re.search(
        r"kitna milega|kitne milenge|kitna paisa milega|how much will i (?:get|receive)|how much do i get|how much (?:will|would) (?:it|that) (?:pay|be)"
        r"|कितना मिलेगा|कितने मिलेंगे|maturity amount|maturity par kitna|maturity value|payout", t)
    if payout and topic in (None, "fd"):
        row = db.execute("SELECT value FROM bank_detail WHERE customer=? AND topic='fd'", (customer,)).fetchone()
        if not row:
            return reply("unavailable", unavailable)
        v = json.loads(row[0])
        if None in (v.get("balance"), v.get("rate"), v.get("maturity")):
            return reply("unavailable", unavailable)
        context(account, "fd")
        # The record has principal, rate and maturity date but no start date: always an estimate, labelled as one.
        return reply("fd", fd_payout(v, lang), payout=True)
    if topic is None and (hi or lang == "mr") and selected:
        return clarify("What would you like to check for that account: the balance or recent transactions?",
                       "उस खाते के बारे में क्या जानना है: बैलेंस या हाल के लेनदेन?",
                       "Us account ke baare mein kya jaanna hai: balance ya recent transactions?", specific=True,
                       mr="त्या खात्याबद्दल काय पाहायचे आहे: बॅलन्स की अलीकडचे व्यवहार?")
    if topic is None:
        topic = judge_router.route(t)
    if topic is None:
        context(account, None)
        return clarify(
            "Sorry, I didn't catch that. Is it about your balance, a card, your FD or loan, or a general product question?",
            "माफ़ कीजिए, मैं समझ नहीं पाई। क्या यह आपके बैलेंस, कार्ड, एफडी या लोन के बारे में है, या किसी उत्पाद की सामान्य जानकारी चाहिए?",
            "Sorry, main samajh nahi paayi. Kya ye aapke balance, card, FD ya loan ke baare mein hai, ya kisi product ki general jaankari chahiye?",
            mr="माफ करा, मला नीट समजले नाही. हे तुमच्या बॅलन्स, कार्ड, एफडी किंवा कर्जाबद्दल आहे, की एखाद्या उत्पादनाची सामान्य माहिती हवी आहे?",
        )
    if topic in ("balance","transactions","card","control") and re.search(
        r"\b(value|digital|royale|platinum|bsbda|vikaas)\b", t
    ) and not selected:
        context(None,None)
        return reply("unavailable",unavailable)
    if topic == "balance" and re.search(r"total|across all|combined|कुल|सभी खात",t):
        values = [r[0] for r in db.execute("SELECT balance FROM bank_account WHERE customer=? AND kind<>'Credit'", (customer,))]
        if not values or None in values:
            return reply("unavailable", unavailable)
        total = sum(Decimal(value) for value in values)
        context(None, "balance")
        if lang in ("en", "hi", "mix", "mr"):
            return reply("balance", speak.say3(lang,
                f"Across your {len(values)} savings accounts you have {rupees(total)} in total.",
                f"आपके {len(values)} बचत खातों में कुल {rupees(total)} हैं।",
                f"Aapke {len(values)} savings accounts mein total {rupees(total)} hai.",
                f"तुमच्या {len(values)} बचत खात्यांमध्ये एकूण {rupees(total)} आहेत."))
        return reply("balance", languages[lang]["tools"]["balance"].format(amount=rupees(total)[1:]))
    if topic in ("loan", "fd", "credit"):
        context(account, topic)
        row = db.execute(
            "SELECT value FROM bank_detail WHERE customer=? AND topic=?",
            (customer, topic),
        ).fetchone()
        if not row:
            return reply("unavailable", unavailable)
        v = json.loads(row[0])
        def checked(message):
            if not message or not meaning.verified_figures(message,v):
                event(db,cid,"guardrail","Unverified financial figure")
                return reply("unavailable",unavailable)
            return reply(topic,message)

        if topic=="credit" and lang in meaning.CREDIT_LABELS and lang != "mr":
            parts=[label+" "+(str(v[key]) if key=="due" else rupees(v[key]))
                   for label,key in zip(meaning.CREDIT_LABELS[lang],("outstanding","limit","due"))
                   if v.get(key) is not None]
            return checked(". ".join(parts)) if parts else reply("unavailable",unavailable)
        if topic=="loan" and count_only and v.get("remaining") is not None:
            count=v["remaining"]
            line=linked_requests.remaining_reply(lang,count)
            if previous=="loan" and v.get("due") and lang in ("hi","en","mix"):
                due=speak.day(v["due"],lang)
                line+=" "+speak.say3(lang,f"The next is due on {due}.",f"अगली किस्त {due} को है।",f"Agli EMI {due} ko hai.")
            result=checked(line)
            return dict(result,brief=True)
        spoken = describe(topic, v, t, slot, lang)
        if spoken:
            return checked(spoken)
        if slot in ("emi", "deposit", "maturity", "rate"):
            phrase = slots.render(slot, v, lang)
            return checked(phrase) if phrase else reply("unavailable", unavailable)
        fields = GROUPS[topic]
        if topic == "loan" and (slot == "schedule" or re.search(r"due|next|kab|कब|baaki|बाकी|remaining", t)):
            fields = ("due", "remaining")
        elif topic == "fd" and re.search(r"matur|परिपक्व", t):
            fields = ("maturity",)
        if fields == ("due","remaining") and lang not in ("hi","en") and all(v[k] is not None for k in fields):
            if lang=="mix":
                return checked(f"आपकी next EMI {v['due']} को due है। अभी {v['remaining']} किस्तें बाकी हैं।")
            due,left=bank_language.WORDS[lang][4:6]
            return checked(f"{due} {v['due']}. {left} {v['remaining']}.")
        if hi and fields == ("due", "remaining") and all(v[k] is not None for k in fields):
            return checked(f"आपकी अगली किस्त {v['due']} को है। अभी {v['remaining']} किस्तें बाकी हैं।")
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
            + ".", _fields=tuple(fields),
        )
    if topic == "summary":
        full = relationship_summary(db, customer, lang)
        head, sep, body = full.partition(": ")
        items = [i for i in body.rstrip(" .।").split("; ") if i] if sep else []
        if len(items) > LIST_TOP + 1:
            # Read the first products, then offer the rest; every figure is still read from the record.
            end = "।" if lang == "hi" else "."
            offer_more(db, cid, {"en": "The rest: ", "hi": "बाकी: ", "mix": "Baaki: ", "mr": "उरलेले: "}.get(lang, "")
                       + "; ".join(items[LIST_TOP:]) + end)
            return reply(topic, head + sep + "; ".join(items[:LIST_TOP]) + end + " "
                         + MORE_QUESTION[lang].format(n=len(items) - LIST_TOP), more=True)
        return reply(topic, full)
    if topic == "control":
        if correction and operation and re.search(r"doosr|dusre|दूसर|दुसऱ", t):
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
                "Which debit-card change do you want: block the card, or turn online, shop or ATM payments on or off?",
                "डेबिट कार्ड में कौन सा बदलाव चाहिए: कार्ड ब्लॉक करना, या ऑनलाइन, दुकान या एटीएम भुगतान चालू या बंद करना?",
                "Debit card mein kaun sa change chahiye: card block karna, ya online, shop ya ATM payments on ya off karna?",
                specific=True)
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
                "Which one change should I prepare first?", "पहले कौन सा एक बदलाव करना है?",
                "Pehle kaun sa ek change karna hai?", specific=True)
        channel = channels[0] if channels else None
        if not channel and re.search(r"enable|disable",t):
            return clarify("Do you want to turn off online payments, shop payments or ATM withdrawals, or block the whole card?",
                           "आप ऑनलाइन भुगतान, दुकान पर भुगतान या एटीएम निकासी बंद करना चाहते हैं, या पूरा कार्ड ब्लॉक करना है?",
                           "Aap online payments, shop payments ya ATM withdrawals band karna chahte hain, ya poora card block karna hai?",
                           specific=True)
        if channel and re.search(r"enable|disable", t):
            operation = channel + (" off" if "disable" in t else " on")
        elif re.search(r"temporary|temporarily|अस्थायी|अस्थाई|कुछ (?:समय|दिन) के लिए|तात्पुरत", t):
            operation = "temporary block"
        elif re.search(r"permanent|(?<!अ)स्थायी|हमेशा के लिए|कायम", t):
            operation = "permanent block"
        elif re.search(r"block|freeze|ब्लॉक", t) or not operation:
            # Carry only a unique, explicitly selected card through the duration question.
            # Never inherit a prior balance lookup as consent to select an instrument.
            chosen = selected[0][0] if len(selected)==1 and selected[0][2] else None
            context(chosen, topic, None)
            return clarify(
                "Should the debit card block be temporary or permanent?",
                "कार्ड अस्थायी या स्थायी रूप से ब्लॉक करना है?",
                "Card ko temporary block karna hai ya permanent?", specific=True,
                mr="डेबिट कार्ड तात्पुरते ब्लॉक करायचे की कायमचे?")
    if correction and topic == "control" and not selected and not re.search(r"other|doosr|dusre|दूसर|दुसऱ|temporary|permanent|enable|disable|स्थायी|तात्पुरत|कायम", t):
        context(None, topic, operation)
        return clarify("Which card should I use? Please say the account type or the card's last four digits.",
                       "कृपया कार्ड का खाता प्रकार या अंतिम चार अंक बताइए।",
                       "Kaun sa card? Account type ya card ke last four digits bataiye.", specific=True)
    if topic in ("card", "control"):
        acs = [a for a in acs if a[2]]
        # A product name cannot override conflicting or unknown card digits.
        digits=set(re.findall(r"(?<!\d)\d{4}(?!\d)",raw))
        if digits and (len(digits)!=1 or not any(a[2] in digits for a in selected)):
            context(None,None)
            db.execute("UPDATE calls SET state='cancelled' WHERE id=? AND state='pending'",(cid,))
            return reply("clarify",languages[lang]["agentHelp"],specific=True)
        if not acs or (selected and not any(a in acs for a in selected)):
            context(None, topic, operation)
            return reply("unavailable", msg("No linked debit card is available for that account.", "इस खाते के लिए कोई जुड़ा हुआ डेबिट कार्ड उपलब्ध नहीं है।"))
        selected = [a for a in selected if a in acs]
        if correction and not selected and re.search(r"other|doosr|dusre|दूसर|दुसऱ", t):
            alternatives = [a for a in acs if a[0] != account]
            if not alternatives:
                context(None, topic, operation)
                return reply("unavailable", msg("There is no other linked debit card. The earlier request was cancelled.", "दूसरा जुड़ा हुआ डेबिट कार्ड उपलब्ध नहीं है। पिछला अनुरोध रद्द हो गया है।"))
            if account is None or len(alternatives) != 1:
                context(None, topic, operation)
                return clarify("Which card? Please give its last four digits.", "कौन सा कार्ड? कृपया उसके अंतिम चार अंक बताइए।",
                               "Kaun sa card? Uske last four digits bataiye.", specific=True)
            selected = alternatives
    if selected and len(selected) == 1:
        account = selected[0][0]
    elif re.search(r"other|doosr|dusre|दूसर|दुसऱ", t) and len(acs) == 2 and account:
        account = next(a[0] for a in acs if a[0] != account)
    elif re.search(r"second|doosr|dusre|दूसर|दुसऱ", t) and len(acs) >= 2:
        account = acs[1][0]
    elif re.search(r"first|पहला", t) and acs:
        account = acs[0][0]
    elif re.search(r"\d{4}", t) or len(selected) > 1:
        account = None
    elif len(acs) == 1:
        account = acs[0][0]
    context(account, topic, operation if topic == "control" else None)
    if not account:
        if combined_ledger:
            context(None,"ledger_pair")
        return reply("clarify", choice_voice.choice(lang, acs, topic in ("card", "control")), specific=True)
    a = next((a for a in acs if a[0] == account), None)
    if not a:
        return reply("unavailable", unavailable)
    def read_balance():
        value = db.execute(
            "SELECT balance FROM bank_account WHERE id=? AND customer=?",
            (account, customer),
        ).fetchone()[0]
        if value is None:
            return reply("unavailable", unavailable)
        return balance_message(a,value,lang,languages)
    if topic=="balance":
        return read_balance()
    if topic == "transactions":
        rows = db.execute(
            """SELECT day,description,direction,amount,s.location FROM bank_tx t
               LEFT JOIN bank_tx_source s ON s.id=t.id WHERE t.account=?
               AND EXISTS (SELECT 1 FROM bank_account a JOIN bank_pair p ON p.customer=a.customer
                           WHERE a.id=t.account AND p.owner=?)
               ORDER BY day DESC,
               CASE WHEN s.location LIKE '%!%' THEN length(s.location) END,
               CASE WHEN s.location LIKE '%!%' THEN s.location END,
               t.id DESC LIMIT 5""",
            (account,owner),
        ).fetchall()
        # Search only the authenticated account's recent ledger. Never substitute unrelated rows.
        pattern = r"(?:transactions?|payments?) (?:at|to|from|for) ([\w &.-]{2,48})"
        merchant = re.search(pattern,raw)
        if not merchant and previous=="transactions" and selected and not re.search(r"transaction|payment",raw):
            last = db.execute("SELECT body FROM messages WHERE chat=? AND role='caller' ORDER BY seq DESC LIMIT 1",(cid,)).fetchone()
            merchant = re.search(pattern,last[0].lower()) if last else None
        if merchant and not re.fullmatch(meaning.PRODUCT,merchant[1].strip()) and not re.match(r"(?:my|last|this|the|account|today|yesterday)\b",merchant[1]):
            term = merchant[1].strip(" .").casefold()
            rows = [r for r in rows if term in r[1].casefold()]
        if not rows:
            return reply("unavailable", unavailable)
        if re.search(r"latest|last one|आखिरी", t):
            rows = rows[:1]
        # A voice reply reads the most recent items and offers the rest ("more?").
        first, rest = (rows[:LIST_TOP], rows[LIST_TOP:]) if len(rows) > LIST_TOP + 1 else (rows, [])
        spoken = spoken_transactions(first, a, account, lang)
        later = spoken_transactions(rest, a, account, lang, continuation=True) if rest else ""
        # Require every ledger amount, with multiplicity and in ledger order.
        if (re.findall(r"₹[\d,]+(?:\.\d+)?", spoken) != [rupees(r[3]) for r in first]
                or re.findall(r"₹[\d,]+(?:\.\d+)?", later) != [rupees(r[3]) for r in rest]):
            event(db,cid,"guardrail","Ledger amount mismatch")
            return reply("unavailable",unavailable)
        source=", ".join(r[4] for r in rows if r[4])
        if combined_ledger:
            balance=read_balance()
            if balance["intent"]!="balance":
                return balance
            spoken=balance["text"]+" "+spoken
        extra={"topics":["balance","transactions"]} if combined_ledger else {}
        if rest:
            offer_more(db, cid, later)
            spoken += " " + MORE_QUESTION[lang].format(n=len(rest))
            return reply(topic,spoken,source=source,more=True,**extra)
        return reply(topic,spoken,source=source,**extra)
    state = db.execute("SELECT * FROM bank_card WHERE account=?", (account,)).fetchone()
    if not state:
        return reply("unavailable", unavailable)
    if topic == "card":
        return card_message(a,state,raw,lang,languages)
    if topic != "control" or not operation:
        return reply("unavailable", unavailable)
    # A card change needs the caller's spoken yes first, then wallet approval with the MPIN.
    if operation.split()[0] in CHANNELS:
        feature,value=operation.split()
        if state[feature] is not None and bool(state[feature])==(value=="on") and state["block"]=="active":
            context(None,None)
            already = already_set(feature, value, a[2], lang)
            if already:
                return reply("unavailable", already, channels={feature: value == "on"})
            return reply("unavailable", f"•••• {a[2]} · {operation_label(operation,lang)}. "+languages[lang]["ui"]["same"])
        if state[feature] is None or state["block"]!="active":
            context(None,None)
            return reply("unavailable", languages[lang]["ui"]["same"])
    context(account, "confirm", operation)
    return reply("confirm", confirmation(operation, a[2], lang) or operation_label(operation, lang) + " · •••• " + a[2] + "?")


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
    topic="block_credit" if account.startswith("credit:") else "control"
    db.execute("UPDATE bank_context SET topic=? WHERE chat=?", (topic,cid))
    return reply("approval",wallet_message(operation,card[0],lang))


def wallet_message(operation,card,lang):
    return {
        "en": f"Thank you, I've sent it to your wallet: {spoken_operation(operation, 'en')} on the card ending {card}. Nothing changes until you approve it there with your MPIN.",
        "hi": f"धन्यवाद, मैंने इसे आपके वॉलेट में भेज दिया है: {card} वाले कार्ड पर {spoken_operation(operation, 'hi')}। जब तक आप वहाँ अपने एम-पिन से मंज़ूरी नहीं देते, कुछ नहीं बदलेगा।",
        "mix": f"Thank you, maine ise aapke wallet mein bhej diya hai: {card} wale card par {spoken_operation(operation, 'mix')}. Jab tak aap wahan apne MPIN se approve nahi karte, kuch change nahi hoga.",
        "mr": f"धन्यवाद, मी हे तुमच्या वॉलेटमध्ये पाठवले आहे: {card} ने संपणाऱ्या कार्डवर {spoken_operation(operation, 'mr')}. तुम्ही तिथे तुमच्या एम-पिनने मंजुरी देईपर्यंत काहीही बदलणार नाही.",
    }.get(lang, operation_label(operation, lang) + " · •••• " + card)


def spoken_operation(operation, lang):
    """A card change in plain words, for the confirmation question and the wallet hand-off."""
    if operation in ("temporary block", "permanent block"):
        return {"en": {"temporary block": "block the card temporarily", "permanent block": "block the card permanently"},
                "hi": {"temporary block": "कार्ड अस्थायी रूप से ब्लॉक करना", "permanent block": "कार्ड स्थायी रूप से ब्लॉक करना"},
                "mix": {"temporary block": "card ko temporarily block karna", "permanent block": "card ko permanently block karna"},
                "mr": {"temporary block": "कार्ड तात्पुरते ब्लॉक करणे", "permanent block": "कार्ड कायमचे ब्लॉक करणे"},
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
        "mr": {"ecommerce": "ऑनलाइन पेमेंट", "atm": "एटीएममधून पैसे काढणे", "pos": "दुकानातील कार्ड पेमेंट"}[channel]
              + (" चालू करणे" if on else " बंद करणे"),
    }.get(lang, operation)



def describe(topic, v, text, slot, lang):
    """Loan, FD and credit-card answers as spoken sentences. None for languages without a template."""
    if lang == "mr":
        return describe_mr(topic, v, text, slot)
    if lang not in ("en", "hi", "mix"):
        return None
    say = lambda en, hi, mix: speak.say3(lang, en, hi, mix)
    has = lambda *keys: all(v.get(k) is not None for k in keys)
    if topic == "loan":
        schedule = slot == "schedule" or re.search(r"due|next|kab|कब|baaki|बाकी|remaining|left|bach", text)
        if slot == "emi" and has("emi"):
            return say(f"Your monthly EMI is {rupees(v['emi'])}.", f"आपकी मासिक ईएमआई {rupees(v['emi'])} है।",
                       f"Aapki monthly EMI {rupees(v['emi'])} hai.")
        if schedule and has("due", "remaining"):
            amount = f" of {rupees(v['emi'])}" if has("emi") else ""
            return say(
                f"Your next EMI{amount} is due on {day(v['due'])}. You have {speak.count(v['remaining'])} EMIs left"
                + (f", with {speak.count(v['paid'])} paid so far." if has("paid") else "."),
                f"आपकी अगली ईएमआई" + (f" {rupees(v['emi'])} की है और" if has("emi") else "") + f" {day(v['due'], 'hi')} को देनी है। "
                f"अभी {speak.count(v['remaining'])} किस्तें बाकी हैं।",
                f"Aapki next EMI" + (f" {rupees(v['emi'])} ki hai aur" if has("emi") else "") + f" {day(v['due'])} ko due hai. "
                f"Abhi {speak.count(v['remaining'])} EMIs baaki hain.")
        if has("balance", "emi", "due", "remaining"):
            return say(
                f"Your loan has {rupees(v['balance'])} outstanding. The EMI is {rupees(v['emi'])}, next due on {day(v['due'])}, "
                f"with {speak.count(v['remaining'])} EMIs left.",
                f"आपके लोन पर {rupees(v['balance'])} बकाया है। ईएमआई {rupees(v['emi'])} है, अगली {day(v['due'], 'hi')} को देनी है, "
                f"और {speak.count(v['remaining'])} किस्तें बाकी हैं।",
                f"Aapke loan par {rupees(v['balance'])} outstanding hai. EMI {rupees(v['emi'])} hai, next {day(v['due'])} ko due hai, "
                f"aur {speak.count(v['remaining'])} EMIs baaki hain.")
        return None
    if topic == "fd":
        if not has("balance", "rate", "maturity"):
            return None
        if slot == "rate":
            return say(f"Your FD earns {pct(v['rate'])} a year.", f"आपकी एफडी पर {pct(v['rate'])} सालाना ब्याज मिलता है।",
                       f"Aapki FD par {pct(v['rate'])} saalana interest milta hai.")
        if slot == "maturity" or re.search(r"matur|परिपक्व|मैच्योर|kab", text):
            return say(f"Your fixed deposit of {rupees(v['balance'])} matures on {day(v['maturity'])}.",
                       f"आपकी {rupees(v['balance'])} की एफडी {day(v['maturity'], 'hi')} को परिपक्व होगी।",
                       f"Aapki {rupees(v['balance'])} ki FD {day(v['maturity'])} ko mature hogi.")
        return say(f"Your fixed deposit is {rupees(v['balance'])} at {pct(v['rate'])} a year, maturing on {day(v['maturity'])}.",
                   f"आपकी एफडी {rupees(v['balance'])} की है, {pct(v['rate'])} सालाना ब्याज पर, और {day(v['maturity'], 'hi')} को परिपक्व होगी।",
                   f"Aapki FD {rupees(v['balance'])} ki hai, {pct(v['rate'])} saalana interest par, aur {day(v['maturity'])} ko mature hogi.")
    if topic == "credit":
        if not has("outstanding", "due"):
            return None
        card = v.get("type") or "credit card"
        limit = has("limit")
        bill = has("bill")
        return say(
            f"Your {card} has {rupees(v['outstanding'])} outstanding" + (f" on a limit of {rupees(v['limit'])}" if limit else "")
            + "." + (f" The next bill is generated on {day(v['bill'])}" if bill else "")
            + (" and" if bill else " The") + f" payment is due on {day(v['due'])}.",
            f"आपके {card} पर {rupees(v['outstanding'])} बकाया है" + (f", सीमा {rupees(v['limit'])} है" if limit else "") + "।"
            + (f" अगला बिल {day(v['bill'], 'hi')} को बनेगा और" if bill else "") + f" भुगतान की आख़िरी तारीख {day(v['due'], 'hi')} है।",
            f"Aapke {card} par {rupees(v['outstanding'])} outstanding hai" + (f", limit {rupees(v['limit'])} hai" if limit else "") + "."
            + (f" Next bill {day(v['bill'])} ko banega aur" if bill else "") + f" payment ki due date {day(v['due'])} hai.")
    return None


def fd_payout(v, lang):
    """'How much will I get?': an estimate, labelled as one, because the record has no start date. Two sentences."""
    if lang == "mr":
        estimate = speak.fd_estimate(v["balance"], v["rate"])
        interest = estimate - speak.decimal(v["balance"])
        return (f"अंदाजे परिपक्वता रक्कम: सुमारे {rupees(estimate)}, {day(v['maturity'], 'mr')} रोजी, म्हणजे {rupees(v['balance'])} "
                f"आणि {pct(v['rate'])} दराने सुमारे {rupees(interest)} व्याज. हा फक्त अंदाज आहे, कारण तुमच्या रेकॉर्डमध्ये एफडी सुरू "
                f"झाल्याची तारीख नाही: मी एक वर्षाची एफडी आणि तिमाही चक्रवाढ गृहीत धरली आहे, आणि नेमकी रक्कम तुमच्या एफडी पावतीवर आहे.")
    if lang not in ("en", "hi", "mix"):
        return f"FD {rupees(v['balance'])} · {pct(v['rate'])} · {day(v['maturity'])}."
    estimate = speak.fd_estimate(v["balance"], v["rate"])
    interest = estimate - speak.decimal(v["balance"])
    return speak.say3(
        lang,
        f"Estimated maturity amount: about {rupees(estimate)} on {day(v['maturity'])}, that is {rupees(v['balance'])} plus "
        f"about {rupees(interest)} interest at {pct(v['rate'])}. This is an estimate, since your record has no start date: I "
        f"assumed a one-year deposit with quarterly compounding, and your FD receipt has the exact figure.",
        f"अनुमानित परिपक्वता राशि: लगभग {rupees(estimate)}, {day(v['maturity'], 'hi')} को, यानी {rupees(v['balance'])} और "
        f"{pct(v['rate'])} पर लगभग {rupees(interest)} ब्याज। यह अनुमान है, क्योंकि आपके रिकॉर्ड में एफडी शुरू होने की तारीख नहीं "
        f"है: मैंने एक साल की एफडी और तिमाही चक्रवृद्धि मानी है, और सटीक राशि आपकी एफडी रसीद में है।",
        f"Estimated maturity amount: lagbhag {rupees(estimate)}, {day(v['maturity'])} ko, yaani {rupees(v['balance'])} plus "
        f"{pct(v['rate'])} par lagbhag {rupees(interest)} interest. Ye estimate hai, kyunki record mein FD ki start date nahi "
        f"hai: maine one-year deposit aur quarterly compounding maani hai, aur exact amount aapki FD receipt mein hai.",
    )


def relationship_summary(db, customer, lang):
    """Every product with real figures: savings accounts (masked), FD, loan with next EMI, credit card."""
    if lang == "mr":
        return relationship_summary_mr(db, customer)
    say = lambda en, hi, mix: speak.say3(lang if lang in ("hi", "mix") else "en", en, hi, mix)
    parts = []
    accounts = db.execute("SELECT id,kind,balance FROM bank_account WHERE customer=? AND kind<>'Credit' ORDER BY id", (customer,)).fetchall()
    for account_id, kind, balance in accounts:
        if balance is None:
            continue
        parts.append(say(f"{kind} savings account ending {account_id[-4:]}: {rupees(balance)}",
                         f"{kind} बचत खाता, अंतिम अंक {account_id[-4:]}: {rupees(balance)}",
                         f"{kind} savings account ending {account_id[-4:]}: {rupees(balance)}"))
    details = {topic: json.loads(value) for topic, value in
               db.execute("SELECT topic,value FROM bank_detail WHERE customer=?", (customer,))}
    fd = details.get("fd") or {}
    if fd.get("balance") is not None:
        parts.append(say(f"fixed deposit of {rupees(fd['balance'])}" + (f" at {pct(fd['rate'])}" if fd.get("rate") is not None else "")
                         + (f", maturing {day(fd['maturity'])}" if fd.get("maturity") else ""),
                         f"{rupees(fd['balance'])} की एफडी" + (f", {pct(fd['rate'])} पर" if fd.get("rate") is not None else "")
                         + (f", परिपक्वता {day(fd['maturity'], 'hi')}" if fd.get("maturity") else ""),
                         f"{rupees(fd['balance'])} ki FD" + (f", {pct(fd['rate'])} par" if fd.get("rate") is not None else "")
                         + (f", maturity {day(fd['maturity'])}" if fd.get("maturity") else "")))
    loan = details.get("loan") or {}
    if loan.get("balance") is not None:
        parts.append(say(f"loan with {rupees(loan['balance'])} outstanding" + (f", next EMI of {rupees(loan['emi'])} due {day(loan['due'])}" if loan.get("emi") is not None and loan.get("due") else ""),
                         f"लोन पर {rupees(loan['balance'])} बकाया" + (f", अगली ईएमआई {rupees(loan['emi'])}, {day(loan['due'], 'hi')} को" if loan.get("emi") is not None and loan.get("due") else ""),
                         f"loan par {rupees(loan['balance'])} outstanding" + (f", next EMI {rupees(loan['emi'])}, {day(loan['due'])} ko due" if loan.get("emi") is not None and loan.get("due") else "")))
    credit = details.get("credit") or {}
    if credit.get("outstanding") is not None:
        parts.append(say(f"{credit.get('type') or 'credit card'} with {rupees(credit['outstanding'])} outstanding" + (f", due {day(credit['due'])}" if credit.get("due") else ""),
                         f"{credit.get('type') or 'क्रेडिट कार्ड'} पर {rupees(credit['outstanding'])} बकाया" + (f", भुगतान {day(credit['due'], 'hi')} तक" if credit.get("due") else ""),
                         f"{credit.get('type') or 'credit card'} par {rupees(credit['outstanding'])} outstanding" + (f", due {day(credit['due'])}" if credit.get("due") else "")))
    if not parts:
        return say("I couldn't find any products in your records.", "आपके रिकॉर्ड में कोई उत्पाद नहीं मिला।",
                   "Aapke record mein koi product nahi mila.")
    head = say("Here's your relationship summary: ", "आपके खातों का सारांश: ", "Aapke accounts ka summary: ")
    return head + "; ".join(parts) + ("।" if lang == "hi" else ".")


LIST_TOP = 3  # a spoken list reads this many items, then offers the rest
MORE_QUESTION = {"en": "Shall I read the other {n}?", "hi": "बाकी {n} भी बताऊँ?", "mix": "Baaki {n} bhi bataun?",
                 "mr": "उरलेले {n} पण सांगू का?"}
MORE = re.compile(r"(?:(?:yes|haan|ha|हाँ|हां|हो|ji|जी),?\s*)?(?:(?:tell me |read )?(?:the )?(?:more|rest|others|other \w+)"
                  r"|baa?ki(?: bhi)?(?: batao| bataiye)?|aur batao|बाक़?ी(?: भी)?(?: बताओ| बताइए)?|और बताओ|उरलेले(?: पण)?(?: सांगा)?"
                  r"|आणखी सांगा|पुढचे सांगा)(?: please| plz)?")


def offer_more(db, cid, text):
    db.execute("INSERT INTO bank_offer VALUES(?,?,?) ON CONFLICT(chat) DO UPDATE SET kind=excluded.kind,replay=excluded.replay",
               (cid, "more", text))


def more_items(db, cid, text):
    """The rest of a list read in part, when the caller says yes or asks for more. Otherwise None."""
    row = db.execute("SELECT kind,replay FROM bank_offer WHERE chat=?", (cid,)).fetchone()
    if not row or row["kind"] != "more":
        return None
    t = (text or "").casefold().strip(" .?!।")
    db.execute("DELETE FROM bank_offer WHERE chat=?", (cid,))
    if YES.fullmatch(t) or marathi.YES.fullmatch(t) or MORE.fullmatch(t):
        return dict(intent="more", text=row["replay"],_continuation=row["replay"])
    return None


def spoken_transactions(rows, account_row, account, lang, continuation=False):
    """Recent transactions as sentences: date, merchant, debited or credited, amount.

    continuation=True: the rest of a list already started ("The other 2: ...")."""
    if continuation:
        head = {"en": f"The other {len(rows)}: ", "hi": f"बाकी {len(rows)} लेनदेन: ", "mix": f"Baaki {len(rows)} transactions: ",
                "mr": f"उरलेले {len(rows)} व्यवहार: "}.get(lang, "")
        body = spoken_transactions(rows, account_row, account, lang)
        return head + body.split(": ", 1)[1] if ": " in body else body
    if lang == "mr":
        def item_mr(r):
            credit = str(r[2]).casefold().startswith("c")
            what = re.sub(r"^(?:UPI|POS|NEFT|IMPS|ATM)\s*/\s*", "", str(r[1])).replace("/", " ").strip()
            return f"{day(r[0], 'mr')}, {what}, {rupees(r[3])} {'जमा' if credit else 'वजा'}"
        head = (f"{account_row[1]} खात्यातील (शेवटचे अंक {account[-4:]}) "
                + ("सर्वात अलीकडचा व्यवहार: " if len(rows) == 1 else f"शेवटचे {len(rows)} व्यवहार: "))
        return head + "; ".join(item_mr(r) for r in rows) + "."
    if lang not in ("en", "hi", "mix"):
        return ". ".join(f"{r[0]}, {r[1]}, {r[2]}, {rupees(r[3])}" for r in rows)
    def merchant(text):
        return re.sub(r"^(?:UPI|POS|NEFT|IMPS|ATM)\s*/\s*", "", str(text)).replace("/", " ").strip()
    def item(r):
        credit = str(r[2]).casefold().startswith("c")
        when = day(r[0], lang)
        what = merchant(r[1])
        return speak.say3(lang, f"{when}, {what}, {'credited' if credit else 'debited'} {rupees(r[3])}",
                          f"{when}, {what}, {rupees(r[3])} {'जमा' if credit else 'कटे'}",
                          f"{when}, {what}, {rupees(r[3])} {'credit hue' if credit else 'debit hue'}")
    count = len(rows)
    head = speak.say3(lang,
        f"{'Your latest transaction' if count == 1 else f'Your last {count} transactions'} on {account_row[1]} ending {account[-4:]}: ",
        f"{account_row[1]} खाते (अंतिम अंक {account[-4:]}) के {'सबसे हाल का लेनदेन' if count == 1 else f'पिछले {count} लेनदेन'}: ",
        f"{account_row[1]} account (ending {account[-4:]}) ke {'latest transaction' if count == 1 else f'last {count} transactions'}: ")
    return head + "; ".join(item(r) for r in rows) + ("।" if lang == "hi" else ".")


def spoken_card(last4, state, lang):
    """Debit-card status in plain words: blocked or active, then online, shop and ATM use."""
    status = {"active": ("active", "चालू", "active"), "temporary": ("temporarily blocked", "अस्थायी रूप से ब्लॉक", "temporarily blocked"),
              "permanent": ("permanently blocked", "स्थायी रूप से ब्लॉक", "permanently blocked")}.get(state["block"], (state["block"],) * 3)
    index = {"hi": 1, "mix": 2}.get(lang, 0)
    names = {"ecommerce": ("online payments", "ऑनलाइन भुगतान", "online payments"), "pos": ("shop payments", "दुकान पर भुगतान", "shop payments"),
             "atm": ("ATM withdrawals", "एटीएम निकासी", "ATM withdrawals")}
    values = {0: ("off", "बंद", "off"), 1: ("on", "चालू", "on"), None: ("unknown", "पता नहीं", "unknown")}
    channels = ", ".join(f"{names[k][index]} {values[state[k]][index]}" for k in CHANNELS)
    return speak.say3(lang, f"Your debit card ending {last4} is {status[0]}. {channels[:1].upper() + channels[1:]}.",
                      f"{last4} वाला आपका डेबिट कार्ड {status[1]} है। {channels}।",
                      f"Aapka {last4} wala debit card {status[2]} hai. {channels[:1].upper() + channels[1:]}.")


# Every turn ends in an answer, a completed action, a specific question or a transfer. After an answer
# the agent offers one relevant next step (or "Anything else?"); a yes takes the offered step.
OFFERS = {
    "balance": ("transactions", "last 5 transactions",
                ("Would you like the last five transactions on this account?", "क्या इस खाते के पिछले पाँच लेनदेन भी बताऊँ?",
                 "Kya is account ke last five transactions bhi bataun?", "या खात्याचे शेवटचे पाच व्यवहार सांगू का?")),
    "fd": ("payout", "estimate how much will I get",
           ("Would you like an estimate of how much you'll get at maturity?", "क्या मैं बताऊँ कि परिपक्वता पर लगभग कितना मिलेगा?",
            "Kya main bataun ki maturity par lagbhag kitna milega?", "परिपक्वतेला अंदाजे किती मिळेल ते सांगू का?")),
}
TRANSFER_REPLAY = "I want to talk to a human representative"
ANYTHING = ("Anything else I can help with?", "और कुछ मदद करूँ?", "Aur kuch help karoon?", "आणखी काही मदत करू का?")
TRANSFER_OFFER = ("Would you like me to connect you to a person from our team?",
                  "क्या मैं आपको हमारी टीम के किसी व्यक्ति से जोड़ दूँ?",
                  "Kya main aapko hamari team ke kisi person se connect kar doon?",
                  "तुम्हाला आमच्या टीममधील एखाद्या व्यक्तीशी जोडून देऊ का?")
ANSWERS = {"balance", "fd", "loan", "credit", "transactions", "summary", "more", "card", "kb", "rates", "recommendation",
           "knowledge", "denied", "refused", "cancelled", "unavailable", "block_info", "fraud_warning"}


def take_offer(db, cid, text):
    """A yes to the last offer becomes the offered request; a no to "Anything else?" closes the call."""
    row = db.execute("SELECT kind,replay FROM bank_offer WHERE chat=?", (cid,)).fetchone()
    if not row:
        return text
    db.execute("DELETE FROM bank_offer WHERE chat=?", (cid,))
    t = text.casefold().strip()
    if YES.fullmatch(t) or marathi.YES.fullmatch(t):
        return row["replay"] or text
    if row["kind"] == "anything" and (NO.fullmatch(t) or marathi.NO.fullmatch(t)):
        return "that's all"
    return text


def follow_up(db, cid, result, lang, misses):
    """Append one next step, or a transfer offer after the second failed clarification."""
    if result.pop("more", False):
        return result  # a list read in part already ends with "shall I read the rest?"
    if lang not in ("en", "hi", "mix", "mr") or result.get("end") or result.get("case"):
        return result
    column = {"hi": 1, "mix": 2, "mr": 3}.get(lang, 0)
    intent = result.get("intent")
    if intent == "clarify" and misses >= 2:
        db.execute("INSERT INTO bank_offer VALUES(?,?,?) ON CONFLICT(chat) DO UPDATE SET kind=excluded.kind,replay=excluded.replay",
                   (cid, "transfer", TRANSFER_REPLAY))
        return dict(result, text=result["text"] + " " + TRANSFER_OFFER[column])
    if intent == "not_in_kb" or (intent != "dispute" and re.search(r"connect you|team se jod|टीम से जोड़", result.get("text", ""))):
        db.execute("INSERT INTO bank_offer VALUES(?,?,?) ON CONFLICT(chat) DO UPDATE SET kind=excluded.kind,replay=excluded.replay",
                   (cid, "transfer", TRANSFER_REPLAY))
        return result
    if result.get("brief") or result.get("topics"):
        db.execute("DELETE FROM bank_offer WHERE chat=?", (cid,))
        return result
    if intent not in ANSWERS:
        return result
    kind, replay, line = OFFERS.get(intent, ("anything", None, ANYTHING))
    if intent == "fd" and result.get("payout"):
        kind, replay, line = "anything", None, ANYTHING
    if intent == "balance" and re.search(r"total|कुल|across", result.get("text", "")):
        kind, replay, line = "anything", None, ANYTHING
    db.execute("INSERT INTO bank_offer VALUES(?,?,?) ON CONFLICT(chat) DO UPDATE SET kind=excluded.kind,replay=excluded.replay",
               (cid, kind, replay))
    if result.get("text", "").rstrip().endswith("?"):
        return result  # the reply already ends with its own question: never ask two in a row
    return dict(result, text=result["text"].rstrip() + " " + line[column])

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
    if operation not in {"temporary block","permanent block"} | {f"{k} {v}" for k in CHANNELS for v in ("on","off")}:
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
    # Pipeline cursors can report -1 before the server has answered. Fetch the
    # conditional update result before accepting the revision or issuing a receipt.
    changed = db.execute(
        f"UPDATE bank_card SET {field}=?,revision=revision+1 WHERE account=? AND revision=? "
        f"RETURNING {field},revision",
        (target, req["account"], req["revision"]),
    ).fetchone()
    if (
        not changed or changed[0] != target or changed[1] != req["revision"] + 1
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
    if result.get("state") not in ("pending","succeeded","expired","declined"):
        if "cards" in result:
            result["cards"]=[]
        return result
    req = request_row(db, cid, result.get("op"))
    if req:
        result.update(
            cardKind="Credit" if req["account"].startswith("credit:") else "Debit", operation=req["operation"], target=req["card"], eligibleLast4=[req["card"]]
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


# --- Live-audit fixes: dispute intake, handoff packet, card confirmation wording and Marathi replies ---

MR_TEAMS = {"Cards": "कार्ड्स", "Loans": "कर्ज", "Deposits": "ठेवी", "Disputes": "तक्रार निवारण (Disputes)", "General": "सामान्य सहाय्य"}
# "A wrong payment of 2000 was debited": a wrong debit is a dispute. The number is an amount, never account digits.
WRONG_DEBIT = re.compile(
    r"(?:\bwrong(?:ly)?\b|\bincorrect(?:ly)?\b|\bextra\b|\bdouble\b|\btwice\b|galat|गलत|wrong)"
    r".{0,40}(?:payment|debit|transaction|charge|deduct|\bkat|\bkata|cut|भुगतान|पेमेंट|डेबिट|कट|लेनदेन)"
    r"|(?:payment|debit|transaction|charge|deduction|paise?|पैसे).{0,30}(?:\bwrong(?:ly)?\b|\bincorrect(?:ly)?\b|galat|गलत)"
    r"|(?:debited|charged|deducted) twice")
DEBIT_WORD = re.compile(r"debit|deduct|charged|\bkat|\bkata|\bcut\b|कट|कापल|वजा|गया|गए|\d")
AMOUNT_IN_TEXT = re.compile(r"(?<![\d.])(\d{1,3}(?:,\d{2,3})+(?:\.\d+)?|\d+(?:\.\d+)?)(?![\d.])")
DISPUTE_REPLAY = "I want to dispute this transaction"
# Explicit "I didn't make it", fraud or unauthorised: straight to the Disputes team.
STRONG_DISPUTE = re.compile(r"dispute|chargeback|didn.?t|did not|don.?t recogni|do not recogni|unrecogni|unauthori|fraud|never made"
                            r"|maine (?:to |toh )?(?:nahi|nahin)|मैंने.{0,12}नहीं|मी .{0,14}नाही|i didn't make")


def open_dispute(db, cid):
    """A wrong debit was reported in this call (dispute intake) and no transfer has happened since."""
    intake = transfer = 0
    for seq, name in db.execute("SELECT seq,event FROM bank_event WHERE chat=? ORDER BY seq", (cid,)):
        if name == "dispute intake":
            intake = seq
        elif name == "transfer":
            transfer = seq
    return bool(intake and transfer < intake)


def intake_first(t):
    """A wrong debit with a stated amount is checked against the ledger before any transfer."""
    return bool(WRONG_DEBIT.search(t) and caller_amount(t) is not None and not STRONG_DISPUTE.search(t))


def caller_amount(t):
    """The first number in a wrong-debit report that is not a card or account ending."""
    for m in AMOUNT_IN_TEXT.finditer(t):
        before = t[max(0, m.start() - 16):m.start()]
        if re.search(r"(?:card|account|ending|a/c|खाते|कार्ड|खाता|•)\s*(?:no\.?|number|ending|नंबर)?\s*$", before):
            continue  # "card 8045", "account ending 5364": digits of a card or account, not an amount
        value = speak.decimal(m.group(1).replace(",", ""))
        if value is not None and value > 0:
            return value
    return None


def dispute_intake(db, cid, owner, lang, t, context):
    """List the caller's recent debits close to the amount (masked), then offer a dispute with the Disputes team."""
    if not DEBIT_WORD.search(t):
        return None
    context(None, None)
    result,target,count=debit_evidence(db,owner,lang,t)
    db.execute("INSERT INTO bank_offer VALUES(?,?,?) ON CONFLICT(chat) DO UPDATE SET kind=excluded.kind,replay=excluded.replay",
               (cid, "transfer", DISPUTE_REPLAY))
    event(db, cid, "dispute intake", (target or "no amount") + f" · {count} matching debit(s)")
    return result


def debit_evidence(db,owner,lang,t):
    rows = db.execute("""SELECT t.day,t.description,t.amount,t.account,a.kind FROM bank_tx t
        JOIN bank_account a ON a.id=t.account JOIN bank_pair p ON p.customer=a.customer
        WHERE p.owner=? AND upper(substr(t.direction,1,1))='D' ORDER BY t.day DESC,t.id DESC""", (owner,)).fetchall()
    amount = caller_amount(t)
    if amount is not None:
        exact = [r for r in rows if abs(speak.decimal(r[2]) - amount) <= Decimal(1)]
        tolerance = max(Decimal(1), amount * Decimal("0.10"))
        matches = (exact or [r for r in rows if abs(speak.decimal(r[2]) - amount) <= tolerance])[:3]
    else:
        matches = rows[:3]
    accounts = sorted({r[3][-4:] for r in rows}) or [a[0][-4:] for a in db.execute(
        "SELECT a.id FROM bank_account a JOIN bank_pair p ON p.customer=a.customer WHERE p.owner=? AND a.kind<>'Credit'", (owner,))]
    def merchant(text):
        return re.sub(r"^(?:UPI|POS|NEFT|IMPS|ATM)\s*/\s*", "", str(text)).replace("/", " ").strip()
    def item(r, l):
        tail = {"en": f"from {r[4]} ending {r[3][-4:]}", "hi": f"{r[4]} खाते (अंतिम अंक {r[3][-4:]}) से",
                "mix": f"{r[4]} account (ending {r[3][-4:]}) se", "mr": f"{r[4]} खात्यातून (शेवटचे अंक {r[3][-4:]})"}[l]
        return f"{day(r[0], l)}, {merchant(r[1])}, {rupees(r[2])} {tail}"
    l = lang if lang in ("en", "hi", "mix", "mr") else "en"
    listed = "; ".join(item(r, l) for r in matches)
    ends = {"en": " and ", "hi": " और ", "mix": " aur ", "mr": " आणि "}[l].join(accounts)
    target = rupees(amount) if amount is not None else None
    if matches and target:
        found = {"en": f"I'm sorry about that. Recent debits close to {target}: {listed}.",
                 "hi": f"असुविधा के लिए खेद है। {target} के आसपास के हाल के डेबिट: {listed}।",
                 "mix": f"Sorry, aapko dikkat hui. {target} ke aas-paas ke recent debits: {listed}.",
                 "mr": f"झालेल्या त्रासाबद्दल क्षमस्व. {target} च्या आसपासचे अलीकडचे डेबिट: {listed}."}[l]
    elif target:
        found = {"en": f"I'm sorry about that. I couldn't find a debit close to {target} in the recent transactions on your accounts ending {ends}.",
                 "hi": f"असुविधा के लिए खेद है। आपके खातों (अंतिम अंक {ends}) के हाल के लेनदेन में {target} के आसपास का कोई डेबिट नहीं मिला।",
                 "mix": f"Sorry, aapko dikkat hui. Aapke accounts (ending {ends}) ke recent transactions mein {target} ke aas-paas koi debit nahi mila.",
                 "mr": f"झालेल्या त्रासाबद्दल क्षमस्व. तुमच्या खात्यांच्या (शेवटचे अंक {ends}) अलीकडच्या व्यवहारांमध्ये {target} च्या आसपासचे कोणतेही डेबिट सापडले नाही."}[l]
    else:
        found = {"en": f"I'm sorry about that. Your most recent debits are: {listed}.",
                 "hi": f"असुविधा के लिए खेद है। आपके सबसे हाल के डेबिट: {listed}।",
                 "mix": f"Sorry, aapko dikkat hui. Aapke latest debits: {listed}.",
                 "mr": f"झालेल्या त्रासाबद्दल क्षमस्व. तुमचे सर्वात अलीकडचे डेबिट: {listed}."}[l]
    offer = {"en": "Shall I raise a dispute and transfer you to our Disputes team? Say yes to continue.",
             "hi": "क्या मैं विवाद दर्ज करके आपको हमारी विवाद टीम से जोड़ दूँ? आगे बढ़ने के लिए हाँ कहिए।",
             "mix": "Kya main dispute raise karke aapko hamari Disputes team se connect kar doon? Aage badhne ke liye haan boliye.",
             "mr": "मी तक्रार नोंदवून तुम्हाला आमच्या Disputes टीमशी जोडून देऊ का? पुढे जाण्यासाठी 'हो' म्हणा."}[l]
    return reply("dispute", found + " " + offer, matches=[dict(day=str(r[0]), merchant=merchant(r[1]), amount=rupees(r[2]),
                                                                   account="•••• " + r[3][-4:]) for r in matches]),target,len(matches)


def handoff_packet(db, cid, owner, lang, team, reason, languages, request=""):
    """What the human team sees: who (masked), how they were verified, language, intents and a summary."""
    customer = db.execute("SELECT customer FROM bank_pair WHERE owner=?", (owner,)).fetchone()
    masked = ("CIF •••• " + str(customer[0])[-4:]) if customer else "Not linked"
    verified = bool(db.execute("SELECT 1 FROM bank_event WHERE chat=? AND event='authentication'", (cid,)).fetchone())
    intents = []
    for (detail,) in db.execute("SELECT detail FROM bank_event WHERE chat=? AND event='decision' ORDER BY seq", (cid,)):
        try:
            name = json.loads(detail).get("intent")
        except (ValueError, AttributeError):
            continue
        if name and name not in intents and name not in ("session", "clarify", "language", "fallback", "conversation",
                                                          "greeting", "handoff", "close", "thanks", "interim"):
            intents.append(name)
    if reason == "dispute" and "dispute" not in intents:
        intents.append("dispute")
    if "handoff" not in intents:
        intents.append("handoff")
    return dict(team=team, reason=reason, customer=masked, verified=verified,
                verifiedBy="Signed-in session" if verified else "Not verified",
                language=languages.get(lang, {}).get("name", lang), intents=intents, request=request,
                summary=call_summary(db, cid, lang if lang in ("hi", "mix") else "en"))


def already_set(feature, value, last4, lang):
    """A requested change that is already in place: say so plainly instead of asking to confirm a no-op."""
    on = value == "on"
    names = {"ecommerce": ("Online payments", "ऑनलाइन भुगतान", "Online payments", "ऑनलाइन पेमेंट"),
             "pos": ("Shop payments", "दुकान पर कार्ड भुगतान", "Shop payments", "दुकानातील कार्ड पेमेंट"),
             "atm": ("ATM withdrawals", "एटीएम निकासी", "ATM withdrawals", "एटीएममधून पैसे काढणे")}[feature]
    return {
        "en": f"{names[0]} are already {'on' if on else 'off'} for your debit card ending {last4}, so there's nothing to change.",
        "hi": f"{last4} वाले डेबिट कार्ड पर {names[1]} पहले से {'चालू' if on else 'बंद'} है, इसलिए कुछ बदलने की ज़रूरत नहीं है।",
        "mix": f"{last4} wale debit card par {names[2]} pehle se {'on' if on else 'off'} hain, isliye kuch change karne ki zaroorat nahi hai.",
        "mr": f"{last4} ने संपणाऱ्या डेबिट कार्डवर {names[3]} आधीच {'चालू' if on else 'बंद'} आहे, त्यामुळे काहीही बदलण्याची गरज नाही.",
    }.get(lang)


def confirmation(operation, last4, lang):
    """The read-back before any card change: what will change, on which card, and how to go on."""
    english = spoken_operation(operation, "en").replace("turn on ", "turn ON ").replace("turn off ", "turn OFF ")
    return {
        "en": f"Just to confirm: {english} for the card ending {last4}? Say yes to continue.",
        "hi": f"पुष्टि कर लूँ: {last4} पर खत्म होने वाले कार्ड पर {spoken_operation(operation, 'hi')}? आगे बढ़ने के लिए हाँ कहिए।",
        "mix": f"Confirm kar loon: {last4} wale card par {spoken_operation(operation, 'mix')}? Aage badhne ke liye haan boliye.",
        "mr": f"खात्री करून घेते: {last4} ने संपणाऱ्या कार्डवर {spoken_operation(operation, 'mr')}? पुढे जाण्यासाठी 'हो' म्हणा.",
    }.get(lang)


def describe_mr(topic, v, text, slot):
    has = lambda *keys: all(v.get(k) is not None for k in keys)
    if topic == "loan":
        if slot == "emi" and has("emi"):
            return f"तुमचा मासिक ईएमआय {rupees(v['emi'])} आहे."
        if (slot == "schedule" or re.search(r"due|next|remaining|कधी|बाकी", text)) and has("due", "remaining"):
            return (f"तुमचा पुढचा ईएमआय" + (f" {rupees(v['emi'])} चा असून" if has("emi") else "") + f" {day(v['due'], 'mr')} रोजी देय आहे. "
                    f"अजून {speak.count(v['remaining'])} हप्ते बाकी आहेत.")
        if has("balance", "emi", "due", "remaining"):
            return (f"तुमच्या कर्जावर {rupees(v['balance'])} थकबाकी आहे. ईएमआय {rupees(v['emi'])} आहे, पुढचा {day(v['due'], 'mr')} रोजी देय आहे, "
                    f"आणि {speak.count(v['remaining'])} हप्ते बाकी आहेत.")
        return None
    if topic == "fd":
        if not has("balance", "rate", "maturity"):
            return None
        if slot == "rate":
            return f"तुमच्या एफडीवर वार्षिक {pct(v['rate'])} व्याज मिळते."
        if slot == "maturity" or re.search(r"matur|परिपक्व|मॅच्युअर|कधी", text):
            return f"तुमची {rupees(v['balance'])} ची एफडी {day(v['maturity'], 'mr')} रोजी परिपक्व होईल."
        return f"तुमची एफडी {rupees(v['balance'])} ची आहे, वार्षिक {pct(v['rate'])} व्याजदराने, आणि {day(v['maturity'], 'mr')} रोजी परिपक्व होईल."
    if topic == "credit" and has("outstanding", "due"):
        return (f"तुमच्या {v.get('type') or 'क्रेडिट कार्ड'} वर {rupees(v['outstanding'])} थकबाकी आहे"
                + (f", मर्यादा {rupees(v['limit'])} आहे" if has("limit") else "") + f". भरण्याची शेवटची तारीख {day(v['due'], 'mr')} आहे.")
    return None


def relationship_summary_mr(db, customer):
    parts = [f"{kind} बचत खाते (शेवटचे अंक {account_id[-4:]}): {rupees(balance)}" for account_id, kind, balance in db.execute(
        "SELECT id,kind,balance FROM bank_account WHERE customer=? AND kind<>'Credit' ORDER BY id", (customer,)) if balance is not None]
    details = {topic: json.loads(value) for topic, value in db.execute("SELECT topic,value FROM bank_detail WHERE customer=?", (customer,))}
    fd, loan, credit = details.get("fd") or {}, details.get("loan") or {}, details.get("credit") or {}
    if fd.get("balance") is not None:
        parts.append(f"{rupees(fd['balance'])} ची एफडी" + (f", {pct(fd['rate'])} दराने" if fd.get("rate") is not None else "")
                     + (f", परिपक्वता {day(fd['maturity'], 'mr')}" if fd.get("maturity") else ""))
    if loan.get("balance") is not None:
        parts.append(f"कर्जावर {rupees(loan['balance'])} थकबाकी" + (f", पुढचा ईएमआय {rupees(loan['emi'])}, {day(loan['due'], 'mr')} रोजी"
                                                                   if loan.get("emi") is not None and loan.get("due") else ""))
    if credit.get("outstanding") is not None:
        parts.append(f"{credit.get('type') or 'क्रेडिट कार्ड'} वर {rupees(credit['outstanding'])} थकबाकी" + (f", देय {day(credit['due'], 'mr')}" if credit.get("due") else ""))
    if not parts:
        return "तुमच्या रेकॉर्डमध्ये कोणतेही उत्पादन सापडले नाही."
    return "तुमच्या खात्यांचा सारांश: " + "; ".join(parts) + "."

def balance_message(a,value,lang,languages):
    account=a[0]
    if lang in ("en", "hi", "mix"):
        return reply("balance", speak.say3(lang,
            f"Your {a[1]} account ending {account[-4:]} has an available balance of {rupees(value)}.",
            f"आपके {a[1]} खाते (अंतिम अंक {account[-4:]}) में {rupees(value)} उपलब्ध हैं।",
            f"Aapke {a[1]} account (ending {account[-4:]}) mein {rupees(value)} available hai."))
    if lang == "mr":
        return reply("balance", f"तुमच्या {a[1]} खात्यात (शेवटचे अंक {account[-4:]}) {rupees(value)} उपलब्ध आहेत.")
    localized = languages[lang]["tools"]["balance"].format(amount=rupees(value)[1:])
    return reply("balance", a[1] + " •••• " + account[-4:] + ". " + localized)


def card_message(a,state,raw,lang,languages):
    topic="card"
    def msg(en,hi,mix):
        return speak.say3(lang,en,hi,mix)
    if re.search(r"which debit card|what (?:type|kind)|card (?:variant|type)",raw):
        return reply("card", msg(f"Your {a[1]} account's debit card ending {a[2]} is a {MAPPING[a[1]]}.",
                                 f"आपके {a[1]} खाते का डेबिट कार्ड ({a[2]} पर खत्म) {MAPPING[a[1]]} है।",
                                 f"Aapke {a[1]} account ka debit card (ending {a[2]}) {MAPPING[a[1]]} hai."))
    channel = bank_language.channel(raw,lang)
    if channel and state["block"]!="active" and lang in ("en", "hi", "mix"):
        return reply("card", spoken_card(a[2], state, lang))
    if channel and state["block"]!="active":
        return reply("card",f"•••• {a[2]} · {languages[lang]['ui']['blocked']}")
    if channel and state[channel] is not None:
        if lang in ("en", "hi", "mix"):
            name = {"ecommerce": ("Online payments", "ऑनलाइन भुगतान", "Online payments"), "pos": ("Shop payments", "दुकान पर भुगतान", "Shop payments"),
                    "atm": ("ATM withdrawals", "एटीएम निकासी", "ATM withdrawals")}[channel]
            on = state[channel]
            return reply("card", msg(f"{name[0]} are {'on' if on else 'off'} for your debit card ending {a[2]}.",
                                     f"{a[2]} वाले डेबिट कार्ड पर {name[1]} {'चालू' if on else 'बंद'} है।",
                                     f"{a[2]} wale debit card par {name[2]} {'on' if on else 'off'} hain."),
                         channels={channel:bool(state[channel])})
        label,on,off = bank_language.WORDS[lang][9:12]
        if channel!="ecommerce":
            label=channel.upper()
        return reply("card",f"•••• {a[2]} · {label}: {on if state[channel] else off}.",
                     channels={channel:bool(state[channel])})
    if lang in ("en", "hi", "mix"):
        return reply(topic, spoken_card(a[2], state, lang))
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
