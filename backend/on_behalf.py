"""A product question asked for someone else ("an FD for my father") is answered, not refused.

Only another person's PERSONAL data is refused (caller_scope.third_party). Opening an FD or an account for a
relative is a product question: the agent answers from the approved KB (tenure, published rates, the senior-citizen
extra, KYC documents), says the deposit must be opened by or with that person in their own name, and offers a
transfer to the Deposits team. Nothing about the relative is looked up.
"""
import re

from backend import caller_scope, kb, speak

RELATION = (r"\b(?:father|mother|dad|daddy|mom|mum|parents?|wife|husband|son|daughter|brother|sister|grand(?:father|mother|pa|ma)"
            r"|father-in-law|mother-in-law|papa|pitaji|mummy|mammi|maa|mata|pati|patni|beta|beti|bhai|behen|dada|dadi|nana|nani)\b"
            r"|पापा|पिताजी|पिता|मम्मी|माँ|मां|माता|पति|पत्नी|बेटा|बेटी|बेटे|भाई|बहन|दादा|दादी|नाना|नानी"
            r"|बाबा|बाबां|वडील|वडिलां|आई|भाऊ|भावा|बहीण|बहिणी|मुलगा|मुला|मुलगी|मुली|बायको|नवरा|नवऱ्या|आजोबा|आजी")
PRODUCT = (r"\bfd\b|fixed deposit|\bdeposit|\brd\b|account|khata|khaata|savings|एफडी|मुदत ठेव|डिपॉझिट|खाता|खाते|बचत")
ASK = (r"open|opening|start|invest|\brate|interest|document|eligib|how|apply|kholn|kholi|khulwa|kaise|kya chahiye|karna hai|karni hai"
       r"|खोल|खुलवा|कैसे|ब्याज|दस्तावेज|कागज|उघड|कसे|व्याज|कागदपत्र|करायच|हवी आहे|पाहिजे|for my|ke liye|के लिए|साठी|on behalf")
PERSONAL = re.compile(r"balance|statement|transactions?|maturity|matur|बैलेंस|बॅलन्स|शिल्लक|लेनदेन|व्यवहार|परिपक्व|मॅच्युअर"
                      r"|\b(?:his|her|their|unka|unki|unke)\b|उनका|उनकी|उनके|त्यांच")


def on_behalf(text):
    """True for a product question asked for a relative that asks for none of their personal data."""
    t = str(text or "").casefold()
    if caller_scope.third_party(t) or PERSONAL.search(t):
        return False
    return bool(re.search(RELATION, t) and re.search(PRODUCT, t) and re.search(ASK, t))


