import os
import tempfile
import unittest
from pathlib import Path
from contextlib import closing
from unittest.mock import patch
from flask import Flask
import server
from backend import mobile_auth, storage


class PhoneProfile(unittest.TestCase):
    def test_verification_keeps_account_and_rejects_replay(self):
        with tempfile.TemporaryDirectory() as root, patch.object(server,'DB',Path(root)/'test.db'), patch.dict(
            os.environ, DATABASE_URL='', PUBLIC_ORIGIN='', SMS_PROVIDER='msg91', MSG91_AUTH_KEY='fixture',
            MSG91_TEMPLATE_ID='fixture', MSG91_WIDGET_ID='', SWARSETU_PHONE_KEY='x'*40, SWARSETU_LEGACY_MOBILE=''
        ), patch.object(mobile_auth.requests,'request') as sms:
            server.init()
            app=Flask(__name__)
            mobile_auth.install(app)
            c=app.test_client()
            phone='+919000000001'
            def post(action, **data):
                return c.post('/api/mobile/profile/'+action,json=data)
            self.assertEqual(c.post('/api/mobile/signin').status_code,404)
            self.assertEqual(post('send',phone=phone).status_code,403)
            with closing(storage.connect(server.DB)) as db, db:
                _, cookie=server.issue_session(db,'caller','')
            c.set_cookie('sw_session',cookie.split(';')[0].split('=')[1])
            sms.return_value.status_code=200
            sms.return_value.json.return_value={'type':'success'}
            self.assertEqual(post('send',phone=phone).status_code,200)
            self.assertEqual(post('verify',phone='+919000000002',otp='123456').status_code,400)
            sms.return_value.json.return_value={'type':'error'}
            self.assertEqual(post('verify',phone=phone,otp='123456').status_code,400)
            sms.return_value.json.return_value={'type':'success'}
            self.assertEqual(post('verify',phone=phone,otp='123456').json['suffix'],'0001')
            self.assertEqual(post('verify',phone=phone,otp='123456').status_code,400)
            self.assertEqual(post('status').json['suffix'],'0001')
            self.assertEqual(sms.call_count,3)
            with closing(storage.connect(server.DB)) as db:
                self.assertEqual(server.account(db,'profile',{},cookie)[0]['name'],'caller')
                self.assertEqual(db.execute('SELECT COUNT(*) FROM mobile_users').fetchone()[0],0)
            with patch.dict(os.environ,MSG91_WIDGET_ID='test',MSG91_WIDGET_TOKEN='client'), patch.object(mobile_auth.requests,'post') as proof:
                self.assertTrue(post('status').json['widget'])
                self.assertEqual(post('send',phone=phone).json['widgetId'],'test')
                proof.return_value.status_code=200
                token='x'*40
                proof.return_value.json.return_value={'type':'success','message':'919000000002'}
                self.assertEqual(post('verify',phone=phone,proof=token).status_code,400)
                proof.return_value.json.return_value={'type':'success','message':phone[1:]}
                self.assertEqual(post('verify',phone=phone,proof=token).json['suffix'],'0001')
                self.assertEqual(post('verify',phone=phone,proof=token).status_code,400)
