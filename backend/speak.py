"""Natural spoken forms for amounts, dates and rates.

Replies are read aloud, so they use what a person would say: ₹1,07,559.07 (Indian digit grouping),
"18 January 2027" rather than 2027-01-18, and sentences rather than field labels. Hindi replies use
Devanagari month names; Hinglish replies stay in Roman script.
"""
import re
from datetime import date
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP

MONTHS = {
    "en": "January February March April May June July August September October November December".split(),
    "hi": "जनवरी फ़रवरी मार्च अप्रैल मई जून जुलाई अगस्त सितंबर अक्टूबर नवंबर दिसंबर".split(),
    "mr": "जानेवारी फेब्रुवारी मार्च एप्रिल मे जून जुलै ऑगस्ट सप्टेंबर ऑक्टोबर नोव्हेंबर डिसेंबर".split(),
}


def decimal(value):
    try:
        return Decimal(str(value))
    except (InvalidOperation, ValueError, TypeError):
        return None


def rupees(value):
    """₹1,07,559.07 · ₹20,000 · ₹4,250.75 (paise kept only when non-zero)."""
    amount = decimal(value)
    if amount is None:
        return str(value)
    amount = amount.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    sign = "-" if amount < 0 else ""
    whole, _, paise = f"{abs(amount):.2f}".partition(".")
    head, tail = whole[:-3], whole[-3:]
    groups = []
    while len(head) > 2:
        groups.insert(0, head[-2:])
        head = head[:-2]
    if head:
        groups.insert(0, head)
    grouped = ",".join(groups + [tail]) if groups else tail
    return f"{sign}₹{grouped}" + ("" if paise == "00" else "." + paise)


def day(value, lang="en", year=True):
    """18 January 2027 (English and Hinglish), 18 जनवरी 2027 (Hindi) or 18 जानेवारी 2027 (Marathi)."""
    try:
        d = value if isinstance(value, date) else date.fromisoformat(str(value)[:10])
    except ValueError:
        return str(value)
    month = MONTHS[lang if lang in ("hi", "mr") else "en"][d.month - 1]
    return f"{d.day} {month} {d.year}" if year else f"{d.day} {month}"


def rate(value):
    """7.5% · 6.5% (no trailing zeros)."""
    amount = decimal(value)
    if amount is None:
        return f"{value}%"
    text = f"{amount.normalize():f}"
    return text + "%"


def count(value):
    try:
        return str(int(Decimal(str(value))))
    except (InvalidOperation, ValueError, TypeError):
        return str(value)


def ending(identifier):
    """Last four digits only, never the full number."""
    return str(identifier)[-4:]


def say3(lang, en, hi, mix, mr=None):
    """Pick the reply for English, Hindi (Devanagari), Hinglish (Roman script) or Marathi when given."""
    if lang == "mr" and mr:
        return mr
    return {"hi": hi, "mix": mix}.get(lang, en)


def fd_estimate(principal, annual_rate, years=1):
    """Maturity value with quarterly compounding, the usual convention for Indian bank FDs."""
    p, r = decimal(principal), decimal(annual_rate)
    if p is None or r is None:
        return None
    quarters = 4 * years
    factor = (Decimal(1) + r / Decimal(400)) ** quarters
    return (p * factor).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


LANGUAGE_NOTE = re.compile(r"^(?:I'll continue in English;|मैं हिंदी में बात करूँगी;|Main Hinglish mein baat karungi;|मी मराठीत बोलेन;)"
                           r"[^.।]*[.।]\s*")
SENTENCE_END = re.compile(r"(?<=[.!?।])\s+")


def reply_shape(text):
    """(sentences before the follow-up question, has a follow-up question) for a spoken reply.

    The rule for voice replies is at most two short sentences, then one short follow-up question. Counted that way:
    the one-time language note ("I'll continue in English; ...") is not part of the answer; the follow-up question
    includes a short instruction after it ("...? Say yes to continue."); and one- or two-word courtesies
    ("Thank you.", "Goodbye.") are not sentences.
    """
    text = LANGUAGE_NOTE.sub("", (text or "").strip())
    sentences = [s.strip() for s in SENTENCE_END.split(text) if s.strip()]
    asked = [i for i, s in enumerate(sentences) if s.endswith("?")]
    body = sentences[:asked[-1]] if asked else sentences
    return [s for s in body if len(s.split()) > 2], bool(asked)
