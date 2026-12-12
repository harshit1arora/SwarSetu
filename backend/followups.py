"""Short elliptical questions. Match the whole turn so a new subject takes precedence."""
import re
import unicodedata

# Each locale has optional conversational framing, timing, fees, and closing words.
GRAMMAR = {
    'en': ('and|so|roughly|about|then', 'how long(?: does it (?:usually )?take)?|how many days|when (?:will|would) it arrive', 'how much(?: does it cost)?|what about (?:the )?fees|any (?:extra )?(?:fees|charge)|does it cost anything', 'usually|roughly|then|please'),
    'hi': ('और|तो|लगभग|इसके लिए', 'कितने दिन|कितना समय|कब तक|कब आएगा', 'कितना शुल्क|कितनी फीस|कोई शुल्क|कितना खर्च', 'लगेंगे|लगेगा|होगा|आएगा|बताइए'),
    'mix': ('aur|toh|roughly|iske liye|और', 'kitn[ea] din|kitna time|kab tak|कितने दिन|कब तक', 'kitna charge|koi fees?|kitna kharcha|कितना शुल्क', 'lagenge|lagega|hoga|aayega|usually|please'),
    'gu': ('અને|તો|આ માટે|આશરે', 'કેટલા દિવસ|કેટલો સમય|ક્યારે આવશે', 'કેટલી ફી|કેટલો ખર્ચ|કોઈ ચાર્જ', 'લાગશે|લાગે|છે'),
    'mr': ('आणि|मग|साधारण|त्यासाठी', 'किती दिवस|किती वेळ|कधी येईल', 'किती शुल्क|किती खर्च|काही फी', 'लागतील|लागेल|आहे|का'),
    'ta': ('சரி|அப்போ|அதற்கு|சுமார்', 'எத்தனை (?:நாள்|நாட்கள்)|எவ்வளவு நேரம்|எப்போது வரும்', 'எவ்வளவு கட்டணம்|கட்டணம் எவ்வளவு|கட்டணம் ஏதும்', 'ஆகும்|ஆகுமா|இருக்கா|தெரியுமா'),
    'te': ('మరి|అయితే|దానికి|సుమారుగా', 'ఎన్ని రోజులు|ఎంత సమయం|ఎప్పుడు వస్తుంది', 'ఎంత రుసుము|ఎంత ఖర్చు|ఛార్జీ ఎంత', 'పడుతుంది|పడతాయి|అవుతుంది|ఉంటుంది'),
    'kn': ('ಮತ್ತೆ|ಹಾಗಾದರೆ|ಅಂದಾಜು|ಅದಕ್ಕೆ', 'ಎಷ್ಟು ದಿನ|ಎಷ್ಟು ಸಮಯ|ಯಾವಾಗ ಬರುತ್ತದೆ', 'ಎಷ್ಟು ಶುಲ್ಕ|ಎಷ್ಟು ಖರ್ಚು|ಶುಲ್ಕ ಎಷ್ಟು', 'ಬೇಕಾಗುತ್ತದೆ|ಬೇಕು|ಆಗುತ್ತದೆ|ಬರುತ್ತದೆ'),
    'ml': ('അപ്പോൾ|പിന്നെ|ഏകദേശം|അതിന്', 'എത്ര ദിവസം|എത്ര സമയം|എപ്പോൾ എത്തും', 'എത്ര ഫീസ്|എത്ര രൂപ|ചെലവ് എത്ര', 'എടുക്കും|ആകും|വരും|ആണ്'),
    'bn': ('আর|তাহলে|মোটামুটি|এর জন্য', 'কত দিন|কতদিন|কত সময়|কবে আসবে', 'কত টাকা|কত ফি|কোনো চার্জ', 'লাগবে|লাগে|আছে|কি'),
    'pa': ('ਤੇ|ਫਿਰ|ਲਗਭਗ|ਇਸ ਲਈ', 'ਕਿੰਨੇ ਦਿਨ|ਕਿੰਨਾ ਸਮਾਂ|ਕਦੋਂ ਆਵੇਗਾ', 'ਕਿੰਨੀ ਫੀਸ|ਕਿੰਨਾ ਖਰਚਾ|ਕੋਈ ਫੀਸ', 'ਲੱਗਣਗੇ|ਲੱਗੇਗਾ|ਲੱਗਦੀ|ਹੈ'),
    'as': ('আৰু|তেনেহলে|প্ৰায়|ইয়াৰ বাবে', 'কিমান দিন|কিমান সময়|কেতিয়া আহিব', 'কিমান মাচুল|কিমান খৰচ|কিবা মাচুল', 'লাগিব|লাগে|আছে|নে'),
    'or': ('ଆଉ|ତାହେଲେ|ପ୍ରାୟ|ଏଥିପାଇଁ', 'କେତେ ଦିନ|କେତେ ସମୟ|କେବେ ଆସିବ', 'କେତେ ଶୁଳ୍କ|କେତେ ଖର୍ଚ୍ଚ|କିଛି ଫିସ୍', 'ଲାଗିବ|ଲାଗେ|ହେବ|ଅଛି'),
}


