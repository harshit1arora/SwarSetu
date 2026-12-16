import io
import unittest
import wave
from backend.choice_voice import PROMPTS, choice, choice_digits
from backend.neural_voice import render_recording


class TestChoices(unittest.TestCase):
    def test_prompt_and_audio_use_only_customer_suffixes(self):
        accounts=[('demo-0999','Value','1234'),('demo-0081','Royale','5678')]
        self.assertEqual(len(PROMPTS),13)
        for lang in PROMPTS:
            with self.subTest(lang=lang):
                text=choice(lang,accounts)
                self.assertEqual(choice_digits(lang,text),['0999','0081'])
                self.assertNotIn('demo-',text)
                self.assertNotIn('1234',text)
                self.assertFalse(choice_digits(lang,text+' extra'))
                self.assertFalse(choice_digits(lang,text.replace('0999','123456')))
                self.assertFalse(choice_digits(lang,choice(lang,accounts,True)))
                with wave.open(io.BytesIO(render_recording(lang,text,1.25))) as w:
                    self.assertEqual(w.getframerate(),16000)
                    self.assertGreater(w.getnframes(),32000)
                    self.assertTrue(any(w.readframes(16000)))
