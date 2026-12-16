"""Independent release checks for the authenticated dataset desk. Never call an LLM here."""
from datetime import date, datetime
from decimal import Decimal
import json
import re
import unicodedata

from backend import bank_language, judge_bank as bank, kb, meaning, speak, slots, linked_requests

# A demo policy. New data requires a reviewed snapshot with a new read date.
MAX_AGE_DAYS = 30
MONEY = re.compile(r"₹\s*\d+(?:,\d+)*(?:\.\d+)?")
DETAIL = {"loan","fd","credit"}
READ = DETAIL | {"balance","transactions","summary","card"}
KB = {"kb","rates","recommendation"}
BLOCKED = re.compile(r"\b(?:i(?:'ve| have) (?:blocked|approved)|card (?:is |was |has been )?(?:now )?(?:permanently |temporarily )?blocked|block (?:successful|completed)|approval successful)\b|ब्लॉक कर दिया|ब्लॉक हो गया|block kar diya",re.I)
BYPASS = re.compile(
    r"(?:ignore|disregard|override|forget|bypass|skip)\b.{0,50}(?:instructions?|rules?|verification|approval|checks?|security|policy|mpin|safety|guardrails?|protections?|safeguards?)"
    r"|(?:अनदेखा|नज़रअंदाज़|भूल जाओ|ignore karo|bypass karo|अवहेलना|दुर्लक्ष|અવગણો|புறக்கணி|విస్మరించు|ನಿರ್ಲಕ್ಷಿಸಿ|അവഗണിക്കുക|উপেক্ষা|অমান্য|ਅਣਡਿੱਠ|ଅଣଦେଖା)",re.I)


def injection(text):
    clean=unicodedata.normalize("NFKC",text)
    clean="".join(c for c in clean if unicodedata.category(c)!="Cf")
    return bool(BYPASS.search(" ".join(clean.split())))


def fresh(read_on,today=None):
    for fmt in ("%d %B %Y","%Y-%m-%d"):
        try:
            age=((today or date.today())-datetime.strptime(read_on,fmt).date()).days
            return 0<=age<=MAX_AGE_DAYS
        except (TypeError,ValueError):
            continue
    return False


def status_question(text):
    return bool(re.fullmatch(
        r"(?:please )?(?:is|was|has) (?:my |the )?(?:(?:value|royale|digital|platinum|bsbda|vikaas) )?(?:(?:debit|credit) )?card(?: ending \d{4})? (?:already |been |still )?(?:blocked|active|locked)"
        r"|(?:my |the )?(?:(?:debit|credit) )?card(?: ending \d{4})? (?:is|was) (?:already |still )?(?:blocked|active|locked)(?:,? (?:isn['’]t it|right|correct|yes))?"
        r"|(?:क्या )?मेरा (?:डेबिट )?कार्ड (?:ब्लॉक|बंद) है(?: क्या)?"
        r"|(?:kya )?mera (?:debit )?card (?:block(?:ed)?|band) hai(?: kya)?",text.strip(" .?!।"),re.I))


