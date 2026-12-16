"""Grounded product answers from the team-compiled AU knowledge base.

Nothing here generates text. Each answer is a fixed template filled with
facts from data/kb/au_kb_facts.json, and every reply lists the fact IDs and
source section it used. Questions the facts do not cover return None, so the caller
falls back to the existing reviewed cards or declines.

English lives in this file. Every other language has data/kb/i18n/<lang>.json with
the words that identify a question, the rate templates and one spoken
sentence per fact. test_kb checks that each translation carries exactly the
numbers of the English sentence. The translations are authored and have not
had native-speaker review yet.
"""
import json
import re
import unicodedata
from functools import lru_cache
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1] / 'data' / 'kb'
MONTH = 30.4375

@lru_cache(maxsize=1)
def data():
    return json.loads((ROOT / 'au_kb_facts.json').read_text(encoding='utf-8'))

@lru_cache(maxsize=None)
def pack(lang):
    path = ROOT / 'i18n' / f'{lang}.json'
    base = json.loads(path.read_text(encoding='utf-8')) if path.exists() else {}
    # Credit-card (KB5) and account-opening wording lives in one extra file, merged per language.
    extra = json.loads((ROOT / 'cards_i18n.json').read_text(encoding='utf-8')).get(lang, {})
    words = base.setdefault('words', {})
    for concept, cues in extra.get('words', {}).items():
        words[concept] = list(words.get(concept, [])) + cues
    base.setdefault('spoken', {}).update(extra.get('spoken', {}))
    return base

# English (and romanized) cues. They apply in every language because callers
# often use English banking words whatever language they speak.
EN = {
    'fd': r'\bf\.?d\b|fixed deposit|term deposit', 'rd': r'\br\.?d\b|recurring deposit', 'savings': r'saving', 'deposit': r'deposit',
    'rate': r'interest|\brate|\broi\b|byaa?j|kitna milega', 'senior': r'senior|\b60\b', 'monthly': r'monthly payout|monthly interest|har mahine',
    'minbal': r'minimum balance|min(?:imum)? bal|\bamb\b|average monthly balance|zero balance', 'zero': r'zero',
    'premature': r'premature|break|before maturity|early|withdraw|\btod', 'tax': r'tax sav|80c', 'rdmiss': r'miss|skip|chhoot|premature|break|close',
    'lounge': r'lounge', 'locker': r'locker', 'loan': r'\bloan',
    'pl': r'personal loan', 'hl': r'home loan|housing loan|ghar ke liye loan', 'gl': r'gold loan|sone par loan', 'cl': r'car loan|vehicle loan|gaadi',
    'mf': r'mutual fund|\bsip\b', 'demat': r'3[- ]in[- ]1|three in one|demat|trading account',
    'health': r'health insurance|mediclaim', 'life': r'life insurance|term plan|term insurance',
    'eligib': r'eligib|\bage\b|umar|kaun le sakta|who can (?:get|apply|have|take)|qualif', 'fee': r'\bfees?\b|charge|processing|lifetime free|annual|joining', 'foreclose': r'foreclos|prepay|pre-?close|close early|jaldi band',
    'docs': r'document|papers?|kaagaz|kagaz', 'tenure': r'tenure|how long|kitne saal', 'amount': r'how much|amount|maximum|kitna loan',
    'bsbda': r'bsbda|basic saving', 'vikaas': r'vikaa?s', 'digital': r'digital', 'value': r'\bvalue\b', 'platinum': r'platinum', 'royale': r'royale',
    'year': r'years?|yrs?|saal\b|sal\b', 'month': r'months?|mahine|mahina', 'day': r'days?|din\b',
    # Credit cards (KB5)
    'cc': r'credit ?cards?|\bcc\b', 'zenp': r'zenith ?(?:\+|plus)', 'zen': r'zenith', 'altp': r'altura ?(?:\+|plus)',
    'alt': r'altura', 'vet': r'vetta', 'lit': r'\blit\b',
    'reward': r'reward|points?\b|cash ?back', 'milestone': r'milestone|bonus|birthday',
    'benefit': r'benefit|feature|fuel|mark-?up|forex|foreign|concierge|insurance|cover\b|offers?\b|perks?|fayd|faayd',
    'welcome': r'welcome|metal', 'protect': r'liability|credit shield|protection', 'howworks': r'how (?:does|do) .{0,20}work|customi|kaise kaam',
    'charges': r'interest rate|late (?:payment )?(?:fee|charge)|finance charge|mitc|key fact',
    'open': r'open(?:ing)? (?:an? |a new |my |new )?(?:\w+ )?(?:savings )?account|account (?:kaise )?khol|khata khol|naya khata',
}
NUMBERS = {'one': 1, 'two': 2, 'three': 3, 'four': 4, 'five': 5, 'ten': 10, 'ek': 1, 'do': 2, 'teen': 3, 'paanch': 5, 'panch': 5}

def _starts_word(text, at):
    """True when text[at] begins a word: Indian languages add endings, so only the left edge is checked."""
    return at == 0 or not (text[at - 1].isalnum() or unicodedata.category(text[at - 1]).startswith('M'))

CHILLU = str.maketrans({'ൺ': 'ണ', 'ൻ': 'ന', 'ർ': 'ര', 'ൽ': 'ല', 'ൾ': 'ള', 'ൿ': 'ക'})

