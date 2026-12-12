import json,os,tempfile,unittest
from contextlib import closing
from unittest.mock import patch
from http.cookiejar import CookieJar
from urllib.error import HTTPError
from urllib.request import Request,build_opener,HTTPCookieProcessor
from tests import test_flow

class ChatAccess(unittest.TestCase):
    setUpClass=classmethod(test_flow.Workflow.setUpClass.__func__)
    tearDownClass=classmethod(test_flow.Workflow.tearDownClass.__func__)
    def client(self):
        return build_opener(HTTPCookieProcessor(CookieJar()))
    def post(self,c,action,**attrs):
        req=Request(f'http://127.0.0.1:{self.http.server_port}/api/{action}',json.dumps(attrs).encode(),{'Content-Type':'application/json'})
        with c.open(req) as resp:return json.load(resp)
    def test_private_history_and_fresh_chat(self):
        a,b=self.client(),self.client()
        base = f'http://127.0.0.1:{self.http.server_port}'
        with a.open(base + '/') as page:
            self.assertIn(b'Open voice desk', page.read())
        for route in ('/desk', '/bank', '/history'):
            with a.open(base + route) as page:
                self.assertTrue(page.url.endswith('/account'))
        with self.assertRaises(HTTPError):self.post(a,'start',lang='en')
        for client,name in [(a,'alice'),(b,'bob')]:self.post(client,'account/signup',name=name,password='temporary-password')
        first=self.post(a,'start',lang='en')['call']
        self.post(a,'turn',call=first,text='How do I reset my debit card PIN?')
        second=self.post(a,'start',lang='en')['call']
        self.assertNotEqual(first,second)
        self.assertEqual(len(self.post(a,'history')['chats']),2)
        self.assertEqual(self.post(b,'history')['chats'],[])
        with self.assertRaises(HTTPError):self.post(b,'transcript',call=first)
        with self.assertRaises(HTTPError):self.post(b,'turn',call=first,text='read')
        self.post(a,'account/logout')
        with self.assertRaises(HTTPError):self.post(a,'history')
        self.post(a,'account/signin',name='alice',password='temporary-password')
        messages=self.post(a,'transcript',call=first)['messages']
        self.assertTrue(any('PIN' in m['body'] and m['url'] for m in messages))
    @patch.dict(os.environ,{'GOOGLE_CLIENT_ID':'test.apps.googleusercontent.com'})
    def test_google_nonce_and_sessions(self):
        jar=CookieJar()
        c=build_opener(HTTPCookieProcessor(jar))
        info=self.post(c,'account/google-config')
        from copy import copy
        google_state=copy(next(iter(jar)))
        google_state.name='g_state'
        google_state.value='{"i_l":0}'
        # Insert the provider cookie before our own, as on a returning browser.
        challenge=next(iter(jar))
        jar.clear()
        jar.set_cookie(google_state)
        jar.set_cookie(challenge)
        with patch('google.oauth2.id_token.verify_oauth2_token',return_value={'sub':'123','nonce':'wrong'}):
            with self.assertRaises(HTTPError):self.post(c,'account/google',credential='fixture')
        with patch('google.oauth2.id_token.verify_oauth2_token',return_value={'sub':'123','nonce':info['nonce'],'given_name':'Ananya','name':'Ananya Rao'}) as verify:
            self.post(c,'account/google',credential='fixture')
            self.assertEqual(verify.call_args.args[-1],info['client'])
            self.assertEqual(self.post(c,'account/profile'),{'name':'google:123','displayName':'Ananya'})
            with c.open(f'http://127.0.0.1:{self.http.server_port}/desk') as desk:
                self.assertTrue(desk.url.endswith('/desk'))
            with self.assertRaises(HTTPError):self.post(c,'account/google',credential='fixture')
if __name__=='__main__':unittest.main()