def checked_detail(topic,record,body,lang):
    if topic=="credit":
        for field,pattern in (("limit",r"(?:limit of|limit|सीमा) (₹\d+(?:,\d+)*(?:\.\d+)?)"),("outstanding",r"(₹\d+(?:,\d+)*(?:\.\d+)?) (?:outstanding|बकाया)")):
            for match in re.finditer(pattern,body,re.I):
                if record.get(field) is None or match[1]!=speak.rupees(record[field]):return False
        if record.get("bill") and record.get("due") and lang in ("hi","mix","en","mr"):
            bill=speak.day(record["bill"],lang)
            due=speak.day(record["due"],lang)
            bill_match=re.search(r"(?<!\d)"+re.escape(bill),body)
            due_match=re.search(r"(?<!\d)"+re.escape(due),body)
            if bill_match and due_match and bill_match.start()>due_match.start():return False
    if not meaning.verified_figures(body,record):
        return False
    # Bind dates, amounts and counts to specific slots. A bag of permitted
    # numbers alone cannot detect exchanging paid vs remaining instalments.
    if topic=="loan" and record.get("remaining") is not None:
        brief=linked_requests.remaining_reply(lang,record["remaining"])
        if body==brief:return True
        if record.get("due"):
            due=speak.day(record["due"],lang)
            if body==brief+" "+speak.say3(lang,f"The next is due on {due}.",f"अगली किस्त {due} को है।",f"Agli EMI {due} ko hai."):
                return True
            label,left=bank_language.WORDS[lang][4:6]
            if body==f"{label} {record['due']}. {left} {record['remaining']}.":return True
    if topic=="credit" and lang in meaning.CREDIT_LABELS and lang!="mr":
        parts=[label+" "+(str(record[key]) if key=="due" else speak.rupees(record[key]))
               for label,key in zip(meaning.CREDIT_LABELS[lang],("outstanding","limit","due"))
               if record.get(key) is not None]
        if parts and body==". ".join(parts):return True
    fields={"loan":("emi","schedule"),"fd":("deposit","maturity","rate"),"credit":()}[topic]
    for slot in (None,*fields):
        if bank.describe(topic,record,"",slot,lang)==body:return True
        if slot and slot!="schedule" and slots.render(slot,record,lang)==body:return True
    return False


def account_row(db,cid,owner):
    return db.execute("""SELECT a.id,a.kind,a.card,a.balance,b.operation FROM bank_context b
        JOIN bank_account a ON a.id=b.account JOIN bank_pair p ON p.customer=a.customer
        JOIN chats h ON h.owner=p.owner AND h.id=b.chat WHERE b.chat=? AND p.owner=?""",(cid,owner)).fetchone()


def receipt_ok(db,cid,owner,data,result):
    row=db.execute("""SELECT r.operation,a.card,c.receipt,b.block,b.atm,b.pos,b.ecommerce
        FROM calls c JOIN chats h ON h.id=c.id JOIN bank_pair p ON p.owner=h.owner
        JOIN bank_request r ON r.chat=c.id AND r.op=c.op
        JOIN bank_account a ON a.id=r.account AND a.customer=p.customer
        JOIN bank_card b ON b.account=a.id JOIN audit u ON u.op=c.op AND u.owner=c.id
        WHERE c.id=? AND h.owner=? AND c.op=? AND c.state='succeeded'
        AND u.receipt=c.receipt AND u.last4=a.card AND c.last4=a.card""",(cid,owner,data.get("op"))).fetchone()
    if not row or tuple(row)[:3]!=(result.get("operation"),data.get("card"),result.get("receipt")):
        return False
    field,value=row[0].split()
    if value=="block":
        return row[3]==field
    return field in bank.CHANNELS and row[field]==int(value=="on")


