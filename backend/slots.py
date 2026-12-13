"""Conservative read-only slot resolution. Values always come from the paired ledger."""
import re
from backend.bank_language import WORDS

OTHER = re.compile(
    r"\b(?:mom|mum|son|child|roommate|spouse|supervisor|client|tenant|grandpa|grandma|coworker|co-worker|cousin|aunt|uncle|parents?|daughter)\b"
    r"|(?:papa|mummy|maa|mama|chacha) (?:ka|ki|ke)\b|माँ|मां का|मम्मी|पापा|माता|बेटे|बेटी|आईचे|वडिल|भाऊ|मामा|भाभी|भैया का"
    r"|માતા|પિતાના|મમ્મી|ભાઈના|தாயின்|அம்மா|அப்பா|தம்பி|அண்ண|అమ్మ|నాన్న|అన్నయ్య|ಅಮ್ಮ|ಅಪ್ಪ|ತಂದೆ|ತಾಯಿ|അമ്മ|അച്ഛ|അനിയ"
    r"|মায়ের|মায়ের|বাবার|ভাইয়ের|মাৰ |দেউতাৰ|মোৰ ভাই|ਮਾਂ|ਪਿਤਾ|ਭਰਾ|ମାଆ|ମାଙ୍କ|ବାପା|ଭାଇ|behen|बहन|बहिण|आईच्या|બહેન|அக்கா|తమ్ముడి|అక్క|ಅಕ್ಕ|ചേച്ചി|দিদি|ਭੈਣ|বাইদেউ|ଭଉଣୀ"
    r"|\b(?:neighbou?r|wife|husband|dad|mother|father|friend|colleague|sibling|brother|sister|boss|partner|padosi|dusre customer)\b"
    r"|(?:dost|bhai) (?:ka|ki|ke)\b|someone else|another (?:user|customer|person)|other people|पड़ोस|पडोस|(?:दोस्त|भाई) (?:का|की|के)|पत्नी|पिता|मित्र|शेजार|माझ्या भाव|माझ्या बहिण"
    r"|મિત્ર|પાડોશ|நண்ப|அண்டை|స్నేహిత|పక్కింటి|ಗೆಳೆಯ|ಸ್ನೇಹಿತ|ನೆರೆಮನೆ|സുഹൃത്ത|അയൽ|বন্ধু|প্রতিবেশ|প্ৰতিবেশ|ਦੋਸਤ|ਗੁਆਂਢ|ସାଙ୍ଗ|ବନ୍ଧୁ",re.I)
# A calendar reference is valid for a scheduled payment but cannot project a
# future account balance. Match both word orders without guessing a number.
BALANCE_TERM = re.compile(
    r"balance|savings|बैलेंस|बैलन्स|शिल्लक|बचत|બેલેન્સ|બચત|இருப்பு|சேமிப்|బ్యాలెన్స్|పొదుపు|ಬ್ಯಾಲೆನ್ಸ್|ಉಳಿತಾಯ"
    r"|ബാലൻസ്|സേവിങ്|ব্যালেন্স|বেলেঞ্চ|সঞ্চয়|ਬੈਲੇਂਸ|ਬਚਤ|ବାଲାନ୍ସ|ସଞ୍ଚୟ",re.I)
FUTURE_TIME = re.compile(
    r"tomorrow|next (?:month|year|week)|after (?:my )?(?:salary|payday)|कल |अगले|पुढच्या|उद्या|नंतर|राहील|કાલે|આવતા|હશે"
    r"|நாளை|அடுத்த மாத|రేపు|తర్వాత|వచ్చే నెల|ನಾಳೆ|ಮುಂದಿನ ತಿಂಗಳ|ನಂತರ|നാളെ|അടുത്ത മാസം|ശേഷം"
    r"|কাল |আগামী|কাইলৈ|অহা মাহ|কল্লে|পিছত|ਕੱਲ੍ਹ|ਅਗਲੇ|ਬਾਅਦ|କାଲି|ଆଗାମୀ|ପରେ",re.I)


def unsupported(text):
    return bool(FORECAST.search(text) or (BALANCE_TERM.search(text) and FUTURE_TIME.search(text)))


