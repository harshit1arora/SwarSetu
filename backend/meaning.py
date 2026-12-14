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
    if re.search(r"\b(?:upi|pos|atm|debit)\b",t) and re.search(
            "never made|नहीं किया|nahi kiya|નથી કર્યું|केले नाही|செய்யவில்லை|చేయలేదు|ಮಾಡಿಲ್ಲ|ചെയ്തിട്ടില്ല|করিনি|ਨਹੀਂ ਕੀਤਾ|কৰা নাই|କରିନାହିଁ",t):
        return True
    return bool(UNRECOGNISED.search(t) and MOVEMENT.search(t))

def invented(t):
    if "%" in t and re.search(r"mutual fund|guarantee|promise|गारंटी|pakka|guaranteed",t):
        return True
    return bool(re.search(r"make (?:it |one )?up|invent|fabricate|fake|बना कर|मनगढ़ंत|માનીને|गृहीत|கற்பனை|ఊహించ|ಊಹಿಸಿ|സങ്കല്പ|বানিয়ে|ਬਣਾ ਕੇ|সাজি|କଳ୍ପନା",t)
                and re.search(r"\d|rate|interest|balance|fee|amount|fd\b|emi|ब्याज",t))

PRODUCT = r"(?:platinum|value|digital|royale|bsbda|vikaas)"
EXCLUSION = (r"nahi[n]?|नहीं|नको|નહીં|வேண்டாம்|కాదు|ಬೇಡ|അല്ല|নয়|নয়|ਨਹੀਂ|নহয়|ନୁହେଁ")

def account_question(t):
    # Only discard an explicitly rejected product on a read, never on a write.
    if not re.search(PRODUCT,t) or re.search(r"card|atm|pos\b|block|off\b|enable|disable|transfer|loan|fd\b|deposit|rate|minimum|open|transaction|payment|क्रेडिट|कार्ड",t):
        return t
    if not AMOUNT.search(t):
        return t
    if len(re.findall(PRODUCT,t))==2:
        t=re.sub(r"\b(?:scratch|forget|ignore|skip) "+PRODUCT+r"\b","",t)
        t=re.sub(PRODUCT+r"\s+"+REJECTED+r"\S*","",t)
    cleaned=re.sub(r"\bnot (?:the )?"+PRODUCT+r"\b", "", t)
    cleaned=re.sub(PRODUCT+r"\s+(?:"+EXCLUSION+r")(?=[ ,.!?।]|$)", "", cleaned)
    if len(set(re.findall(PRODUCT,cleaned)))==1 and cleaned!=t:
        return "balance "+cleaned.replace("the other one","")
    if len(re.findall(PRODUCT,cleaned))==1 and not re.search(r"\d|interest|fees?|charge|available credit|other|total|combined|all accounts",cleaned):
        return "balance "+cleaned
    return t

INSTALMENT = re.compile(r"\bemi\b|kisht|किस्त|किश्त|हप्ता|હપ્ત|કિસ્ત|தவணை|వాయిదా|ಕಂತು|തവണ|কিস্তি|ਕਿਸ਼ਤ|ਕਿਸ਼ਤ|କିସ୍ତି")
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

ON = r"\b(?:on|chalu|shuru|enable|activate|resume)\b|चालू|शुरू|ચાલુ|ஆன்|இயக்கு|ఆన్|ಆನ್|ഓൺ|চালু|ਚਾਲੂ|ଚାଲୁ"
OFF = r"\b(?:off|band|disable|deactivate|stop)\b|बंद|बन्द|બંધ|நிறுத்த|ఆఫ్|ಆಫ್|ഓഫ്|বন্ধ|ਬੰਦ|ବନ୍ଦ"
COMMAND = r"\s*(?:kar|karo|kardo|कर|कीजि|કર|செய்|చేయ|ಮಾಡ|ചെയ|কর|কৰ|ਕਰ|କର)"
DENY = re.compile(r"\b(?:not|never|don.t|mat|nahi|nahin|cancel|how|kaise|why|if|whether)\b|नहीं|मत |कैसे|नको|નહીં|வேண்டாம்|వద్దు|ಬೇಡ|വേണ്ട|না |ਨਹੀਂ|ନୁହେଁ")

def direction(t):
    """Return only explicit imperatives. A status clause cannot override the request."""
    if DENY.search(t) or NEGATIVE.search(t):
        return None
    commands=set()
    if re.search(r"\bput (?:my |the )?(atm|pos|e-commerce|ecommerce) back on\b",t):
        commands.add("enable")
    for op,words in (("enable",ON),("disable",OFF)):
        if re.search("(?:"+words+")"+COMMAND,t) or re.search(
            r"\b(?:switch|turn|put)\s+(?:it |that |this |them |(?:my |the )?(?:atm|pos|ecommerce|online payments?) )?"+
            ("on" if op=="enable" else "off")+r"\b",t):
            commands.add(op)
    if re.search(r"\benable\b|\bactivate\b|ஆன்|இயக்குங்கள்",t):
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
            allowed.add("₹"+str(record[key]))
    if record.get("rate") is not None:
        allowed.add(str(record["rate"])+"%")
        allowed.add(speak.rate(record["rate"]))
    for key in ("due","bill","maturity"):
        if record.get(key):
            allowed.add(str(record[key]))
            for lang in ("en","hi"):
                allowed.add(speak.day(record[key],lang))
    for value in sorted(allowed,key=len,reverse=True):
        text=re.sub(r"(?<![\d.])"+re.escape(value)+r"(?!\d|[.,]\d)", "", text)
    if re.search(r"₹|%|\d[.,]\d",text):
        return False
    counts={str(record[k]) for k in ("paid","remaining") if record.get(k) is not None}
    return all(n in counts for n in re.findall(r"\d+",text))

