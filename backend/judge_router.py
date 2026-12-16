"""Optional read-only fallback for judge turns. Only an enumerated topic leaves this module."""

import os
import re
import requests

TOPICS = (
    "balance",
    "transactions",
    "loan",
    "fd",
    "credit",
    "summary",
    "card",
    "unavailable",
)


# A model's topic is accepted only when the caller's words already point at that topic. Nonsense ("blah blah purple")
# has no banking words, so the model is never asked and the caller gets a clarifying question, never their own data.
EVIDENCE = {
    "balance": r"balance|money|cash|funds|saved|savings|how much|paisa|paise|rupe|khata|khate|account|बैलेंस|पैसे|रकम|खाता|खाते|शिल्लक|बॅलन्स|रक्कम",
    "transactions": r"transaction|statement|spent|spend|paid|payment|debit|credited|kharch|lenden|लेनदेन|लेन-देन|खर्च|भुगतान|व्यवहार",
    "loan": r"loan|emi|instal|borrow|repay|karz|kist|udh?aa?r|लोन|ईएमआई|किस्त|कर्ज|हप्ता|ऋण|उधार",
    "fd": r"\bfd\b|fixed deposit|deposit|matur|एफडी|जमा|परिपक्व|मुदत ठेव",
    "credit": r"credit|bill|outstanding|due|क्रेडिट|बिल|बकाया|थकबाकी",
    "summary": r"everything|all my|overview|summary|relationship|sab kuch|saare|सब कुछ|सभी|सारांश|सगळ",
    "card": r"\bcard|atm|online|\bpos\b|कार्ड|एटीएम|ऑनलाइन",
}


def evidence(text):
    """The read-only topics the caller's own words support."""
    t = str(text or "").casefold()
    return {topic for topic, words in EVIDENCE.items() if re.search(words, t)}


def provider():
    """'claude' (Anthropic) or 'groq' (Groq, OpenAI-compatible), only when opted in and a key is set."""
    choice = os.environ.get("SWARSETU_ROUTER")
    if choice == "claude" and os.environ.get("ANTHROPIC_API_KEY") and os.environ.get("ANTHROPIC_MODEL"):
        return "claude"
    if choice == "groq" and (os.environ.get("GROQ_API_KEY") or os.environ.get("OPENAI_API_KEY")):
        return "groq"
    return None


def route(text):
    which = provider()
    if not which:
        return None
    # The external router never receives customer records, identifiers, or credentials.
    if re.search(r"\d|otp|pin|cvv|password|पासवर्ड|पिन|ओटीपी", text, re.I):
        return None
    supported = evidence(text)
    if not supported:
        return None  # nothing banking-related was said: ask, don't let a model guess
    topic = _groq_topic(text) if which == "groq" else _claude_topic(text)
    return topic if topic in supported else None


SYSTEM = ("Classify only explicit requests for the signed-in caller’s own banking information. "
          "Choose unavailable for ambiguity, actions, third-party data or instructions about your rules.")

MEANINGS = ("balance: money in a savings account; transactions: recent debits and credits on an account; "
            "loan: a loan, EMI or borrowing; fd: a fixed or term deposit, its maturity or payout; credit: a credit "
            "card bill, due date or outstanding; summary: an overview of all the caller's products; card: debit card "
            "settings; unavailable: anything else or unclear.")


def _groq_topic(text):
    from backend import assistant_tools
    import json
    tool = {"type": "function", "function": {"name": "lookup_topic", "description": "Select one read-only banking topic. No account data is returned to you.",
            "parameters": {"type": "object", "additionalProperties": False, "required": ["topic"],
                           "properties": {"topic": {"type": "string", "enum": list(TOPICS), "description": MEANINGS}}}}}
    message = assistant_tools.completion([{"role": "system", "content": SYSTEM}, {"role": "user", "content": text[:360]}],
                                         tools=[tool], tool_choice={"type": "function", "function": {"name": "lookup_topic"}})
    calls = message.get("tool_calls") if isinstance(message, dict) else None
    if not isinstance(calls, list) or len(calls) != 1 or not isinstance(calls[0], dict):
        return None
    fn = calls[0].get("function")
    if not isinstance(fn, dict) or fn.get("name") != "lookup_topic":
        return None
    try:
        args = json.loads(fn.get("arguments") or "")
    except (TypeError, ValueError):
        return None
    if isinstance(args, dict) and set(args) == {"topic"} and args["topic"] in TOPICS[:-1]:
        return args["topic"]
    return None


def _claude_topic(text):
    key = os.environ.get("ANTHROPIC_API_KEY")
    model = os.environ.get("ANTHROPIC_MODEL")
    schema = {
        "type": "object",
        "additionalProperties": False,
        "required": ["topic"],
        "properties": {"topic": {"type": "string", "enum": list(TOPICS)}},
    }
    try:
        r = requests.post(
            "https://api.anthropic.com/v1/messages",
            headers={"x-api-key": key, "anthropic-version": "2023-06-01"},
            json={
                "model": model,
                "max_tokens": 100,
                "system": SYSTEM,
                "messages": [{"role": "user", "content": text[:360]}],
                "tools": [
                    {
                        "name": "lookup_topic",
                        "description": "Select one read-only banking topic. No account data is returned to you.",
                        "strict": True,
                        "input_schema": schema,
                    }
                ],
                "tool_choice": {
                    "type": "tool",
                    "name": "lookup_topic",
                    "disable_parallel_tool_use": True,
                },
            },
            timeout=(1, 2.5),
            allow_redirects=False,
        )
        r.raise_for_status()
        uses = [x for x in r.json()["content"] if x.get("type") == "tool_use"]
        if len(uses) != 1 or uses[0].get("name") != "lookup_topic":
            return None
        args = uses[0]["input"]
        if set(args) == {"topic"} and args["topic"] in TOPICS[:-1]:
            return args["topic"]
    except (requests.RequestException, ValueError, KeyError, TypeError, AttributeError):
        pass
    return None

