"""Caller-language detection for the desk and the phone line.

The caller's first substantive words decide the language, the agent confirms it once, and a later
utterance that is clearly in another language switches the call without asking again. A language
picked by hand (the desk picker or an explicit "speak in Hindi") is an override: auto-detection then
stops until the caller asks for another language by name.

Detection is deliberately conservative. Short or ambiguous turns ("yes", "4101", "ok") never change
the language; only a non-Latin script, or a Latin sentence with clear English or Hinglish wording, does.
"""
import re
import time

from backend import conversation

SCRIPTS = (
    ("gu", r"[઀-૿]"), ("pa", r"[਀-੿]"), ("or", r"[଀-୿]"),
    ("ta", r"[஀-௿]"), ("te", r"[ఀ-౿]"), ("kn", r"[ಀ-೿]"),
    ("ml", r"[ഀ-ൿ]"),
)
BENGALI = re.compile(r"[ঀ-৿]")
ASSAMESE = re.compile(r"[ৰৱ]|আপোনা|মোৰ|কিমান|নেকি|মই|মোক|খোলক|কৰক|পাতিব|চাওঁ|কওক|কেনেকৈ|কেতিয়া|বিচাৰ|লাগিব|বেলেঞ্চ|বাছি লৈ")
DEVANAGARI = re.compile(r"[ऀ-ॿ]")
MARATHI = re.compile(r"आहे|आहेत|माझ[ाीे]|माझ्या|मला|काय |किती|नाही|करा\b|सांग|तुमच|कापल|झाल[ेा]|गेले|बोलायच|पाहिजे|हवे|कधी|खात्या|चुकीच|व्यवहार|हप्ता|भावाच|बॅलन्स|एवढ[ंे]|आभारी आहे|प्लॅटिनम|व्हॅल्यू")
LATIN_WORD = re.compile(r"[a-z]+(?:'[a-z]+)?")
# Roman-script Hindi words. Two of them (or one with no English function words) mark Hinglish.
HINGLISH = set("""mera meri mere mujhe mujhko hai hain kya kitna kitni kitne kab kaise kyun batao bataiye bata
karo kariye kijiye karna karni karwa kar chahiye nahi nahin haan haa ji wala wali wale aur ka ki ke ko se mein
pe par abhi paisa paise khata khate dikhao dikha milega milegi milenge chalu band hoga hogi tha thi aap aapka
aapki apna apni bhi sirf bas itna kuch koi dena do lena gaya gayi gaye kho gum rakh rakho chalega theek shukriya
dhanyavaad namaste wapas baki baaki bachi agli agla pichle pichhla""".split())
ENGLISH = set("""the is are my what when how much many which please can could would will i me you your to of
for on in at and or with about show tell check give want need balance account card loan fd emi rate interest
next due last transactions statement block turn off on payments online deposit savings""".split())
NAMES = {"en": ("English", "अंग्रेज़ी", "English"), "hi": ("Hindi", "हिंदी", "Hindi"), "mix": ("Hinglish", "हिंग्लिश", "Hinglish")}


def detect(text):
    """Return a language code when the utterance clearly shows one, else None."""
    t = conversation.normalize(text or "")
    if not t or t == "[sensitive utterance withheld]":
        return None
    for code, pattern in SCRIPTS:
        if len(re.findall(pattern, t)) >= 2:
            return code
    if len(BENGALI.findall(t)) >= 2:
        return "as" if ASSAMESE.search(t) else "bn"
    devanagari = len(DEVANAGARI.findall(t))
    words = LATIN_WORD.findall(t)
    if devanagari >= 2:
        if MARATHI.search(t):
            return "mr"
        if re.search(r"\b(please|voice|banking|call|desk|start|open|help|balance|card|block|show|check|history|payment|account|due|next)\b", t, re.I):
            return "mix"
        # Mostly Latin words around a Devanagari term is still Hinglish; otherwise Hindi.
        return "mix" if len(words) > 2 * max(1, len(t.split()) - len(words)) else "hi"
    if not words:
        return None
    hindi = sum(w in HINGLISH for w in words)
    english = sum(w in ENGLISH for w in words)
    if re.search(r"\b(mujhe|mera|meri|mere|batao|dikhao|karo|karna|khol\w*|chahiye|kab|kitna|kitni|kaise|baaki|agli|kardo|karna|kholo|dikha|bataiye|chalu|karni)\b", t):
        return "mix"
    if hindi >= 2 or (hindi == 1 and english == 0 and len(words) >= 2):
        return "mix"
    if english >= 2 or (len(words) >= 3 and hindi == 0):
        return "en"
    return None


