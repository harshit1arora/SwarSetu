"""HTTP integration tests against a new ephemeral sandbox database."""
import json
import tempfile
import threading
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.error import HTTPError
from urllib.request import Request, urlopen
import server
from contextlib import closing
from backend import storage

class Workflow(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp=tempfile.TemporaryDirectory()
        server.DB=Path(cls.tmp.name)/'test.db'
        server.init()
        cls.http=server.ThreadingHTTPServer(('127.0.0.1',0),server.Handler)
        threading.Thread(target=cls.http.serve_forever,daemon=True).start()
        # Dataset modes have no free sign-up, so create the test login directly.
        with closing(storage.connect(server.DB)) as db,db:
            storage.begin_write(db)
            server.create_user(db,'sandbox-tester','isolated-test-password')
            cls.cookie=server.issue_session(db,'sandbox-tester','')[1].split(';')[0]
    @classmethod
    def tearDownClass(cls):
        cls.http.shutdown()
        cls.http.server_close()
        cls.tmp.cleanup()
    def api(self,path,**a):
        req=Request(f'http://127.0.0.1:{self.http.server_port}/api/{path}',json.dumps(a).encode(),{'Content-Type':'application/json','Cookie':self.cookie})
        with urlopen(req) as res: return json.load(res)
    def journey(self,lang='mix',text='Mera card kho gaya'):
        c=self.api('start',lang=lang)
        self.api('turn',call=c['call'],text=text)
        session=self.api('login',code=c['code'],pin=c['pin'])['session']
        w=self.api('wallet',session=session)
        self.assertEqual(w['state'],'pending')
        return c['call'],session,w['op']
    def test_locales_and_duplicate_approval(self):
        for lang,msg,follow in [('en','I lost my card','replacement please'),('hi','मेरा कार्ड खो गया','नया कार्ड कैसे मिलेगा'),('mix','Mera debit card kho gaya','ab replacement kaise milega')]:
            call,s,op=self.journey(lang,msg)
            with ThreadPoolExecutor(2) as pool:
                receipts=list(pool.map(lambda _:self.api('approve',session=s,op=op,card='4242')['receipt'],range(2)))
            self.assertEqual(receipts[0],receipts[1])
            self.assertEqual(self.api('status',call=call)['receipt'],receipts[0])
            self.assertEqual([c['blocked'] for c in self.api('wallet',session=s)['cards']],[1,0])
            r=self.api('turn',call=call,text=follow)
            self.assertEqual(r['text'],server.ARTICLE[lang])
            self.assertIn('CARD-02',r['source'])
    def test_cross_wallet_decline_and_disconnect(self):
        call,s,op=self.journey()
        _,other,_=self.journey()
        with self.assertRaises(HTTPError): self.api('approve',session=other,op=op,card='4242')
        self.api('decline',session=s,op=op)
        with self.assertRaises(HTTPError): self.api('approve',session=s,op=op,card='4242')
        self.api('turn',call=call,text='block card')
        op=self.api('status',call=call)['op']
        self.api('end',call=call)
        with self.assertRaises(HTTPError): self.api('approve',session=s,op=op,card='4242')
        self.assertFalse(any(c['blocked'] for c in self.api('wallet',session=s)['cards']))
    def test_expired_and_negated(self):
        call,s,op=self.journey()
        import sqlite3
        from contextlib import closing
        with closing(sqlite3.connect(server.DB)) as db, db:
            db.execute('UPDATE calls SET until=0 WHERE id=?',(call,))
        with self.assertRaises(HTTPError): self.api('approve',session=s,op=op,card='4242')
        self.assertEqual(self.api('status',call=call)['state'],'expired')
        self.api('turn',call=call,text='block card')
        self.api('turn',call=call,text='do not block it')
        self.assertEqual(self.api('status',call=call)['state'],'cancelled')
if __name__=='__main__': unittest.main()