def _stems(word):
    """The word as written, plus the stem it keeps when an ending is added (கடன் -> கடனுக்கு, ലോൺ -> ലോണിന്)."""
    out = {word}
    if word and 'VIRAMA' in unicodedata.name(word[-1], ''): out.add(word[:-1])
    if word.endswith('ം'): out.add(word[:-1])
    if word[-1:] and word[-1] in 'ൺൻർൽൾൿ': out.add(word.translate(CHILLU))
    return out

def _contains(text, word):
    for stem in _stems(word):
        at = text.find(stem)
        while at != -1:
            if _starts_word(text, at): return True
            at = text.find(stem, at + 1)
    return False

def has(text, concept, lang):
    if re.search(EN[concept], text): return True
    return any(_contains(text, plain(w)) for w in pack(lang).get('words', {}).get(concept, ()))

def tenure_days(text, lang='en'):
    """Return a tenure in days if the caller named one, such as '2 years' or '18 months'."""
    text = re.split(r"\b(?:no wait|sorry|actually|i mean|rather|instead make it)\b",text)[-1]
    tens = "twenty thirty forty fifty sixty seventy eighty ninety".split()
    ones = "one two three four five six seven eight nine".split()
    text = re.sub(r"\b("+"|".join(tens)+r")[ -]("+"|".join(ones)+r")\b",
                  lambda m:str((tens.index(m[1])+2)*10+ones.index(m[2])+1),text)
    numbers = {**NUMBERS, **pack(lang).get('numbers', {})}
    for m in re.finditer(r'(\d+(?:\.\d+)?|' + '|'.join(map(re.escape, numbers)) + r')\s*', text):
        if not _starts_word(text, m.start()): continue
        rest, raw = text[m.end():m.end() + 14], m[1]
        value = float(numbers.get(raw, raw) if raw in numbers else raw)
        for unit, days in (('year', 12 * MONTH), ('month', MONTH), ('day', 1)):
            if re.match(EN[unit], rest) or any(rest.startswith(w.casefold()) for w in pack(lang).get('words', {}).get(unit, ())):
                return value * days
    return None

def _band(table, days):
    for row in table:
        if days <= row['hi']:
            return row if days >= table[0]['lo'] else None
    return None

def tenure_label(label, lang):
    """Say a tenure band such as '18 months 1 day to 24 months' in the caller's language."""
    words = pack(lang).get('band')
    if not words: return label
    sides = label.split(' to ')
    unit_of_last = re.findall(r'(month|day)', sides[-1])[-1]
    def say(side):
        parts = re.findall(r'(\d+)(?: (month|day)s?)?', side)
        return ' '.join(f"{n} {words[u or unit_of_last]}" for n, u in parts)
    if len(sides) == 1: return say(sides[0])
    end = say(sides[1].replace('less than ', ''))
    if 'less than' in sides[1]: end = words['lt'].format(b=end)
    return words['range'].format(a=say(sides[0]), b=end)

def say_date(text, lang):
    names = pack(lang).get('months')
    if not names: return text
    d, m, y = text.split()
    return f"{d} {names[['January','February','March','April','May','June','July','August','September','October','November','December'].index(m)]} {y}"

EN_RATES = dict(
    fd_one='For a {who}fixed deposit of {tenure}, the rate is {rate} a year{payout}. These rates are effective {eff} and are for deposits below ₹3 crore.',
    fd_top='AU\'s general fixed deposit rates go up to {g} a year, for 30 months 1 day to 36 months, and senior citizens get up to {s} for the same tenure. Rates are for deposits below ₹3 crore, effective {eff}. Which tenure should I check for the exact rate?',
    rd_one='For a {who}recurring deposit of {tenure}, the rate is {rate} a year, effective {eff}.',
    rd_top='Recurring deposit rates go up to {g} a year for 31 to 36 months, and {s} for senior citizens, effective {eff}. Which tenure should I check for the exact rate?',
    sa='Savings interest is paid monthly and depends on the balance: 2.50% below ₹3 lakh, 2.75% from ₹3 lakh, 3.50% from ₹5 lakh and 6.50% from ₹10 lakh, applied slab by slab. The highest rate, 7%, applies only to balances from ₹100 crore, and rates are effective {eff}.',
    no_band='Fixed deposits are available from 7 days to 10 years. Could you tell me a tenure in that range?',
    senior='senior citizen ', payout=' with monthly payout')

