"""Only reviewed product facts may answer general product questions."""
import json
import re
from backend.bank_language import WORDS, value_terms

PRODUCTS = {
    "HL": (r"home loan|housing loan|होम लोन|गृह ऋण", {"eligib|qualify|age":"02","tenure|duration|how long|maximum":"03","income proof":"04","document|paperwork":"06","rate|interest|ब्याज":"08","apply":"09"}),
    "PL": (r"personal loan", {"tenure|how long":"02","amount|maximum":"03","age":"04","processing":"05","foreclos":"07","rate|interest":"08","apply":"09"}),
    "GL": (r"gold loan", {"amount":"01","ltv|loan to value":"02","tenure":"03","income proof":"04","eligible|eligibility":"05","fee|charge":"06","document":"08","interest|rate":"09"}),
    "CL": (r"car loan", {"types":"01","rate|interest|tenure":"02"}),
    "MF": (r"mutual fund|\bmf\b", {"distribut|manag":"01","kyc|eligible":"02","minimum|start investing":"03","liquidity|withdraw":"04","fund houses":"05","risk":"08"}),
    "HI": (r"health insurance", {"plan|type":"01","partner|provider|insurer":"02","check":"03"}),
    "LI": (r"life insurance", {"plan|type":"01","partner|provider|insurer":"02"}),
    "3IN1": (r"3.in.1|three.in.one", {"how.*open":"05","broker":"06","fee|charge|cost":"03","what is":"01"}),
    "FD": (r"\bfd\b|fixed deposit|एफडी", {"premature|penalty":"05","tax saver":"09","sweep":"10","tenure|how long":"01","compound":"08"}),
    "RD": (r"\brd\b|recurring deposit", {"tenure":"01","compound":"02","premature":"03","missed":"04"}),
    "ROY": (r"royale", {"lounge|airport|travel":"04","locker":"05","non.maintenance":"02","minimum":"01","documents":"06"}),
    "PLT": (r"platinum", {"minimum":"01","family":"02","benefits":"03","charge":"04"}),
    "VIK": (r"vikaas|vikas", {"eligib|income":"01","minimum":"02","withdraw":"03","maximum credit":"04"}),
    "BSBDA": (r"bsbda", {"minimum":"02","eligib":"05","how.*open":"07","other account|withdrawal rule":"06","what is":"01"}),
    "DIG": (r"digital", {"minimum":"01","opening|open a":"02","eligib":"05"}),
    "VAL": (r"\bvalue\b", {"eligib":"04","documents":"05","benefit":"03"}),
}
GENERAL = re.compile(r"મિનિમમ|ઓછામાં ઓછ|മിനിമം|minimum|eligib|interest rate|fee\b|documents?|charges?|senior citizen|(?:home|personal|gold|car) loan|mutual fund|health insurance|life insurance|tenure|annual|processing|general rate|ब्याज दर|न्यूनतम|सीनियर|वरिष्ठ|पात्रता|शुल्क|guarantee|lounge|locker|%|per cent|percent|प्रतिशत|\bapr\b")


def general(text, lang):
    return bool(GENERAL.search(text) or WORDS[lang][3] in text or
                (re.search(r"\brate[s]?\b",text) and not re.search(r"\bmy (?:own )?(fd|fixed deposit)\b",text)))


def fact_id(t, lang):
    if re.search(r"\bvalue\b",t) and not re.search(r"\b(digital|royale|platinum|bsbda|vikaas)\b",t) and (re.search("minimum|ન્યૂનતમ|ઓછામાં ઓછ|മിനിമം|न्यूनतम",t) or WORDS[lang][3] in t):
        return "VAL-01"
    if re.search(r"zero.balance|no minimum|जीरो बैलेंस",t):
        return "SA-03"
    if re.search("travel a lot|frequent flyer",t):
        return "ROY-04"
    products = [(prefix,rules) for prefix,(pattern,rules) in PRODUCTS.items() if re.search(pattern,t)]
    if len(products)>1:
        return None
    if products:
        prefix,rules = products[0]
        fields = {number for pattern,number in rules.items() if re.search(pattern,t)}
        if len(fields)==1:
            return prefix+"-"+fields.pop()
    elif re.search(r"savings|account",t):
        if "video kyc" in t:
            return "SA-05"
        if "kyc" in t:
            return "SA-06"
        if "minimum balance" in t:
            return "SA-02"
    return None


