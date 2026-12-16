"""Resolve linked read-only requests without replaying prior utterances or actions."""
import json
import re
from backend import bank_language, meaning, slots

LOAN = re.compile(r"\bemis?\b|instal+ment|ईएमआई|ईएमआय|किस्त|हप्त|હપ્ત|தவண|వాయిదా|ಕಂತು|ഗഡു|কিস্ত|ਕਿਸ਼ਤ|ਕਿਸ਼ਤ|କିସ୍ତ")
FD = re.compile(r"\bfd\b|fixed deposit|एफडी|सावधि जमा|মেয়াদি আমানত|நிலையான வைப்பு|ફિક્સ્ડ ડિપોઝિટ")
MATURITY = re.compile(r"matur|परिपक्व|पूरी|मैच्योर|संपेल|પાક|முடி|ముగు|ಮುಗಿ|തീരും|শেষ|ਪੂਰੀ|ଶେଷ")
JOIN = re.compile(r"\b(?:and|plus|also|aur)\b|[,;?।]|और|आणि|અને|மற்றும்|మరియు|ಮತ್ತು|കൂടാതെ|আর|এবং|আৰু|ਅਤੇ|ଏବଂ")
SCHEDULE = re.compile(r"next|due|when|left|remaining|kab|agli|कब|अगली|बाकी|पुढ|ક્યારે|எப்போது|ఎప్పుడు|ಯಾವಾಗ|എപ്പോൾ|কবে|কেতিয়া|ਕਦੋਂ|କେବେ")
EXCLUDE = re.compile(r"\d|[₹%]|\b(?:not|no|without|transfer|pay|close|open|break|withdraw|block|cancel|change|rate|interest|new|other|someone|if|instead|sorry|actually|nahi|mat)\b|credit|balance|transaction|नहीं|मत |दर |ब्याज|ब्लॉक|बंद|रद्द|कार्ड|card|senior|premature|forecast|eligib|hypothetical")
BACK = re.compile(r"back to (?:the |my )?(?:first|previous|earlier)|earlier one|पहले वाली|पिछली बात|pehle wal|pichl[ia]|previous topic")
REPAIR = re.compile(r"\b(?:sorry|i mean|i meant|actually|scratch that|mera matlab)\b|सॉरी|मेरा मतलब")


def correct_card(t):
    """Only carry an explicit block verb across a single unambiguous self-repair."""
    pieces=REPAIR.split(t,maxsplit=1)
    if len(pieces)!=2 or meaning.NEGATIVE.search(t) or re.search(
        r"\d|\b(?:not|never|no|mat|nahi|cancel|unblock|if|how|why|status|lost)\b|नहीं|मत |रद्द|कैसे|हटाओ",t):
        return t
    initial,final=pieces
    old=re.findall(r"credit|क्रेडिट|debit|डेबिट",initial)
    new=re.findall(r"credit|क्रेडिट|debit|डेबिट",final)
    if len(old)!=1 or len(new)!=1 or REPAIR.search(final.replace("i meant","").replace("i mean","")):
        return t
    if re.search(r'\b(?:digital|value|royale|platinum|bsbda|vikaas)\b',initial) or not re.search(r"\bblock\b|ब्लॉक",t):
        return t
    if not re.search(r"\bblock\b|ब्लॉक",final):
        if not re.fullmatch(r"[ ,.-]*(?:(?:i meant|i mean) )?(?:my |the )?(?:debit|credit|क्रेडिट|डेबिट)(?: card| कार्ड)?(?: permanently| temporarily| स्थायी रूप से| अस्थायी रूप से)?[.।! ]*",final):
            return t
        final='block '+final
    return final.strip(' ,.')


# Only a count question with an instalment anchor can inherit a different topic.
COUNT = re.compile(r"how many|कितन|kitn|किती|કેટલ|எத்தனை|ఎన్ని|ಎಷ್ಟು|എത്ര|কত|কিমান|ਕਿੰਨ|କେତେ")
REMAIN = re.compile(r"left|remaining|baak|bach|बाकी|बच|उरल|शिल्लक|બાકી|மீத|మిగ|ಉಳಿದ|ബാക്കി|বাকি|বাকী|ਬਾਕੀ|ବାକି")
def previous_read(db,cid,q,previous):
    if previous not in ('loan','fd','balance','transactions','credit') or EXCLUDE.search(q):
        return None
    if FD.search(q) or LEDGER.search(q) or re.search(r"cards?|rewards?|cheques?|points?|offers?|payments? to|पॉइंट|चेक|कार्ड",q) or not (COUNT.search(q) and REMAIN.search(q)):
        return None
    if re.search(r"\b(?:days?|weeks?|months?|years?|hours?|din|mahine|saal)\b|दिन|महीन|साल|दिवस|દિવસ|நாள்|రోజు|ದಿನ|ദിവസ|দিন|ਦਿਨ|ଦିନ",q):
        return ""
    if LOAN.search(q) or (previous=="loan" and not BACK.search(q)):
        return "next emi remaining"
    rows=db.execute("SELECT detail FROM bank_event WHERE chat=? AND event='bank lookup' ORDER BY seq DESC LIMIT 8",(cid,)).fetchall()
    if not rows:
        return None
    # A count following a two-part answer refers to the instalments, not the deposit.
    if not BACK.search(q) and "loan + fd" not in rows[0][0]:
        return None
    topics=[row[0].split(' · ')[0] for row in rows]
    prior=next((topic for topic in topics if topic!=previous),None)
    return 'next emi remaining' if prior=='loan' else ''


