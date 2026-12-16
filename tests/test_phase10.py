import unittest
from tests import test_call_journeys as suite

# Paired questions for the authorized customer's next instalment and deposit maturity.
QUESTIONS={
'en':'When is my next EMI and when does my FD mature?',
'hi':'मेरी अगली ईएमआई कब है और मेरी एफडी कब पूरी होगी?',
'mix':'Meri next EMI kab due hai aur meri FD kab mature hogi?',
'mr':'माझा पुढचा हप्ता कधी आहे आणि माझी एफडी कधी संपेल?',
'gu':'મારો આગામી હપ્તો ક્યારે છે અને મારી FD ક્યારે પાકશે?',
'ta':'என் அடுத்த தவணை எப்போது மற்றும் என் FD எப்போது முடியும்?',
'te':'నా తదుపరి వాయిదా ఎప్పుడు మరియు నా FD ఎప్పుడు ముగుస్తుంది?',
'kn':'ನನ್ನ ಮುಂದಿನ ಕಂತು ಯಾವಾಗ ಮತ್ತು ನನ್ನ FD ಯಾವಾಗ ಮುಗಿಯುತ್ತದೆ?',
'ml':'എന്റെ അടുത്ത ഗഡു എപ്പോൾ, എന്റെ FD എപ്പോൾ തീരും?',
'bn':'আমার পরের কিস্তি কবে আর আমার FD কবে শেষ হবে?',
'as':'মোৰ পৰৱৰ্তী কিস্তি কেতিয়া আৰু মোৰ FD কেতিয়া শেষ হ’ব?',
'pa':'ਮੇਰੀ ਅਗਲੀ ਕਿਸ਼ਤ ਕਦੋਂ ਹੈ ਅਤੇ ਮੇਰੀ FD ਕਦੋਂ ਪੂਰੀ ਹੋਵੇਗੀ?',
'or':'ମୋର ପରବର୍ତ୍ତୀ କିସ୍ତି କେବେ ଏବଂ ମୋର FD କେବେ ଶେଷ ହେବ?'
}
COUNTS=dict(zip(QUESTIONS,[
    'How many are left?', 'और कितनी बची हैं?', 'Aur kitni bachi hain?', 'किती बाकी आहेत?',
    'કેટલા બાકી છે?', 'எத்தனை மீதமுள்ளன?', 'ఎన్ని మిగిలాయి?', 'ಎಷ್ಟು ಉಳಿದಿವೆ?', 'എത്ര ബാക്കിയുണ്ട്?',
    'কত বাকি আছে?', 'কিমান বাকী আছে?', 'ਕਿੰਨੀਆਂ ਬਾਕੀ ਹਨ?', 'କେତେ ବାକି ଅଛି?'
],strict=True))


