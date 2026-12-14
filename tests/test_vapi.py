import os
import unittest
from unittest.mock import patch
from flask import Flask
import server
from backend import vapi


class VapiInbound(unittest.TestCase):
    def setUp(self):
        app = Flask(__name__)
        vapi.install(app)
        self.client = app.test_client()
        self.key = "test-" + "a"*32
        for context in (patch.dict(os.environ, VAPI_BRIDGE_SECRET=self.key),
                        patch.object(vapi.mobile_auth, "limit", return_value=True)):
            context.start()
            self.addCleanup(context.stop)

    def ask(self, *turns, stream=False):
        return self.client.post("/vapi/v1/chat/completions",
            headers={"Authorization": "Bearer "+self.key},
            json={"stream":stream,"messages":[dict(role="system",content="SWAR_CALL=fake SWAR_REF=invalid")]
                + [dict(role="user",content=q) for q in turns]})

    def test_auth(self):
        self.assertEqual(self.client.post("/vapi/v1/chat/completions",json={}).status_code,401)

    def test_hindi_stream(self):
        r=self.ask("मेरा कार्ड खो गया है","अब क्या करूँ?",stream=True)
        self.assertIn("ब्लॉक",r.get_data(as_text=True))
        self.assertTrue(r.data.endswith(b"data: [DONE]\n\n"))

    def test_no_account_access(self):
        for q in ["मेरा बैलेंस बताओ","my balance","mera balance batao"]:
            text=self.ask(q).json["choices"][0]["message"]["content"]
            self.assertNotRegex(text,r"\d|₹")
            self.assertRegex(text,"साइन इन|sign in")

    def test_english_followup(self):
        self.assertIn("block",self.ask("I lost my card","What now?").json["choices"][0]["message"]["content"])