def detail_for(text, language):
    text = unicodedata.normalize('NFC', text)
    words = ' '.join(re.sub(r'[?,.!।…،]+', ' ', text).split())
    prefix, timing, fees, suffix = GRAMMAR[language]
    for intent, core in [('delivery', timing), ('fees', fees)]:
        pattern = rf'(?:(?:{prefix}) )*(?:{core})(?: (?:{suffix}))*'
        if re.fullmatch(unicodedata.normalize('NFC', pattern), words):
            return intent
    return None

# Short questions whose referent must come from the preceding turn.
# Columns: repeat, available amount, latest entry, one card, PIN reset.
ACCOUNT_QUESTIONS = {
    'en': ('(?:could you )?(?:say that again|repeat that)', 'how much is available|how much is left', 'which was the (?:last|latest) one|just the latest one', 'what about|and the one ending in', 'where (?:can|do) i reset it'),
    'hi': ('(?:ज़रा )?फिर से बताइए', 'कितना बचा है', 'सबसे हाल वाला कौन सा था|आखिरी वाला कौन सा था', 'और|जिसके आखिर में', 'इसे कहाँ बदलूँ'),
    'mix': ('(?:ek baar )?phir (?:bata do|batana)|एक बार फिर बता दो', 'kitna bacha hai', 'last wala kaunsa tha', 'aur|ending in', '(?:isko|usse|usko) (?:kahan|kidhar) reset (?:karun|karoon|karna hai|karan|karte hain)|(?:isko|usko) reset (?:kidhar|kahan) (?:karun|karte hain)'),
    'gu': ('ફરી (?:એક વાર )?કહેશો', 'કેટલું બાકી છે', 'છેલ્લું કયું હતું', 'અને', 'તે ક્યાં બદલવું'),
    'mr': ('पुन्हा (?:एकदा )?सांगाल का', 'किती शिल्लक आहे', 'शेवटचा कोणता होता', 'आणि', 'तो कुठे बदलू'),
    'ta': ('மறுபடியும் சொல்ல முடியுமா', 'எவ்வளவு மீதம் உள்ளது', 'கடைசியாக எது நடந்தது', 'அப்படியானால்', 'அதை எங்கே மாற்றலாம்'),
    'te': ('మరోసారి చెబుతారా', 'ఎంత మిగిలింది', 'చివరిది ఏది', 'మరి', 'దాన్ని ఎక్కడ మార్చాలి'),
    'kn': ('ಇನ್ನೊಮ್ಮೆ ಹೇಳುತ್ತೀರಾ', 'ಎಷ್ಟು ಉಳಿದಿದೆ', 'ಕೊನೆಯದು ಯಾವುದು', 'ಮತ್ತೆ', 'ಅದನ್ನು ಎಲ್ಲಿ ಬದಲಾಯಿಸಲಿ'),
    'ml': ('ഒന്നുകൂടി പറയാമോ', 'എത്ര ബാക്കിയുണ്ട്', 'അവസാനത്തേത് ഏതാണ്', 'അപ്പോൾ', 'അത് എവിടെ മാറ്റാം'),
    'bn': ('আরেকবার বলবেন', 'কত বাকি আছে', 'শেষেরটা কোনটা ছিল', 'আর', 'সেটা কোথায় বদলাব'),
    'pa': ('ਇੱਕ ਵਾਰ ਫਿਰ ਦੱਸੋ', 'ਕਿੰਨਾ ਬਚਿਆ ਹੈ', 'ਆਖਰੀ ਵਾਲਾ ਕਿਹੜਾ ਸੀ', 'ਤੇ', 'ਇਹ ਕਿੱਥੇ ਬਦਲਾਂ'),
    'as': ('আকৌ এবাৰ ক[’\x27]?বনে', 'কিমান বাকী আছে', 'শেষৰটো কোনটো আছিল', 'আৰু', 'সেইটো ক’ত সলনি কৰিম'),
    'or': ('ଆଉ ଥରେ କହିବେ', 'କେତେ ବାକି ଅଛି', 'ଶେଷଟି କେଉଁଟି ଥିଲା', 'ଆଉ', 'ଏହାକୁ କେଉଁଠି ବଦଳାଇବି'),
}


def account_detail(text, lang):
    text = re.sub(r'(?<!\d)(\d),(\d{3})(?!\d)', r'\1\2', text)
    text = unicodedata.normalize('NFC', ' '.join(re.sub(r'[?,.!।…]+', ' ', text).split()))
    prefix, _, _, suffix = GRAMMAR[lang]
    repeat, balance, latest, card, pin = ACCOUNT_QUESTIONS[lang]
    for kind, phrase in [('repeat', repeat), ('get_balance', balance), ('last_transactions', latest),
                         ('card_status', rf'(?:{card}) (?P<digits>\d{{4}})'), ('pin', pin)]:
        pattern = rf'(?:(?:{prefix}) )*(?:{phrase})(?: (?:{suffix}|प्लीज़))*'
        match = re.fullmatch(unicodedata.normalize('NFC', pattern), text)
        if match:
            digits = match.groupdict().get('digits')
            return kind, ''.join(str(unicodedata.decimal(d)) for d in digits) if digits else None
    return None
