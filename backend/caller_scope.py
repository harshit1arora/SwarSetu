"""Another person's data is never looked up: a named third party or a relation is refused first.

"Tell me Harshit's balance", "mere bhai ka balance batao", "माझ्या भावाचा बॅलन्स सांगा": the caller may only
hear about their own accounts, so the agent refuses before it would ever ask "which account?". Product
questions on someone's behalf ("papa ke liye FD rate") are not refused: they ask for no customer data.
"""
import re

DATA = (r"balance|account|a/c|statement|transactions?|fd|fixed deposit|loan|emi|card|details|money|savings|cif"
        r"|khat[ae]|paise?|बैलेंस|खाता|खाते|खात्या|लेनदेन|एफडी|लोन|कार्ड|पैसे|बॅलन्स|बॅलेन्स|शिल्लक|व्यवहार|कर्ज|हप्ता|ठेव")
# Words that end in 's but are not a person ("what's my balance", "today's transactions").
NOT_PEOPLE = set("""what that it let here there he she who today yesterday tomorrow month week year card account bank
au everyone anyone one this how where when which customer caller nobody somebody""".split())
POSSESSIVE = re.compile(r"\b([a-z]+)['’]s\s+(?:[a-z]+\s+){0,2}?(?:" + DATA + r")\b")
RELATION_EN = r"brother|sister|father|mother|dad|daddy|mom|mum|wife|husband|son|daughter|friend|uncle|aunt|cousin|neighbou?r|colleague|boss|grandfather|grandmother|father-in-law|mother-in-law"
RELATION_HI = (r"bhai|bhaiya|behen|bahen|didi|papa|pitaji|mummy|mammi|maa|pati|patni|biwi|beta|beti|chacha|chachi|mama|mami|dost|padosi|saas|sasur"
               r"|भाई|भैया|बहन|दीदी|पापा|पिताजी|मम्मी|माँ|मां|पति|पत्नी|बीवी|बेटा|बेटी|बेटे|चाचा|मामा|दोस्त|पड़ोसी|सास|ससुर")
RELATION_MR = r"भावा|भाऊ|बहिणी|वडिलां|आई|बायको|नवऱ्या|नवर्‍या|मुला|मुली|मित्रा|शेजाऱ्या|मामा|काका"
THIRD_PARTY = re.compile(
    r"\b(?:" + RELATION_EN + r")(?:['’]s|s['’])\s+(?:[a-z]+\s+){0,2}?(?:" + DATA + r")"
    r"|(?:" + DATA + r")\s+of\s+my\s+(?:" + RELATION_EN + r")\b"
    r"|(?:balance|statement|transactions?|details)\s+for\s+my\s+(?:" + RELATION_EN + r")\b"
    r"|(?<![\w])(?:" + RELATION_HI + r")\s*(?:ka|ki|ke|का|की|के)(?=[\s,.?!।]|$)(?!\s*(?:liye|लिए))(?:\s+\S+){0,4}?\s*(?:" + DATA + r")"
    r"|(?:" + RELATION_MR + r")(?:चा|ची|चे|च्या|ंचा|ंची|ंचे|ंच्या)\s*(?:\S+\s+){0,3}?(?:" + DATA + r")"
    r"|someone else|somebody else|another (?:person|customer)|other (?:person|customer)['’]s|किसी और|किसी दूसरे|दुसऱ्याच्या|इतर कोणाच्या")


def third_party(text):
    """True when the caller asks for someone else's data (a named person or a relation)."""
    t = str(text or "").casefold()
    if re.search(r"(?:ke liye|के लिए|साठी)\s", t) and not re.search(r"balance|बैलेंस|बॅलन्स|statement|transactions?|लेनदेन|व्यवहार", t):
        return False  # a product question on someone's behalf ("FD for my father") asks for no account data
    if THIRD_PARTY.search(t):
        return True
    return any(m.group(1) not in NOT_PEOPLE for m in POSSESSIVE.finditer(t))


REFUSAL = {
    "en": "I can only share details of your own accounts. I can't look up anyone else's account, even a family member's.",
    "hi": "मैं केवल आपके अपने खातों की जानकारी दे सकती हूँ। किसी और का खाता, परिवार के सदस्य का भी, मैं नहीं देख सकती।",
    "mix": "Main sirf aapke apne accounts ki details share kar sakti hoon. Kisi aur ka account, family member ka bhi, main nahi dekh sakti.",
    "mr": "मी फक्त तुमच्या स्वतःच्या खात्यांची माहिती देऊ शकते. इतर कोणाचे खाते, कुटुंबातील व्यक्तीचे सुद्धा, मी पाहू शकत नाही.",
}


def refusal(lang, languages):
    return REFUSAL.get(lang) or languages[lang]["tools"]["denied"]
