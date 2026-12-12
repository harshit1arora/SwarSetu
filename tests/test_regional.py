"""Regional catalog and request-boundary checks using a disposable database."""
import unittest
from tests import test_flow
import server

class RegionalCalls(unittest.TestCase):
    setUpClass=classmethod(test_flow.Workflow.setUpClass.__func__)
    tearDownClass=classmethod(test_flow.Workflow.tearDownClass.__func__)
    api=test_flow.Workflow.api

    def test_kannada_atm_pin_reset(self):
        for question in ('ನನ್ನ ಎಟಿಎಂ ಪಿನ್ ಮರೆತುಹೋಯಿತು. ಹೊಸ ಪಿನ್ ಹೊಂದಿಸುವ ಕ್ರಮ ತಿಳಿಸುತ್ತೀರಾ?',
                         'ATM PIN ನೆನಪಿಲ್ಲ, ಮರುಹೊಂದಿಸಲು ಸಹಾಯ ಮಾಡುತ್ತೀರಾ?'):
            call=self.api('start',lang='kn')['call']
            reply=self.api('turn',call=call,text=question)
            self.assertEqual(reply['intent'],'pin')
            self.assertEqual(reply['text'],server.CARDS['pin']['kn'])
            self.assertEqual(self.api('status',call=call)['state'],'idle')
        self.assertIsNone(server.regional_routing.recognized('ನನ್ನ ಫೋನ್ ಪಿನ್ ಮರೆತಿದ್ದೇನೆ','kn'))

    def test_all_answer_translations_and_sources(self):
        for code in server.LANGUAGES:
            for intent in server.CARDS:
                with self.subTest(language=code,intent=intent):
                    reply=server.answer(intent,code)
                    self.assertTrue(reply['text'])
                    self.assertTrue(reply['url'].startswith('https://www.au.bank.in/'))
                    if code!='en':
                        self.assertNotEqual(reply['text'],server.answer(intent,'en')['text'])

    def test_hypothetical_cancel_and_language(self):
        for code,pack in server.LANGUAGES.items():
            if 'loss' not in pack:continue
            with self.subTest(language=code):
                call=self.api('start',lang=code)
                args={'call':call['call']}
                self.api('turn',**args,text=pack['hypothetical'].split(',')[0]+' '+pack['missingExample'])
                self.assertEqual(self.api('status',**args)['state'],'idle')
                self.api('turn',**args,text=pack['noun'].split(',')[0]+' '+pack['explicit'].split(',')[0])
                self.assertEqual(self.api('status',**args)['state'],'pending')
                self.api('turn',**args,text=pack['cancel'].split(',')[0])
                wallet_key=self.api('login',code=call['code'],pin=call['pin'])['session']
                wallet=self.api('wallet',session=wallet_key)
                self.assertEqual(wallet['state'],'cancelled')
                self.assertEqual(wallet['lang'],code)
                self.assertFalse(any(card['blocked'] for card in wallet['cards']))
if __name__=='__main__': unittest.main()