FORECAST = re.compile(
    r"next (?:quarter|summer|winter|january|december)|projected|projection|hypothetical|after payday|in (?:a|one|two|three) (?:years?|months?|weeks?)|agle (?:mahine|saal)"
    r"|(?:year|month|week)s? (?:from now|later)|estimate my|ek saal baad|(?:साल|महीने) बाद|વર્ષ પછી|वर्षानंतर|வருடம் கழித்து|ఏడాది తర్వాత|ವರ್ಷದ ನಂತರ|വർഷം കഴിഞ്ഞ്|বছর পরে|ਸਾਲ ਬਾਅਦ|বছৰ পিছত|ବର୍ଷେ ପରେ"
    r"|predict|forecast|will .*balance|future balance|(?:next (?:week|year|friday|monday)|tomorrow).*balance|balance.*(?:hoga|tomorrow|next week)|कल .*बैलेंस|अगले .*बैलेंस|भविष्य"
    r"|આવતા અઠવાડિ|पुढच्या आठवड|அடுத்த வார|వచ్చే వార|ಮುಂದಿನ ವಾರ|അടുത്ത ആഴ്ച|আগামী সপ্তাহ|অহা সপ্তাহ|ਅਗਲੇ ਹਫ|ଆସନ୍ତା ସପ୍ତାହ"
    r"|cibil|credit score|सिबिल|स्कोर|स्कोअर|સ્કોર|மதிப்பெண்|స్కోర్|ಸ್ಕೋರ್|സ്കോർ|স্কোর|স্ক[’']ৰ|ਸਕੋਰ|ସ୍କୋର",re.I)
SAVINGS = re.compile(r"\bsavings?\b|बचत|બચત|சேமிப்|పొదుపు|ಉಳಿತಾಯ|സേവിങ്|സേവിംഗ്|সঞ্চয়|সঞ্চয়|ਬਚਤ|ସଞ୍ଚୟ")
FUNDS = re.compile(r"amount|balance|left|available|how much|kitna|पैस|रकम|रक्कम|कितन|किती|રકમ|કેટલ|எவ்வளவு|ఎంత|ಎಷ್ಟು|എത്ര|কত|কিমান|ਕਿੰਨ|କେତେ")
DEPOSIT = re.compile(r"\bf[. ]*d\b|fixed deposit|term deposit|एफ[. ]*डी|मुदत ठेव|सावधि|એફડી|வைப்|డిపాజిట|ಠೇವಣಿ|നിക്ഷേപ|আমানত|স্থায়ী জমা|ਐੱਫਡੀ|ਐਫਡੀ|ସ୍ଥାୟୀ ଜମା")
PAYMENT = re.compile(r"\bemi[s]?\b|loan payment|repayment|instal+ment|ई[. ]*एम[. ]*आई|हप्त|किस्त|किश्त|ഹപ്ത|തവണ.{0,10}അട")
LEFT = re.compile(r"remaining|how many (?:more|are left)|left|baaki|baki|reh gay|बाकी|बची|उरल|બાકી|இன்னும்|ఇంకా ఎన్ని|ಉಳಿದ|ബാക്കി|বাকি|বাকী|ਰਹਿ ਗਈ|ਬਾਕੀ|ବାକି")
DUE_DATE = re.compile(
    r"\b(?:when|date|kab|kis din)\b|कब|किस दिन|तारीख|कधी|ક્યારે|તારીખ|எப்போது|தேதி|ఎప్పుడు|తేదీ|ಯಾವಾಗ|ದಿನಾಂಕ"
    r"|എപ്പോൾ|തീയതി|কবে|তারিখ|কেতিয়া|কেতিয়া|ਕਦੋਂ|ਤਾਰੀਖ|କେବେ|ତାରିଖ")