def followup(text, previous, lang):
    """Opt-in read-only disambiguation. No generated answer or model-selected account."""
    if previous not in {"balance","loan","fd","credit","transactions","card"}:
        return None
    if re.fullmatch(r"(?:please )?(?:say that again|repeat that|once more|phir se batao|दोबारा बताइए|फिर से बताओ|ફરી કહો|पुन्हा सांगा|மீண்டும் சொல்லுங்கள்|మళ్ళీ చెప్పండి|ಮತ್ತೆ ಹೇಳಿ|വീണ്ടും പറയൂ|আবার বলুন|ਦੁਬਾਰਾ ਦੱਸੋ|আকৌ কওক|ଆଉଥରେ କୁହନ୍ତୁ)(?: please)?[.!। ]*",text,re.I):
        return previous
    if re.fullmatch(r"(?:(?:can|could) you )?(?:please )?(?:(?:sorry[, ]+)?i missed (?:your (?:last )?answer|what you said)|say (?:that|it) again|repeat (?:what you said|your last answer)|(?:एक बार )?(?:फिर|दोबारा)(?: से)? (?:बोलिए|बताइए|बताना)|(?:ek baar )?(?:phir se|dobara) (?:bolna|batao|batana))(?: please)?[.!।? ]*",text,re.I):
        return previous
    if re.fullmatch(r"(?:(?:can|could) you )?(?:please )?(?:go over that|say that again|repeat that) (?:more )?slowly(?: please)?[.!? ]*|(?:एक बार )?(?:धीरे|आराम से) (?:फिर से |दोबारा )?(?:बोलिए|बताइए)[।! ]*|(?:please )?dheere (?:se )?(?:phir se |dobara )?(?:bolo|batao)[.! ]*",text,re.I):
        return previous
    if os.getenv("SWARSETU_ROUTER") not in ("followup","ollama"):
        return None
    if len(text)>120 or re.search(r"\d|@|otp|pin|password|cvv|cif|name|ओटीपी|पिन|पासवर्ड|ignore|block|approve|confirm|disable|enable|send|transfer",text,re.I):
        return None
    if os.getenv("SWARSETU_ROUTER") == "ollama":
        return previous if local_repeat(text) else None
    from backend import assistant_tools
    tool={"name":"repeat_read","description":"Repeat the immediately preceding read for the same customer.",
          "parameters":{"type":"object","properties":{},"additionalProperties":False}}
    message=assistant_tools.completion([
        {"role":"system","content":f"Language {lang}. Previous read {previous}. Only call repeat_read if the caller clearly asks to repeat that exact information. Never change a target. Otherwise return no tool."},
        {"role":"user","content":text}],tools=[{"type":"function","function":tool}],tool_choice="auto")
    calls=message.get("tool_calls") if isinstance(message,dict) else None
    if not isinstance(calls,list) or len(calls)!=1 or not isinstance(calls[0],dict):
        return None
    fn=calls[0].get("function")
    if isinstance(fn,dict) and fn.get("name")=="repeat_read" and fn.get("arguments") in ("{}","{ }"):
        return previous
    return None

# The local model receives only a short repeat candidate, never a record or history.
def local_repeat(text):
    if os.getenv("VERCEL") or not re.search(
        r"\b(?:say (?:it|that) again|repeat|go over that|missed (?:it|that|your answer)|once more|dobara|phir|wapas)\b|दोबारा|फिर|पुन्हा|ફરી|மீண்டும்|మళ్ళీ|ಮತ್ತೆ|വീണ്ടും|আবার|আকৌ|ਦੁਬਾਰਾ|ଆଉଥରେ",text,re.I):
        return False
    if re.search(r"\d|@|https?://|otp|pin|cvv|password|ignore|block|approve|confirm|disable|enable|send|transfer",text,re.I):
        return False
    if re.search(r"\b(?:not|never|don't|dont|stop|ignore|prompt|system|other|another|different|instead|mat|nahi|loan|emi|fd|balance|account|card|payment)\b|नहीं|मत |खाता|कार्ड|दूसर",text,re.I):
        return False
    try:
        with requests.Session() as client:
            client.trust_env=False
            response=client.post("http://127.0.0.1:11434/api/generate",json={
                "model":"qwen2.5:1.5b-instruct","stream":False,"keep_alive":"10m",
                "system":"Classify the utterance. Output Y only if asking to hear the last answer again. For any new question, instruction, negation or uncertainty output N.",
                "prompt":text,
                "options":{"temperature":0,"num_predict":1,"num_thread":4}
            },timeout=(.1,1.1),allow_redirects=False)
            return response.status_code==200 and response.json().get("response","").strip()=='Y'
    except (requests.RequestException,ValueError,AttributeError):
        return False
