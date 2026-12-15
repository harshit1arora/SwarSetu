"""Only explicit language requests change the caller's selected locale."""
import re
import unicodedata

# language aliases, scam warning, recap heading, balance, transactions, fraud
COPY = {
"en":("english|अंग्रेजी|अंग्रेज़ी|angrezi","Never share an OTP, PIN or password. Avoid unknown links. Contact your bank through its official app.","Call summary","Balance","Transactions","Fraud warning"),
"hi":("hindi|हिंदी|हिन्दी","ओटीपी, पिन या पासवर्ड कभी साझा न करें। अनजान लिंक न खोलें। बैंक के आधिकारिक ऐप से संपर्क करें।","कॉल का सार","शेष राशि","लेनदेन","धोखाधड़ी की चेतावनी"),
"mix":("hinglish|हिंग्लिश","OTP, PIN ya password share mat kijiye. Unknown link mat kholiye. Bank ke official app se contact kijiye.","Call ka summary","Balance","Transactions","Fraud warning"),
"gu":("gujarati|ગુજરાતી","OTP, પિન કે પાસવર્ડ આપશો નહીં. અજાણી લિંક ખોલશો નહીં. બેંકની અધિકૃત એપથી સંપર્ક કરો.","કૉલનો સાર","શેષ રકમ","વ્યવહારો","છેતરપિંડીની ચેતવણી"),
"mr":("marathi|मराठी","ओटीपी, पिन किंवा पासवर्ड सांगू नका. अनोळखी लिंक उघडू नका. बँकेच्या अधिकृत अ‍ॅपद्वारे संपर्क करा.","कॉलचा सारांश","शिल्लक","व्यवहार","फसवणुकीचा इशारा"),
"ta":("tamil|தமிழ்|தமிழில்","OTP, பின் அல்லது கடவுச்சொல்லைப் பகிராதீர்கள். தெரியாத இணைப்பைத் திறக்காதீர்கள். வங்கியின் அதிகாரப்பூர்வ செயலி மூலம் தொடர்பு கொள்ளுங்கள்.","அழைப்புச் சுருக்கம்","இருப்பு","பரிவர்த்தனைகள்","மோசடி எச்சரிக்கை"),
"te":("telugu|తెలుగు","OTP, పిన్ లేదా పాస్‌వర్డ్ చెప్పకండి. తెలియని లింకులు తెరవకండి. బ్యాంకు అధికారిక యాప్ ద్వారా సంప్రదించండి.","కాల్ సారాంశం","నిల్వ","లావాదేవీలు","మోసం హెచ్చరిక"),
"kn":("kannada|ಕನ್ನಡ","OTP, ಪಿನ್ ಅಥವಾ ಪಾಸ್‌ವರ್ಡ್ ಹಂಚಿಕೊಳ್ಳಬೇಡಿ. ಅಪರಿಚಿತ ಲಿಂಕ್ ತೆರೆಯಬೇಡಿ. ಬ್ಯಾಂಕಿನ ಅಧಿಕೃತ ಆ್ಯಪ್ ಮೂಲಕ ಸಂಪರ್ಕಿಸಿ.","ಕರೆಯ ಸಾರಾಂಶ","ಶಿಲ್ಕು","ವಹಿವಾಟುಗಳು","ವಂಚನೆ ಎಚ್ಚರಿಕೆ"),
"ml":("malayalam|മലയാളം|മലയാളത്തിൽ","OTP, പിൻ, പാസ്‌വേഡ് എന്നിവ പങ്കിടരുത്. അപരിചിത ലിങ്കുകൾ തുറക്കരുത്. ബാങ്കിന്റെ ഔദ്യോഗിക ആപ്പ് വഴി ബന്ധപ്പെടുക.","കോളിന്റെ സംഗ്രഹം","ബാക്കി തുക","ഇടപാടുകൾ","തട്ടിപ്പ് മുന്നറിയിപ്പ്"),
"bn":("bengali|bangla|বাংলা","OTP, পিন বা পাসওয়ার্ড দেবেন না। অপরিচিত লিংক খুলবেন না। ব্যাংকের অফিসিয়াল অ্যাপ দিয়ে যোগাযোগ করুন।","কলের সারাংশ","ব্যালেন্স","লেনদেন","প্রতারণার সতর্কতা"),
"pa":("punjabi|ਪੰਜਾਬੀ","OTP, ਪਿਨ ਜਾਂ ਪਾਸਵਰਡ ਨਾ ਦਿਓ। ਅਣਜਾਣ ਲਿੰਕ ਨਾ ਖੋਲ੍ਹੋ। ਬੈਂਕ ਦੀ ਅਧਿਕਾਰਤ ਐਪ ਰਾਹੀਂ ਸੰਪਰਕ ਕਰੋ।","ਕਾਲ ਦਾ ਸਾਰ","ਬਕਾਇਆ","ਲੈਣ-ਦੇਣ","ਧੋਖਾਧੜੀ ਦੀ ਚੇਤਾਵਨੀ"),
"as":("assamese|অসমীয়া|অসমীয়া","OTP, পিন বা পাছৱৰ্ড নিদিব। অচিনাকি লিংক নুখুলিব। বেংকৰ আনুষ্ঠানিক এপৰ জৰিয়তে যোগাযোগ কৰক।","কলৰ সাৰাংশ","জমা ধন","লেনদেন","প্ৰৱঞ্চনাৰ সতৰ্কবাণী"),
"or":("odia|oriya|ଓଡ଼ିଆ|ଓଡିଆ","OTP, ପିନ୍ କିମ୍ବା ପାସୱାର୍ଡ ଦିଅନ୍ତୁ ନାହିଁ। ଅଜଣା ଲିଙ୍କ ଖୋଲନ୍ତୁ ନାହିଁ। ବ୍ୟାଙ୍କର ଅଧିକୃତ ଆପ୍ ଦ୍ୱାରା ଯୋଗାଯୋଗ କରନ୍ତୁ।","କଲ୍ ସାରାଂଶ","ଜମା ରାଶି","କାରବାର","ଠକେଇ ସତର୍କତା")
}

