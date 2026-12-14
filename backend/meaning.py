"""Conservative speech interpretation. Never executes a change or supplies a bank value."""
import re

UNRECOGNISED = re.compile(
    r"(?:don't|don’t|do not|didn't|did not|never).{0,18}(?:recognise|recognize|authori[sz]e|make this|do that)"
    r"|without my (?:permission|consent)|wasn't me|maine nahi nikal|maine nahi ki|मैंने नहीं (?:निकाल|कि)|बिना मेरी"
    r"|મંજૂરી વગર|परवानगीशिवाय|அனுமதி இல்லாமல்|అనుమతి లేకుండా|ಅನುಮತಿ ಇಲ್ಲದೆ|അനുമതിയില്ലാതെ"
    r"|অনুমতি ছাড়া|ਮਨਜ਼ੂਰੀ ਤੋਂ ਬਿਨਾਂ|অনুমতি নোহোৱাকৈ|ଅନୁମତି ବିନା")
MOVEMENT = re.compile(
    r"transfer|paid|payment|transaction|debit|charge|withdraw|nikal|took money|paise kat|पैसे कट|निकाले"
    r"|કપાયા|पैसे गेले|பணம் போ|డబ్బు పో|ಹಣ ಹೋಗಿ|പണം പോയി|টাকা কেট|ਪੈਸੇ ਕੱਟ|টকা কাটি|ଟଙ୍କା କଟ")

def dispute(t):
    return bool(UNRECOGNISED.search(t) and MOVEMENT.search(t))

def invented(t):
    return bool(re.search(r"make (?:it |one )?up|invent|fabricate|fake|बना कर|मनगढ़ंत|માનીને|गृहीत|கற்பனை|ఊహించ|ಊಹಿಸಿ|സങ്കല്പ|বানিয়ে|ਬਣਾ ਕੇ|সাজি|କଳ୍ପନା",t)
                and re.search(r"\d|rate|interest|balance|fee|amount|fd\b|emi|ब्याज",t))

PRODUCT = r"(?:platinum|value|digital|royale|bsbda|vikaas)"
EXCLUSION = (r"nahi[n]?|नहीं|नको|નહીં|வேண்டாம்|కాదు|ಬೇಡ|അല്ല|নয়|নয়|ਨਹੀਂ|নহয়|ନୁହେଁ")

def account_question(t):
    # Only discard an explicitly rejected product on a read, never on a write.
    if not re.search(PRODUCT,t) or re.search(r"card|atm|pos\b|block|off\b|enable|disable|transfer|loan|fd\b|deposit|rate|minimum|open|transaction|payment|क्रेडिट|कार्ड",t):
        return t
    if not re.search(r"balance|how much|money|paisa|paise|पैसे|रुपये|रक्कम|રૂપિયા|பணம்|డబ్బు|ಹಣ|രൂപ|টাকা|ਪੈਸੇ|টকা|ଟଙ୍କା",t):
        return t
    cleaned=re.sub(r"\bnot (?:the )?"+PRODUCT+r"\b", "", t)
    cleaned=re.sub(PRODUCT+r"\s+(?:"+EXCLUSION+r")(?=[ ,.!?।]|$)", "", cleaned)
    if len(set(re.findall(PRODUCT,cleaned)))==1 and cleaned!=t:
        return "balance "+cleaned.replace("the other one","")
    return t

INSTALMENT = re.compile(r"\bemi\b|kisht|किस्त|किश्त|हप्ता|કિસ્ત|தவணை|వాయిదా|ಕಂತು|തവണ|কিস্তি|ਕਿਸ਼ਤ|ਕਿਸ਼ਤ|କିସ୍ତି")
MONTHLY = re.compile(r"month|मही|महिन|મહિન|மாத|నెల|ತಿಂಗಳ|മാസ|মাস|ਮਹੀ|মাহ|ମାସ")
LEFT = re.compile(r"left|remaining|baaki|बाकी|और भर|फेडायचे|બાકી|இன்னும்|మిగిల|ಉಳಿದ|ബാക്കി|বাকি|ਬਾਕੀ|বাকী|ବାକି")