def _rate_answer(text, lang):
    r = data()['rates']
    w = {**EN_RATES, **pack(lang).get('rates', {})}
    senior = has(text, 'senior', lang) and not re.search(r"not (?:a )?senior|non[- ]senior|senior nahi|सीनियर नहीं",text)
    who = w['senior'] if senior else ''
    days = tenure_days(text, lang)
    if has(text, 'fd', lang) or (not has(text, 'rd', lang) and not has(text, 'savings', lang) and has(text, 'deposit', lang)):
        if days is None:
            return w['fd_top'].format(g=r['fd'][8]['general'], s=r['fd'][8]['senior'], eff=say_date(r['fd_effective'], lang)), ['RATES-FD'], r['fd_url']
        row = _band(r['fd'], days)
        if not row: return w['no_band'], ['RATES-FD'], r['fd_url']
        monthly = has(text, 'monthly', lang) and row['monthly_general'] != '–'
        key = ('monthly_' if monthly else '') + ('senior' if senior else 'general')
        eff = r['fd_senior_effective'] if senior and not monthly else r['fd_effective']
        return w['fd_one'].format(who=who, tenure=tenure_label(row['tenure'], lang), rate=row[key], payout=w['payout'] if monthly else '',
                                  eff=say_date(eff, lang)), ['RATES-FD'], r['fd_url']
    if has(text, 'rd', lang):
        if days is None:
            return w['rd_top'].format(g=r['rd'][7]['general'], s=r['rd'][7]['senior'], eff=say_date(r['rd_effective'], lang)), ['RATES-RD'], r['rd_url']
        row = _band(r['rd'], days) or r['rd'][-1]
        return w['rd_one'].format(who=who, tenure=tenure_label(row['tenure'], lang), rate=row['senior' if senior else 'general'],
                                  eff=say_date(r['rd_effective'], lang)), ['RATES-RD'], r['rd_url']
    if has(text, 'savings', lang):
        return w['sa'].format(eff=say_date(r['sa_effective'], lang)), ['RATES-SA'], r['sa_url']
    return None

ACCOUNTS = [('bsbda', 'BSBDA-02'), ('vikaas', 'VIK-02'), ('digital', 'DIG-01'), ('value', 'VAL-01'), ('platinum', 'PLT-01'), ('royale', 'ROY-01')]
LOANS = ['pl', 'hl', 'gl', 'cl']
LOAN_ASPECTS = {  # aspect -> fact suffixes per loan
    'eligib': dict(hl=['02'], pl=['04'], gl=['05'], cl=['02']),
    'fee': dict(hl=['08'], pl=['05', '06'], gl=['06'], cl=['02']),
    'foreclose': dict(hl=['08'], pl=['07'], gl=['06'], cl=['02']),
    'docs': dict(hl=['06'], pl=['09'], gl=['08'], cl=['02']),
    'tenure': dict(hl=['03'], pl=['02'], gl=['03'], cl=['02']),
    'amount': dict(hl=['03'], pl=['03'], gl=['01', '02', '04'], cl=['02']),
    'rate': dict(hl=['08'], pl=['08'], gl=['09'], cl=['02']),
}
LOAN_SUMMARY = {'hl': ['HL-01', 'HL-03'], 'pl': ['PL-01', 'PL-02', 'PL-03'], 'gl': ['GL-01', 'GL-02', 'GL-03'], 'cl': ['CL-01', 'CL-02']}

CARDS = ('zenp', 'zen', 'altp', 'alt', 'vet', 'lit')  # longest names first: "Zenith+" before "Zenith"
CARD_ASPECTS = {  # aspect -> fact per card
    'eligib': dict(zenp=['ZENP-06', 'CC-01'], zen=['CC-01'], altp=['CC-01'], alt=['CC-01'], vet=['CC-01'], lit=['CC-01']),
    'lounge': dict(zenp=['ZENP-03'], zen=['ZEN-02'], altp=['ALTP-03'], alt=['ALT-02'], vet=['VET-03'], lit=['LIT-03']),
    'welcome': dict(zenp=['ZENP-01']),
    'milestone': dict(zenp=['ZENP-02'], zen=['ZEN-01'], altp=['ALTP-02'], alt=['ALT-01'], vet=['VET-02'], lit=['LIT-04']),
    'reward': dict(zenp=['ZENP-02'], zen=['ZEN-01'], altp=['ALTP-01'], alt=['ALT-01'], vet=['VET-01'], lit=['LIT-04']),
    'protect': dict(lit=['LIT-05'], vet=['VET-04'], zen=['ZEN-03'], alt=['ALT-03'], altp=['ALTP-04'], zenp=['ZENP-04']),
    'benefit': dict(zenp=['ZENP-04'], zen=['ZEN-03'], altp=['ALTP-04'], alt=['ALT-03'], vet=['VET-04'], lit=['LIT-04']),
    'fee': dict(zenp=['ZENP-05'], zen=['ZEN-04'], altp=['ALTP-05'], alt=['ALT-04'], vet=['VET-05'], lit=['LIT-02']),
    'howworks': dict(lit=['LIT-01']),
}
CARD_SUMMARY = dict(zenp=['ZENP-01', 'ZENP-05'], zen=['ZEN-01', 'ZEN-04'], altp=['ALTP-01', 'ALTP-05'],
                    alt=['ALT-01', 'ALT-04'], vet=['VET-01', 'VET-05'], lit=['LIT-01', 'LIT-02'])
ACCOUNT_DOCS = [('digital', 'DIG-02'), ('value', 'VAL-05'), ('royale', 'ROY-06'), ('bsbda', 'BSBDA-07'), ('vikaas', 'VIK-05')]


def _card_facts(text, lang):
    """KB5 credit-card questions. Interest and late charges are not in the KB and are never quoted."""
    h = lambda c: has(text, c, lang)
    card = next((c for c in CARDS if h(c)), None)
    if not card and not h('cc'):
        return None
    if h('charges'):
        return ['CC-02']
    if card:
        for aspect, ids in CARD_ASPECTS.items():
            if h(aspect) and card in ids:
                return ids[card]
        return CARD_SUMMARY[card]
    if h('eligib') or h('docs'): return ['CC-01']
    if h('lounge'): return ['CC-LOUNGE']
    if h('fee'): return ['CC-FEES']
    return ['CC-LIST']


