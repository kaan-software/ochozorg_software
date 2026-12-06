"""Geautomatiseerde API-regressietests met tijdelijke database en fictieve data."""
import http.cookiejar
import json
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer
from pathlib import Path
import app

class APITests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp=tempfile.TemporaryDirectory()
        app.DB=Path(cls.tmp.name)/'test.sqlite3'
        app.setup()
        cls.server=ThreadingHTTPServer(('127.0.0.1',0),app.Handler)
        cls.port=cls.server.server_address[1]
        cls.thread=threading.Thread(target=cls.server.serve_forever,daemon=True);cls.thread.start()
    @classmethod
    def tearDownClass(cls):cls.server.shutdown();cls.server.server_close();cls.tmp.cleanup()
    def setUp(self):
        self.jar=http.cookiejar.CookieJar()
        self.opener=urllib.request.build_opener(urllib.request.HTTPCookieProcessor(self.jar))
    def req(self,path,body=None):
        data=None if body is None else json.dumps(body).encode()
        request=urllib.request.Request(f'http://127.0.0.1:{self.port}/api/{path}',data=data,headers={'Content-Type':'application/json'})
        try:
            with self.opener.open(request) as r:return r.status,json.load(r)
        except urllib.error.HTTPError as e:return e.code,json.load(e)
    def login(self,who,pw):return self.req('login',{'login':who,'password':pw})
    def test_01_unauthorized(self):self.assertEqual(self.req('state')[0],401)
    def test_02_admin_registration_and_matching(self):
        self.assertEqual(self.login('admin','OchoDemo!Admin2026')[0],200)
        self.assertEqual(self.req('clients',{'name':'Demo Test','language':'Turks','specialty':'Angst'})[0],200)
        clients=self.req('state')[1]['clients'];cid=next(c['id'] for c in clients if c['name']=='Demo Test')
        candidates=self.req('match-candidates',{'client_id':cid})[1]['candidates']
        self.assertTrue(any(x['suitable'] for x in candidates))
        self.assertEqual(self.req('match',{'client_id':cid,'therapist_id':2})[0],400)
        self.assertEqual(self.req('match',{'client_id':cid,'therapist_id':1})[0],200)
        self.assertEqual(self.req('appointments',{'client_id':cid,'therapist_id':1,'start_at':'2027-02-01T13:30'})[0],200)
        self.assertEqual(self.req('appointments',{'client_id':cid,'therapist_id':1,'start_at':'2027-02-01T13:30'})[0],409)
        self.assertEqual(self.req('client-update',{'client_id':cid,'name':'Demo Test','language':'Arabisch','specialty':'Angst'})[0],200)
        cl=next(c for c in self.req('state')[1]['clients'] if c['id']==cid)
        self.assertIsNone(cl['therapist_id']);self.assertEqual(cl['status'],'Intake')
        self.assertEqual(self.req('status',{'client_id':cid,'status':'Gekoppeld'})[0],400)
    def test_03_role_boundaries(self):
        self.assertEqual(self.login('sara','OchoDemo!Therapeut2026')[0],200)
        self.assertEqual(self.req('clients',{'name':'A','language':'Turks','specialty':'Angst'})[0],403)
        self.assertEqual(self.req('match-candidates',{'client_id':1})[0],403)
        self.assertEqual(self.req('appointments',{'client_id':1,'therapist_id':1,'start_at':'2027-02-03T11:00'})[0],403)
        self.assertEqual(self.req('state')[0],200)
    def test_04_patient_scope(self):
        self.assertEqual(self.login('patient001','OchoDemo!Patient2026')[0],200)
        d=self.req('state')[1];self.assertEqual(len(d['clients']),1);self.assertEqual(d['clients'][0]['id'],1)
        self.assertEqual(self.req('client-update',{'client_id':1,'name':'X','language':'Turks','specialty':'Angst'})[0],403)
    def test_05_logout(self):
        self.login('admin','OchoDemo!Admin2026');self.assertEqual(self.req('logout',{})[0],200);self.assertEqual(self.req('state')[0],401)
    def test_06_logout_without_body(self):
        # v0.8: uitloggen werkt ook als de browser geen JSON-body meestuurt (bevinding acceptatietest T15).
        self.login('admin','OchoDemo!Admin2026')
        request=urllib.request.Request(f'http://127.0.0.1:{self.port}/api/logout',data=b'',method='POST')
        with self.opener.open(request) as r:self.assertEqual(r.status,200)
        self.assertEqual(self.req('state')[0],401)
if __name__=='__main__':unittest.main(verbosity=2)
