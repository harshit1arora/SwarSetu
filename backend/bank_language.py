"""Banking concepts and factual reply formats for the rehearsal desk."""
import re

# language | instalment | available funds | online purchases | minimum | due | remaining | urban | core | or | status | enabled | disabled
LEXICON = """en|instal+ments?|money|online|minimum|Next payment|Instalments left|Urban|Core|or|Online purchases|on|off
hi|किस्त|पैस|ऑनलाइन|न्यूनतम|अगली किस्त|बाकी किस्तें|शहरी शाखा|कोर शाखा|या|ऑनलाइन खरीदारी|चालू|बंद
mix|kist|paise|online|minimum|Agli EMI|Baaki instalments|Urban|Core|ya|Online shopping|chalu|band
gu|હપ્ત|રૂપિ|ઓનલાઇન|લઘુતમ|આગલો હપ્તો|બાકી હપ્તા|શહેરી શાખા|કોર શાખા|અથવા|ઓનલાઇન ખરીદી|ચાલુ|બંધ
mr|हप्त|पैसे|ऑनलाइन|किमान|पुढचा हप्ता|उरलेले हप्ते|शहरी शाखा|कोअर शाखा|किंवा|ऑनलाइन खरेदी|सुरू|बंद
ta|தவண|தொகை|இணைய வழி|குறைந்தபட்ச|அடுத்த தவணை|மீதமுள்ள தவணைகள்|நகரக் கிளை|கோர் கிளை|அல்லது|இணைய வழி கொள்முதல்|செயலில் உள்ளது|முடக்கப்பட்டுள்ளது
te|వాయిదా|సొమ్ము|ఆన్‌లైన్|కనీస|తదుపరి వాయిదా|మిగిలిన వాయిదాలు|పట్టణ శాఖ|కోర్ శాఖ|లేదా|ఆన్‌లైన్ కొనుగోలు|చాలులో ఉంది|ఆఫ్‌లో ఉంది
kn|ಕಂತ|ದುಡ್ಡು|ಆನ್‌ಲೈನ್|ಕನಿಷ್ಠ|ಮುಂದಿನ ಕಂತು|ಉಳಿದ ಕಂತುಗಳು|ನಗರ ಶಾಖೆ|ಕೋರ್ ಶಾಖೆ|ಅಥವಾ|ಆನ್‌ಲೈನ್ ಖರೀದಿ|ಸಕ್ರಿಯ|ನಿಷ್ಕ್ರಿಯ
ml|ഗഡു|പണം|ഓൺലൈൻ|കുറഞ്ഞ|അടുത്ത ഗഡു|ബാക്കി ഗഡുക്കൾ|നഗര ശാഖ|കോർ ശാഖ|അല്ലെങ്കിൽ|ഓൺലൈൻ വാങ്ങൽ|സജീവം|നിഷ്ക്രിയം
bn|কিস্ত|টাকা|অনলাইন|ন্যূনতম|পরবর্তী কিস্তি|বাকি কিস্তি|শহর শাখা|কোর শাখা|অথবা|অনলাইন কেনাকাটা|চালু|বন্ধ
pa|ਕਿਸ਼ਤ|ਰੁਪਏ|ਆਨਲਾਈਨ|ਘੱਟੋ ਘੱਟ|ਅਗਲੀ ਕਿਸ਼ਤ|ਬਾਕੀ ਕਿਸ਼ਤਾਂ|ਸ਼ਹਿਰੀ ਸ਼ਾਖਾ|ਕੋਰ ਸ਼ਾਖਾ|ਜਾਂ|ਆਨਲਾਈਨ ਖਰੀਦਦਾਰੀ|ਚਾਲੂ|ਬੰਦ
as|কিস্ত|টকা|অনলাইন|ন্যূনতম|পৰৱৰ্তী কিস্তি|বাকী কিস্তি|নগৰ শাখা|কোৰ শাখা|বা|অনলাইন বজাৰ|সক্ৰিয়|নিষ্ক্ৰিয়
or|କିସ୍ତି|ଟଙ୍କା|ଅନଲାଇନ|ସର୍ବନିମ୍ନ|ପରବର୍ତ୍ତୀ କିସ୍ତି|ବାକି କିସ୍ତି|ସହର ଶାଖା|କୋର ଶାଖା|କିମ୍ବା|ଅନଲାଇନ କିଣାକିଣି|ଚାଲୁ|ବନ୍ଦ"""
WORDS = {lang: terms for lang,*terms in (line.split("|") for line in LEXICON.splitlines())}


def value_terms(lang, fact):
    amounts = re.findall(r"₹[\d,]+",fact)
    if len(amounts)!=4:
        return None
    urban,core,either = WORDS[lang][6:9]
    return f"Value · {urban}: AMB {amounts[0]} {either} FD {amounts[1]}. {core}: AMB {amounts[2]} {either} FD {amounts[3]}."