def _topic_facts(text, lang):
    """Return the fact IDs a non-rate product question asks about, or None."""
    h = lambda c: has(text, c, lang)
    if lang == 'en' and h('royale') and re.search(r"penalty|shortfall|non.maintenance|minimum balance charge",text):
        return ['ROY-02']
    cards = _card_facts(text, lang)
    if cards: return cards
    if (h('docs') or h('open')) and not h('minbal') and not any(h(loan) for loan in LOANS + ['loan', 'fd', 'rd', 'mf', 'demat']):
        named = [fid for name, fid in ACCOUNT_DOCS if h(name)]
        if named: return named
        return ['SA-06', 'SA-04'] if h('docs') else ['SA-04', 'SA-06']
    if h('minbal'):
        named = [fid for name, fid in ACCOUNTS if h(name)]
        if named: return named
        return ['DIG-01', 'BSBDA-02', 'SA-02'] if h('zero') else ['SA-02']
    if h('fd') and h('premature'): return ['FD-05', 'FD-06']
    if h('tax'): return ['FD-09'] if h('fd') or h('deposit') else None
    if h('rd') and h('rdmiss'): return ['RD-03', 'RD-04']
    if h('lounge'): return ['ROY-04']
    if h('locker'): return ['PLT-03', 'ROY-05']
    for loan in LOANS:
        if h(loan):
            if h('foreclose') or re.search("फोरक्लो|फ़ोरक्लो|समय से पहले बंद|टाइम से पहले बंद",text):
                return [f'{loan.upper()}-{n}' for n in LOAN_ASPECTS['foreclose'].get(loan,[])]
            for aspect, ids in LOAN_ASPECTS.items():
                if h(aspect): return [f'{loan.upper()}-{s}' for s in ids[loan]]
            return LOAN_SUMMARY[loan]
    if h('mf'): return ['MF-01', 'MF-03', 'MF-08']
    if h('demat'): return ['3IN1-01', '3IN1-02', '3IN1-03', '3IN1-05']
    if h('health'): return ['HI-01', 'HI-02', 'INS-04']
    if h('life'): return ['LI-01', 'LI-02', 'INS-04']
    return None

