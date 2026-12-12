"""Held-out caller wording, spanning each supported language."""
import unittest
import server
from tests import test_flow

QUESTIONS = {
    "en": ("pin","The cash machine wants four digits for my debit card and I've forgotten my PIN. Where do I reset it?","delivery","How long does the replacement debit card take to reach my doorstep?"),
    "hi": ("pin","डेबिट कार्ड का एटीएम पिन याद नहीं आ रहा, फिर से कैसे बनाऊँ?","fees","डेबिट कार्ड इस्तेमाल करने का सालाना शुल्क कहाँ देखूँ?"),
    "mix": ("pin","ATM pe debit card ka PIN yaad nahi aa raha, reset kidhar se karun?","delivery","Replacement debit card ghar pahunchne mein kitne din lagenge?"),
    "gu": ("pin","મારા ડેબિટ કાર્ડનો પિન યાદ નથી, હવે શું કરું?","fees","મારું ડેબિટ કાર્ડ વાપરવા માટે કેટલો ચાર્જ લાગે છે?"),
    "mr": ("pin","एटीएमवर डेबिट कार्डचा पिन आठवत नाही, पुन्हा कसा मिळेल?","fees","माझ्या डेबिट कार्डचे वार्षिक शुल्क कुठे पाहू?"),
    "ta": ("pin","என் டெபிட் கார்டின் பின் எண்ணை மறந்துவிட்டேன், எப்படி மாற்றுவது?","fees","என் டெபிட் கார்டுக்கான வருடாந்திர கட்டணம் எவ்வளவு?"),
    "te": ("pin","నా డెబిట్ కార్డు పిన్ మర్చిపోయాను, కొత్తది ఎలా పెట్టుకోవాలి?","fees","డెబిట్ కార్డుకు వార్షిక రుసుము ఎంత ఉంటుంది?"),
    "kn": ("pin","ನನ್ನ ಡೆಬಿಟ್ ಕಾರ್ಡ್ ಪಿನ್ ಮರೆತಿದ್ದೇನೆ, ಮತ್ತೆ ಹೇಗೆ ಹೊಂದಿಸಲಿ?","fees","ಡೆಬಿಟ್ ಕಾರ್ಡಿಗೆ ವರ್ಷಕ್ಕೆ ಎಷ್ಟು ಶುಲ್ಕ ಕೊಡಬೇಕು?"),
    "ml": ("pin","എന്റെ ഡെബിറ്റ് കാർഡിന്റെ പിൻ മറന്നു, പുതിയത് എങ്ങനെ സജ്ജമാക്കും?","fees","ഡെബിറ്റ് കാർഡിന്റെ വാർഷിക ഫീസ് എവിടെ നോക്കാം?"),
    "bn": ("pin","আমার ডেবিট কার্ডের পিন মনে পড়ছে না, কী করে বদলাব?","fees","ডেবিট কার্ড রাখার জন্য বছরে কত ফি লাগে?"),
    "pa": ("pin","ਮੇਰੇ ਡੈਬਿਟ ਕਾਰਡ ਦਾ ਪਿੰਨ ਭੁੱਲ ਗਿਆ, ਨਵਾਂ ਕਿਵੇਂ ਬਣਾਵਾਂ?","fees","ਮੇਰੇ ਡੈਬਿਟ ਕਾਰਡ ਦੀ ਸਾਲਾਨਾ ਫੀਸ ਕਿੱਥੇ ਵੇਖਾਂ?"),
    "as": ("pin","মোৰ ডেবিট কাৰ্ডৰ পিন পাহৰিলোঁ, নতুনকৈ কেনেকৈ লওঁ?","fees","ডেবিট কাৰ্ডৰ বছৰেকীয়া মাচুল কিমান দিব লাগে?"),
    "or": ("pin","ମୋ ଡେବିଟ୍ କାର୍ଡର ପିନ୍ ଭୁଲିଗଲି, ନୂଆ ପିନ୍ କେମିତି କରିବି?","fees","ଡେବିଟ୍ କାର୍ଡର ବାର୍ଷିକ ଶୁଳ୍କ କେତେ ଦେବାକୁ ପଡ଼େ?")
}

class CallerQuestions(unittest.TestCase):
    setUpClass=classmethod(test_flow.Workflow.setUpClass.__func__)
    tearDownClass=classmethod(test_flow.Workflow.tearDownClass.__func__)
    api=test_flow.Workflow.api

    def test_questions(self):
        self.assertEqual(set(QUESTIONS),set(server.LANGUAGES))
        for lang,(a,q,b,r) in QUESTIONS.items():
            for expected,text in [(a,q),(b,r)]:
                with self.subTest(lang=lang,intent=expected):
                    call=self.api("start",lang=lang)["call"]
                    reply=self.api("turn",call=call,text=text)
                    self.assertEqual(reply.get("intent"),expected)
                    self.assertEqual(reply["text"],server.CARDS[expected][lang])
                    self.assertTrue(reply["url"].startswith("https://www.au.bank.in/"))
                    self.assertEqual(self.api("status",call=call)["state"],"idle")