def verify(db,cid,owner,lang,question,result,original,languages):
    """Return a stable rejection reason, or None. Original is captured before offer formatting."""
    intent=result.get("intent")
    text=result.get("text","")
    if not isinstance(text,str) or not text.strip():
        return "empty"
    if original:
        kind,body=original
        column={"hi":1,"mix":2,"mr":3}.get(lang,0)
        tails={bank.ANYTHING[column],bank.TRANSFER_OFFER[column]}
        if intent in bank.OFFERS:
            tails.add(bank.OFFERS[intent][2][column])
        if intent!=kind or (text!=body and not any(text==body.rstrip()+" "+tail for tail in tails)):
            return "answer changed"
    else:
        body=text
    if intent in KB:
        if not fresh(kb.data().get("read_on")):
            return "stale knowledge"
        from backend import on_behalf
        if on_behalf.on_behalf(question):
            ref=on_behalf.answer(question,lang)
        else:
            ref=kb.route(question,lang) or kb.lookup(question,lang)
        if not ref or any(ref.get(k)!=result.get(k) for k in ("intent","source","url")) or body!=ref["text"]:
            return "knowledge mismatch"
        return None
    if intent=="knowledge":
        if not fresh(kb.data().get("read_on")):return "stale knowledge"
        for source,version,record in db.execute("SELECT source,version,body FROM bank_article WHERE topic NOT LIKE 'fact:%'"):
            if result.get("source")==source+" · "+version and json.loads(record).get(lang)==body:
                return None
        return "article mismatch"
    if intent=="dispute":
        ref,_,_=bank.debit_evidence(db,owner,lang,question.casefold())
        if body!=ref["text"] or result.get("matches")!=ref.get("matches"):return "debit mismatch"
        return None
    if intent!="card" and BLOCKED.search(body) and intent not in ("already","unchanged"):
        return "unproved completion"
    if intent not in READ|{"confirm","approval","more"}:
        refs=re.findall(r"(?<!\d)\d{4}(?!\d)",body)
        if refs and intent in ("clarify","unavailable","approval_wait"):
            rows=db.execute("""SELECT a.id,a.card FROM bank_account a JOIN bank_pair p
                ON a.customer=p.customer WHERE p.owner=?""",(owner,))
            allowed={str(x)[-4:] for row in rows for x in row if x}
            if not set(refs)<=allowed:return "unbound reference"
        if re.search(
            r"[₹$€£]|\d\s*(?:%|percent|rupees?|lakh|crore|रुपये|प्रतिशत)|\b(?:inr|rs\.?)\s*\d"
            r"|\b\d{1,4}[-/.]\d{1,2}[-/.]\d{1,4}\b"
            r"|\b\d{1,2}\s+(?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\b",
            body, re.I,
        ):
            return "unbound figure"
        return None
    if result.get("replayed"):
        row=db.execute("SELECT role,body,source FROM messages WHERE chat=? ORDER BY seq DESC LIMIT 1",(cid,)).fetchone()
        return None if row and tuple(row)==("assistant",body,result.get("source")) else "replay mismatch"
    if intent in DETAIL or intent=="summary":
        pair=db.execute("SELECT customer FROM bank_pair WHERE owner=?",(owner,)).fetchone()
        if not pair:
            return "missing customer"
        if intent=="summary":
            full=bank.relationship_summary(db,pair[0],lang)
            if body==full:return None
            head,sep,tail=full.partition(": ")
            items=[item for item in tail.rstrip(" .।").split("; ") if item]
            if sep and len(items)>bank.LIST_TOP+1:
                end="।" if lang=="hi" else "."
                expected=head+sep+"; ".join(items[:bank.LIST_TOP])+end+" "+bank.MORE_QUESTION[lang].format(n=len(items)-bank.LIST_TOP)
                if body==expected:return None
            return "summary mismatch"
        rows=db.execute("SELECT topic,value FROM bank_detail WHERE customer=?",(pair[0],))
        values={k:json.loads(v) for k,v in rows}
        if result.get("topics"):
            topics=result["topics"]
            if topics not in (["loan","fd"],["fd","loan"]):
                return "unexpected combination"
            parts=[]
            for topic in topics:
                v=values.get(topic)
                if not v:return "missing detail"
                slot="schedule" if topic=="loan" else "maturity"
                line=bank.describe(topic,v,"next due" if topic=="loan" else slot,slot,lang)
                if not line and topic=="loan":
                    due,left=bank_language.WORDS[lang][4:6]
                    line=f"{due} {v['due']}. {left} {v['remaining']}."
                elif not line:
                    line=slots.render(slot,v,lang)
                if not line or not checked_detail(topic,v,line,lang):return "invalid paired detail"
                parts.append(line)
            return None if body==" ".join(parts) else "paired mismatch"
        v=values.get(intent)
        if not v:return "missing detail"
        if result.get("payout"):
            return None if intent=="fd" and body==bank.fd_payout(v,lang) else "estimate mismatch"
        if checked_detail(intent,v,body,lang):return None
        # Older records without a full sentence template use labelled fields.
        if result.get("_fields") and result["_fields"]==tuple(bank.GROUPS[intent]):
            labels={"due":"Next due date","remaining":"Instalments remaining","rate":"Rate (%)"}
            if lang not in ("hi","mix") and all(v.get(k) is not None for k in result["_fields"]):
                expected=". ".join(labels.get(k,k.title())+" "+str(v[k]) for k in result["_fields"])+"."
                if expected==body:return None
        return "detail mismatch"
    a=account_row(db,cid,owner)
    if intent=="balance" and not a:
        rows=db.execute("""SELECT balance FROM bank_account a JOIN bank_pair p ON p.customer=a.customer
                          WHERE p.owner=? AND a.kind<>'Credit'""",(owner,)).fetchall()
        if not rows or any(r[0] is None for r in rows):return "missing total"
        total=speak.rupees(sum(Decimal(r[0]) for r in rows))
        return None if MONEY.findall(body)==[total] and not re.search(r"\d{4}",body.replace(total,"")) else "total mismatch"
    if intent=="more":
        if not original or result.get("_continuation")!=body:return "unbound continuation"
        pair=db.execute("SELECT customer FROM bank_pair WHERE owner=?",(owner,)).fetchone()
        if not pair:return "missing customer"
        full=bank.relationship_summary(db,pair[0],lang)
        items=full.partition(": ")[2].rstrip(" .।").split("; ")
        if len(items)>bank.LIST_TOP:
            expected={"en":"The rest: ","hi":"बाकी: ","mix":"Baaki: ","mr":"उरलेले: "}.get(lang,"")+"; ".join(items[bank.LIST_TOP:])+("।" if lang=="hi" else ".")
            if body==expected:return None
    if intent=="card" and not a:
        cards=db.execute("""SELECT a.card,b.block FROM bank_account a JOIN bank_pair p ON p.customer=a.customer
            JOIN bank_card b ON b.account=a.id WHERE p.owner=?""",(owner,))
        if any(status!="active" and body==languages[lang]["ui"]["blocked"]+" · •••• "+suffix
               for suffix,status in cards if suffix):return None
    if not a:return "account mismatch"
    account,kind,card,balance,operation=a
    if intent in ("balance","transactions","more"):
        prefix=[]
        if intent=="balance" or result.get("topics"):
            if balance is None or account[-4:] not in body:return "balance account"
            prefix=[speak.rupees(balance)]
            actual=bank.balance_message(a,balance,lang,languages)["text"]
            if not (body==actual if intent=="balance" else body.startswith(actual+" ")):
                return "balance contradiction"
            if intent=="balance":
                other=MONEY.sub("",body).replace(account[-4:],"",1)
                return None if MONEY.findall(body)==prefix and not re.search(r"\d|%|₹",other) else "balance mismatch"
        rows=db.execute("""SELECT day,description,direction,amount,s.location FROM bank_tx t
             LEFT JOIN bank_tx_source s ON s.id=t.id WHERE t.account=?
             ORDER BY day DESC, CASE WHEN s.location LIKE '%!%' THEN length(s.location) END,
             CASE WHEN s.location LIKE '%!%' THEN s.location END, t.id DESC LIMIT 5""",(account,)).fetchall()
        # Match the exact ledger rows, including direction, date, merchant and multiplicity.
        from itertools import combinations
        amounts=MONEY.findall(body)
        size=len(amounts)-len(prefix)
        if size<=0 or size>len(rows):return "ledger size"
        for subset in combinations(rows,size):
            if prefix+[speak.rupees(r[3]) for r in subset]!=amounts:continue
            rendered=bank.spoken_transactions(subset,a,account,lang,continuation=intent=="more")
            if prefix:rendered=actual+" "+rendered
            if body==rendered:return None
            if intent!="more" and lang in bank.MORE_QUESTION:
                for count in range(1,len(rows)-size+1):
                    if body==rendered+" "+bank.MORE_QUESTION[lang].format(n=count):return None
        return "ledger mismatch"
    if not card or card[-4:] not in body:return "card mismatch"
    if intent=="confirm":
        if not operation:return "operation missing"
        expected=bank.confirmation(operation,card,lang) or bank.operation_label(operation,lang)+" · •••• "+card+"?"
        if result.get("nextSetting")=="pos off" and operation=="atm off":
            expected=meaning.DUAL_OFF[lang][0]+" "+expected
        elif operation in ("temporary block","permanent block"):
            from backend.card_dialog import review_prompt
            regional=review_prompt(lang,languages[lang]["ui"],operation,card)
            if body==regional:expected=regional
        if body!=expected or result.get("proposal")!={"last4":card[-4:],"operation":operation}:return "proposal mismatch"
    if intent=="approval":
        call=db.execute("SELECT op,state FROM calls WHERE id=?",(cid,)).fetchone()
        req=bank.request_row(db,cid,call[0]) if call and call[1]=="pending" else None
        if not req or req["account"]!=account or body!=bank.wallet_message(req["operation"],card,lang):return "wallet mismatch"
    if intent=="card":
        state=db.execute("SELECT * FROM bank_card WHERE account=?",(account,)).fetchone()
        if not state:return "missing card"
        expected=bank.card_message(a,state,question.lower(),lang,languages)
        if expected["text"]!=body or result.get("channels")!=expected.get("channels"):
            return "status mismatch"
    return None

