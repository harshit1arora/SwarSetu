import os
import tempfile
import unittest
from contextlib import closing
from pathlib import Path
from unittest.mock import patch
from xml.etree import ElementTree as ET

from flask import Flask
from twilio.request_validator import RequestValidator
from backend import chats
from backend import inbound
import server
from backend import storage


class DialIn(unittest.TestCase):
    def test_signed_call_and_separate_approval(self):
        origin="https://phone.example"
        number="+12025550123"
        token="local-unit-test-token"
        sid="CA"+"a"*32
        twilio=RequestValidator(token)
        with tempfile.TemporaryDirectory() as directory, patch.object(server,"DB",Path(directory)/"test.db"), patch.dict(os.environ,{"TWILIO_PHONE_NUMBER":number,"TWILIO_AUTH_TOKEN":token,"PUBLIC_ORIGIN":origin}):
            app=Flask(__name__)
            inbound.install(app)
            client=app.test_client()
            server.init()
            def call(path,**fields):
                data=dict(CallSid=sid,To=number,**fields)
                signature=twilio.compute_signature(origin+path,data)
                res=client.post(path,data=data,headers={"X-Twilio-Signature":signature})
                self.assertEqual(res.status_code,200)
                return ET.fromstring(res.data)
            def internal(action,**args):
                with closing(storage.connect(server.DB)) as db,db:
                    storage.begin_write(db)
                    return chats.dispatch(db,action,args,"test-owner",server.api,server.LANGUAGES)
            def next_path(xml):
                return xml.find("Gather").attrib["action"][len(origin):]
            self.assertEqual(client.post("/phone/incoming").status_code,403)
            for lang,words in [("en","I lost my card"),("hi","मेरा डेबिट कार्ड खो गया"),("mix","Mera debit card kho gaya")]:
                with self.subTest(lang=lang):
                    sid="CA"+{"en":"a","hi":"b","mix":"c"}[lang]*32
                    chat=internal("start",lang=lang)
                    menu=call("/phone/incoming")
                    paired=call(next_path(menu),Digits=chat["phoneCode"])
                    path=next_path(paired)
                    lost=call(path,SpeechResult=words)
                    self.assertEqual(next_path(lost),next_path(call(path,SpeechResult=words)))
                    session=internal("login",code=chat["code"],pin=chat["pin"])["session"]
                    wallet=internal("wallet",session=session)
                    self.assertEqual(wallet["state"],"pending")
                    result=internal("approve",session=session,op=wallet["op"],card="4242")
                    confirmed=call(next_path(lost),Digits="1")
                    reply=confirmed.find("Gather/Say").text
                    self.assertIn(" ".join(result["receipt"]),reply)
                    self.assertIn(server.answer("replacement",lang)["text"],reply)
                    call("/phone/status",CallStatus="completed")
                    self.assertFalse(internal("status",call=chat["call"])["live"])
