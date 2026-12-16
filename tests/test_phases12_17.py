import json, os, unittest
from datetime import date
from unittest.mock import patch, Mock
from xml.etree import ElementTree as ET
from flask import Flask
from twilio.request_validator import RequestValidator
from backend import operations, insights, inbound
from tests import test_phase10 as prior

class Extended(prior.suite.RegistrationBase):
    customer=prior.PhaseTen.customer
    register_by_mobile=prior.PhaseTen.register_by_mobile
    call=prior.PhaseTen.call
    say=prior.PhaseTen.say


    def setUp(self):
        super().setUp()
        with self.db() as db,db:
            prior.suite.storage.begin_write(db)
            prior.suite.judge_bank.link_phone(db,'0001',prior.suite.ALICE,'tester')
        self.user=self.customer()

    def test_report(self):
        cid=self.call(self.user)
        self.say(self.user,cid,"my next EMI")
        self.assertEqual(self.post("/api/audio",self.user,call=cid,first=812,total=3021).status_code,200)
        self.assertNotEqual(self.post("/api/audio",self.user,call=cid,first=850,total=32).status_code,200)
        self.post("/api/end",self.user,call=cid)
        self.assertNotEqual(self.post("/api/intelligence",key="no").status_code,200)
        with self.db() as db:key=db.execute("SELECT key FROM operator_access").fetchone()[0]
        data=self.post("/api/intelligence",key=key).json
        self.assertEqual(data["verified"],1)
        self.assertEqual(data["resolved"],1)
        self.assertEqual(data["firstP95Ms"],812)
        self.assertEqual(data["completeP95Ms"],3021)
        self.assertNotIn(cid,json.dumps(data))
        self.assertNotIn("my next EMI",json.dumps(data))

    def test_risk(self):
        cid=self.call(self.user)
        first=self.say(self.user,cid,"I lost my phone")
        self.assertEqual(first["risk"]["reason"],"Lost device")
        self.assertIn('SIM',first['text'])
        second=self.say(self.user,cid,"Someone wants me to install AnyDesk")
        self.assertTrue(second['reauth'])
        self.assertNotEqual(self.post('/api/insights',self.user).status_code,200)

    def test_patterns(self):
        rows=[('2026-'+m+'-03','Uber','debit','200') for m in ('10','11','12','12')]
        report=insights.analyze(rows,date(2026,12,17))
        self.assertEqual(len(report),4,report)
        self.assertEqual(insights.analyze([('2026-12-18','Uber','debit','20')],date(2026,12,17)),[])
        self.assertEqual(self.post('/api/insights',self.user).status_code,200)
        self.assertNotEqual(self.post('/api/insights').status_code,200)

    def test_phone(self):
        app=Flask(__name__)
        inbound.install(app)
        client=app.test_client()
        origin='https://phone.example'
        number='+12025550123'
        token='fixture'
        def dial(path,**kw):
            data=dict(To=number,CallSid='CA'+'b'*32,**kw)
            sig=RequestValidator(token).compute_signature(origin+path,data)
            r=client.post(path,data=data,headers={'X-Twilio-Signature':sig})
            self.assertEqual(r.status_code,200,r.data)
            return ET.fromstring(r.data)
        result=None
        with patch.dict(os.environ,TWILIO_AUTH_TOKEN=token,TWILIO_PHONE_NUMBER=number,SWARSETU_INBOUND='1'):
            result=self.post('/api/start',self.user,lang='en').json
            with patch.dict(os.environ,PUBLIC_ORIGIN=origin):
                self.assertEqual(client.post('/phone/incoming').status_code,403)
                self.assertIsNotNone(dial('/phone/incoming').find('Gather'))
                paired=dial('/phone/pair',Digits=result['phoneCode'])
                path=paired.find('Gather').get('action')[len(origin):]
                answer=dial(path,SpeechResult='When is my next EMI?',Confidence='0.98')
                self.assertIn('EMI',''.join(answer.itertext()))
                self.assertEqual(ET.tostring(answer),ET.tostring(dial(path,SpeechResult='When is my next EMI?',Confidence='0.98')))
                path=answer.find('Gather').get('action')[len(origin):]
                bye=dial(path,SpeechResult='Goodbye')
                self.assertIsNone(bye.find('Gather'))
                self.assertIsNotNone(bye.find('Hangup'))

    def test_provider_recovers(self):
        with patch.object(operations,'providers',{}),patch.object(operations.time,'monotonic',return_value=1) as clock:
            send=Mock(return_value=Mock(status_code=503))
            for _ in range(3):operations.protect('test',send)
            with self.assertRaises(operations.requests.ConnectionError):operations.protect('test',send)
            self.assertEqual(send.call_count,3)
            clock.return_value=22
            send.return_value.status_code=200
            operations.protect('test',send)
            self.assertEqual(operations.providers['test']['streak'],0)


    def test_customer_ivr(self):
        from backend import customers,step_up,mobile_auth
        origin='https://ivr.example'
        n='+12025550103'
        caller=prior.suite.ALICE
        with self.db() as db,db:
            prior.suite.storage.begin_write(db)
            name=db.execute('SELECT owner FROM bank_pair WHERE customer=?',('0001',)).fetchone()[0]
            db.execute('CREATE TABLE IF NOT EXISTS customer_directory(phone TEXT PRIMARY KEY, customer TEXT UNIQUE, display TEXT)')
            db.execute('CREATE TABLE IF NOT EXISTS customer_pins(owner TEXT PRIMARY KEY, salt BLOB, digest BLOB)')
            db.execute('INSERT INTO customer_directory VALUES(?,?,?)',(customers.mobile(caller),'0001','Test'))
            db.execute('INSERT INTO customer_pins VALUES(?,?,?)',(name,b'salt',customers.derive('4692',b'salt')))
            step_up.bind_number(db,name,caller)
        app=Flask(__name__)
        inbound.install(app)
        client=app.test_client()
        def dial(action,**kw):
            path='/phone/'+action
            data=dict(To=n,From=caller,CallSid='CA'+'d'*32,**kw)
            sig=RequestValidator('fixture').compute_signature(origin+path,data)
            r=client.post(path,data=data,headers={'X-Twilio-Signature':sig})
            self.assertEqual(r.status_code,200,r.data)
            return ET.fromstring(r.data)
        with patch.dict(os.environ,SWAR_CUSTOMER_MODE='1',SWARSETU_PHONE_AUTH='otp',PUBLIC_ORIGIN=origin,
                        TWILIO_AUTH_TOKEN='fixture',TWILIO_PHONE_NUMBER=n,MSG91_TEMPLATE_ID='fixture'),patch.object(mobile_auth,'verify') as sms:
            self.assertIn('language',dial('incoming').find('Gather').get('action'))
            self.assertIn('otp',dial('language',SpeechResult='English').find('Gather').get('action'))
            sms.assert_called_with(caller)
            self.assertIn('mpin',dial('otp',Digits='123456').find('Gather').get('action'))
            sms.assert_called_with(caller,'123456')
            self.assertIsNone(dial('mpin',Digits='1111').find('Redirect'))
            self.assertIsNotNone(dial('mpin',Digits='4692').find('Redirect'))
            path=dial('pair').find('Gather').get('action').split('/phone/')[1]
            reply=dial(path,SpeechResult='my next EMI',Confidence='0.99')
            self.assertIn('EMI',''.join(reply.itertext()))

    def test_review(self):
        cid=self.call(self.user)
        self.say(self.user,cid,'my next EMI')
        self.assertTrue(self.post('/api/assessment',self.user,call=cid,matched=True).json['ok'])
        self.assertEqual(self.post('/api/assessment',self.user,call=cid,matched=False).status_code,400)
        with self.db() as db:
            from backend.intelligence import report
            self.assertEqual(report(db)['intentAccuracy'],100)

    def test_redis_and_fallback(self):
        from backend.intelligence import report
        client=Mock()
        client.get.return_value=None
        with self.db() as db, patch.dict(os.environ,SWARSETU_REDIS_URL="redis://127.0.0.1:6300"),patch.object(operations,'cache',return_value=client):
            snapshot=operations.dashboard(db)
            client.setex.assert_called_once()
            client.get.return_value=json.dumps(snapshot)
            self.assertEqual(operations.dashboard(db),snapshot)
            client.get.side_effect=TimeoutError()
            self.assertEqual(operations.dashboard(db)["calls"],report(db)["calls"])

    def test_reminders_only_with_dates(self):
        with self.db() as db,db:
            prior.suite.storage.begin_write(db)
            owner=db.execute("SELECT owner FROM bank_pair WHERE customer='0001'").fetchone()[0]
            db.execute("UPDATE bank_detail SET value=? WHERE customer='0001' AND topic='loan'",(json.dumps(dict(emi="4900",due="2026-12-25")),))
            report=insights.report(db,owner,date(2026,12,18))
            self.assertIn('Next EMI',[r[0] for r in report['items']])
            self.assertNotIn('Next EMI',[r[0] for r in insights.report(db,owner,date(2026,12,27))['items']])
            self.assertFalse(insights.report(db,'not-a-customer')['items'])

    card_state=prior.suite.CallJourneys.card_state

    def test_warning_cancels_wallet(self):
        cid=prior.suite.CallJourneys.block_flow(self,self.user)
        first=self.say(self.user,cid,"A stranger asked me to share my OTP")
        self.assertEqual(first['intent'],'fraud_warning')
        status=self.post('/api/status',self.user,call=cid,trace=True).json
        self.assertEqual(status['state'],'cancelled')
        self.assertEqual(status['risks'],['Credential request'])
        self.assertEqual(self.card_state()['block'],'active')
