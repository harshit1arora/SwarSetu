"""KB5 credit cards and KB1 account opening: every fact answerable in English, Hindi and Hinglish."""
import json
import re
import unittest
from pathlib import Path

from backend import kb

ROOT = Path(__file__).resolve().parents[1]
EXTRA = json.loads((ROOT / "data" / "kb" / "cards_i18n.json").read_text(encoding="utf8"))
KB5 = [f for f in kb.data()["facts"] if f.split("-")[0] in ("CC", "ALT", "ALTP", "LIT", "ZEN", "ZENP", "VET")]
NAMES = {"en": dict(zenp="Zenith+", zen="Zenith", altp="Altura Plus", alt="Altura", vet="Vetta", lit="LIT"),
         "hi": dict(zenp="ज़ेनिथ प्लस", zen="ज़ेनिथ", altp="अल्टुरा प्लस", alt="अल्टुरा", vet="वेटा", lit="लिट कार्ड"),
         "mix": dict(zenp="Zenith plus", zen="Zenith", altp="Altura plus", alt="Altura", vet="Vetta", lit="LIT")}
ASK = {
    "en": dict(fee="What is the annual fee on the {c} credit card?", lounge="Does the {c} credit card have lounge access?",
               reward="What rewards does the {c} credit card give?", milestone="What milestone bonus does {c} give?",
               benefit="What other benefits does the {c} credit card have?", welcome="What is the {c} welcome benefit?",
               eligib="Who is eligible for the {c} credit card?", protect="What protection cover does {c} give?",
               howworks="How does the {c} credit card work?"),
    "hi": dict(fee="{c} क्रेडिट कार्ड की सालाना फीस कितनी है?", lounge="{c} क्रेडिट कार्ड में लाउंज मिलता है?",
               reward="{c} क्रेडिट कार्ड पर रिवॉर्ड क्या हैं?", milestone="{c} पर माइलस्टोन बोनस क्या है?",
               benefit="{c} क्रेडिट कार्ड के फायदे क्या हैं?", welcome="{c} का वेलकम बेनिफिट क्या है?",
               eligib="{c} क्रेडिट कार्ड की पात्रता क्या है?", protect="{c} में सुरक्षा कवर कितना है?",
               howworks="{c} क्रेडिट कार्ड कैसे काम करता है?"),
    "mix": dict(fee="{c} credit card ki annual fees kitni hai", lounge="{c} credit card mein lounge milta hai kya",
                reward="{c} credit card pe rewards kya hain", milestone="{c} pe milestone bonus kya hai",
                benefit="{c} credit card ke fayde kya hain", welcome="{c} ka welcome benefit kya hai",
                eligib="{c} credit card kaun le sakta hai", protect="{c} mein protection cover kitna hai",
                howworks="{c} credit card kaise kaam karta hai"),
}
GENERAL = {"en": ["What is the interest rate on AU credit cards?", "Which credit cards do you have?"],
           "hi": ["क्रेडिट कार्ड की ब्याज दर क्या है?", "आपके पास कौन से क्रेडिट कार्ड हैं?"],
           "mix": ["credit card ki late fee kitni hai", "aapke paas kaunse credit cards hain"]}


def numbers(text):
    text = text.replace("24x7", "").replace("0101", "")
    return sorted(n.replace(",", "") for n in re.findall(r"\d+(?:[.,]\d+)*", text))


