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
        env=dict(DATABASE_URL="",VERCEL="",VOICE_TRIAL_ENABLED="1",BOLNA_API_KEY="test",
                 BOLNA_AGENT_ID="agent",BOLNA_INBOUND_NUMBER="+919000000000",SARVAM_API_KEY="test",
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
        cloud_speech.install(app)
        self.client=app.test_client()
        self.phone="+919000000001"
        with storage.request_transaction(server.DB) as db:
            _,cookie=server.issue_session(db,"caller","")
            step_up.bind_number(db,"caller",self.phone)
        self.client.set_cookie("sw_session",server.session_cookie(cookie))

    def post(self,action,**data):
        return self.client.post("/api/voice/"+action,json=data)

    @patch.dict(os.environ, SWAR_WEB_VOICE="bolna")
    def test_web_session(self):
        self.assertFalse(voice.sarvam())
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

    def ask(self,*words,stream=False):
        return self.client.post("/bolna/v1/chat/completions",
            headers={"Authorization":"Bearer "+"x"*40},
            json=dict(stream=stream,messages=[dict(role="user",content=t) for t in words]))

    @patch.object(voice.requests, "get")
    def test_callback(self, check):
        check.return_value.json.return_value = {"status":"in-progress"}
        self.provider.return_value.status_code=200
        self.provider.return_value.json.return_value={"execution_id":"abc"}
        self.assertEqual(self.post("start",phone="+919000000002",lang="en",mode="callback").status_code,403)
        self.provider.assert_not_called()
        data=self.post("start",phone=self.phone,lang="en",mode="callback").json
        self.assertEqual(self.provider.call_args.kwargs["json"]["recipient_phone_number"],self.phone)
        self.assertEqual(self.provider.call_args.kwargs["json"]["agent_data"]["language"],"en")
        self.assertIsNone(data["linkCode"])
        ref=self.provider.call_args.kwargs["json"]["user_data"]["swar_ref"]
        self.assertNotIn(ref,str(data))
        def talk(token,*questions):
            return self.client.post("/bolna/v1/chat/completions",
                headers={"Authorization":"Bearer "+"x"*40},
                json=dict(messages=[dict(role="system",content="SWAR_REF="+token)]+
                          [dict(role="user",content=q) for q in questions])).json["choices"][0]["message"]["content"]
        self.assertIn("unavailable",talk("0"*64,"my balance"))
        self.assertIn("balance",talk(ref,"my balance"))
        talk(ref,"my balance","I lost my debit card")
        self.assertEqual(self.post("status",call=data["call"]).json["state"],"pending")
        self.assertEqual(self.post("start",phone=self.phone,lang="en",mode="callback").status_code,409)
        self.provider.assert_called_once()
        self.assertEqual(self.provider.call_args.args[0],"https://api.bolna.ai/call")

        check.return_value.json.return_value = {"status":"completed"}
        with patch.object(voice, "limit", return_value=True):
            result = self.post("status",call=data["call"]).json
        self.assertEqual(result, {"phase":"ended","reason":"completed","linked":True})
        self.assertIn("unavailable", talk(ref,"my balance"))
        self.provider.assert_called_once()

    @patch.object(voice.requests,"get")
    def test_rejected_call_and_retry(self,get):
        get.return_value.json.return_value={"status":"queued"}
        provider=self.provider.return_value
        provider.status_code=400
        provider.text="Trial accounts can only make calls to verified phone numbers."
        def dial():
            return self.post("start",phone=self.phone,lang="hi",mode="callback")
        self.assertIn("Verify this number in Bolna",dial().json["error"])
        provider.status_code=200
        provider.json.return_value={"execution_id":"retry1"}
        self.assertEqual(dial().status_code,200)
        self.assertEqual(dial().status_code,409)
        self.assertEqual(self.provider.call_count,2)

    def test_hindi_setting_survives_english_transcript(self):
        self.assertIn("आवाज़",voice.phone_turn([dict(role="system",content="SWAR_LANG=hi"),
                                                dict(role="user",content="Hello")]))

    def test_late_link_after_hello(self):
        data=self.post("start",phone=self.phone,mode="inbound",lang="hi").json
        cid,code=data["call"],data["linkCode"]
        turns=["Hello.", "Yes, I am there."]
        self.assertIn("hear you",self.ask(*turns).json["choices"][0]["message"]["content"])
        self.assertIsNone(voice.call_link("OTP is "+code))
        self.assertEqual(voice.call_link("zero one two three four five six seven"),"01234567")
        self.assertEqual(voice.call_link("कॉल लिंक १२३४ ५६७८।"),"12345678")
        turns.append("The call link is "+code+".")
        self.ask(*turns)
        self.assertEqual(self.post("status",call=cid).json["phase"],"review")
        self.post("confirm",call=cid)
        self.ask(*turns,"मेरा बैलेंस कितना है?")
        self.assertEqual(self.post("status",call=cid).json["decisions"][0]["intent"],"get_balance")

    @patch.object(voice.requests,"get")
    @patch.dict(os.environ,BOLNA_FROM_NUMBER="+919000000004")
    def test_verified_route(self,get):
        get.return_value.json.return_value=[]
        def dial():
            return self.post("start",phone=self.phone,mode="callback",lang="hi")
        self.assertEqual(dial().status_code,503)
        self.provider.assert_not_called()
        get.return_value.json.return_value=[{"phone_number":"+919000000004","agent_id":"agent"}]
        self.provider.return_value.status_code=200
        self.provider.return_value.json.return_value={"execution_id":"route"}
        self.assertEqual(dial().status_code,200)
        self.assertEqual(self.provider.call_args.kwargs["json"]["from_phone_number"],"+919000000004")

    @patch.object(voice.requests,"get")
    def test_timeout_does_not_redial(self,get):
        self.provider.side_effect=voice.requests.Timeout()
        def dial():
            return self.post("start",phone=self.phone,mode="callback",lang="hi")
        first=dial()
        self.assertEqual(first.status_code,202)
        self.assertEqual(self.post("resume").json,{"call":first.json["call"],"lang":"hi"})
        self.assertEqual(dial().status_code,409)
        self.assertEqual(self.post("status",call=first.json["call"]).json["phase"],"uncertain")
        self.provider.assert_called_once()
        get.assert_not_called()

    @patch.object(voice.requests,"get")
    def test_abandoned_busy_link(self,get):
        self.provider.return_value.status_code=200
        self.provider.return_value.json.side_effect=[{"execution_id":"old"},{"execution_id":"new"}]
        get.return_value.json.return_value={"status":"busy"}
        for _ in range(2):
            self.assertEqual(self.post("start",phone=self.phone,mode="callback",lang="en").status_code,200)
        self.assertEqual(self.provider.call_count,2)

    def test_busy(self):
        self.provider.return_value.status_code=200
        self.provider.return_value.json.return_value={"execution_id":"busytest"}
        cid=self.post("start",phone=self.phone,lang="hi",mode="callback").json["call"]
        with patch.object(voice.requests,"get") as check:
            check.return_value.json.return_value={"status":"busy","conversation_duration":0,"total_cost":0}
            self.assertEqual(self.post("status",call=cid).json["reason"],"busy")
            self.assertEqual(self.post("resume").json,{})
        self.provider.return_value.json.return_value={"execution_id":"redial"}
        self.assertEqual(self.post("start",phone=self.phone,lang="hi",mode="callback").status_code,200)

    @patch.dict(os.environ,VERCEL="1",BOLNA_INBOUND_AGENT_ID="inbound")
    @patch.object(voice.requests,"get")
    def test_production_inbound_inventory(self,get):
        for agent,expected in [(None,""),("wrong",""),("inbound","+919000000000")]:
            with patch.object(voice,"_inbound_cache",None):
                get.return_value.json.return_value=[dict(phone_number="+919000000000",agent_id=agent)]
                self.assertEqual(voice.number(),expected)
                self.assertEqual(voice.number(),expected)
        self.assertEqual(get.call_count,3)

    def test_dedicated_line(self):
        self.client.delete_cookie("sw_session")
        self.assertEqual(self.post("options").json["aiNumber"], "+919000000000")
        for invalid in ("", "+91180012001200", "tel:123"):
            with patch.dict(os.environ,BOLNA_INBOUND_NUMBER=invalid):
                options=self.post("options").json
                self.assertFalse(options["inbound"])
                self.assertEqual(options["aiNumber"], "")
        self.assertEqual(self.post("start",mode="inbound",phone=self.phone,lang="en").status_code,401)

    def test_inbound(self):
        self.assertEqual(self.client.post("/bolna/v1/chat/completions",json={}).status_code,401)
        data=self.post("start",phone=self.phone,mode="inbound",lang="en").json
        self.provider.assert_not_called()
        cid,code=data["call"],data["linkCode"]
        self.assertEqual(self.post("confirm",call=cid).json["phase"],"waiting")
        self.assertIn("Confirm",self.ask(code).text)
        self.assertNotIn("balance is",self.ask(code,"my balance").text)
        self.assertEqual(self.post("confirm",call=cid).json["phase"],"active")
        self.assertIn("balance",self.ask(code,"my balance").text)
        self.assertIn("[DONE]",self.ask(code,"my balance",stream=True).text)
        self.assertIn("history changed",self.ask(code,"changed","balance").text)
        self.ask(code,"my balance","I lost my debit card")
        status=self.post("status",call=cid).json
        self.assertEqual(status["state"],"pending")
        self.assertEqual(sum(d["intent"]=="get_balance" for d in status["decisions"]),1)
        self.assertNotIn(code,str(status))
        with storage.request_transaction(server.DB) as db:
            session=voice.dispatch(db,"caller","wallet-open",call=cid)["session"]
            w=voice.dispatch(db,"caller","wallet",session=session)
            self.assertTrue(w["requireOtp"])
            with self.assertRaises(ValueError):
                voice.dispatch(db,"caller","approve",session=session,op=w["op"],card="4242")
        self.post("end",call=cid)
        self.assertIn("unavailable",self.ask(code).text)

    def test_demo_emi(self):
        for q in ("मेरी अगली ई.एम.आई. कब है?", "मेरी अगली ईएमआई कब है?", "व्हेन इज़ माय नेक्स्ट ईएमआई?", "meri agli emi kab h"):
            with patch.dict(os.environ, SWAR_PUBLIC_DEMO_LOAN="2027-01-05,35"):
                reply=self.ask(q).json["choices"][0]["message"]["content"]
                self.assertIn("डेमो",reply)
                self.assertIn("5 जनवरी 2027",reply)
                self.assertIn("35",reply)
            with patch.dict(os.environ, SWAR_PUBLIC_DEMO_LOAN=""):
                self.assertNotIn("2027",self.ask(q).text)

    def test_public_inbound(self):
        with patch.object(server,"retriever") as r:
            r.return_value.match.return_value="pin"
            self.assertEqual(self.ask("How can I reset my ATM PIN?").json["choices"][0]["message"]["content"],
                             server.CARDS["pin"]["en"])
            r.return_value.match.return_value="block"
            self.assertIn("haven't blocked",self.ask("Block my card").text)

    def test_unlinked_help(self):
        for q in ("मेरा कार्ड खो गया है, उसको ब्लॉक करें। लॉक कर दो।","मेरा क्रेडिट कार्ड खो गया, उसको ब्लॉक कर दो।"):
            self.assertIn("ब्लॉक नहीं हुआ",voice.phone_turn([dict(role="user",content=q)]))
        self.assertIn("sign in",self.ask("my balance").text)
        with patch.object(server,"retriever") as r:
            r.return_value.match.return_value="unsupported"
            self.provider.return_value.json.return_value={"choices":[{"message":{"content":"invented"}}]}
            self.assertIn("verified answer",self.ask("send the moon").text)

    @patch.dict(os.environ,SWAR_VOICE_PERSONA="fixture")
    def test_persona(self):
        def ask(*qs):
            return voice.phone_turn([dict(role="system",content="SWAR_LANG=hi")]+[dict(role="user",content=t) for t in qs])
        q="मेरा क्रेडिट कार्ड खो गया है।"
        self.assertIn("7812",ask(q))
        self.assertIn("4242",ask(q,"नहीं, डेबिट वाला"))
        turns=[q,"नहीं, डेबिट वाला","हाँ"]
        self.assertIn("ब्लॉक हो गया",ask(*turns))
        self.assertIn("4242",ask(*turns,"हाँ"))
        self.assertIn("चालू है",ask(*turns,"क्रेडिट कार्ड का स्टेटस क्या है"))
        self.assertIn("चालू है",ask("डेबिट कार्ड का स्टेटस"))
        self.assertIn("चालू है",ask(q,"नहीं","क्रेडिट कार्ड का स्टेटस"))
        self.assertIn("दिन अच्छा",ask(q,"धन्यवाद"))
        self.assertIn("हर्षित",ask("मेरा नाम बताओ"))
        self.assertIn("डेमो",ask("मेरे खाते में कितने पैसे हैं"))
        self.assertIn("डेमो",ask("मेरा मोबाइल नंबर क्या है"))
        self.assertIn("क्रेडिट या डेबिट",ask("मेरा कार्ड खो गया है"))
        self.assertIn("बिल",ask("कार्ड जमा कैसे हुआ?"))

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
        self.assertEqual(self.post("speak?lang=as",text="demo").status_code,400)

    def test_vercel(self):
        with patch.dict(os.environ,VERCEL="1",VERCEL_ENV="production",DATABASE_URL="configured"):
            self.assertTrue(self.post("options").json["callback"])
            self.assertEqual(self.client.post("/api/voice/start",json={},headers={"Origin":"https://foreign.invalid"}).status_code,403)
            with patch.dict(os.environ,VERCEL_ENV="preview"):
                self.assertFalse(self.post("options").json["callback"])
            with patch.dict(os.environ,SWARSETU_PHONE_KEY=""):
                self.assertFalse(self.post("options").json["callback"])
            self.provider.assert_not_called()

    def test_off_and_anonymous(self):
        with patch.dict(os.environ,VOICE_TRIAL_ENABLED="0"):
            self.assertFalse(self.post("options").json["callback"])
            self.assertEqual(self.post("start",mode="callback",lang="hi",phone=self.phone).status_code,503)
        self.client.delete_cookie("sw_session")
        self.assertEqual(self.post("start",mode="callback",lang="hi",phone=self.phone).status_code,401)
        self.provider.assert_not_called()
