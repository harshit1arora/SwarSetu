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
from backend import mobile_auth, step_up, storage


class SmsLogin(unittest.TestCase):
    phone='+919000000001'

    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        settings=dict(DATABASE_URL='',PUBLIC_ORIGIN='',SMS_PROVIDER='msg91',MSG91_WIDGET_ID='fixture',
                      MSG91_AUTH_KEY='test',MSG91_WIDGET_TOKEN='client',SWARSETU_PHONE_KEY='x'*40)
        for context in (patch.object(server,'DB',Path(tmp.name)/'test.db'),patch.dict(os.environ,settings),
                        patch.object(mobile_auth.requests,'post')):
            self.provider=context.start()
            self.addCleanup(context.stop)
        self.provider.return_value.status_code=200
        self.provider.return_value.json.return_value={'type':'success','message':self.phone[1:]}
        server.init()
        self.app=Flask(__name__)
        mobile_auth.install(self.app)
        self.client=self.app.test_client()
        self.link('alice',self.phone)
        self.link('bob','+918000000001')
        self.token='header.'+base64.urlsafe_b64encode(json.dumps({'iat':int(time.time())+1}).encode()).decode()+'.fixture'

    def link(self,owner,phone):
        with closing(storage.connect(server.DB)) as db,db:
            step_up.bind_number(db,owner,phone)
            db.execute('INSERT INTO phone_checks(owner,suffix,verified) VALUES(?,?,?)',(owner,phone[-4:],time.time()))

    def post(self,action,client=None,**extra):
        return (client or self.client).post('/api/mobile/login/'+action,
            headers={'Origin':'http://localhost'},json=dict({'phone':self.phone},**extra))

    def test_session_matches_full_number_and_cannot_approve(self):
        sent=self.post('send')
        self.assertEqual(sent.status_code,200)
        self.assertNotIn('authkey',sent.get_data(as_text=True).lower())
        self.assertEqual(self.post('verify',proof=self.token).status_code,200)
        cookie=self.client.get_cookie('sw_session')
        self.assertTrue(cookie.http_only)
        with closing(storage.connect(server.DB)) as db:
            user=server.account(db,'profile',{},'sw_session='+cookie.value)[0]
            self.assertEqual(user['name'],'alice')
            self.assertFalse(db.execute('SELECT 1 FROM wallet_checks').fetchone())
        self.assertEqual(self.post('verify',proof=self.token).status_code,400)

    def test_unlinked_and_duplicate_numbers_rejected(self):
        self.link('other',self.phone)
        self.post('send')
        self.assertEqual(self.post('verify',proof=self.token).status_code,400)
        self.assertIsNone(self.client.get_cookie('sw_session'))

    def test_challenge_is_browser_bound_and_expires(self):
        self.assertEqual(self.post('send').status_code,200)
        self.assertEqual(self.post('send').status_code,429)
        self.assertEqual(self.post('verify',client=self.app.test_client(),proof=self.token).status_code,400)
        self.assertEqual(self.post('verify',phone='+918000000001',proof=self.token).status_code,400)
        with closing(storage.connect(server.DB)) as db,db:
            db.execute('UPDATE sms_logins SET started=0')
        self.assertEqual(self.post('verify',proof=self.token).status_code,400)
        self.provider.assert_not_called()

    def test_wrong_provider_phone(self):
        self.post('send')
        self.provider.return_value.json.return_value={'type':'success','message':'918000000001'}
        self.assertEqual(self.post('verify',proof=self.token).status_code,400)
        self.assertIsNone(self.client.get_cookie('sw_session'))

    def test_unknown_number(self):
        phone='+917000000001'
        self.provider.return_value.json.return_value={'type':'success','message':phone[1:]}
        self.assertEqual(self.post('send',phone=phone).status_code,200)
        self.assertEqual(self.post('verify',phone=phone,proof=self.token).status_code,400)
        self.assertIsNone(self.client.get_cookie('sw_session'))