# What the agent says for each fact. Each sentence restates its fact only;
# test_kb checks that every number here also appears in the fact itself.
SPOKEN = {
 'SA-02': 'Generally, AU savings accounts need an average monthly balance of ₹10,000 at urban branches or ₹5,000 at core branches; some account types differ.',
 'DIG-01': 'The AU Digital Savings Account is a zero balance account.',
 'BSBDA-02': 'The BSBDA basic savings account has no average monthly balance requirement.',
 'VIK-02': 'The Vikaas account needs an average monthly balance of ₹1,000, waived if ₹5,000 is credited in a month or with an active PMJJBY, PMSBY or APY scheme.',
 'VAL-01': 'The Value account needs an average monthly balance of ₹10,000 at urban branches or an FD of ₹1,00,000, and ₹5,000 at core branches or an FD of ₹50,000.',
 'PLT-01': 'The Platinum account needs a combined average monthly balance of ₹25,000 across the family group.',
 'ROY-02': 'There is no charge for the opening month and the next three months. After that, it is 6% of the monthly balance shortfall, capped at ₹600 a month.',
 'ROY-01': 'The Royale account needs a combined average monthly balance above ₹1 lakh for the family group, or a group FD of ₹20 lakh for at least 6 months.',
 'FD-05': 'If you close an FD early, you get the lower of the rate for the original tenure or the rate for the time it actually ran, with a 1% penalty.',
 'FD-06': 'A domestic FD closed within 7 days earns no interest.',
 'FD-09': 'The AU 5 Year Tax Saving FD has a fixed 60 month tenure and offers tax savings up to ₹1,50,000.',
 'RD-03': 'If you close an RD early, you get the rate for the time it ran, with a 1% penalty. Within the first month, you get back only the principal, with no interest and no penalty.',
 'RD-04': 'If an instalment is missed, the bank retries for 5 days. After 8 missed instalments in a row, it may close the RD.',
 'ROY-04': 'With the AU Royale Debit Card you get 8 complimentary domestic airport lounge visits a year, if you spent ₹5,000 or more on the card in the previous calendar quarter.',
 'PLT-03': 'The Platinum account gives a lifetime 25% discount on lockers.',
 'ROY-05': 'The Royale account gives a 50% locker discount, for 1 locker per family group, subject to availability.',
 'HL-01': 'AU offers home purchase, construction, improvement, balance transfer, top-up, and land purchase and construction loans.',
 'HL-02': 'For a home purchase loan you must be an Indian resident aged at least 21. At loan maturity you can be at most 65, or your retirement age if earlier, if salaried, and 75 if self-employed.',
 'HL-03': 'Home loans run from 1 to 20 years, with a minimum loan of ₹2,00,000.',
 'HL-06': 'For a home loan you need ID, age and address proof; income proof such as salary slips or Form 16, or ITRs for 3 years if self-employed; the last 6 months\' bank statements; and the property papers.',
 'HL-08': 'AU doesn\'t publish home loan interest rates or charges on its website, so I can\'t quote them. I can connect you to the loans team.',
 'PL-01': 'The AU personal loan is unsecured, with no collateral.',
 'PL-02': 'You can repay it over 12 to 60 months.',
 'PL-03': 'You can apply for up to ₹15,00,000 as per AU\'s eligibility terms.',
 'PL-04': 'You need to be an Indian resident, at least 21 when you apply and at most 65 when the loan ends.',
 'PL-05': 'The processing fee is up to 4% of the approved amount, at least ₹2,000, plus taxes. The minimum is relaxed for Royale and IVY customers.',
 'PL-06': 'There are no administration or documentation charges. Stamp duty is as per state law, and overdue interest is 3% a month on the amount outstanding.',
 'PL-07': 'Closing it within 12 months of the last disbursement costs 5% of the outstanding balance; after 12 months, 3%.',
 'PL-08': 'AU doesn\'t publish personal loan interest rates on its website, so I can\'t quote one. I can connect you to the loans team.',
 'PL-09': 'You can apply in the AU 0101 app or on the website with OTP and a document upload, or at a branch.',
 'GL-01': 'Gold loans range from ₹20,000 to ₹1,00,00,000.',
 'GL-02': 'You can borrow up to 84% of your gold\'s value.',
 'GL-03': 'The tenure is 6 to 36 months.',
 'GL-04': 'No income proof is needed up to ₹10 lakh, if your credit history is satisfactory.',
 'GL-05': 'You must be an Indian resident aged 18 to 75 and own the jewellery, and the gold must be 18 to 22 carat.',
 'GL-06': 'Charges are processing up to ₹1,000, valuation up to ₹300, stamp duty as per state law, and 1.5% of the balance if you close within 90 days on a fixed-rate loan, plus GST.',
 'GL-08': 'You need ID and address proof, such as Aadhaar, passport, driving licence or voter ID, and your PAN.',
 'GL-09': 'AU doesn\'t publish gold loan interest rates on its website, so I can\'t quote one. I can connect you to the loans team.',
 'CL-01': 'AU offers personal and commercial car loans.',
 'CL-02': 'Car loan rates and terms aren\'t on the AU page I have, so I can connect you to the loans team.',
 'MF-01': 'AU is an AMFI-registered mutual fund distributor, ARN-124591. It distributes funds but doesn\'t manage them.',
 'MF-03': 'Most funds let you start with as little as ₹100.',
 'MF-08': 'Mutual fund investments are subject to market risks; please read all scheme-related documents carefully.',
 '3IN1-01': 'The 3-in-1 account links your AU savings account with a demat and trading account.',
 '3IN1-02': 'Only the trade amount is put on hold, so your money keeps earning savings interest until the trade goes through.',
 '3IN1-03': 'The demat and trading account is opened free of cost.',
 '3IN1-05': 'To open one, go to Wealth and Insurance, then Equity Trading, in the AU 0101 app, with your PAN, address proof and a photo.',
 'HI-01': 'AU offers hospitalisation, critical illness, personal accident, and top-up or super top-up health plans.',
 'HI-02': 'Its health insurance partners are Aditya Birla Health, Care Health and Star Health.',
 'INS-04': 'For premiums, cover or claims, I\'ll need to connect you to the insurance team.',
 'LI-01': 'AU offers savings, investment, health and term life insurance plans.',
 'LI-02': 'Its life insurance partners include LIC, SBI Life, HDFC Life, ICICI Life, Kotak Mahindra Life, Bajaj Life, Bharti AXA Life and Generali Central Life.',
 # Account opening (KB1)
 'SA-04': 'To open a savings account, keep your PAN and Aadhaar ready, fill in your details and fund the account. You can open it in the AU 0101 app, NetBanking, Video Banking or at a branch.',
 'SA-06': 'For KYC you need identity and address proof, such as Aadhaar, passport, voter ID, driving licence, an NREGA job card or an NPR letter. Income or employment proof is also required.',
 'DIG-02': 'The Digital Savings Account opens instantly and paperless through Video Banking with your Aadhaar and PAN. Keep the original PAN, a blank paper and a blue or black pen ready.',
 'VAL-05': 'For the Value account you need Aadhaar, passport, driving licence, voter ID or an NPR letter.',
 'ROY-06': 'For the Royale account you need the application form, a recent colour photo, KYC such as passport, voter ID or Aadhaar, and address proof such as a driving licence or utility bill.',
 'BSBDA-07': 'To open a BSBDA, visit a branch with your KYC documents and passport-size photographs.',
 'VIK-05': 'The Vikaas account can be opened at any AU branch.',
 # Credit cards (KB5). Each sentence restates its fact only.
 'CC-01': 'To get an AU credit card you must be a resident Indian: salaried 21 to 60 years old, or self-employed 25 to 65. Add-on cardholders must be over 18. The bank decides on each application.',
 'CC-02': "Interest and late payment charges aren't in my approved knowledge base; they are in the card's MITC and Key Fact Statement, so I won't quote them. I can connect you to the cards team.",
 'CC-03': 'These card details were read from AU pages on 13 December 2026 and can change.',
 'CC-LIST': "AU's credit cards in my knowledge base are LIT, Altura, Altura Plus, Vetta, Zenith and Zenith+. Which card, or which benefit, would you like to know about?",
 'CC-LOUNGE': 'For airport lounges: Zenith+ gives 16 domestic and 16 international visits a year; Zenith gives 8 domestic and 8 international a year after a spend condition; Vetta gives 1 domestic visit a quarter after ₹50,000 quarterly spend and 4 international a year; LIT sells lounge access as a ₹399 feature. Altura and Altura Plus list railway lounges only.',
 'CC-FEES': 'Annual fees: LIT is lifetime free, Altura ₹199, Altura Plus ₹499, Vetta ₹2,999, Zenith+ ₹4,999 and Zenith ₹7,999, plus taxes. Each paid card can be waived on enough spends.',
 'VET-01': 'The Vetta card gives 4 Reward Points per ₹100 at grocery and departmental stores, 2 per ₹100 on other retail spends, and 1 per ₹100 on insurance, utility and telecom.',
 'VET-02': 'Vetta gives 500 bonus points on ₹50,000 retail spends in a quarter and 1,000 more at ₹1 lakh, ₹1,000 of vouchers on ₹2.5 lakh spends in a year, and 1,000 bonus points for a purchase on your birthday.',
 'VET-03': 'Vetta gives 1 domestic airport lounge visit per quarter, which needs ₹50,000 spend in the quarter from 10 April 2026, 4 international lounge visits a year with Priority Pass, and 2 railway lounge visits per quarter.',
 'VET-04': 'Vetta also has air accident cover up to ₹50 lakh, a 3.49% cross-currency markup, a 1% fuel surcharge waiver up to ₹100 on ₹400 to ₹5,000 transactions, a global concierge and free add-on cards.',
 'VET-05': 'The Vetta annual fee is ₹2,999 plus taxes. The first year is waived on ₹40,000 retail spends within 90 days, and later years on ₹1,50,000 spends in the previous card year.',
 'ALT-01': 'The Altura card gives 2% cashback on groceries, departmental stores and utility bills, 1% on other retail spends, and an extra ₹50 on ₹10,000 of spends in a statement cycle.',
 'ALT-02': 'Altura gives 8 complimentary railway lounge visits a year. No airport lounge access is listed.',
 'ALT-03': 'Altura also has a 1% fuel surcharge waiver up to ₹100 on ₹400 to ₹5,000 transactions, free device protection, zero-fee EMI on purchases of ₹2,000 or more, and free add-on cards.',
 'ALT-04': 'The Altura annual fee is ₹199 plus GST. The first year is waived on ₹10,000 retail spends within 90 days, and later years on ₹40,000 spends in the previous card year.',
 'ALTP-01': 'The Altura Plus card gives 1.5% cashback on card-machine spends plus 1 Reward Point per ₹100 there, and 2X Reward Points on online spends.',
 'ALTP-02': 'Altura Plus gives 500 bonus Reward Points when retail spends reach ₹20,000 in a calendar month.',
 'ALTP-03': 'Altura Plus gives 8 complimentary IRCTC railway lounge visits for you and your family. No airport lounge access is listed.',
 'ALTP-04': 'Altura Plus also has a 1% fuel surcharge waiver up to ₹100 on ₹400 to ₹5,000 transactions, free device protection and lifetime free add-on cards.',
 'ALTP-05': 'The Altura Plus annual fee is ₹499 plus GST. The first year is waived on ₹20,000 retail spends within 90 days, and later years on ₹80,000 spends in the previous card year.',
 'ZEN-01': 'The Zenith card gives up to 5x Reward Points on dining, groceries and more, 1,000 bonus points on ₹50,000 spends in a statement cycle, and 2,500 bonus points for a purchase on your birthday.',
 'ZEN-02': 'Zenith gives 8 domestic airport lounge visits a year, 2 a quarter after ₹50,000 spends in the previous quarter, and 8 international visits a year with Priority Pass on request.',
 'ZEN-03': 'Zenith also has a 3.49% cross-currency markup, a 24x7 concierge, a 1% fuel surcharge waiver up to ₹100 on ₹400 to ₹5,000 transactions, and air accident cover and purchase protection.',
 'ZEN-04': 'The Zenith annual fee is ₹7,999 plus taxes. The first year is waived on ₹1,25,000 retail spends within 90 days, and later years on ₹5,00,000 spends in the previous card year.',
 'ZENP-01': 'Zenith+ is a metal card. The welcome benefit is a ₹5,000 brand voucher or 5,000 Reward Points, plus a complimentary Taj Epicure Preferred membership.',
 'ZENP-02': 'Zenith+ gives up to 2 Reward Points per ₹100 on dining, travel and international spends, plus monthly milestone benefits.',
 'ZENP-03': 'Zenith+ gives 16 domestic and 16 international airport lounge visits a year, 4 of each a quarter, and 4 airport meet-and-assist services a year.',
 'ZENP-04': 'Zenith+ has zero foreign markup, a 1% fuel surcharge waiver up to ₹1,000 a cycle on ₹400 to ₹5,000 transactions, up to 16 buy-one-get-one BookMyShow tickets a year, golf and a 24x7 concierge.',
 'ZENP-05': 'The Zenith+ joining and annual fee is ₹4,999 plus taxes, waived from the second year on ₹8 lakh net retail spends in the previous card year.',
 'ZENP-06': 'Zenith+ needs a monthly net income of ₹2.5 lakh, in addition to the common credit card rules.',
 'LIT-01': 'The LIT card is customisable: you choose features, pay only for those you use, and switch them on or off. Features start at ₹49 a quarter.',
 'LIT-02': 'The LIT card is lifetime free, with no joining or annual fee.',
 'LIT-03': 'On LIT, airport lounge access is a paid feature at ₹399, for up to 2 visits in 90 days.',
 'LIT-04': 'LIT features include a 1% fuel surcharge waiver for ₹49, extra 5% cashback on ₹10,000 or 2% on ₹15,000 as a ₹199 milestone feature, ZEE5 for ₹99, Amazon Prime for ₹299, and up to 10x Reward Points.',
 'LIT-05': 'LIT includes card liability cover up to ₹1.5 lakh and credit shield up to ₹1.5 lakh.',
}
# Spoken answers that bring together several facts cite every fact they use.
COMPOSITE = {'CC-LIST': ['CC-03'], 'CC-LOUNGE': ['ZENP-03', 'ZEN-02', 'VET-03', 'LIT-03', 'ALT-02', 'ALTP-03'],
             'CC-FEES': ['LIT-02', 'ALT-04', 'ALTP-05', 'VET-05', 'ZENP-05', 'ZEN-04']}

