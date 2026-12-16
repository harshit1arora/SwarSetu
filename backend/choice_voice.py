"""Public prompt text only. Account suffixes are read from the active customer's rows."""
PROMPTS = {
    'en': ('Which account do you mean', 'Which card do you mean', 'ending', 'or'),
    'hi': ('आप कौन सा खाता पूछ रहे हैं', 'आप कौन सा कार्ड पूछ रहे हैं', 'अंतिम अंक', 'या'),
    'mix': ('Kaun sa account', 'Kaun sa card', 'ending', 'ya'),
    'mr': ('कोणते खाते', 'कोणते कार्ड', 'शेवटचे अंक', 'की'),
    'gu': ('કયું ખાતું', 'કયું કાર્ડ', 'છેલ્લા અંક', 'અથવા'),
    'ta': ('எந்தக் கணக்கு', 'எந்த அட்டை', 'கடைசி இலக்கங்கள்', 'அல்லது'),
    'te': ('మీరు ఏ ఖాతా గురించి అడుగుతున్నారు', 'మీరు ఏ కార్డు గురించి అడుగుతున్నారు', 'చివరి అంకెలు', 'లేదా'),
    'kn': ('ಯಾವ ಖಾತೆ', 'ಯಾವ ಕಾರ್ಡ್', 'ಕೊನೆಯ ಅಂಕೆಗಳು', 'ಅಥವಾ'),
    'ml': ('ഏത് അക്കൗണ്ടാണ് ഉദ്ദേശിച്ചത്', 'ഏത് കാർഡാണ് ഉദ്ദേശിച്ചത്', 'അവസാന അക്കങ്ങൾ', 'അല്ലെങ്കിൽ'),
    'bn': ('কোন অ্যাকাউন্টের কথা বলছেন', 'কোন কার্ডের কথা বলছেন', 'শেষ সংখ্যা', 'নাকি'),
    'as': ('আপুনি কোনটো একাউণ্টৰ কথা কৈছে', 'আপুনি কোনখন কাৰ্ডৰ কথা কৈছে', 'শেষৰ অংক', 'নে'),
    'pa': ('ਤੁਸੀਂ ਕਿਹੜੇ ਖਾਤੇ ਬਾਰੇ ਪੁੱਛ ਰਹੇ ਹੋ', 'ਤੁਸੀਂ ਕਿਹੜੇ ਕਾਰਡ ਬਾਰੇ ਪੁੱਛ ਰਹੇ ਹੋ', 'ਆਖਰੀ ਅੰਕ', 'ਜਾਂ'),
    'or': ('କେଉଁ ଖାତା ବିଷୟରେ ପଚାରୁଛନ୍ତି', 'କେଉଁ କାର୍ଡ ବିଷୟରେ ପଚାରୁଛନ୍ତି', 'ଶେଷ ଅଙ୍କ', 'ନା'),
}


def choice(lang, accounts, card=False):
    account_q, card_q, ending, either = PROMPTS[lang]
    options = []
    for number, kind, suffix, *_ in accounts:
        digits = suffix if card and suffix else number[-4:]
        tail = f'{ending} {digits}'
        options.append(f'{kind} ({tail})' if lang in ('hi','mr') else f'{kind} {tail}')
    joined = ', '.join(options[:-1]) + f' {either} ' + options[-1] if len(options)>1 else options[0]
    return (card_q if card else account_q) + ': ' + joined + '?'

def choice_digits(code, text):
    """Accept only complete account prompts from the template, never arbitrary prose."""
    import re
    if code not in PROMPTS:
        return []
    question, _, ending, either = PROMPTS[code]
    if not text.startswith(question + ': ') or not text.endswith('?'):
        return []
    options = text[len(question)+2:-1].replace(f' {either} ', ', ').split(', ')
    if not 2 <= len(options) <= 8:
        return []
    tail = re.escape(ending) + r' ([0-9]{4})'
    if code in ('hi', 'mr'):
        tail = r'\(' + tail + r'\)'
    matches = [re.fullmatch(r"[^\d,:?()\n]{1,48} " + tail, option) for option in options]
    return [m[1] for m in matches] if all(matches) else []
