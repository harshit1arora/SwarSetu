"""Language-specific evidence for read-only and informational intents."""
import json
import re
import unicodedata
from pathlib import Path

TERMS=json.loads((Path(__file__).resolve().parents[1] / "data/routing_terms.json").read_text(encoding="utf8"))

PRIORITY_LANGUAGES={"pa","ta","bn","as","te","gu","or"}

def normalize(text):
    return unicodedata.normalize("NFC",text.casefold()).replace("\u200c","").replace("\u200d","")

def recognized(text,lang):
    text=normalize(text)
    def contains(word):
        word=normalize(word)
        if word.isascii():
            return re.search(r"(?<![a-z])"+re.escape(word)+(r"(?![a-z])" if len(word)<4 else ""),text) is not None
        return word in text
    found={key for key,words in TERMS.get(lang,{}).items() if any(contains(w) for w in words)}
    if {"atm","pin"} <= found and not found.intersection({"fee","arrival"}):
        return "pin"
    if {"card","status"} <= found and not found.intersection({"replace","fee","eta","overseas"}):
        return "card_status"
    if lang in PRIORITY_LANGUAGES:
        found.update(key for key,words in TERMS["en"].items() if any(contains(w) for w in words))
        if {"handoff","talk"}<=found:return "handoff"
        if {"atm","pin","reset"}<=found:return "pin"
        if {"account","eligible"}<=found:return "eligibility"
        if {"card","status"}<=found and not found.intersection({"overseas","replace","fee","eta"}):
            return "card_status"
        if {"card","replace","eta"}<=found:return "delivery"
        if {"card","replace"}<=found and not found.intersection({"fee","arrival","pin"}):return "replacement"
        # Tamil பின் also means "after"; require PIN-specific context.
        if lang=="ta" and "pin" in found and "reset" not in found and "ரகசிய" not in text:
            found.discard("pin")
    if lang=="kn" and {"atm","pin","reset"}<=found:return "pin"
    if "recent" in found and "transactions" in found:return "last_transactions"
    if lang=="mr" and re.fullmatch(r"माझी (?:उपलब्ध )?शिल्लक किती(?: आहे)?[?।. ]*",text.strip()):
        return "get_balance"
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