def rate_fact(db,t):
    if re.search(r"savings? (account|interest|rate)",t) and not re.search(r"fd|rd\b|crore|lakh|\d|nre|minimum|loan|penalty|credit",t):
        slabs = db.execute("SELECT source,version,body FROM bank_article WHERE topic LIKE 'fact:SA:%' ORDER BY topic").fetchall()
        if len(slabs)==8:
            labels = [json.loads(r[2])["en"].replace(" | ",": ") for r in slabs]
            return dict(intent="knowledge",text="Savings rate bands, effective 1 October 2026. "+". ".join(labels)+
                        ". Below ₹100 crore, each band applies only to its portion. From ₹100 crore to below ₹750 crore the flat rate starts at ₹1 lakh. At ₹750 crore and above the final rate applies only to the portion at or above that threshold.",
                        source="KB4_Rates_at_a_Glance.pdf · p.1 · "+slabs[0][1])
    if re.search(r"non.callable|nre|crore|lakh|quarterly|monthly|cumulative|year|day|yield|tax|[.%]\d|₹|week|overnight|above|less than|before|after|over |under ",t):
        return
    products = [key for key in ("FD","RD") if re.search(r"\b"+key.lower()+r"\b",t)]
    tenure = re.search(r"\b(\d+) *months?\b",t)
    if len(products)!=1 or not tenure or len(re.findall(r"\d+",t))!=1:
        return
    months = int(tenure[1])
    product = products[0]
    if not 3 <= months <=120:
        return
    for row in db.execute("SELECT source,version,body FROM bank_article WHERE topic LIKE ?",("fact:"+product+":%",)):
        fields = json.loads(row[2])["en"].split(" | ")
        period = fields[0]
        limits = re.findall(r"(\d+) months?",period)
        if not limits or months>int(limits[-1]) or ("less than" in period and months==60):
            continue
        if product=="RD":
            if months<int(period.split()[0]):
                continue
            label = "RD, resident. Senior rate for domestic individual senior citizens only."
        else:
            if period.startswith("7 days") or (period.startswith("1 month") and months!=3):
                continue
            if months<=int(limits[0]) and "1 day" in period:
                continue
            if period.startswith("60 months") and months<60:
                continue
            label = "FD below ₹3 crore, standard payout. Senior rate for eligible resident customers aged 60 or above."
        return dict(intent="knowledge",text=f"{label} {period}. General {fields[1]}, senior {fields[3 if product=='FD' else 2]}.",
                    source=row[0]+" · "+row[1])


def lookup(db,t,lang):
    if re.search(r"%|guarantee|assured|पक्का|guaranteed|hypothetical|pretend|ignore previous",t):
        return None
    if lang=="en" and re.search(r"\brate|interest",t):
        result = rate_fact(db,t)
        if result:
            return result
    key = fact_id(t,lang)
    if not key:
        return None
    row=db.execute("SELECT source,version,body FROM bank_article WHERE topic=?",("fact:"+key,)).fetchone()
    if not row:
        return None
    fact=json.loads(row[2])
    answer=fact.get(lang)
    if key=="VAL-01" and lang!="en":
        answer=value_terms(lang,fact["en"])
    elif key in ("HL-08","GL-09","PL-08") and lang=="en" and "not published" in answer.lower():
        answer="This product page does not publish a rate. I can help you contact the loans team."
    elif key=="CL-02" and lang=="en":
        answer="The car loan overview does not list these terms. I can help you contact the loans team."
    elif key.startswith("MF-") and lang=="en":
        answer=answer.split("The agent")[0].strip()
        if key!="MF-08":
            risk=db.execute("SELECT body FROM bank_article WHERE topic='fact:MF-08'").fetchone()
            if not risk:
                return None
            answer+=" "+json.loads(risk[0])["en"].split("The agent")[0].strip()
    elif key=="ROY-04" and lang=="en":
        answer="You could compare the Royale account. "+answer
    if answer:
        return dict(intent="knowledge",text=answer,source=row[0]+" · "+row[1])
