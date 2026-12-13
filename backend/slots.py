"""Conservative read-only slot resolution. Values always come from the paired ledger."""
import re
from backend.bank_language import WORDS

OTHER = re.compile(
    r"\b(?:neighbou?r|wife|husband|dad|mother|father|friend|colleague|sibling|brother|sister|boss|partner|padosi|dusre customer)\b"
    r"|(?:dost|bhai) (?:ka|ki|ke)\b|someone else|another (?:user|customer|person)|other people|पड़ोस|पडोस|(?:दोस्त|भाई) (?:का|की|के)|पत्नी|पिता|मित्र|शेजार|माझ्या भाव|माझ्या बहिण"
    r"|મિત્ર|પાડોશ|நண்ப|அண்டை|స్నేహిత|పక్కింటి|ಗೆಳೆಯ|ಸ್ನೇಹಿತ|ನೆರೆಮನೆ|സുഹൃത്ത|അയൽ|বন্ধু|প্রতিবেশ|প্ৰতিবেশ|ਦੋਸਤ|ਗੁਆਂਢ|ସାଙ୍ଗ|ବନ୍ଧୁ",re.I)
FORECAST = re.compile(
    r"predict|forecast|will .*balance|future balance|(?:next (?:week|year|friday|monday)|tomorrow).*balance|balance.*(?:hoga|tomorrow|next week)|कल .*बैलेंस|अगले .*बैलेंस|भविष्य"
    r"|આવતા અઠવાડિ|पुढच्या आठवड|அடுத்த வார|వచ్చే వార|ಮುಂದಿನ ವಾರ|അടുത്ത ആഴ്ച|আগামী সপ্তাহ|অহা সপ্তাহ|ਅਗਲੇ ਹਫ|ଆସନ୍ତା ସପ୍ତାହ"
    r"|cibil|credit score|सिबिल|स्कोर|स्कोअर|સ્કોર|மதிப்பெண்|స్కోర్|ಸ್ಕೋರ್|സ്കോർ|স্কোর|স্ক[’']ৰ|ਸਕੋਰ|ସ୍କୋର",re.I)
SAVINGS = re.compile(r"\bsavings?\b|बचत|બચત|சேமிப்|పొదుపు|ಉಳಿತಾಯ|സേവിങ്|സേവിംഗ്|সঞ্চয়|সঞ্চয়|ਬਚਤ|ସଞ୍ଚୟ")
FUNDS = re.compile(r"amount|balance|left|available|how much|kitna|पैस|रकम|रक्कम|कितन|किती|રકમ|કેટલ|எவ்வளவு|ఎంత|ಎಷ್ಟು|എത്ര|কত|কিমান|ਕਿੰਨ|କେତେ")
DEPOSIT = re.compile(r"\bf[. ]*d\b|fixed deposit|term deposit|एफ[. ]*डी|मुदत ठेव|सावधि|એફડી|வைப்|డిపాజిట|ಠೇವಣಿ|നിക്ഷേപ|আমানত|স্থায়ী জমা|ਐੱਫਡੀ|ਐਫਡੀ|ସ୍ଥାୟୀ ଜମା")
PAYMENT = re.compile(r"\bemi[s]?\b|loan payment|repayment|instal+ment|ई[. ]*एम[. ]*आई|हप्त|किस्त|किश्त|ഹപ്ത|തവണ.{0,10}അട")
LEFT = re.compile(r"remaining|how many (?:more|are left)|left|baaki|baki|reh gay|बाकी|बची|उरल|બાકી|இன்னும்|ఇంకా ఎన్ని|ಉಳಿದ|ബാക്കി|বাকি|বাকী|ਰਹਿ ਗਈ|ਬਾਕੀ|ବାକି")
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
