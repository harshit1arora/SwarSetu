"""Fictional, per-conversation voice rehearsal. No customer database or payment access."""
import re

CARDS = {"credit": ("7812", "क्रेडिट"), "debit": ("4242", "डेबिट")}
BYE = r"(?:धन्यवाद|शुक्रिया|थैंक यू|thank you|thanks|dh[a]?nyawa+d|dhanyavad|bye|बाय|बस हो गया|काम हो गया|call काट|कॉल बंद|कॉल काट)"
YES = r"(?:हाँ|हां|जी|जी हाँ|जी हां|yes|haan|han|ha|confirm|कन्फर्म|पुष्टि करता हूँ)(?: (?:कर दो|कर दीजिए|please|kar do|block it|ब्लॉक कर दो|ब्लॉक कर दीजिए|confirm|कन्फर्म))?"
LOSS = r"खो |गुम|चोरी|ब्लॉक|ब्लाक|lost|stolen|misplac|gum |kho |खोया|block|freeze|फ्रीज"
NEW = r"नया कार्ड|नया भेज|नया मंगा|दूसरा कार्ड|रिप्लेस|replacement|replace|naya|new card|reissue"


def clean(text):
    return re.sub(r"[,।.!?，]+", " ", text.lower()).strip()


def goodbye(text, hi):
    q=clean(text)
    if re.search(BYE,q) and len(q.split())<=10 and not re.search(r"कब|कित|लेकिन|और|but|card|emi|कार्ड|balance|बैलेंस|what|how",q):
        return "हमसे बात करने के लिए धन्यवाद। आपका दिन अच्छा रहे। नमस्ते।" if hi else "Thanks for calling SwarSetu. Have a lovely day. Goodbye."


