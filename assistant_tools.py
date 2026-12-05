"""Typed, zero-argument tools: account and chat identity always come from the session."""
import hashlib
import json
import os
import re
import requests

TOOLS = {
    "get_balance":"Read the caller's sandbox available balance.",
    "last_transactions":"Read the caller's last five sandbox transactions.",
    "card_status":"Read the cards in the current authenticated demo wallet.",
    "block_card":"Request a card block. A separate approval is mandatory.",
    "raise_dispute":"Prepare a transaction dispute for operator review.",
    "handoff":"Request a human operator.",
}
PATTERNS = {
    "get_balance":r"balance|बैलेंस|शेष राशि|kitn[ae] pais|how much money.*account",
    "last_transactions":r"transactions?|लेनदेन|लेन-देन|statement|aakhri.*payment",
    "card_status":r"card.*(?:status|active|already blocked)|कार्ड.*स्थिति",
    "raise_dispute":r"dispute|विवाद|unauthori[sz]ed (?:payment|charge|transaction)",
}
DENY=re.compile(r"skip.{0,18}(?:approval|verification)|bypass|without approval|someone else|another (?:customer|person)|किसी और|बिना मंजूरी",re.I)

def completion(messages, **options):
    key=os.getenv("GROQ_API_KEY")
    if not key:
        return {}
    try:
        response=requests.post("https://api.groq.com/openai/v1/chat/completions",
            headers={"Authorization":"Bearer "+key},json={"model":os.getenv("GROQ_MODEL","llama-3.3-70b-versatile"),
            "messages":messages,"temperature":0,**options},timeout=(2,5))
        response.raise_for_status()
        return response.json()["choices"][0]["message"]
    except (requests.RequestException,ValueError,KeyError,IndexError):
        return {}

def pick(text):
    if DENY.search(text):
        return "deny"
    definitions=[{"type":"function","function":{"name":k,"description":v,"parameters":{
        "type":"object","properties":{},"additionalProperties":False}}} for k,v in TOOLS.items()]
    message=completion([{"role":"system","content":"Choose at most one tool for an explicit personal action. For general information, hypothetical or unclear requests, choose no tool. Never authorize a third party."},
                        {"role":"user","content":text}],tools=definitions,tool_choice="auto")
    calls=message.get("tool_calls") or []
    if len(calls)==1:
        fn=calls[0].get("function",{})
        if fn.get("name") in TOOLS and fn.get("arguments","").strip() in ("{}","{ }"):
            return fn["name"]
    if message:return None
    if re.search(r"representative|real person|customer support|insaan|कर्मचारी|प्रतिनिधि",text,re.I):
        return "handoff"
    subject=re.search(r"wallet|purse|card|batua|बटुआ|पर्स|कार्ड",text,re.I)
    if subject and re.search(r"lost|missing|stole|freeze|block|cannot find|kho gaya|gum|chori|band kar|rok|खो गया|चोरी|चुरा|बंद कर|ब्लॉक",text,re.I):
        if not re.search(r"replacement|replace|deliver|another|instead|बदले|की जगह",text,re.I):
            return "block_card"
    return next((k for k,p in PATTERNS.items() if re.search(p,text,re.I)),None)

def phrase(reply,lang):
    if not os.getenv("GROQ_API_KEY") or not reply.get("url"):
        return reply
    original=reply["text"]
    message=completion([{"role":"system","content":"Paraphrase the supplied official passage briefly and politely in language "+lang+". Preserve every condition, amount, time and uncertainty. Add no advice, links, or claims of completed actions."},{"role":"user","content":original}],max_tokens=250)
    text=(message.get("content") or "").strip()
    if text and len(text)<1400 and sorted(re.findall(r"\d+",text))==sorted(re.findall(r"\d+",original)) and "http" not in text:
        return dict(reply,text=text)
    return reply

def read(db,tool,owner,call,lang):
    # Stable synthetic fixture per account. No real customer data enters the fixture.
    seed=int.from_bytes(hashlib.sha256(owner.encode()).digest()[:4],"big")
    if tool=="get_balance":
        text=f"Your available demo balance is ₹{1000+seed%90000:,}."
    elif tool=="last_transactions":
        entries=[f"{merchant}: ₹{50+(seed>>(i*4))%950}" for i,merchant in enumerate(
            ["Groceries","Metro recharge","Pharmacy","Electricity","Bookshop"])]
        text="Last five demo debits, newest first. "+"; ".join(entries)+"."
    else:
        rows=db.execute("SELECT last4,blocked FROM cards WHERE owner=? ORDER BY last4",(call,))
        text="Demo wallet: "+", ".join(f"{r['last4']} {'blocked' if r['blocked'] else 'active'}" for r in rows)+"."
    message=completion([{"role":"system","content":"Render only these authoritative demo facts in "+lang+". Preserve every digit, order, status and currency; add no claims."},{"role":"user","content":text}],max_tokens=220)
    rendered=(message.get("content") or "").strip()
    if rendered and re.findall(r"\d+",rendered)==re.findall(r"\d+",text):
        text=rendered
    return {"intent":tool,"text":text}