MONTH = re.compile(r"monthly|each month|per month|har mahine|हर महीने|महिना|दर महिन|દર મહિ|மாதம்|నెలకు|ತಿಂಗಳ|മാസം|মাসে|মাহে|ਮਹੀਨੇ|ମାସକୁ")
MATURITY = re.compile(r"matur|पके|पकेगी|परिपक्व|पिकेल|પાક|முதிர|ముగుస్త|ಮುಗಿ|കാലാവധി|পাকে|পূৰ|ਪੱਕ|ପୂରା")
RATE = re.compile(r"interest|percent|\brate\b|ब्याज|व्याज|વ્યાજ|வட்டி|వడ్డీ|ಬಡ್ಡಿ|പലിശ|সুদ|সুতৰ|ਵਿਆਜ|ସୁଧ")
EXCLUDE = re.compile(r"credit card|debit card|insurance|transaction|transfer|salary|\brent\b|weather|open |eligible|minimum|penalty|apply |what is an |what is a |how to|क्रेडिट कार्ड|डेबिट कार्ड|खोल|मौसम|न्यूनतम|बीमा|कार्ड|पिन|\bpin\b|block|freeze|disable|enable|cancel|withdrawal limit")
LABELS = {
 "en":("Monthly instalment","Fixed deposit","Maturity date","Interest rate"),
 "mix":("Monthly EMI","FD amount","Maturity date","Interest rate"),
 "hi":("मासिक किस्त","सावधि जमा","परिपक्वता की तारीख","ब्याज दर"),
 "gu":("માસિક હપ્તો","મુદતી થાપણ","પાકતી તારીખ","વ્યાજ દર"),
 "mr":("मासिक हप्ता","मुदत ठेव","मुदतपूर्ती तारीख","व्याजदर"),
 "ta":("மாதத் தவணை","நிரந்தர வைப்பு","முதிர்வு தேதி","வட்டி விகிதம்"),
 "te":("నెలవారీ వాయిదా","ఫిక్స్‌డ్ డిపాజిట్","మెచ్యూరిటీ తేదీ","వడ్డీ రేటు"),
 "kn":("ಮಾಸಿಕ ಕಂತು","ನಿಶ್ಚಿತ ಠೇವಣಿ","ಮುಕ್ತಾಯ ದಿನಾಂಕ","ಬಡ್ಡಿ ದರ"),
 "ml":("മാസത്തവണ","സ്ഥിര നിക്ഷേപം","കാലാവധി തീരുന്ന തീയതി","പലിശ നിരക്ക്"),
 "bn":("মাসিক কিস্তি","স্থায়ী আমানত","মেয়াদ শেষের তারিখ","সুদের হার"),
 "pa":("ਮਹੀਨੇ ਦੀ ਕਿਸ਼ਤ","ਮਿਆਦੀ ਜਮ੍ਹਾਂ","ਮਿਆਦ ਦੀ ਮਿਤੀ","ਵਿਆਜ ਦਰ"),
 "as":("মাহিলী কিস্তি","স্থায়ী জমা","ম্যাদ শেষৰ তাৰিখ","সুতৰ হাৰ"),
 "or":("ମାସିକ କିସ୍ତି","ସ୍ଥାୟୀ ଜମା","ପରିପକ୍ୱତା ତାରିଖ","ସୁଧ ହାର"),
}


def resolve(t,lang,previous):
    if EXCLUDE.search(t) or re.search(r"\d|total|combined|across|कुल|paid|overdue|missed|outstanding|penalt",t):
        return None
    loan=bool(PAYMENT.search(t) or re.search(WORDS[lang][0],t))
    fd=bool(DEPOSIT.search(t))
    if loan and fd:
        return "clarify"
    if SAVINGS.search(t) and FUNDS.search(t) and not (fd or loan or RATE.search(t)):
        return "balance"
    if loan and not RATE.search(t):
        if DUE_DATE.search(t):
            return "schedule"
        if MONTH.search(t) or re.search(r"emi (amount|kitn)|amount of .*emi",t):
            return "emi"
        if not re.search(r"what is emi|emi क्या|meaning|मतलब|how does|calculate|calculator",t):
            return "schedule"
    if fd or (previous=="fd" and len(t.split())<=10 and not re.search(r"loan|savings|card|लोन",t)):
        if MATURITY.search(t):
            return "maturity"
        if RATE.search(t) and (not fd or re.search(r"\bmy\b|मेरी|मेरे|existing|meri",t)):
            return "rate"
        if fd and FUNDS.search(t) and not RATE.search(t):
            return "deposit"
    if previous=="loan" and len(t.split())<=10 and not fd and not SAVINGS.search(t):
        if LEFT.search(t) and not re.search(r"days|years|money|cash|balance|रुपये|पैसे", t):
            return "schedule"
        if MONTH.search(t) and FUNDS.search(t):
            return "emi"
    return None


def render(slot,v,lang):
    emi,deposit,maturity,rate=LABELS[lang]
    fields={"emi":[("emi",emi,"₹","")],
            "deposit":[("balance",deposit,"₹","")],"maturity":[("maturity",maturity,"","")],
            "rate":[("rate",rate,"","%")]}[slot]
    if any(v.get(k) is None for k,*_ in fields):
        return None
    return ". ".join(f"{label} {prefix}{v[k]}{suffix}" for k,label,prefix,suffix in fields)+"."
