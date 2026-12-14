import base64
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from flask import Flask
import server
from backend import voice,storage,step_up,cloud_speech


class Trial(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        env=dict(DATABASE_URL="",VERCEL="",VOICE_TRIAL_ENABLED="1",SARVAM_API_KEY="test",
                 SWARSETU_PHONE_KEY="y"*40,
                 SWARSETU_DATA_MODE="sandbox",OPENAI_API_KEY="",GROQ_API_KEY="")
        for ctx in (patch.dict(os.environ,env),patch.object(server,"DB",Path(tmp.name)/"test.db"),
                    patch.object(voice.requests,"post")):
            self.provider=ctx.start()
            self.addCleanup(ctx.stop)
        speech=patch.object(voice,"speech_post",self.provider)
        speech.start()
        self.addCleanup(speech.stop)
        server.init()
        app=Flask(__name__)
        app.config['MAX_CONTENT_LENGTH']=8000
        voice.install(app)
        cloud_speech.install(app)
        self.client=app.test_client()
        self.phone="+919000000001"
        with storage.request_transaction(server.DB) as db:
            _,cookie=server.issue_session(db,"caller","")
            step_up.bind_number(db,"caller",self.phone)
        self.client.set_cookie("sw_session",server.session_cookie(cookie))

    def post(self,action,**data):
        return self.client.post("/api/voice/"+action,json=data)

    def test_only_browser_speech_is_exposed(self):
        for path in ("options","web-session","web-config","callback"):
            self.assertEqual(self.post(path).status_code,400)
        self.provider.assert_not_called()

    def test_sarvam(self):
        self.assertTrue(self.client.post("/api/cloud-speech").json["sarvam"])
        self.provider.return_value.json.return_value={"transcript":"meri EMI"}
        for lang in server.LANGUAGES:
            response=self.client.post("/api/voice/recognize?lang="+lang,data=b"\0"*32000,
                                      content_type="application/octet-stream")
            self.assertEqual(response.json["text"],"meri EMI")
            request=self.provider.call_args.kwargs
            self.assertEqual(request["data"]["mode"],"codemix" if lang=="mix" else "transcribe")
            self.assertTrue(request["files"]["file"][1].startswith(b"RIFF"))
        self.provider.return_value.json.return_value={"audios":[base64.b64encode(b"RIFFfixture").decode()]}
        self.assertEqual(self.post("speak?lang=or",text="demo").data,b"RIFFfixture")
        self.assertEqual(self.provider.call_args.kwargs["json"]["language_code"],"od-IN")
        self.assertEqual(self.provider.call_args.kwargs["json"]["speaker"],"simran_enhi_customer")
        self.assertEqual(self.provider.call_args.kwargs["json"]["pace"],1.15)
        for rate in (0.78,0.91,1.25):
            self.post("speak?lang=hi",text="demo",rate=rate)
            self.assertEqual(self.provider.call_args.kwargs["json"]["pace"],rate)
        self.assertEqual(self.post("speak?lang=as",text="demo").status_code,400)

    def test_vercel(self):
        with patch.dict(os.environ,VERCEL="1",VERCEL_ENV="production",DATABASE_URL="configured"):
            self.assertEqual(self.client.post("/api/voice/recognize?lang=en",json={},headers={"Origin":"https://foreign.invalid"}).status_code,403)
            self.provider.assert_not_called()

    def test_anonymous_speech(self):
        self.client.delete_cookie("sw_session")
        self.assertEqual(self.post("speak?lang=en",text="demo").status_code,401)
        self.provider.assert_not_called()
if __name__=="__main__":
    unittest.main()