class CreditCardKnowledge(unittest.TestCase):
    def test_all_32_kb5_facts_answerable_in_three_languages(self):
        self.assertEqual(len(KB5), 32)
        for lang in ("en", "hi", "mix"):
            seen = set()
            questions = [ASK[lang][aspect].format(c=NAMES[lang][card])
                         for aspect, cards in kb.CARD_ASPECTS.items() for card in cards]
            questions += [NAMES[lang][card] + (" credit card" if lang != "hi" else " क्रेडिट कार्ड") for card in kb.CARDS]
            questions += GENERAL[lang]
            for question in questions:
                answer = kb.route(question, lang)
                self.assertIsNotNone(answer, (lang, question))
                for fid in answer["facts"]:
                    self.assertIn(fid, answer["source"])
                seen.update(answer["facts"])
                if lang == "mix":
                    self.assertNotRegex(answer["text"], "[ऀ-ॿ]", question)
                if lang == "hi":
                    self.assertRegex(answer["text"], "[ऀ-ॿ]", question)
            self.assertEqual(sorted(set(KB5) - seen), [], lang)

    def test_translations_keep_the_english_numbers(self):
        for lang in ("hi", "mix"):
            for fid, text in EXTRA[lang]["spoken"].items():
                self.assertEqual(numbers(text), numbers(kb.SPOKEN[fid]), (lang, fid))

    def test_english_sentences_only_use_numbers_from_their_facts(self):
        facts = kb.data()["facts"]
        for fid in [f for f in kb.SPOKEN if f in facts and f.split("-")[0] in ("CC", "ALT", "ALTP", "LIT", "ZEN", "ZENP", "VET", "SA", "ROY", "VAL", "DIG")] + list(kb.COMPOSITE):
            source = " ".join(facts[i]["text"] for i in kb.COMPOSITE.get(fid, [fid])).replace(",", "")
            for n in numbers(kb.SPOKEN[fid]):
                self.assertIn(n, source, fid)

    def test_charges_never_quoted_and_own_card_stays_personal(self):
        answer = kb.route("What is the late payment fee on the Vetta credit card?", "en")
        self.assertEqual(answer["intent"], "not_in_kb")
        self.assertNotRegex(answer["text"], r"₹|\d+%")
        for question in ("my credit card bill", "credit card bill kab hai", "my credit card limit"):
            self.assertIsNone(kb.route(question, "mix"), question)

    def test_account_opening_documents_and_fd_penalty(self):
        for lang, question in (("en", "What documents do I need to open a savings account?"),
                               ("hi", "बचत खाता खोलने के लिए कौन से दस्तावेज़ चाहिए?"),
                               ("mix", "savings account kholne ke liye kaunse documents chahiye")):
            self.assertEqual(kb.route(question, lang)["facts"][:1], ["SA-06"])
        for lang, question in (("en", "What is the penalty for breaking an FD early?"),
                               ("hi", "एफडी समय से पहले तोड़ने पर कितना जुर्माना है?"),
                               ("mix", "FD tod di to penalty kitni lagegi")):
            answer = kb.route(question, lang)
            self.assertIn("FD-05", answer["facts"])
            self.assertIn("1%", answer["text"])

    def test_recommendations_end_with_profile_caveat(self):
        for lang, question in (("en", "I want a zero balance account"), ("en", "I travel a lot, which account gives lounge access?"),
                               ("en", "I am a senior citizen, which deposit is best for me?"),
                               ("hi", "मुझे ज़ीरो बैलेंस खाता चाहिए"), ("mix", "main bahut travel karta hoon, lounge wala account batao"),
                               ("hi", "मैं सीनियर सिटीजन हूँ, मेरे लिए कौन सी एफडी अच्छी है?")):
            answer = kb.route(question, lang)
            self.assertEqual(answer["intent"], "recommendation", question)
            # The caveat closes the reply (joined into its last sentence, so it may start lower-case).
            self.assertTrue(answer["text"].lower().endswith(kb.PROFILE_NOTE[lang].lower()), question)


class LandingPage(unittest.TestCase):
    def test_fd_example_is_the_kb4_rate_with_its_source(self):
        packs = json.loads((ROOT / "data" / "languages.json").read_text(encoding="utf8"))
        rates = kb.data()["rates"]
        top = rates["fd"][8]
        self.assertIn("RATES-FD", packs["en"]["home"]["sFd"])
        for code, pack in packs.items():
            answer = pack["home"]["aFd"]
            self.assertNotIn("7.25", answer, code)
            self.assertIn(top["general"], answer, code)
            self.assertIn(top["senior"], answer, code)
        # The landing examples quote the stand-in sample customer CIF83526008, as the agent would.
        self.assertIn("₹1,07,559.07", packs["en"]["home"]["aBalance"])
        self.assertIn("15 January 2027", packs["en"]["home"]["aEmi"])