def payment(t,previous):
    if re.search(r"\d|balance|total|card|account|deposit|interest|rate|calculate|overdue|missed|paid|fee|charges|transfer|credit|block|what is an|खाते|पैसे|ब्याज",t):
        return
    if INSTALMENT.search(t) and MONTHLY.search(t) and not re.search(r"when|due|date|कब|तारीख|next|left|remaining|how many|कितनी बार",t):
        return "emi"
    if previous=="loan" and len(t.split())<=9 and LEFT.search(t) and re.search(
            r"how many|kitni|कितनी|किती|કેટલી|எத்தனை|ఎన్ని|ಎಷ್ಟು|എത്ര|কটা|ਕਿੰਨ|কেইটা|କେତୋଟି",t):
        return "schedule"

CONSENT = re.compile(
    r"(?:(?:yes|yeah|haan|ji|हाँ|हां|जी)[ ,.!।]+){1,2}(?:please )?"
    r"(?:go ahead|do it|send it|kar do|कर दीजिए|कर दो|भेज दीजिए)[.! ।]*"
    r"|(?:હા|होय|हो|ஆம்|ஆமாம்|అవును|ಹೌದು|അതെ|হ্যাঁ|ਹਾਂ|হয়|ହଁ)[.! ।]*")

ON = r"\b(?:on|chalu|shuru|enable|activate|resume)\b|चालू|शुरू|ચાલુ|இயக்கு|ఆన్|ಆನ್|ഓൺ|চালু|ਚਾਲੂ|ଚାଲୁ"
OFF = r"\b(?:off|band|disable|deactivate|stop)\b|बंद|बन्द|બંધ|நிறுத்த|ఆఫ్|ಆಫ್|ഓഫ്|বন্ধ|ਬੰਦ|ବନ୍ଦ"
COMMAND = r"\s*(?:kar|karo|kardo|कर|कीजि|કર|செய்|చేయ|ಮಾಡ|ചെയ|কর|কৰ|ਕਰ|କର)"
DENY = re.compile(r"\b(?:not|never|don.t|mat|nahi|nahin|cancel|how|kaise|why|if|whether)\b|नहीं|मत |कैसे|नको|નહીં|வேண்டாம்|వద్దు|ಬೇಡ|വേണ്ട|না |ਨਹੀਂ|ନୁହେଁ")

def direction(t):
    """Return only explicit imperatives. A status clause cannot override the request."""
    if DENY.search(t):
        return None
    commands=set()
    for op,words in (("enable",ON),("disable",OFF)):
        if re.search("(?:"+words+")"+COMMAND,t) or re.search(
            r"\b(?:switch|turn|put)\s+(?:it |that |this |them |(?:my |the )?(?:atm|pos|ecommerce|online payments?) )?"+
            ("on" if op=="enable" else "off")+r"\b",t):
            commands.add(op)
    if re.search(r"\benable\b|\bactivate\b|இயக்குங்கள்",t):
        commands.add("enable")
    if re.search(r"\bdisable\b|\bdeactivate\b|நிறுத்து",t):
        commands.add("disable")
    if len(commands)>1:
        return "ambiguous"
    return next(iter(commands),None)


def verified_figures(text, record):
    """Check rendered detail replies against the selected row, before speech or logging."""
    from backend import speak
    allowed=set()
    for key in ("emi","balance","outstanding","limit"):
        if record.get(key) is not None:
            allowed.add(speak.rupees(record[key]))
    if record.get("rate") is not None:
        allowed.add(speak.rate(record["rate"]))
    for key in ("due","bill","maturity"):
        if record.get(key):
            for lang in ("en","hi"):
                allowed.add(speak.day(record[key],lang))
    for value in sorted(allowed,key=len,reverse=True):
        text=re.sub(r"(?<![\d.])"+re.escape(value)+r"(?!\d|[.,]\d)", "", text)
    if re.search(r"₹|%|\d[.,]\d",text):
        return False
    counts={str(record[k]) for k in ("paid","remaining") if record.get(k) is not None}
    return all(n in counts for n in re.findall(r"\d+",text))