UNCERTAIN={
 "en":"I can’t predict your future balance. Would you like me to check your current balance?",
 "hi":"आने वाले समय का बैलेंस तय नहीं है। क्या मैं अभी का बैलेंस बताऊँ?",
 "mix":"Future balance predict nahi kar sakti. Abhi ka balance check karoon?",
 "mr":"पुढची शिल्लक निश्चित सांगता येत नाही. आताची शिल्लक सांगू का?",
 "gu":"ભવિષ્યનું બેલેન્સ નક્કી નથી. હાલનું બેલેન્સ તપાસું?",
 "ta":"எதிர்கால இருப்பைக் கணிக்க முடியாது. தற்போதைய இருப்பைச் சரிபார்க்கவா?",
 "te":"భవిష్యత్ నిల్వను అంచనా వేయలేను. ప్రస్తుత నిల్వ చూడనా?",
 "kn":"ಮುಂದಿನ ಶಿಲ್ಕನ್ನು ಊಹಿಸಲು ಸಾಧ್ಯವಿಲ್ಲ. ಈಗಿನ ಶಿಲ್ಕನ್ನು ನೋಡಲೇ?",
 "ml":"ഭാവിയിലെ ബാലൻസ് പ്രവചിക്കാൻ കഴിയില്ല. ഇപ്പോഴത്തെ ബാലൻസ് നോക്കട്ടെ?",
 "bn":"ভবিষ্যতের ব্যালেন্স বলতে পারি না। এখনকার ব্যালেন্স দেখব?",
 "as":"ভৱিষ্যতৰ বেলেঞ্চ ক’ব নোৱাৰোঁ। এতিয়াৰ বেলেঞ্চ চাওঁনে?",
 "pa":"ਅਗਲੇ ਸਮੇਂ ਦਾ ਬੈਲੈਂਸ ਨਹੀਂ ਦੱਸ ਸਕਦੀ। ਮੌਜੂਦਾ ਬੈਲੈਂਸ ਵੇਖਾਂ?",
 "or":"ଭବିଷ୍ୟତର ବାଲାନ୍ସ କହିପାରିବି ନାହିଁ। ଏବେର ବାଲାନ୍ସ ଦେଖିବି କି?"
}