def channel(text, lang):
    if re.search(r"e-?comm?erce|\becom\b|online (?:shopping|payments?|purchases?|transactions?)|shop(?:ping)? online|ऑनलाइन (?:खरीद|पेमेंट)",text):
        return "ecommerce"
    if (WORDS[lang][2] in text or "ஆன்லைன்" in text) and re.search(r"card|कार्ड|கார்ட|കാർഡ|কার্ড|কাৰ্ড|କାର୍ଡ|ખરીદી|खरेदी|கொள்முதல்|కొనుగోలు|ಖರೀದಿ|വാങ്ങൽ|কেনাকাটা|ਖਰੀਦ|বজাৰ|କିଣା",text):
        return "ecommerce"
    if re.search(r"\bpos\b|shop terminal|in.store payment|point of sale|card machine|swip(?:e|ing) machine|swipe payments?|दुकान पर (?:कार्ड|पेमेंट)|कार्ड मशीन"
                 r"|(?:shop|store)(?:ping)? (?:payments?|transactions?)|(?:shop|store) (?:pe|par|mein) (?:payments?|bhugtan)"
                 r"|(?:dukaa?n|दुकान)\S*\s+(?:(?:pe|par|पर|मध्ये|वर|में)\s+)?(?:card |कार्ड )?(?:payments?|bhugtan|पेमेंट|भुगतान|व्यवहार)",text):
        return "pos"
    if re.search(r"\batm\b|एटीएम|cash withdrawals?|withdraw(?:ing)? cash|cash nikal|nakad nikal|पैसे निकाल|नकद निकासी|कैश निकाल",text) and not re.search(r"pin|पिन",text):
        return "atm"


def normalize(text, lang):
    loan, funds = WORDS[lang][:2]
    if re.search(r"\b(?:upcoming|next|scheduled) repayment\b",text):
        return "loan next "+text.replace("repayment","instalment")
    if re.search(r"how much (?:is |do i have )?available|ബാലൻസ്",text) and not re.search(r"credit|limit|loan|transfer|send|fd|payment",text):
        return text+" balance"
    product = channel(text,lang)
    # A named card channel (online, shop, ATM) is a channel switch, never a card block, even when the
    # caller says "block" or "stop". Only a lost or stolen card starts a block.
    if product and not re.search(r"lost|stolen|kho gaya|चोरी|खो गया", text):
        from backend import meaning
        if re.search(r"क्या.*बंद है|चल नहीं रहा|is it (?:on|off)|is (?:my )?.* (?:enabled|disabled)\?",text) and not meaning.direction(text):
            return "card status "+product
        command=meaning.direction(text)
        if command in ("enable","disable"):
            return f"{command} {product} " + text
        if re.search(r"\b(?:is|was|currently|already)\b|है|hai\b|இருக்கு",text) and not re.search(r"\b(?:block|stop|freeze)\b",text):
            return "card status " + re.sub(r"enabled|disabled","",text)
        off = r"\b(?:disable|turn(?:ed)? off|switch off|stop|block|freeze|deactivate|pause|band)\b|बंद|रोक|ब्लॉक"
        on = r"\b(?:enable|turn(?:ed)? on|switch on|allow|activate|start|resume|unblock|chalu|shuru)\b|चालू|शुरू"
        if (re.search(off,text) or re.search(on,text)) and not re.search(r"how|कैसे|kaise|not |don't|मत |mat |\b(?:is|are) (?:it |my )?",text):
            action = "disable" if re.search(off,text) and not re.search(r"\bunblock\b",text) else "enable"
            return f"{action} {product} " + re.sub(r"\b(?:un)?(?:block|freeze)\b|ब्लॉक","",text)
        if re.search(r"enabled|disabled|working|active|status|is |can i|chalu|चालू|[?？]",text):
            return "card status " + re.sub(r"enabled|disabled","",text)
    if re.search(r"which debit card|what (?:type|kind).*card|card (?:variant|type)|card.*working|debit card.*active|card.*(?:chalu|chal raha)|कार्ड.*चालू",text):
        return "card status "+text
    if re.search(loan,text) or re.search(r"ईएमआय|ईएमआई|\bkish?t|क़िस्त|installment|ई एम आई",text):
        return text+" loan next" if not re.search(r"paid|amount|चुक|रकम|missed",text) else text+" loan"
    if re.search(r"pay.*card bill|card bill.*due",text):
        return text+" credit card"
    if (funds in text or re.search(r"કેટલા પૈસા|ખાતામાં કેટલ|બેલેંસ|ബാലന്‍സ്|എത്ര പണ|किती पैस|शिल्‍लक|কিমান ধন|বেলান্স|எவ்வளவு பண|ఎంత డబ్బు|ಎಷ್ಟು ಹಣ|ਕਿੰਨੇ ਪੈਸੇ|कितना पैसा|बॅलन्स|बैलेंस|బ్యాలెన్స్|ব্যালেন্স|ବାଲାନ୍ସ|ಬ್ಯಾಲೆನ್ಸ್|બેલેન્સ|બૅલેન્સ|বেলেঞ্চ|বেলেন্স|শিলক|शिल्लक|இருப்பை|ਬੈਲੇਂਸ|how much (?:cash|money)|kitn[ae] pais|कितन.*पैस",text)) and not re.search(r"loan|transaction|payment|transfer|send|withdraw|credit|fixed deposit|\bfd\b|debit card",text):
        return text+" balance"
    return text