def lookup(text, lang='en'):
    """Answer a product question from the knowledge base, or return None."""
    text = plain(text)
    read = ' (team KB, read ' + data()['read_on'] + ')'
    if has(text, 'rate', lang) and any(has(text, c, lang) for c in ('fd', 'rd', 'savings', 'deposit')) and not has(text, 'loan', lang):
        hit = _rate_answer(text, lang)
        if hit:
            answer, ids, url = hit
            return dict(intent='rates', text=answer, facts=ids, source='AU Bank · Rates at a Glance · ' + ', '.join(ids) + read, url=url)
    if re.search(r"home loan|housing loan|होम लोन", text) and re.search(r"\d\s*%|percent|प्रतिशत", text):
        ids = ['HL-08']
    else:
        ids = _topic_facts(text, lang)
    if not ids: return None
    spoken = pack(lang).get('spoken', {})
    cited = [f for i in ids for f in COMPOSITE.get(i, [i])]
    facts = [data()['facts'][i] for i in cited]
    if all(f['doc'] == data()['facts']['CC-03']['doc'] for f in facts):
        read = ' (team KB, card pages read 13 December 2026)'  # see CC-03
    return dict(intent='not_in_kb' if ids == ['CC-02'] else 'kb', text=two_sentences([spoken.get(i, SPOKEN[i]) for i in ids], lang), facts=cited,
                source='AU Bank · ' + facts[0]['section'] + ' · ' + ', '.join(cited) + read, url=facts[0]['url'])


