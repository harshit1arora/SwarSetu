"""Resolve card type and corrections before creating a wallet request."""
import re
import unicodedata

# Each pair doubles as the spoken choices and the action labels.
CHOICES = {
    "en": ("Temporary", "permanent"),
    "hi": ("अस्थायी", "स्थायी"),
    "mix": ("Temporary", "permanent"),
    "gu": ("કામચલાઉ", "કાયમી"), "mr": ("तात्पुरते", "कायमचे"),
    "ta": ("தற்காலிகம்", "நிரந்தரம்"), "te": ("తాత్కాలికం", "శాశ్వతం"),
    "kn": ("ತಾತ್ಕಾಲಿಕ", "ಶಾಶ್ವತ"), "ml": ("താൽക്കാലികം", "സ്ഥിരം"),
    "bn": ("সাময়িক", "স্থায়ী"), "pa": ("ਆਰਜ਼ੀ", "ਪੱਕੇ ਤੌਰ ਤੇ"),
    "as": ("অস্থায়ী", "স্থায়ী"), "or": ("ଅସ୍ଥାୟୀ", "ସ୍ଥାୟୀ"),
}
CREDIT = re.compile("credit|क्रेडिट|ક્રેડિટ|கிரெடிட்|క్రెడిట్|ಕ್ರೆಡಿಟ್|ക്രെഡിറ്റ്|ক্রেডিট|ক্ৰেডিট|ਕ੍ਰੈਡਿਟ|କ୍ରେଡିଟ୍")
DEBIT = re.compile("debit|डेबिट|ડેબિટ|டெபிட்|డెబిట్|ಡೆಬಿಟ್|ഡെബിറ്റ്|ডেবিট|ਡੈਬਿਟ|ଡେବିଟ୍")
BLOCK = re.compile(r"\bblock\b|freeze|ब्लॉक|ब्लाक|બ્લોક|பிளாக்|బ్లాక్|ಬ್ಲಾಕ್|ബ്ലോക്ക്|ব্লক|ਬਲੌਕ|ਬਲਾਕ|ବ୍ଲକ")
NEGATIVE = re.compile(r"unblock|do not|don.t|never|cancel|मत |mat |रद्द|नहीं|nahi|বাতিল|வேண்டாம்|वापस")
QUESTION = re.compile(r"how |what if|can i |कैसे|kaise|if i |क्या होगा|why |procedure|process|fees?|charges?")