def paired(db,owner,lang,q,describe):
    loan,fd=LOAN.search(q),FD.search(q)
    if not (loan and fd and JOIN.search(q) and MATURITY.search(q) and SCHEDULE.search(q)):
        return None
    if EXCLUDE.search(q) or meaning.NEGATIVE.search(q) or not re.search(r"\b(?:my|mera|meri|mere)\b|मेर|माझ|માર|என்|నా|ನನ್ನ|എന്റെ|আমার|মোৰ|ਮੇਰ|ମୋ",q):
        return None
    topics=['loan','fd'] if loan.start()<fd.start() else ['fd','loan']
    rows=db.execute("""SELECT d.topic,d.value FROM bank_detail d JOIN bank_pair p ON p.customer=d.customer
        WHERE p.owner=? AND d.topic IN ('loan','fd')""",(owner,)).fetchall()
    if len(rows)!=2:
        return {}
    records={k:json.loads(v) for k,v in rows}
    parts=[]
    for topic in topics:
        record=records.get(topic)
        if not record or not record.get('due' if topic=='loan' else 'maturity'):
            return {}
        if topic=='loan' and record.get('remaining') is None:
            return {}
        slot='schedule' if topic=='loan' else 'maturity'
        message=describe(topic,record,'next due' if topic=='loan' else 'maturity',slot,lang)
        if not message and topic=='loan':
            due,left=bank_language.WORDS[lang][4:6]
            message=f"{due} {record['due']}. {left} {record['remaining']}."
        elif not message:
            message=slots.render(slot,record,lang)
        if not message or not meaning.verified_figures(message,record):
            return {}
        parts.append(message)
    return dict(intent=topics[-1],topics=topics,text=' '.join(parts))

BALANCE = re.compile(r"balance|बैलेंस|बँलेन्स|शिल्लक|બેલેન્સ|இருப்பு|బ్యాలెన్స్|ಬ್ಯಾಲೆನ್ಸ್|ബാലൻസ്|ব্যালেন্স|বেলেঞ্চ|বেলেন্স|ਬੈਲੇਂਸ|ବାଲାନ୍ସ")
LEDGER = re.compile(r"transactions?|लेन[ -]?देन|व्यवहार|લેવડદેવડ|பரிவர்த்தனை|లావాదేవ|ವಹಿವಾಟ|ഇടപാട|লেনদেন|ਲੈਣ[ -]?ਦੇਣ|ନେଣଦେଣ")
ACCOUNT_ONLY = re.compile(r"(?:the |my )?(?:"+meaning.PRODUCT+r"|\d{4})(?: account| वाला| वाला खाता| wala)?[.।! ]*")


def ledger_pair(t):
    if not (BALANCE.search(t) and LEDGER.search(t) and JOIN.search(t)):
        return False
    if re.search(r"\b(?:not|no|cancel|transfer|pay|total|across|without|except|nahi|mat|instead|sorry)\b|नहीं|मत |रद्द|card|credit|कार्ड|ब्लॉक|block|freeze|disable|enable|atm",t):
        return False
    return not (meaning.NEGATIVE.search(t) or LOAN.search(t) or FD.search(t))

def remaining_reply(lang,count):
    """Keep a count follow-up to one sentence, including the unit."""
    if lang=="en":
        return f"You have {count} EMI left." if count==1 else f"You have {count} EMIs left."
    if lang=="hi":
        return f"जी, अभी {count} किस्त बाकी है।" if count==1 else f"जी, अभी {count} किस्तें बाकी हैं।"
    if lang=="mix":
        return f"Ji, abhi {count} EMI baaki hai." if count==1 else f"Ji, abhi {count} EMIs baaki hain."
    return f"{bank_language.WORDS[lang][5]} {count}."
