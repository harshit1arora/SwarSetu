"""Release checks against the synthetic fixture with independent expected values."""
from unittest.mock import patch
from tests import test_phase10 as prior
from backend import judge_bank
import json

class LiveDesk(prior.suite.RegistrationBase):
    customer=prior.PhaseTen.customer
    register_by_mobile=prior.PhaseTen.register_by_mobile
    call=prior.PhaseTen.call
    say=prior.PhaseTen.say
    grant=prior.suite.CallJourneys.grant
    block_flow=prior.suite.CallJourneys.block_flow
    card_state=prior.suite.CallJourneys.card_state

    def setUp(self):
        super().setUp()
        with self.db() as db,db:
            prior.suite.storage.begin_write(db)
            judge_bank.link_phone(db,'0001',prior.suite.ALICE,'tester')
        self.user=self.customer()

    def entries(self,cid):
        return self.post('/api/statement',self.user,call=cid).json['entries']

    def test_all_languages(self):
        for lang,q in prior.QUESTIONS.items():
            with self.subTest(lang=lang):
                cid=self.call(self.user,lang)
                r=self.say(self.user,cid,q)
                self.assertEqual(r['verification'],'checked')
                loan,fd=r['panels']
                self.assertEqual(loan['remaining'],8)
                self.assertEqual(fd['deposit'],'₹20,000')
                self.assertNotEqual(loan['due'],fd['maturity'])
                self.post('/api/end',self.user,call=cid)
                self.assertEqual({x['kind'] for x in self.entries(cid)},{'loan','fd'})

    def test_receipt_requires_committed_action(self):
        cid=self.block_flow(self.user)
        self.assertEqual(self.entries(cid),[])
        session=self.post('/api/wallet-open',self.user,call=cid).json['session']
        wallet=self.post('/api/wallet',self.user,session=session).json
        fields=dict(session=session,op=wallet['op'],card='4101')
        grant=self.grant(self.user,fields)
        r=self.post('/api/approve',self.user,**fields,grant=grant,mpin=prior.suite.MPIN)
        self.assertEqual(r.status_code,200,r.json)
        entries=self.entries(cid)
        self.assertEqual(len(entries),1)
        self.assertEqual(entries[0]['receipt'],r.json['receipt'])
        self.assertEqual(entries[0]['suffix'],'4101')
        with self.db() as db,db:
            prior.suite.storage.begin_write(db)
            db.execute("DELETE FROM audit WHERE owner=?",(cid,))
        self.assertEqual(self.entries(cid),[])

    def test_snapshot_and_scope(self):
        cid=self.call(self.user)
        r=self.say(self.user,cid,'What is the Value balance?')
        self.assertEqual(r['panels'][0]['balance'],'₹4,250.75')
        self.assertEqual(r['panels'][0]['suffix'],'0022')
        with self.db() as db,db:
            prior.suite.storage.begin_write(db)
            db.execute("UPDATE bank_account SET balance='9999' WHERE customer='0001'")
        self.assertEqual(self.entries(cid)[0]['balance'],'₹4,250.75')
        self.assertNotEqual(self.post('/api/statement',call=cid).status_code,200)
        self.assertNotEqual(self.post('/api/statement',self.user,call='not-owned').status_code,200)

    def test_rejected_value_never_displayed(self):
        cid=self.call(self.user)
        real=judge_bank.handle
        def corrupt(*a,**kw):
            answer=real(*a,**kw)
            return dict(answer,text=answer['text']+' ₹12,34,567')
        with patch.object(judge_bank,'handle',corrupt):
            r=self.say(self.user,cid,'Value balance')
        self.assertEqual(r['verification'],'withheld')
        self.assertNotIn('panels',r)
        self.assertEqual(self.entries(cid),[])


# Each test gets a separate temporary database. No change reaches a real bank.
def approval_case(lang,question):
    def test(self):
        from backend.card_dialog import CHOICES
        cid=self.call(self.user,lang)
        for q in [question, "4101", CHOICES[lang][1]]:
            r=self.say(self.user,cid,q,lang)
            if r.get("intent")=="confirm":break
        self.assertEqual(r.get("proposal"),dict(operation="permanent block",last4="4101"),r)
        self.assertEqual(r["panels"][0]["suffix"],"4101")
        pending=self.say(self.user,cid,{"hi":"हां हां","mix":"haan haan","en":"yes yes"}.get(lang,"yes"),lang)
        self.assertEqual(pending["intent"],"approval",pending)
        self.assertEqual(self.entries(cid),[])
        session=self.post('/api/wallet-open',self.user,call=cid).json['session']
        wallet=self.post('/api/wallet',self.user,session=session).json
        fields=dict(session=session,op=wallet['op'],card='4101')
        grant=self.grant(self.user,fields)
        result=self.post('/api/approve',self.user,**fields,grant=grant,mpin=prior.suite.MPIN)
        self.assertEqual(result.status_code,200,result.json)
        self.assertEqual(self.card_state()['block'],'permanent')
        self.post('/api/end',self.user,call=cid)
        entries=self.entries(cid)
        self.assertEqual(len(entries),1)
        self.assertEqual(entries[0]['receipt'],result.json['receipt'])
        self.assertEqual(entries[0]['operation'],'permanent block')
    return test

from evaluation.desk_holdout import QUESTIONS
for language,(_,question) in QUESTIONS.items():
    setattr(LiveDesk,"test_approval_"+language,approval_case(language,question))
