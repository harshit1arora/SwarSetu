"""Verify phrase coverage, language selection and audible PCM including variable identifiers."""
import json, wave,io
import unittest
import numpy as np
from backend.neural_voice import CATALOG,render_recording,slow_replay

class NeuralVoiceBank(unittest.TestCase):
    def test_all_templates(self):
        for code,phrases in CATALOG.items():
            for phrase in phrases:
                with self.subTest(code=code,phrase=phrase[:20]):
                    msg=phrase.replace('{digits}','4 2 4 2').replace('{receipt}','A B C D E F 0 1').replace('{case}','CASE-AE901B')
                    audio=render_recording(code,msg,0.91)
                    self.assertIsNotNone(audio)
                    with wave.open(io.BytesIO(audio)) as wav:
                        self.assertEqual(wav.getframerate(),16000)
                        self.assertEqual(wav.getnchannels(),1)
                        samples=np.frombuffer(wav.readframes(wav.getnframes()),dtype='<i2')
                    self.assertGreater(len(samples),3200)
                    self.assertGreater(float(np.sqrt(np.mean(samples.astype(float)**2))),20)
    def test_replay_slows_without_deepening_the_voice(self):
        hz=16000
        original=(np.sin(2*np.pi*200*np.arange(hz)/hz)*15000).astype('<i2')
        slowed=np.frombuffer(slow_replay(original.tobytes()),dtype='<i2')
        self.assertGreater(len(slowed),len(original)*1.08)
        segment=slowed[1000:9000].astype(float)
        peak=np.argmax(abs(np.fft.rfft(segment*np.hanning(len(segment)))))*hz/len(segment)
        self.assertAlmostEqual(peak,200,delta=4)
if __name__=='__main__': unittest.main()