def answer(text, lang):
    """KB-grounded FD answer for a relative, with the opening rule and a Deposits transfer offer."""
    data = kb.data()
    r, facts = data["rates"], data["facts"]
    top = r["fd"][8]  # the highest published slab (30 months 1 day to 36 months), as in kb's own rate answer
    general_eff = speak.day(_iso(r["fd_effective"]), lang if lang in ("hi", "mr") else "en")
    senior_eff = speak.day(_iso(r["fd_senior_effective"]), lang if lang in ("hi", "mr") else "en")
    account = not re.search(r"\bfd\b|fixed deposit|deposit|एफडी|मुदत ठेव|डिपॉझिट|\brd\b", text.casefold())
    l = lang if lang in ("en", "hi", "mix", "mr") else "en"
    if account:
        body = {
            "en": "An account is opened in the account holder's own name with their own KYC, so your relative needs to open it themselves, "
                  "online with video KYC or at a branch, and you can go with them. They'll need identity and address proof, such as "
                  "Aadhaar, passport, voter ID or driving licence. I can't open it or look up their details on this call.",
            "hi": "खाता उसी व्यक्ति के नाम और उनके अपने केवाईसी से खुलता है, इसलिए उन्हें खुद खाता खोलना होगा, ऑनलाइन वीडियो केवाईसी से या शाखा में, "
                  "आप उनके साथ जा सकते हैं। उन्हें पहचान और पते का प्रमाण चाहिए, जैसे आधार, पासपोर्ट, वोटर आईडी या ड्राइविंग लाइसेंस। "
                  "इस कॉल पर मैं खाता नहीं खोल सकती और उनकी जानकारी नहीं देख सकती।",
            "mix": "Account usi person ke naam aur unke apne KYC se khulta hai, isliye unhe khud kholna hoga, online video KYC se ya branch mein, "
                   "aap unke saath ja sakte hain. Unhe identity aur address proof chahiye, jaise Aadhaar, passport, voter ID ya driving licence. "
                   "Is call par main account nahi khol sakti aur unki details nahi dekh sakti.",
            "mr": "खाते त्याच व्यक्तीच्या नावाने आणि त्यांच्या स्वतःच्या केवायसीने उघडले जाते, त्यामुळे त्यांना स्वतः खाते उघडावे लागेल, ऑनलाइन व्हिडिओ केवायसीने "
                  "किंवा शाखेत, तुम्ही त्यांच्यासोबत जाऊ शकता. त्यांना ओळख आणि पत्त्याचा पुरावा लागेल, जसे आधार, पासपोर्ट, मतदार ओळखपत्र किंवा ड्रायव्हिंग लायसन्स. "
                  "या कॉलवर मी खाते उघडू शकत नाही किंवा त्यांची माहिती पाहू शकत नाही.",
        }[l]
        sources = ["SA-03", "SA-06"]
    else:
        g, s = top["general"], top["senior"]
        body = {
            "en": f"A fixed deposit is opened in the depositor's own name with their own KYC, so your relative needs to open it themselves, "
                  f"or you can go with them to a branch. From our published rates: FDs run from 7 days to 10 years, and the general rate goes up to "
                  f"{g} a year for 30 months 1 day to 36 months (effective {general_eff}). Resident senior citizens aged 60 or more get up to "
                  f"0.50% a year extra on deposits below ₹3 crore, up to {s} for the same tenure (effective {senior_eff}). They'll need identity "
                  f"and address proof, such as Aadhaar, passport, voter ID or driving licence. I can't open it or look up their details on this call.",
            "hi": f"एफडी जमाकर्ता के अपने नाम और उनके अपने केवाईसी से खुलती है, इसलिए उन्हें खुद एफडी खोलनी होगी, या आप उनके साथ शाखा जा सकते हैं। "
                  f"प्रकाशित दरों के अनुसार: एफडी 7 दिन से 10 साल तक की होती है, और सामान्य दर 30 महीने 1 दिन से 36 महीने के लिए {g} सालाना तक है "
                  f"({general_eff} से लागू)। 60 साल या उससे अधिक के निवासी वरिष्ठ नागरिकों को ₹3 करोड़ से कम की जमा पर 0.50% सालाना तक अतिरिक्त मिलता है, "
                  f"उसी अवधि के लिए {s} तक ({senior_eff} से लागू)। उन्हें पहचान और पते का प्रमाण चाहिए, जैसे आधार, पासपोर्ट, वोटर आईडी या ड्राइविंग लाइसेंस। "
                  f"इस कॉल पर मैं एफडी नहीं खोल सकती और उनकी जानकारी नहीं देख सकती।",
            "mix": f"FD depositor ke apne naam aur unke apne KYC se khulti hai, isliye unhe khud FD kholni hogi, ya aap unke saath branch ja sakte hain. "
                   f"Published rates ke hisaab se: FD 7 din se 10 saal tak hoti hai, aur general rate 30 months 1 day se 36 months ke liye {g} saalana tak hai "
                   f"({general_eff} se lagu). 60 saal ya usse zyada ke resident senior citizens ko ₹3 crore se kam ke deposit par 0.50% saalana tak extra milta hai, "
                   f"usi tenure ke liye {s} tak ({senior_eff} se lagu). Unhe identity aur address proof chahiye, jaise Aadhaar, passport, voter ID ya "
                   f"driving licence. Is call par main FD nahi khol sakti aur unki details nahi dekh sakti.",
            "mr": f"एफडी ठेवीदाराच्या स्वतःच्या नावाने आणि त्यांच्या स्वतःच्या केवायसीने उघडली जाते, त्यामुळे त्यांना स्वतः एफडी उघडावी लागेल, किंवा तुम्ही त्यांच्यासोबत "
                  f"शाखेत जाऊ शकता. प्रकाशित दरांनुसार: एफडी 7 दिवसांपासून 10 वर्षांपर्यंत असते, आणि सामान्य दर 30 महिने 1 दिवस ते 36 महिन्यांसाठी वार्षिक {g} पर्यंत आहे "
                  f"({general_eff} पासून लागू). 60 किंवा अधिक वयाच्या निवासी ज्येष्ठ नागरिकांना ₹3 कोटींपेक्षा कमी ठेवीवर वार्षिक 0.50% पर्यंत जास्त मिळते, "
                  f"त्याच कालावधीसाठी {s} पर्यंत ({senior_eff} पासून लागू). त्यांना ओळख आणि पत्त्याचा पुरावा लागेल, जसे आधार, पासपोर्ट, मतदार ओळखपत्र किंवा "
                  f"ड्रायव्हिंग लायसन्स. या कॉलवर मी एफडी उघडू शकत नाही किंवा त्यांची माहिती पाहू शकत नाही.",
        }[l]
        sources = ["FD-01", "FD-02", "SA-06", "RATES-FD"]
    offer = {"en": "Would you like me to transfer you to our Deposits team to arrange it?",
             "hi": "क्या मैं आपको इसके लिए हमारी जमा (Deposits) टीम से जोड़ दूँ?",
             "mix": "Kya main aapko iske liye hamari Deposits team se connect kar doon?",
             "mr": "हे करण्यासाठी तुम्हाला आमच्या ठेवी (Deposits) टीमशी जोडून देऊ का?"}[l]
    for fact in sources:
        assert fact == "RATES-FD" or fact in facts, fact  # every statement is backed by an approved KB fact
    return dict(intent="kb", text=body + " " + offer, source="KB · " + ", ".join(sources), url=r["fd_url"] if not account else None)


REPLAY = "I want to talk to a human about opening a fixed deposit"


def _iso(spoken):
    """'1 September 2026' -> '2026-09-01' for speak.day (KB dates are stored as spoken English)."""
    from datetime import datetime
    return datetime.strptime(spoken, "%d %B %Y").date().isoformat()