def route(db,cid,owner,lang,t,account,previous,operation,context,pack):
    ongoing=previous in ("block_credit","block_debit")
    t="".join(str(unicodedata.decimal(ch)) if ch.isdecimal() else ch for ch in t)
    numbers="zero one two three four five six seven eight nine शून्य एक दो तीन चार पाँच छह सात आठ नौ".split()
    forms={word:str(i%10) for i,word in enumerate(numbers)}
    forms.update({"जीरो":"0","ज़ीरो":"0","पांच":"5","छः":"6"})
    units="(?:"+"|".join(forms)+")"
    t=re.sub(r"(?<!\w)"+units+r"(?:[ -]+"+units+r"){3}(?!\w)",
             lambda m:"".join(forms[x] for x in re.split("[ -]+",m[0])),t)
    t=re.sub(r"(?<=\d)[ -](?=\d)", "", t)
    if ongoing and re.search(r"doosr|दूसर",t):
        t=re.sub(r"[.,।]?\s*(?:pehl[ae] wal[ae] (?:ko )?mat block karna|पहल[ेा] वाल[ेा] (?:को )?ब्लॉक मत करना)[.!।]?\s*$","",t)
    if ongoing:
        t=re.sub(r"^(?:credit|debit|क्रेडिट)\s*(?:card|कार्ड)?\s*(?:नहीं|nahi|नही)[, ]+", "", t)
        t=re.sub(r"^(?:no|नहीं|nahi|sorry|actually|i meant|मेरा मतलब)[, ।]+","",t)
    credit, debit = bool(CREDIT.search(t)),bool(DEBIT.search(t))
    if previous=="control" and (credit or debit) and not BLOCK.search(t):
        db.execute("UPDATE calls SET state='cancelled' WHERE id=? AND state='pending'",(cid,))
        if not re.search(r"bill|due|payment|limit|statement|status",t):
            ongoing=True
            operation=None
    # Standard debit controls use the inbound journey, including channel and account selection.
    if not ongoing and debit and not credit and lang in ("en","hi","mix"):
        return None
    if not ongoing and not (BLOCK.search(t) and (credit or debit)):
        return None
    if not ongoing and re.search("atm|ecommerce|pos |online|एटीएम|enable|disable",t):
        return None
    ui=pack["ui"]
    def answer(text,intent="clarify"):
        # "Which card?" or "temporary or permanent?" is a targeted question, not a failed turn.
        return dict(text=text,intent=intent,specific=intent=="clarify")
    a,b=CHOICES[lang]
    temporary=bool(re.search(r"temporar|temp\b|अस्था(?:यी|ई)|फिलहाल|कुछ समय",t) or a.lower() in t)
    permanent=bool(re.search(r"permanent|हमेशा|(?<!अ)स्था(?:यी|ई)",t) or (b in t and a not in t))
    digits=re.findall(r"(?<!\d)\d{4}(?!\d)",t)
    named=re.findall(r"\b(?:digital|value|royale|platinum|vikaas|bsbda)\b",t)
    if ongoing and re.search(r"balance|statement|बैलेंस|\bemi\b|bill due|खाते में",t) and not BLOCK.search(t):
        return None
    if ongoing and not (named or credit or debit or digits or temporary or permanent or BLOCK.search(t)
                         or NEGATIVE.search(t) or re.search(r"दूसर|other|instead|wait|wrong|गलत|doosr",t)):
        return None
    db.execute("UPDATE calls SET state='cancelled' WHERE id=? AND state='pending'",(cid,))
    if NEGATIVE.search(t) or QUESTION.search(t) or (credit and debit) or len(digits)>1 or (temporary and permanent):
        context(None,None)
        return answer(ui["same"])
    kind="credit" if credit or (not debit and previous=="block_credit") else "debit"
    topic="block_"+kind
    if previous!=topic:
        account=None
    if temporary or permanent:
        operation="temporary block" if temporary else "permanent block"
    elif not ongoing or BLOCK.search(t):
        operation=None
    cards=db.execute("""SELECT a.id,a.card,c.revision,c.block,a.kind FROM bank_account a
        JOIN bank_pair p ON p.customer=a.customer JOIN bank_card c ON c.account=a.id
        WHERE p.owner=? AND (a.kind='Credit')=? ORDER BY a.id""",(owner,kind=="credit")).fetchall()
    if not cards:
        context(None,topic)
        return answer({"hi":"इस खाते से जुड़ा क्रेडिट कार्ड नहीं मिला।" if kind=="credit" else "इस खाते से जुड़ा डेबिट कार्ड नहीं मिला।",
                       "en":f"No linked {kind} card is available.", "mix":f"Is account par {kind} card nahi mila."}.get(lang,ui["same"]),"unavailable")
    options=" / ".join("•••• "+x[1] for x in cards)
    if re.search(r"wrong|गलत|wait|instead|रुको",t) and not (credit or debit or digits or named):
        context(None,topic,None)
        return answer(ui["same"]+" · "+options)
    if digits:
        selected=[x for x in cards if x[1]==digits[0]]
    elif named:
        selected=[x for x in cards if x[4].lower() in named]
    elif re.search(r"other|दूसर|doosr",t):
        selected=[x for x in cards if account and x[0]!=account]
    elif account and not (credit or debit):
        selected=[x for x in cards if x[0]==account]
    else:
        selected=cards
    if len(selected)!=1:
        context(None,topic,operation)
        return answer({"en":"Which card? ", "hi":"कौन सा कार्ड? ", "mix":"Kaunsa card? "}.get(lang,"")+options+" ?")
    key,last,rev,state,_=selected[0]
    context(key,topic,operation)
    if not operation:
        question={"en":"Should I block it temporarily or permanently?", "hi":"कार्ड कुछ समय के लिए ब्लॉक करूँ या हमेशा के लिए?",
                  "mix":"Card temporary block karun ya permanent?", "mr":"कार्ड तात्पुरते ब्लॉक करू की कायमचे?"}.get(lang,a+" / "+b+"?")
        return answer("•••• "+last+" · "+question)
    if state=="permanent" or state==operation.split()[0]:
        context(None,None)
        return answer(ui["blocked"]+" · •••• "+last,"card")
    context(key,"confirm",operation)
    from backend import judge_bank
    spoken=judge_bank.confirmation(operation,last,lang)
    if spoken:
        return answer(spoken,"confirm")
    return answer(review_prompt(lang,ui,operation,last),"confirm")


def review_prompt(lang,ui,operation,last):
    a,b=CHOICES[lang]
    prompt={"en":"Send this request to your wallet for approval? Say yes or no.",
            "hi":"क्या अनुरोध मंज़ूरी के लिए वॉलेट में भेजूँ? हाँ या नहीं कहिए।",
            "mix":"Wallet mein approval ke liye bhejun? Haan ya na boliye."}.get(lang,ui["review"]+"?")
    return "•••• "+last+" · "+(a if operation.startswith("temporary") else b)+" · "+prompt
