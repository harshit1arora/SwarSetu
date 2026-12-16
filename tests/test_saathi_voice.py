import unittest
from unittest.mock import patch
from flask import Flask
from backend import voice


class GuideVoiceTests(unittest.TestCase):
    def setUp(self):
        app = Flask(__name__)
        app.config["MAX_CONTENT_LENGTH"] = 8000
        voice.install(app)
        self.client = app.test_client()

    def post(self, data=bytes(32000), origin="http://localhost"):
        return self.client.post("/api/saathi/listen", data=data,
                                content_type="application/octet-stream", headers={"Origin": origin})

    @patch.object(voice, "sarvam", return_value=True)
    @patch.object(voice, "speech_post")
    def test_reject_without_speech(self, send, enabled):
        self.assertEqual(self.post(origin="https://other.invalid").status_code, 403)
        self.assertEqual(self.post(bytes(320002)).status_code, 413)
        self.assertEqual(self.post(bytes(6501)).status_code, 400)
        with patch.object(voice, "within_limits", return_value=False):
            self.assertEqual(self.post().status_code, 429)
        send.assert_not_called()

    @patch.dict("os.environ", SARVAM_API_KEY="fixture", VOICE_TRIAL_ENABLED="1")
    @patch.object(voice, "within_limits", return_value=True)
    @patch.object(voice, "speech_post")
    def test_odia_and_no_speech(self, send, allowed):
        send.return_value.json.return_value = dict(language_code="od-IN", transcript="କଥା")
        result = self.post()
        self.assertEqual(result.get_json(), dict(language="or", text="କଥା"))
        self.assertEqual(result.headers["Cache-Control"], "no-store")
        self.assertEqual(send.call_args.kwargs["data"]["language_code"], "unknown")
        send.return_value.json.return_value = dict(transcript=" ")
        self.assertEqual(self.post().status_code, 422)

    @patch.dict("os.environ", SARVAM_API_KEY="fixture", VOICE_TRIAL_ENABLED="1")
    @patch.object(voice, "within_limits", return_value=True)
    @patch.object(voice, "speech_post")
    def test_selected_assamese(self, send, allowed):
        send.return_value.json.return_value = dict(language_code="as-IN", transcript="অসমীয়া")
        response = self.client.post("/api/saathi/listen", data=bytes(32000),
            content_type="application/octet-stream",
            headers={"Origin": "http://localhost", "X-Guide-Language": "as"})
        self.assertEqual(response.get_json()["language"], "as")
        self.assertEqual(send.call_args.kwargs["data"]["language_code"], "as-IN")

    def test_optional_voice_pricing(self):
        with patch.dict("os.environ", STT_INR_PER_MINUTE="0.5", TTS_INR_PER_1000_CHARS="3.0"):
            self.assertEqual(voice.usage("STT_INR_PER_MINUTE",0.5), {"X-Voice-Cost-INR":"0.25000000"})
            self.assertEqual(voice.usage("TTS_INR_PER_1000_CHARS",0.1), {"X-Voice-Cost-INR":"0.30000000"})
        for rate in ["-1","nan","inf",""]:
            with patch.dict("os.environ", STT_INR_PER_MINUTE=rate):
                self.assertEqual(voice.usage("STT_INR_PER_MINUTE",1),{})