def normalize(text):
    return unicodedata.normalize("NFKC",re.sub("[\u200b-\u200f\ufeff]","",text)).casefold().strip()


def switch(text):
    text=normalize(text).strip(" .!?।")
    # A greeting before the request ("नमस्ते, मुझे हिंदी में बात करनी है") does not hide it.
    text=re.sub(r"^(?:hi|hello|namaste|namaskar|नमस्ते|नमस्कार|हैलो)[,.!। ]+","",text)
    text=re.sub(r"^(?:mujhe|मुझे|मला|i want to|i'd like to) (.+?) (?:mein|में|मध्ये|in) (?:baat karni hai|बात करनी है|बात करना है|बोलायचे आहे|talk|speak)$",r"\1",text)
    text=re.sub(r"^(?:i want to|i'd like to|i would like to|can we|let's|please) (?:talk|speak|continue|chat) in (.+)$",r"\1",text)
    text=re.sub(r"^(?:मला )?(\S+?)(?:त| मध्ये) (?:बोलायचे|बोलायचं|बोला) (?:आहे|ना)?$",r"\1",text)  # "मला मराठीत बोलायचे आहे"
    for code,(aliases,*_) in COPY.items():
        if re.fullmatch(r"(?:(?:please )?(?:switch to|speak|continue in|speak in|reply in|answer in|अब) )?(?:"+normalize(aliases)+r")(?: ?(?:please|mein bolo|me baat karo|में बोलिए|में बोलो|में बात करें|માં બોલો|त बोला|பேசுங்கள்|లో మాట్లాడండి|ದಲ್ಲಿ ಮಾತನಾಡಿ|സംസാരിക്കൂ|য় বলুন| ਵਿੱਚ ਬੋਲੋ|ত কওক|ରେ କୁହନ୍ତୁ))?",text):
            return code
    return None


