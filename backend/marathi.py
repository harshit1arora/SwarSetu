"""Marathi understanding by rules first: caller words are mapped to the routing words the rule engine uses.

The caller's transcript is never changed (the audit trail keeps what was said). Only the routing copy gets
English tags appended, e.g. "माझा बॅलन्स किती आहे?" -> "... balance". The optional model router is
consulted only when these rules and the shared rules both miss.
"""
import re

SYNONYMS = (
    # (Marathi pattern, routing words). Card controls (block, ATM, online, on/off) are not tagged: the shared
    # card rules already read Marathi (bank_language, card_dialog), and extra tags would change their counts.
    (r"बॅलन्स|बॅलेन्स|बेलेन्स|बॅलेंस|बैलेंस|शिल्लक|किती पैसे आहेत|किती रक्कम", "balance"),
    (r"व्यवहार|ट्रान्झॅक्शन|ट्रान्जॅक्शन|ट्रांझॅक्शन|ट्रान्झेक्शन|देयके|स्टेटमेंट", "transactions"),
    (r"शेवटच(?:े|ा|ी) (?:पाच|५)|मागील (?:पाच|५)", "last 5"),
    (r"शेवटचा व्यवहार|शेवटचे पेमेंट", "latest"),
    (r"मुदत ठेव|एफडी|फिक्स(?:्ड)? डिपॉझिट", "fd"),
    (r"किती (?:पैसे )?मिळतील|किती मिळेल|किती रक्कम मिळेल", "how much will i get"),
    (r"मॅच्युअर|मॅच्युरिटी|परिपक्व|कधी पूर्ण", "maturity"),
    (r"ईएमआय|ईएमआई|हप्त(?:ा|े|्याची|्यांची)", "emi"),
    (r"कर्ज|लोन", "loan"),
    (r"पुढचा|पुढील|पुढचे", "next"),
    (r"किती (?:हप्ते )?(?:बाकी|उरले)|बाकी आहेत|उरलेले", "remaining"),
    (r"माणसाशी|माणूस|व्यक्तीशी|कोणाशी तरी बोल|प्रतिनिधी|एजंट|कर्मचाऱ्याशी", "talk to a human"),
    (r"चुकीच(?:ा|े|ी)|चुकून|चुकीने", "wrong"),
    (r"(?:पैसे|रक्कम) (?:कापले|कापली|वजा झाल|गेले)|कापले गेले|डेबिट झाल", "debited payment"),
    (r"मी (?:हा |हे |तो )?(?:व्यवहार|पेमेंट)? ?(?:केला|केले|केलं) नाही", "i didn't make this transaction"),
    (r"तक्रार|विवाद", "dispute"),
    (r"सारांश|सगळी खाती|सर्व खाती|सगळ्या खात्यांची|माझ्याकडे काय काय", "relationship summary"),
    (r"व्हॅल्यू|वॅल्यू|व्हॅल्यु|वॅल्यु", "value"),
    (r"प्लॅटिनम|प्लॅटिनम", "platinum"),
    (r"डिजिटल", "digital"),
    (r"रॉयल|रोयल", "royale"),
)
# "That's all, thank you": the call closes with a summary.
CLOSING = re.compile(r"(?:(?:ठीक आहे|बरं|हो|नाही)[, ]*)?(?:(?:धन्यवाद|थँक्यू|आभारी आहे|एवढं(?:च)?|एवढे(?:च)?|बस्स?|बाकी काही (?:नको|नाही)|आणखी काही (?:नको|नाही)|काही नको)[,.! ।]*){1,4}")
YES = re.compile(r"(?:हो|होय|हो चालेल|चालेल|हो करा|हो पाठवा|ठीक आहे)[.!। ]*")
NO = re.compile(r"(?:नाही|नको|नको करू)[.!। ]*")
SPOKEN_DIGITS = {"शून्य": "0", "एक": "1", "दोन": "2", "तीन": "3", "चार": "4", "पाच": "5", "सहा": "6", "सात": "7", "आठ": "8", "नऊ": "9"}


def route_text(t):
    """The routing copy of a Marathi utterance: the original words plus the matching routing tags."""
    t = "".join(str(ord(ch) - 0x966) if "०" <= ch <= "९" else ch for ch in str(t or ""))
    stripped = t.strip(" ?!.।")
    if CLOSING.fullmatch(stripped):
        return "thank you, that's all"
    if YES.fullmatch(stripped):
        return "yes"
    if NO.fullmatch(stripped):
        return "no"
    tags = [tag for pattern, tag in SYNONYMS if re.search(pattern, t)]
    return (t + " " + " ".join(tags)).strip() if tags else t


MONTHS = "जानेवारी फेब्रुवारी मार्च एप्रिल मे जून जुलै ऑगस्ट सप्टेंबर ऑक्टोबर नोव्हेंबर डिसेंबर".split()
