import base64
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from flask import Flask
import server
from backend import voice,storage,step_up,cloud_speech,bolna


class Trial(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        env=dict(DATABASE_URL="",VERCEL="",VOICE_TRIAL_ENABLED="1",BOLNA_INBOUND_NUMBER="+919000000000",SARVAM_API_KEY="test",
                 SWARSETU_PHONE_KEY="y"*40,BOLNA_BRIDGE_SECRET="x"*40,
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
        bolna.install(app)
        cloud_speech.install(app)
        self.client=app.test_client()
        self.phone="+919000000001"
        with storage.request_transaction(server.DB) as db:
            _,cookie=server.issue_session(db,"caller","")
            step_up.bind_number(db,"caller",self.phone)
        self.client.set_cookie("sw_session",server.session_cookie(cookie))

    def post(self,action,**data):
        return self.client.post("/api/voice/"+action,json=data)

    @patch.dict(os.environ, SWAR_WEB_VOICE="bolna", BOLNA_API_KEY="test", BOLNA_AGENT_ID="agent", BOLNA_WEB_AGENT_ID="")
    def test_web_session(self):
        self.assertTrue(voice.sarvam())
        self.assertTrue(self.post("web-config").json["bolna"])
        self.assertEqual(self.post("web-session").status_code,403)
        self.provider.assert_not_called()
        def mint():
            return self.client.post("/api/voice/web-session",headers={"Origin":"http://localhost"},json={"agent_id":"other"})
        self.provider.return_value.status_code=200
        self.provider.return_value.json.return_value=dict(sip_username="u",sip_password="p",wss_url="wss://example.org",sip_domain="example.org",private="hidden")
        result=mint()
        self.assertEqual(result.status_code,200)
        self.assertNotIn("private",result.json)
        self.assertEqual(result.headers["Cache-Control"],"no-store")
        self.assertEqual(self.provider.call_args.kwargs["json"],{"agent_id":"agent"})
        self.provider.return_value.status_code=401
        self.assertEqual(mint().status_code,502)
        with patch.object(voice,"within_limits",return_value=False):
            self.assertEqual(mint().status_code,429)
        self.client.delete_cookie("sw_session")
        self.assertEqual(mint().status_code,401)

    def ask(self,*words,stream=False,call="CA-test-1",caller="+919811122233"):
        system=dict(role="system",content=f"You are SwarSetu. SWAR_CALL={call} SWAR_FROM={caller}")
        return self.client.post("/bolna/v1/chat/completions",
            headers={"Authorization":"Bearer "+"x"*40},
            json=dict(stream=stream,messages=[system]+[dict(role="user",content=t) for t in words]))

    def test_no_outbound_calling(self):
        """Inbound only: there is no callback route and the server never asks Bolna to dial."""
        for action in ("start","status","confirm","end","resume"):
            self.assertEqual(self.post(action,mode="callback",lang="en",phone=self.phone).status_code,400)
        options=self.post("options").json
        self.assertNotIn("callback",options)
        self.assertEqual(options["aiNumber"],"+919000000000")
        self.provider.assert_not_called()
        for name in ("BOLNA_API_KEY","BOLNA_AGENT_ID","BOLNA_FROM_NUMBER"):
            for path in ("backend/voice.py","backend/bolna.py","frontend/js/phone.js",".env.example"):
                self.assertNotIn(name,(Path(server.ROOT)/path).read_text(encoding="utf8"))

    def test_dedicated_line(self):
        self.client.delete_cookie("sw_session")
        self.assertEqual(self.post("options").json["aiNumber"], "+919000000000")
        for invalid in ("", "+91180012001200", "+918001200120", "+180012001200", "tel:123"):
            with patch.dict(os.environ,BOLNA_INBOUND_NUMBER=invalid):
                options=self.post("options").json
                self.assertEqual(options["aiNumber"], "" if invalid!="+918001200120" else invalid)
        home=(Path(server.ROOT)/"frontend/pages/home.html").read_text(encoding="utf8")
        script=(Path(server.ROOT)/"frontend/js/phone.js").read_text(encoding="utf8")
        self.assertNotIn("1800",home+script)
        self.assertNotIn('id="callback"',home)
        self.assertIn("AI phone line coming soon",script)

    def test_bridge_requires_secret(self):
        self.assertEqual(self.client.post("/bolna/v1/chat/completions",json={}).status_code,401)
        self.assertEqual(self.client.post("/bolna/v1/chat/completions",json={},
                         headers={"Authorization":"Bearer wrong"}).status_code,401)
        with patch.dict(os.environ,BOLNA_BRIDGE_SECRET="short"):
            self.assertEqual(self.ask("hello").status_code,401)

    def test_unknown_caller_gets_kb_help_only(self):
        reply=self.ask("What is the FD rate for senior citizens?").json["choices"][0]["message"]["content"]
        self.assertIn("%",reply)
        private=self.ask("What is the FD rate for senior citizens?","What is my balance?").json["choices"][0]["message"]["content"]
        self.assertIn("register",private)
        self.assertNotIn("₹",private)
        keypad=self.ask("What is the FD rate for senior citizens?","What is my balance?","dtmf_number: 123456").json
        self.assertIn("register",keypad["choices"][0]["message"]["content"])
        self.assertNotIn("123456",str(keypad))
        self.assertIn("[DONE]",self.ask("hello",stream=True).text)
        self.provider.assert_not_called()

    def test_call_without_call_id_is_stateless_general_help(self):
        response=self.client.post("/bolna/v1/chat/completions",headers={"Authorization":"Bearer "+"x"*40},
            json=dict(messages=[dict(role="user",content="mera balance kitna hai")]))
        self.assertNotIn("₹",response.json["choices"][0]["message"]["content"])

    def test_language_follows_caller(self):
        hindi=self.ask("सीनियर सिटीजन के लिए एफडी की ब्याज दर क्या है?",call="CA-hi").json["choices"][0]["message"]["content"]
        self.assertRegex(hindi,"[\u0900-\u097f]")
        self.assertIn("हिंदी",hindi)  # confirmed once
        again=self.ask("सीनियर सिटीजन के लिए एफडी की ब्याज दर क्या है?","होम लोन की ब्याज दर क्या है?",call="CA-hi").json["choices"][0]["message"]["content"]
        self.assertNotIn("हिंदी में बात करूँगी",again)
        english=self.ask("सीनियर सिटीजन के लिए एफडी की ब्याज दर क्या है?","होम लोन की ब्याज दर क्या है?",
                         "What documents do I need to open a savings account?",call="CA-hi").json["choices"][0]["message"]["content"]
        self.assertNotRegex(english,"[\u0900-\u097f]")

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
        self.post("speak?lang=hi",text="demo",rate=0.78)
        self.assertEqual(self.provider.call_args.kwargs["json"]["pace"],0.85)
        self.assertEqual(self.post("speak?lang=as",text="demo").status_code,400)

    def test_vercel(self):
        with patch.dict(os.environ,VERCEL="1",VERCEL_ENV="production",DATABASE_URL="configured"):
            self.assertEqual(self.client.post("/api/voice/options",json={},headers={"Origin":"https://foreign.invalid"}).status_code,403)
            self.provider.assert_not_called()

    def test_anonymous_speech(self):
        self.client.delete_cookie("sw_session")
        self.assertEqual(self.post("speak?lang=en",text="demo").status_code,401)
        self.provider.assert_not_called()
if __name__=="__main__":
    unittest.main()
