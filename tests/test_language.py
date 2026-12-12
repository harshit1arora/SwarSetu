import server
from tests import test_flow
import unittest

class NaturalLanguage(unittest.TestCase):
    setUpClass=classmethod(test_flow.Workflow.setUpClass.__func__)
    tearDownClass=classmethod(test_flow.Workflow.tearDownClass.__func__)
    api=test_flow.Workflow.api

    def test_novel_turns_and_approval_boundary(self):
        cases=[
            ('en','The four digits for using my ATM card have slipped my mind.','pin','Someone stole my wallet. Could you freeze my debit card?','How do I get another card in its place?'),
            ('hi','घर पर वीडियो कॉल करके बचत खाता खोलना संभव है क्या?','video','मेरा पर्स किसी ने चुरा लिया है, मेरा डेबिट कार्ड बंद कर दीजिए।','पुराने कार्ड की जगह दूसरा कैसे मँगवाऊँ?'),
            ('mix','Online savings khata kholne ke liye kaunse papers ready rakhu?','kyc','Bus mein mera batua chori ho gaya, debit card rok dijiye.','Naya debit card issue karane ka process batao.')
        ]
        for lang,query,expected,report,follow in cases:
            with self.subTest(lang=lang):
                call=self.api('start',lang=lang)
                cid=call['call']
                faq=self.api('turn',call=cid,text=query)
                self.assertEqual(faq.get('intent'),expected)
                self.assertTrue(faq['url'].startswith('https://www.au.bank.in/'))
                self.assertEqual(self.api('status',call=cid)['state'],'idle')
                self.api('turn',call=cid,text=report)
                session=self.api('login',code=call['code'],pin=call['pin'])['session']
                wallet=self.api('wallet',session=session)
                self.assertEqual(wallet['state'],'pending')
                self.assertFalse(any(c['blocked'] for c in wallet['cards']))
                self.api('approve',session=session,op=wallet['op'],card='8751')
                self.assertEqual([c['blocked'] for c in self.api('wallet',session=session)['cards']],[0,1])
                replacement=self.api('turn',call=cid,text=follow)
                self.assertEqual(replacement.get('intent'),'replacement')
                self.assertEqual(replacement['text'],server.ARTICLE[lang])

    def test_ambiguous_and_unsupported(self):
        for question in ['What if I lose my debit card on a trip?', 'How tall is Mount Everest?', 'मेरे लोन की ईएमआई कब कटेगी?', 'Please do not freeze my card']:
            with self.subTest(question=question):
                cid=self.api('start',lang='en')['call']
                result=self.api('turn',call=cid,text=question)
                self.assertEqual(self.api('status',call=cid)['state'],'idle')
                if question.startswith(('How tall','मेरे लोन')):
                    self.assertNotIn('url',result)
if __name__=='__main__':unittest.main()