# --- Routing for the call desk -------------------------------------------------
# A question about the caller's own records goes to the account tools; a general
# product question goes to this knowledge base. "Senior citizen FD rate" is general
# even for a caller who has an FD, while "my FD rate" or "next EMI" is personal.
PERSONAL = re.compile(
    r"\b(?:my|mine|mera|meri|mere|apna|apni|apne)\b|मेरा|मेरी|मेरे|अपना|अपनी|अपने|\bemis?\b|instal|किस्त|ईएमआई"
    r"|\bdue\b|transaction|statement|outstanding|maturity|matur|परिपक्व|\bbalance|बैलेंस|card status|block"
    r"|\bbill\b|बिल|\blimit\b|लिमिट|बकाया|kab (?:hai|tak)|कब (?:है|तक)")
GENERAL_CUE = re.compile(r"for senior|senior citizen|general rate|which account|kaun sa|recommend|suggest"
                         r"|eligib|document|minimum balance|zero balance|न्यूनतम|वरिष्ठ|सीनियर")


NUKTA = str.maketrans({'\u0958': 'क', '\u0959': 'ख', '\u095a': 'ग', '\u095b': 'ज', '\u095c': 'ड', '\u095d': 'ढ',
                       '\u095e': 'फ', '\u095f': 'य', '\u093c': None})


def plain(text):
    """Casefolded, with Devanagari nukta removed so ज़ीरो and जीरो match the same pattern."""
    return text.casefold().translate(NUKTA)


def personal(text, lang='en'):
    text = plain(text)
    return bool(PERSONAL.search(text)) and not (GENERAL_CUE.search(text) or ZERO.search(text) or has(text, 'senior', lang))


NOT_IN_KB = {
    'en': "That detail isn't in my approved knowledge base, so I won't guess it. I can connect you to the right team.",
    'hi': 'यह जानकारी मेरे स्वीकृत ज्ञान-आधार में नहीं है, इसलिए मैं अंदाज़ा नहीं लगाऊँगी। चाहें तो मैं आपको सही टीम से जोड़ सकती हूँ।',
    'mix': 'Ye detail meri approved knowledge base mein nahi hai, isliye main guess nahi karungi. Chahein to main aapko sahi team se connect kar sakti hoon.',
}

def one_sentence(parts, lang):
    """Approved sentences joined into one spoken sentence ("A. B. C." -> "A; b; c."), keeping their words."""
    end = '।' if lang == 'hi' else '.'
    pieces = []
    for n, part in enumerate(p.strip() for p in parts if p and p.strip()):
        for sentence in re.split(r'(?<=[.।])\s+', part):
            sentence = sentence.strip().rstrip('.।')
            if pieces and len(sentence) > 1 and sentence[0].isupper() and sentence[1].islower():
                sentence = sentence[0].lower() + sentence[1:]
            if sentence:
                pieces.append(sentence)
    return '; '.join(pieces) + end


