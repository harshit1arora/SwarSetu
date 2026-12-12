import base64
import json
import os
import tempfile
import time
import unittest
from contextlib import closing
from pathlib import Path
from unittest.mock import patch
from flask import Flask
import server
from backend import chats, mobile_auth, storage, step_up


class CardSecurity(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        env=dict(DATABASE_URL='', PUBLIC_ORIGIN='', SMS_PROVIDER='msg91', MSG91_AUTH_KEY='fixture',
                 MSG91_WIDGET_ID='widget', MSG91_WIDGET_TOKEN='client', SWARSETU_PHONE_KEY='x'*48,
                 SWARSETU_DATA_MODE='sandbox', GROQ_API_KEY='',OPENAI_API_KEY='')
        for context in (patch.object(server,'DB',Path(tmp.name)/'test.db'),patch.dict(os.environ,env),
                        patch.object(mobile_auth.requests,'post')):
            self.provider=context.start()
            self.addCleanup(context.stop)
        server.init()
        app=Flask(__name__)
        mobile_auth.install(app)
        self.client=app.test_client()
        self.phone='+919000000001'
        self.provider.return_value.status_code=200
        self.provider.return_value.json.return_value={'type':'success','message':self.phone[1:]}
        with closing(storage.connect(server.DB)) as db,db:
            _,cookie=server.issue_session(db,'caller','')
            self.sid=server.session_cookie(cookie)
            step_up.bind_number(db,'caller',self.phone)
        self.client.set_cookie('sw_session',self.sid)
        self.call=self.run_action('start',lang='en')['call']
        reply=self.run_action('turn',call=self.call,text='I lost my debit card, please block it')
        self.assertIn('Never say',reply['text'])
        session=self.run_action('wallet-open',call=self.call)['session']
        w=self.run_action('wallet',session=session)
        self.assertTrue(w['requireOtp'] and w['bound'])
        self.fields=dict(session=session,card='4242',op=w['op'])

    def run_action(self,action,**data):
        with storage.request_transaction(server.DB) as db:
            return chats.dispatch(db,action,data,'caller',server.api,server.LANGUAGES,login=self.sid)

    def otp(self,action,**extra):
        data=dict(self.fields,phone=self.phone)
        data.update(extra)
        return self.client.post('/api/mobile/wallet/'+action,json=data)

    def proof(self,age=0):
        body=base64.urlsafe_b64encode(json.dumps({'iat':int(time.time())-age}).encode()).decode()
        return 'mock.'+body+'.signature'

    def grant(self):
        self.assertEqual(self.otp('send').status_code,200)
        result=self.otp('verify',proof=self.proof())
        self.assertEqual(result.status_code,200,result.json)
        return result.json['grant']

    def test_private_decision_feed(self):
        grant=self.grant()
        def snapshot():
            return self.run_action("status",call=self.call,trace=True)
        self.assertEqual(snapshot()["state"],"pending")
        events=snapshot()["decisions"]
        self.assertEqual([e["outcome"] for e in events[:2]],["OTP verified","Challenge started"])
        with storage.request_transaction(server.DB) as db:
            with self.assertRaises(PermissionError):
                chats.dispatch(db,"status",dict(call=self.call,trace=True),"other",server.api,server.LANGUAGES)
        result=self.run_action("approve",**self.fields,grant=grant)
        self.assertIn(result["receipt"],snapshot()["decisions"][0]["source"])
        self.assertNotIn("decisions",self.run_action("status",call=self.call))
        for secret in (grant,self.phone,self.sid,self.fields["session"],self.fields["op"]):
            self.assertNotIn(secret,str(snapshot()["decisions"]))
        self.assertEqual(self.run_action("end",call=self.call,trace=True)["decisions"][0]["outcome"],"Call ended")

    def test_direct_bypass_and_wrong_phone(self):
        for grant in ('','fake'):
            with self.assertRaises(ValueError):
                self.run_action('approve',**self.fields,grant=grant)
        self.assertEqual(self.otp('send',phone='+918000000001').status_code,400)
        self.assertEqual(self.otp('send',op='another').status_code,400)
        self.assertEqual(self.otp('verify',proof=self.proof()).status_code,400)
        self.provider.assert_not_called()
        self.assertEqual(self.run_action('status',call=self.call)['state'],'pending')

    def test_only_exact_card_and_session_can_approve(self):
        grant=self.grant()
        self.assertEqual(self.run_action('status',call=self.call)['state'],'pending')
        with self.assertRaises(ValueError):
            self.run_action('approve',**dict(self.fields,card='8751'),grant=grant)
        with patch.object(self,'sid','different'):
            with self.assertRaises(ValueError):
                self.run_action('approve',**self.fields,grant=grant)
        result=self.run_action('approve',**self.fields,grant=grant)
        self.assertTrue(result['receipt'])
        with closing(storage.connect(server.DB)) as db:
            self.assertFalse(db.execute('SELECT 1 FROM wallet_checks').fetchone())
            self.assertEqual(db.execute('SELECT count(*) FROM audit').fetchone()[0],1)

    def test_old_token_expiry_and_retry(self):
        self.otp('send')
        self.assertEqual(self.otp('verify',proof=self.proof(600)).status_code,400)
        grant=self.grant()
        with closing(storage.connect(server.DB)) as db,db:
            db.execute('UPDATE wallet_checks SET expires=0')
        with self.assertRaises(ValueError):
            self.run_action('approve',**self.fields,grant=grant)
        self.run_action('decline',**self.fields)
        self.run_action('retry',call=self.call,op=self.fields['op'])
        w=self.run_action('wallet',session=self.fields['session'])
        self.assertNotEqual(w['op'],self.fields['op'])
        with self.assertRaises(ValueError):
            self.run_action('approve',**dict(self.fields,op=w['op']),grant=grant)