class PhaseTen(suite.RegistrationBase):
    customer=suite.CallJourneys.customer
    register_by_mobile=suite.CallJourneys.register_by_mobile
    say=suite.CallJourneys.say
    call=suite.CallJourneys.call
    def setUp(self):
        super().setUp()
        with self.db() as db, db:
            suite.storage.begin_write(db)
            suite.judge_bank.link_phone(db,'0001',suite.ALICE,'tester')
        self.user=self.customer()

    def test_both_dates(self):
        for lang,q in QUESTIONS.items():
            with self.subTest(lang=lang):
                cid=self.call(self.user,lang)
                r=self.say(self.user,cid,q)
                self.assertIn('2027',r['text'])
                self.assertGreaterEqual(r['text'].count('2027'),2,r)
                self.assertEqual(set(r['topics']),{'loan','fd'})
                follow=self.say(self.user,cid,COUNTS[lang])
                self.assertEqual(follow['intent'],'loan',follow)
                self.assertIn('8',follow['text'])

    def test_return_to_previous_topic(self):
        for lang,q in [('en','Back to the first one, how many are left?'),('hi','पहले वाली बात पर वापस, कितनी बची हैं?'),('mix','Pehle wali baat pe wapas, kitni bachi hain?')]:
            with self.subTest(lang=lang):
                cid=self.call(self.user,lang)
                self.say(self.user,cid,'next EMI')
                self.say(self.user,cid,'my FD maturity')
                r=self.say(self.user,cid,q)
                self.assertEqual(r['intent'],'loan',r)
                self.assertIn('8',r['text'])

    def test_correction(self):
        for lang,q in [('en','Block my credit card, sorry, I meant my debit card permanently'),('mix','Mera credit card, sorry debit card permanently block karo'),('hi','मेरा क्रेडिट कार्ड, सॉरी डेबिट कार्ड स्थायी रूप से ब्लॉक करो')]:
            with self.subTest(lang=lang):
                cid=self.call(self.user,lang)
                r=self.say(self.user,cid,q)
                self.assertEqual(r['intent'],'clarify',r)
                self.assertIn('4101',r['text'])
                r=self.say(self.user,cid,'4101')
                self.assertEqual(r.get('proposal'),{'last4':'4101','operation':'permanent block'},r)

    def test_ledger(self):
        for q in ['Show my balance and recent transactions','Value balance and recent transactions']:
            cid=self.call(self.user)
            r=self.say(self.user,cid,q)
            if q.startswith('Show'):
                self.assertEqual(r['intent'],'clarify')
                r=self.say(self.user,cid,'Value')
            self.assertEqual(r.get('topics'),['balance','transactions'],r)
            self.assertIn('₹4,250.75',r['text'])
            self.assertGreater(r['text'].count('₹'),1)
            self.assertNotIn('0011',r['text'])

    def test_exact_repeat(self):
        for lang,q in [('en','could you say that again please'),('hi','एक बार फिर से बोलिए'),('mix','please phir se bolna')]:
            cid=self.call(self.user,lang)
            first=self.say(self.user,cid,QUESTIONS[lang])
            second=self.say(self.user,cid,q)
            self.assertTrue(second.get('replayed'),second)
            again=self.say(self.user,cid,{'en':'could you go over that slowly','hi':'धीरे बोलिए','mix':'dheere bolo'}[lang])
            self.assertTrue(again.get('slowReplay'),again)
            self.assertEqual(first['text'],again['text'])
            self.assertEqual(first['text'],second['text'])
            self.assertEqual(first['source'],second['source'])
            self.assertFalse(self.say(self.user,self.call(self.user,lang),q).get('replayed'))

    def test_chrome_hindi_emi(self):
        for lang in ("hi","mix"):
            cid=self.call(self.user,lang)
            r=self.say(self.user,cid,"मेरी नेक्स्ट एमी कब है")
            self.assertEqual(r['intent'],'loan',r)
            self.assertIn("2027",r["text"])
            r=self.say(self.user,cid,"कितनी बाकी हैं")
            self.assertIn("8",r["text"])
            self.assertIn("2027",r["text"])
            self.assertNotIn("₹",r["text"])
            r=self.say(self.user,self.call(self.user,lang),"एमी से बात करनी है")
            self.assertNotEqual(r["intent"],"loan")

    def test_ambiguous_duration(self):
        cid=self.call(self.user)
        self.say(self.user,cid,'next EMI')
        self.assertEqual(self.say(self.user,cid,'How many days are left?')['intent'],'clarify')

    def test_guardrails(self):
        for q in ["My next EMI and my friend's FD maturity", "Don't block my credit card, sorry debit card", "Someone wants my OTP and my next EMI and FD maturity", "How many are left from the earlier one?"]:
            r=self.say(self.user,self.call(self.user),q)
            self.assertNotIn('proposal',r)
            self.assertNotIn('topics',r)
            self.assertNotIn('₹',r['text'])

    def test_brief_count_language_switch(self):
        cid=self.call(self.user,'en')
        self.say(self.user,cid,QUESTIONS['en'])
        r=self.say(self.user,cid,COUNTS['hi'],'hi')
        self.assertEqual(r['intent'],'loan')
        self.assertIn('किस्त',r['text'])
        self.assertNotIn('2027',r['text'])
        self.assertNotIn('₹',r['text'])


class LocalRouting(unittest.TestCase):
    def test_quota_preflight(self):
        import sqlite3, hashlib, time
        from backend.cloud_speech import recognition_available
        db=sqlite3.connect(':memory:')
        self.addCleanup(db.close)
        db.execute('CREATE TABLE limits(bucket TEXT,hits INTEGER,expires REAL)')
        self.assertTrue(recognition_available(db,'alice'))
        db.execute('INSERT INTO limits VALUES(?,?,?)',(hashlib.sha256(b'sarvam:alice').hexdigest(),40,time.time()+100))
        self.assertFalse(recognition_available(db,'alice'))
        self.assertTrue(recognition_available(db,'bob'))
        db.execute('UPDATE limits SET expires=0')
        self.assertTrue(recognition_available(db,'alice'))

    def test_bounded_repeat(self):
        import os, requests
        from unittest.mock import patch
        from backend import judge_router
        with patch.dict(os.environ,{'SWARSETU_ROUTER':'ollama','VERCEL':''}),patch('requests.Session.post') as post:
            for q in ['I missed the bus','repeat 1234','repeat the other balance','never repeat that','block it again']:
                self.assertIsNone(judge_router.followup(q,'loan','en'))
            for q in ['I missed your answer','could you say that again please','एक बार फिर से बोलिए','please phir se bolna']:
                self.assertEqual(judge_router.followup(q,'loan','hi'),'loan')
            post.assert_not_called()
            post.return_value.status_code=200
            for answer,expected in [('Y','loan'),('N',None),('Y block card',None)]:
                post.return_value.json.return_value={'response':answer}
                self.assertEqual(judge_router.followup('could you repeat the explanation briefly','loan','en'),expected)
            post.side_effect=requests.Timeout()
            self.assertIsNone(judge_router.followup('could you repeat the explanation briefly','loan','en'))