def schema(db):
    db.executescript("""CREATE TABLE IF NOT EXISTS lang_state(key TEXT PRIMARY KEY, lang TEXT NOT NULL,
        fixed INTEGER NOT NULL DEFAULT 0, confirmed INTEGER NOT NULL DEFAULT 0, updated REAL)""")


def remember(db, key, lang, fixed):
    db.execute("""INSERT INTO lang_state(key,lang,fixed,confirmed,updated) VALUES(?,?,?,0,?)
        ON CONFLICT(key) DO UPDATE SET lang=excluded.lang,fixed=excluded.fixed,updated=excluded.updated""",
               (key, lang, 1 if fixed else 0, time.time()))


def state(db, key):
    return db.execute("SELECT lang,fixed,confirmed FROM lang_state WHERE key=?", (key,)).fetchone()


def resolve(db, key, text, current, languages):
    """Pick this turn's language. Returns (lang, note) where note is a one-time confirmation to prepend."""
    row = state(db, key)
    if row is None:
        return current, None
    lang, fixed, confirmed = row["lang"], row["fixed"], row["confirmed"]
    found = detect(text)
    if fixed or not found or found not in languages:
        return lang, None
    if confirmed and found != lang and not clear_switch(text, found, lang):
        # Sticky: a short or mixed turn ("Value वाला" in a Marathi call) keeps the call's language.
        return lang, None
    note = None
    if found != lang:
        # The language note is spoken once, only when the language actually changes (never on normal answers).
        note = confirmation(found)
    db.execute("UPDATE lang_state SET lang=?,confirmed=1,updated=? WHERE key=?", (found, time.time(), key))
    return found, note


HINDI_ONLY = re.compile(r"है|हैं|मेरा|मेरी|मेरे|मुझे|क्या|चाहिए|बताइए|बताओ|कीजिए|दीजिए|नहीं है|कितना|\b(?:hai|hain|mera|meri|mujhe|kya|chahiye|batao|bataiye)\b")


def clear_switch(text, found, current):
    """Switch an established call language only when the caller clearly speaks another one."""
    t = conversation.normalize(text or "")
    words = len(t.split())
    devanagari = {"hi", "mr"}
    if current == "mr" and found in ("hi", "mix"):
        return words >= 3 and bool(HINDI_ONLY.search(t))
    if found in ("en", "mix") and current in ("en", "mix"):
        return words >= 3
    if (found in devanagari) != (current in devanagari) and found in ("en", "mix", "hi", "mr") and current in ("en", "mix", "hi", "mr"):
        return words >= 3
    return True


def fix(db, key, lang):
    """An explicit request ("Hindi mein bolo") overrides detection for the rest of the call."""
    db.execute("UPDATE lang_state SET lang=?,fixed=1,confirmed=1,updated=? WHERE key=?", (lang, time.time(), key))


def confirmation(lang):
    return {
        "en": "I'll continue in English; say another language's name any time to switch.",
        "hi": "मैं हिंदी में बात करूँगी; भाषा बदलनी हो तो बस उसका नाम बोलिए।",
        "mix": "Main Hinglish mein baat karungi; language badalni ho to bas uska naam boliye.",
        "mr": "मी मराठीत बोलेन; भाषा बदलायची असेल तर फक्त तिचे नाव सांगा.",
    }.get(lang)