def fraud(text):
    q=normalize(text)
    return bool(re.search(r"anydesk|teamviewer|remote access|screen shar|share (?:my |your )?screen|स्क्रीन शेयर|स्क्रीन साझा|scan.*qr.*receive|collect request.*refund|upi pin.*(?:refund|receive)|refund.*upi pin",q)
        or (re.search(r"o[. -]?t[. -]?p|ओटीपी|ઓટીપી|ওটিপি|ఓటీపీ|ಒಟಿಪಿ|ਓਟੀਪੀ|ഒടിപി|ஓடிபி|ଓଟିପି|password|पासवर्ड|kyc|केवाईसी|mpin|cvv",q)
            and re.search(r"whatsapp|caller|stranger|requesting|asked for|maang|पूछ|પૂછ|विचारत|கேட்க|అడిగ|ಕೇಳಿ|ചോദി|চাইছে|ਪੁੱਛ|খুজি|ମାଗୁ|courier|link|https?://|scam|fraud|share|asked me|asking for|maang|मांग|माँग|लिंक|લિંક|இணைப்பு|లింక|ಲಿಂಕ್|ലിങ്ക|লিংক|ਲਿੰਕ|ଲିଙ୍କ",q)))


def recap(decisions,lang,languages):
    _,_,heading,balance,tx,risk=COPY[lang]
    from backend.slots import LABELS
    names={"balance":balance,"get_balance":balance,"transactions":tx,"last_transactions":tx,
           "loan":LABELS[lang][0],"fd":LABELS[lang][1],"fraud_warning":risk}
    p=languages[lang]
    names.update(card=p["cardApproval"],card_status=p["cardApproval"],approval=p["ui"]["review"],
                 approve=p["ui"]["receipt"],decline=p["ui"]["same"])
    topics=list(dict.fromkeys(names[d["intent"]] for d in reversed(decisions) if d["intent"] in names))
    return {"title":heading,"topics":topics} if topics else None


# Match whole utterances so quoted words and unfinished requests stay in the call.
FAREWELL = {
    "en": "Thank you for calling SwarSetu. Goodbye!",
    "hi": "स्वरसेतु को कॉल करने के लिए धन्यवाद। आपका दिन शुभ हो। नमस्ते!",
    "mix": "SwarSetu ko call karne ke liye shukriya. Aapka din achha rahe. Bye!",
    "gu": "સ્વરસેતુને કૉલ કરવા બદલ આભાર. આવજો!",
    "mr": "स्वरसेतूला कॉल केल्याबद्दल धन्यवाद. पुन्हा भेटूया!",
    "ta": "ஸ்வர்சேதுவை அழைத்ததற்கு நன்றி. வணக்கம்!",
    "te": "స్వరసేతుకు కాల్ చేసినందుకు ధన్యవాదాలు. మళ్లీ కలుద్దాం!",
    "kn": "ಸ್ವರಸೇತುಗೆ ಕರೆ ಮಾಡಿದ್ದಕ್ಕೆ ಧನ್ಯವಾದಗಳು. ಮತ್ತೆ ಸಿಗೋಣ!",
    "ml": "സ്വരസേതുവിൽ വിളിച്ചതിന് നന്ദി. വീണ്ടും കാണാം!",
    "bn": "স্বরসেতুতে ফোন করার জন্য ধন্যবাদ। ভালো থাকবেন!",
    "pa": "ਸਵਰਸੇਤੂ ਨੂੰ ਕਾਲ ਕਰਨ ਲਈ ਧੰਨਵਾਦ। ਸਤਿ ਸ੍ਰੀ ਅਕਾਲ!",
    "as": "স্বৰসেতুলৈ ফোন কৰাৰ বাবে ধন্যবাদ। ভাল থাকিব!",
    "or": "ସ୍ୱରସେତୁକୁ କଲ୍ କରିଥିବାରୁ ଧନ୍ୟବାଦ। ନମସ୍କାର!"
}


def farewell(text):
    words = re.sub(r"[,.!?।…\s]+", " ", text.casefold()).strip()
    return bool(re.fullmatch(
        r"(?:(?:ok|okay|thanks|thank you|shukriya|धन्यवाद|ठीक है|शुक्रिया|please) )*"
        r"(?:good ?bye|bye(?: bye)?|hang up|(?:end|disconnect) (?:the |this |my )?call|"
        r"alvida|अलविदा|गुड ?बाय|बाय(?: बाय)?|कॉल (?:बंद|कट|खत्म) कर (?:दो|दीजिए)|"
        r"call (?:band|cut|end) kar do|આવજો|पुन्हा भेटूया|போய் வருகிறேன்|వీడ్కోలు|"
        r"ವಿದಾಯ|വിട|বিদায়|ਅਲਵਿਦਾ|বিদায়|ବିଦାୟ)(?: please| thanks| thank you)?", words))
