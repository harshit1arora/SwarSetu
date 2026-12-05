"""Language-specific evidence for read-only and informational intents."""
import json
import re
import unicodedata
from pathlib import Path

TERMS=json.loads(Path(__file__).with_name("routing_terms.json").read_text(encoding="utf8"))

def recognized(text,lang):
    text=unicodedata.normalize("NFC",text.casefold())
    def contains(word):
        if word.isascii():
            return re.search(r"(?<![a-z])"+re.escape(word)+(r"(?![a-z])" if len(word)<4 else ""),text) is not None
        return word in text
    found={key for key,words in TERMS.get(lang,{}).items() if any(contains(w) for w in words)}
    if "recent" in found and "transactions" in found:return "last_transactions"
    if {"account","balance"}<=found:return "get_balance"
    if {"card","pin"}<=found:return "pin"
    if {"card","fee"}<=found:return "fees"
    if {"card","arrival"}<=found:return "delivery"
    if {"card","overseas"}<=found:return "usage"
    # Replacement is a subject shared by ordering and delivery questions.
    # Let semantic retrieval disambiguate when there is no specific qualifier.
    if {"account","video"}<=found:return "video"
    if {"deposit","kyc"}<=found:return "fd"
    if {"account","kyc"}<=found:return "kyc"
    if {"account","interest"}<=found:return "rates"
    return None