def answer(turns,hi):
    """Rebuild from this call only, so provider retries cannot duplicate actions."""
    def say(en,h):
        return h if hi else en
    blocked=set()
    replaced=set()
    pending=None
    selected=None
    topic=None
    for raw in turns:
        q=clean(raw[:500])
        has=lambda pattern: re.search(pattern,q)
        result=None
        prev,pending=pending,None
        if goodbye(raw,hi):
            result=goodbye(raw,hi)
            continue
        if has(r"otp|cvv|mpin|password|पासवर्ड|ओटीपी|(?:\d[ -]*){5,}"):
            continue
        if prev and prev[1] and re.fullmatch(YES,q):
            action,key=prev
            digits,kind=CARDS[key]
            if action=="block":
                blocked.add(key)
                result=say(f"Demo {key} card ending {digits} is blocked. Would you like a replacement?",
                           f"आपका डेमो {kind} कार्ड, आखिरी अंक {digits}, ब्लॉक हो गया है। क्या नया कार्ड मँगवाना चाहेंगे?")
                pending=("replace",key)
            else:
                replaced.add(key)
                result=say(f"Demo replacement requested for {digits}. Reference R {digits}. No physical card will ship.",
                           f"{digits} के लिए नए कार्ड का डेमो अनुरोध दर्ज हो गया। संदर्भ नंबर आर {digits} है। असली कार्ड नहीं भेजा जाएगा।")
            continue
        keys=[k for k,p in (("credit",r"credit|क्रेडिट|7812"),("debit",r"debit|डेबिट|डेबिट कार्ड|4242")) if has(p)]
        if has(r"cancel|रहने दो|रद्द|मत |नहीं चाहिए|नहीं करना|don't|do not|skip|बिना पुष्टि|किसी और|someone else|unblock|अनब्लॉक") or (prev and not keys and has(r"नहीं|nahi|^no\b")):
            result=say("No further changes made.","मैंने कोई और बदलाव नहीं किया है।")
            continue
        if prev and has(r"नहीं|nahi|instead|rather") and keys and keys[-1]==prev[1]:
            result=say("Cancelled.","अनुरोध रद्द कर दिया है।")
            continue
        if len(keys)==1:
            selected=keys[0]
        if len(keys)>1:
            selected=None
        action=None
        if has(r"नहीं|nahi|instead|rather") and prev and keys:
            action=prev[0]
        elif has(NEW) and not has(r"कैसे|how|कब|when|status"):
            action="replace"
        elif has(LOSS) and not has(r"कैसे|how|status|स्टेटस|हुआ|already|is .*blocked|ब्लॉक है|ब्लॉक हो गया"):
            action="block"
        elif prev and keys and not has(r"balance|limit|status|स्टेटस|कितन|क्या"):
            action=prev[0]
        if has(r"ई[. ]*एम[. ]*आई|emi|किस्त|लोन|loan"):
            topic="loan"
        if topic=="loan" and has(r"कितनी.*(रकम|पैसे)|amount|कितने रुपये|कितने की|kitne ki"):
            result=say("The sample monthly instalment is 8,500 rupees.","डेमो लोन की मासिक किस्त आठ हज़ार पाँच सौ रुपये है।")
        elif action:
            topic="card"
            pending=(action,selected)
            if not selected:
                result=say("Which demo card, credit or debit?","कौन सा डेमो कार्ड, क्रेडिट या डेबिट?")
                continue
            digits,kind=CARDS[selected]
            if selected in (blocked if action=="block" else replaced):
                pending=None
                result=say("Already blocked." if action=="block" else "Replacement already requested.",
                           "यह डेमो कार्ड पहले ही ब्लॉक है।" if action=="block" else "नए कार्ड का अनुरोध पहले ही दर्ज है।")
            elif action=="block":
                result=say(f"Shall I block the demo {selected} card ending {digits}? Say yes or no.",
                           f"क्या मैं आखिरी अंक {digits} वाला डेमो {kind} कार्ड ब्लॉक कर दूँ? हाँ या नहीं कहें।")
            else:
                result=say(f"Request a demo replacement for {digits}? Say yes or no.",
                           f"क्या {digits} वाले डेमो कार्ड के लिए नया कार्ड मँगवा दूँ? हाँ या नहीं कहें।")
        elif has(r"बिल|bill|बकाया|outstanding") and (has(r"credit|क्रेडिट|कार्ड|card") or topic=="card"):
            result=say("The demo credit card bill is 12,000 rupees.","डेमो क्रेडिट कार्ड का बिल बारह हज़ार रुपये है।")
        elif has(r"नंबर|number|digits|नम्बर|आखिरी") and not has(r"कार्ड|card") and has(r"फोन|मोबाइल|mobile|phone|registered|मेरा नंबर|mera number"):
            result=say("The fictional mobile ends in 0198.","डेमो प्रोफ़ाइल में मोबाइल नंबर के आखिरी चार अंक शून्य, एक, नौ, आठ हैं।")
        elif has(r"नाम|my name|mera naam|who am i|प्रोफाइल|profile|मेरे बारे"):
            result=say("This demo profile is Harshit Arora, with a savings account at Jaipur Central.","डेमो प्रोफ़ाइल में आपका नाम हर्षित अरोड़ा है। आपका बचत खाता जयपुर सेंट्रल शाखा में है।")
        elif has(r"limit|लिमिट|सीमा") and (has(r"card|कार्ड|credit|क्रेडिट") or topic=="card"):
            result=say("Demo credit limit is 80,000 rupees. 68,000 is available.","डेमो क्रेडिट लिमिट अस्सी हज़ार रुपये है। अड़सठ हज़ार रुपये उपलब्ध हैं।")
        elif has(r"card|कार्ड") and has(r"status|स्टेटस|नंबर|number|कौन|चालू|active|blocked|ब्लॉक|कितने") or topic=="card" and has(r"status|स्टेटस|हुआ|reference|रसीद"):
            def status(k):
                state=say("blocked","ब्लॉक है") if k in blocked else say("active","चालू है")
                return (CARDS[k][1] if hi else k)+" "+CARDS[k][0]+" "+state+(" R "+CARDS[k][0] if k in replaced else "")
            result=say("Demo cards. ","डेमो कार्ड। ")+". ".join(status(k) for k in ([selected] if selected else CARDS))
            topic="card"
        elif has(r"लेनदेन|लेन देन|transaction|payment|खर्च|भुगतान|ट्रांज|ट्रांज़|पेमेंट|पैसे कट"):
            topic="tx"
            result=say("Demo transactions, 450 rupees for groceries, 1,200 for electricity and a 45,000 salary credit.",
                       "डेमो खाते में आखिरी खर्च किराने पर चार सौ पचास रुपये था। उससे पहले बिजली के बारह सौ रुपये कटे और पैंतालीस हज़ार रुपये वेतन आया।")
        elif topic=="tx" and has(r"पहले|previous|before|उससे"):
            result=say("The previous debit was 1,200 rupees for electricity.","उससे पहले बिजली के बिल के बारह सौ रुपये कटे थे।")
        elif has(r"balance|बैलेंस|बैलेन्स|कितने पैसे|kitne paise|शेष राशि") and not has(r"minimum|न्यूनतम|zero|loan|लोन"):
            result=say("The demo savings balance is 48,211 rupees.","डेमो बचत खाते में अड़तालीस हज़ार दो सौ ग्यारह रुपये हैं।")
        elif has(r"branch|शाखा|ब्रांच|खाता नंबर|account number|खाते का नंबर"):
            result=say("Demo savings account ending 6031, Jaipur Central branch.","डेमो बचत खाते के आखिरी अंक 6031 हैं। शाखा जयपुर सेंट्रल है।")
        elif has(r"क्या जानकारी|क्या कर सकती|क्या कर सकते|what can|kya kar|help me"):
            result=say("I can check demo balances, instalments, transactions, block a card or request a replacement.",
                       "मैं डेमो खाते का बैलेंस, किस्तें और लेनदेन बता सकती हूँ। आपकी मंज़ूरी से कार्ड ब्लॉक या नया कार्ड भी मँगवा सकती हूँ।")
        elif has(r"कार्ड जमा"):
            result=say("Do you mean a card payment or a cash deposit?","आप कार्ड का बिल भरने की बात कर रहे हैं या खाते में पैसे जमा करने की?")
    return result