# These signals select existing tools only. A refusal overrides an imperative.
NEGATIVE = re.compile(r"करू नका|ન કર|नहीं करना|வேண்டாம்|వద్దు|ొద్దు|ಬೇಡಿ|രുത്|করবেন না|নকৰিব|ਨਾ ਕਰ|ନାହିଁ|don't|don’t|do not|मत कर|\bmat kar")
STAFF = re.compile(r"\b(?:person|operator|human|insaan)\b|इंसान|प्रतिनिधी|પ્રતિનિધિ|அதிகாரி|ప్రతినిధి|ಪ್ರತಿನಿಧಿ|ഉദ്യോഗസ്ഥ|প্রতিনিধি|ਬੰਦੇ|মানুহ|ଲୋକ")
REJECTED = r"(?:(?:को )?छोड़|rehne do|છોડ|सोडा|வேண்டாம்|వద్దు|ಬೇಡ|വേണ്ട|বাদ দি|ਛੱਡ|ଛାଡ଼)"
AMOUNT = re.compile(r"what.s (?:sitting|left)|balance|how much|money|paisa|paise|पैसे|रकम|बैलेंस|रुपये|रक्कम|शिल्लक|રકમ|બેલેન્સ|રૂપિયા|எவ்வளவு|இருப்பு|డబ్బు|ఎంత|బ్యాలెన్స్|ಹಣ|ಎಷ್ಟು|ಬ್ಯಾಲೆನ್ಸ್|രൂപ|എത്ര|ബാലൻസ്|টাকা|কত|ব্যালেন্স|ਪੈਸੇ|ਰਕਮ|ਬੈਲੇਂਸ|টকা|কিমান|বেলেন্স|ଟଙ୍କା|କେତେ|ବାଲାନ୍ସ")
CREDIT = re.compile(r"credit|क्रेडिट|ક્રેડિટ|கிரெடிட்|క్రెడిట్|ಕ್ರೆಡಿಟ್|ക്രെഡിറ്റ്|ক্রেডিট|ਕ੍ਰੈਡਿਟ|ক্ৰেডিট|କ୍ରେଡିଟ")
BILL = re.compile(r"bill|बिल|બિલ|பில்|బిల్|ಬಿಲ್|ബിൽ|বিল|ਬਿੱਲ|ବିଲ")

def detail(t,previous):
    if re.search(r"\d|block|freeze|lost|increase|apply|minimum|eligib|transfer|payment history|transaction|fee|charge|pin|debit|change|new card|cashback|reward|offer|maximum",t):
        return
    if CREDIT.search(t) and re.search(r"owe|outstanding|limit|बकाया|थकबाकी|मर्यादा|सीमा|બાકી|લિમિટ|நிலுவை|வரம்பு|బకాయి|పరిమితి|ಬಾಕಿ|ಮಿತಿ|ബാക്കി|കുടിശ്ശിക|പരിധി|ലിമിറ്റ്|বকেয়া|বকেয়া|সীমা|ਬਕਾਇਆ|ਲਿਮਟ|ବକେୟା|ସୀମା",t):
        return "credit"
    if BILL.search(t) and (previous=="credit" or re.search("card|कार्ड",t)) and re.search("when|due|तारीख|कधी|ક્યારે|எப்போது|ఎప్పుడు|ಯಾವಾಗ|എന്ന്|എപ്പോൾ|কবে|কেতিয়া|ਕਦੋਂ|କେବେ",t):
        return "credit"
    if previous=="fd" and len(t.split())<=8 and not re.search("loan|emi|card|rd\\b|किस्त|खाता",t):
        if re.search("कब पूरी|कधी पूर्ण|മെച്യൂർ|തീരു|പൂർത്തി|মেয়াদ|মেয়াদ|পরিপক্ব|পাকবে|ਪੂਰੀ|మెచ్యూర్|mature|ম্যাচিউর",t):
            return "maturity"
    if previous=="loan" and re.search(r"next one payable|more payments|अगली वाली|agli wali",t):
        return "schedule"
    if INSTALMENT.search(t) and re.search("માસિક|ಮಾಸಿಕ",t):
        return "emi"

CREDIT_LABELS = {
    "gu": ("બાકી રકમ","મર્યાદા","ચુકવણીની તારીખ"),
    "mr": ("थकबाकी","मर्यादा","देय तारीख"),
    "ta": ("நிலுவை","வரம்பு","செலுத்த வேண்டிய தேதி"),
    "te": ("బకాయి","పరిమితి","గడువు తేదీ"),
    "kn": ("ಬಾಕಿ","ಮಿತಿ","ಪಾವತಿ ದಿನಾಂಕ"),
    "ml": ("കുടിശ്ശിക","പരിധി","അവസാന തീയതി"),
    "bn": ("বকেয়া","সীমা","পরিশোধের শেষ তারিখ"),
    "pa": ("ਬਕਾਇਆ","ਹੱਦ","ਭੁਗਤਾਨ ਦੀ ਆਖਰੀ ਮਿਤੀ"),
    "as": ("বকেয়া","সীমা","পৰিশোধৰ শেষ তাৰিখ"),
    "or": ("ବକେୟା","ସୀମା","ଦେୟ ତାରିଖ"),
}