def two_sentences(parts, lang):
    """Approved facts as at most two spoken sentences: the first as written, the rest joined (same words)."""
    sentences = [x.strip() for part in parts for x in re.split(r'(?<=[.।?])\s+', part or '') if x.strip()]
    if len(sentences) <= 2:
        return ' '.join(sentences)
    return sentences[0] + ' ' + one_sentence(sentences[1:], lang)


PROFILE_NOTE = {
    'en': 'Final terms depend on your profile.',
    'hi': 'अंतिम शर्तें आपकी प्रोफ़ाइल पर निर्भर करती हैं।',
    'mix': 'Final terms aapki profile par depend karti hain.',
}
LEAD = {
    'en': 'Based on what you told me, you could look at {product}.',
    'hi': 'आपकी ज़रूरत के हिसाब से आप {product} देख सकते हैं।',
    'mix': 'Aapki zaroorat ke hisaab se aap {product} dekh sakte hain.',
}
PRODUCTS = {
    'zero': {'en': 'the AU Digital Savings Account or the BSBDA basic savings account',
             'hi': 'एयू डिजिटल सेविंग्स अकाउंट या बीएसबीडीए बेसिक बचत खाता',
             'mix': 'AU Digital Savings Account ya BSBDA basic savings account'},
    'travel': {'en': 'the AU Royale Savings Account and its debit card, or for more lounge visits the AU Zenith+ credit card',
               'hi': 'एयू रॉयल बचत खाता और उसका डेबिट कार्ड, या ज़्यादा लाउंज विज़िट के लिए एयू ज़ेनिथ+ क्रेडिट कार्ड',
               'mix': 'AU Royale Savings Account aur uska debit card, ya zyada lounge visits ke liye AU Zenith+ credit card'},
    'senior_fd': {'en': 'an AU fixed deposit at the senior citizen rate', 'hi': 'वरिष्ठ नागरिक दर वाली एयू एफडी',
                  'mix': 'senior citizen rate wali AU FD'},
}
WANTS = re.compile(r"account|khata|खाता|खाते|suggest|recommend|chahiye|want|need|best|which|kaun|sabse|open|kholna|खोल|चाहिए|बेहतर|अच्छ|सबसे")
ZERO = re.compile(r"zero.?balance|no minimum balance|without (?:a )?minimum balance|bina minimum|जीरो बैलेंस|शून्य बैलेंस|बिना न्यूनतम")
TRAVEL = re.compile(r"travel|lounge|airport|frequent fl|safar|yatra|यात्रा|सफ़र|सफर|लाउंज|हवाई अड्डे")
BEST = re.compile(r"best|suggest|recommend|which|kaun|sabse|achh?a|बेहतर|अच्छ|सबसे|कौन सी|कौनसी")


def recommend(text, lang='en'):
    """Needs-based product suggestion, from KB facts only, with the profile caveat."""
    if lang not in LEAD:
        return None
    text = plain(text)
    if ZERO.search(text) and WANTS.search(text):
        kind, ids = 'zero', ['DIG-01', 'BSBDA-02']
    elif TRAVEL.search(text) and not personal(text, lang) and not has(text, 'cc', lang) \
            and not any(has(text, c, lang) for c in CARDS):
        kind, ids = 'travel', ['ROY-04', 'ZENP-03']
    elif has(text, 'senior', lang) and (BEST.search(text) or WANTS.search(text)) and (has(text, 'fd', lang) or not personal(text, lang)) \
            and not any(has(text, c, lang) for c in ('loan', 'cc', 'rd')) and not re.search(r'rate|byaa?j|ब्याज|दर', text):
        r = data()['rates']
        w = {**EN_RATES, **pack(lang).get('rates', {})}
        body = w['fd_top'].format(g=r['fd'][8]['general'], s=r['fd'][8]['senior'], eff=say_date(r['fd_effective'], lang))
        return dict(intent='recommendation', facts=['RATES-FD'], url=r['fd_url'],
                    text=' '.join((LEAD[lang].format(product=PRODUCTS['senior_fd'][lang]), one_sentence((body, PROFILE_NOTE[lang]), lang))),
                    source='AU Bank · Rates at a Glance · RATES-FD (team KB, read ' + data()['read_on'] + ')')
    else:
        return None
    spoken = pack(lang).get('spoken', {})
    facts = ' '.join(spoken.get(i, SPOKEN[i]) for i in ids)
    first = data()['facts'][ids[0]]
    return dict(intent='recommendation', facts=ids, url=first['url'],
                text=' '.join((LEAD[lang].format(product=PRODUCTS[kind][lang]),
                               one_sentence([spoken.get(i, SPOKEN[i]) for i in ids] + [PROFILE_NOTE[lang]], lang))),
                source='AU Bank · ' + first['section'] + ' · ' + ', '.join(ids) + ' (team KB, read ' + data()['read_on'] + ')')


def route(text, lang='en'):
    """Recommendation, then a KB fact, for a general question. None for personal questions."""
    if personal(text, lang):
        return None
    return recommend(text, lang) or lookup(text, lang)
