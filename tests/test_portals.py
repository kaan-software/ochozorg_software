"""Tests voor de aparte patiënten- en behandelarenportalen, uitsluitend demo-data."""
import base64, http.cookiejar, json, tempfile, threading, unittest, urllib.request, urllib.error
from datetime import datetime, timedelta
from pathlib import Path
from http.server import ThreadingHTTPServer
import app

class PortalTests(unittest.TestCase):
 @classmethod
 def setUpClass(cls):
  cls.temp=tempfile.TemporaryDirectory();app.DB=Path(cls.temp.name)/'portal.sqlite3';app.setup()
  cls.server=ThreadingHTTPServer(('127.0.0.1',0),app.Handler)
  cls.port=cls.server.server_address[1];cls.thread=threading.Thread(target=cls.server.serve_forever,daemon=True);cls.thread.start()
 @classmethod
 def tearDownClass(cls):cls.server.shutdown();cls.server.server_close();cls.temp.cleanup()
 def conn(self,who,password):
  jar=http.cookiejar.CookieJar();op=urllib.request.build_opener(urllib.request.HTTPCookieProcessor(jar))
  def req(endpoint,data=None,raw=False):
   request=urllib.request.Request(f'http://127.0.0.1:{self.port}/api/{endpoint}',data=None if data is None else json.dumps(data).encode(),headers={'Content-Type':'application/json'})
   try:
    with op.open(request) as r:return r.status,(r.read() if raw else json.loads(r.read()))
   except urllib.error.HTTPError as e:
    return e.code,(e.read() if raw else json.loads(e.read()))
  self.assertEqual(req('login',{'login':who,'password':password})[0],200);return req
 def test_01_private_notes_and_documents(self):
  therapist=self.conn('sara','OchoDemo!Therapeut2026');patient=self.conn('patient001','OchoDemo!Patient2026')
  shared=patient('care')[1]
  self.assertTrue(shared['appointments']);self.assertTrue(shared['notes']);self.assertTrue(shared['documents']);self.assertTrue(shared['slots'])
  self.assertTrue(all(n['shared_with_patient'] for n in shared['notes']))
  self.assertTrue(all(d['shared_with_patient'] for d in shared['documents']))
  self.assertEqual(patient('document/'+str(shared['documents'][0]['id']),raw=True)[0],200)
  existing=therapist('care')[1]['notes'];self.assertGreater(len(existing),len(shared['notes']))
  self.assertEqual(patient('care-note',{'client_id':1,'title':'X','body':'Y'})[0],403)
  self.assertEqual(patient('availability',{'start_at':'2028-03-03T10:00'})[0],403)
 def test_02_slot_booking_and_restrictions(self):
  therapist=self.conn('sara','OchoDemo!Therapeut2026');patient=self.conn('patient001','OchoDemo!Patient2026')
  start=(datetime.now()+timedelta(days=33)).replace(hour=14,minute=0,second=0,microsecond=0).strftime('%Y-%m-%dT%H:%M')
  self.assertEqual(therapist('availability',{'start_at':start,'duration_minutes':45})[0],200)
  sid=next(s['id'] for s in patient('care')[1]['slots'] if s['start_at']==start)
  self.assertEqual(patient('book',{'slot_id':sid})[0],200)
  self.assertEqual(patient('book',{'slot_id':sid})[0],409)
  self.assertEqual(therapist('availability-remove',{'slot_id':sid})[0],409)
  self.assertFalse(any(x['id']==sid for x in patient('care')[1]['slots']))
  self.assertEqual(therapist('book',{'slot_id':sid})[0],403)
 def test_03_therapist_cannot_access_other_patient(self):
  therapist=self.conn('sara','OchoDemo!Therapeut2026')
  self.assertEqual(therapist('care-note',{'client_id':2,'title':'X','body':'Y'})[0],403)
  pdf=base64.b64encode(b'%PDF-1.4\n%%EOF').decode()
  self.assertEqual(therapist('care-document',{'client_id':2,'title':'wrong','filename':'x.pdf','content_base64':pdf})[0],403)
  self.assertEqual(therapist('care-document',{'client_id':1,'title':'x','filename':'x.txt','content_base64':pdf})[0],400)
 def test_04_non_shared_document_is_not_visible(self):
  therapist=self.conn('sara','OchoDemo!Therapeut2026');patient=self.conn('patient001','OchoDemo!Patient2026')
  pdf=base64.b64encode(b'%PDF-1.4\n%%EOF').decode()
  self.assertEqual(therapist('care-document',{'client_id':1,'title':'Intern testdocument','filename':'internal.pdf','content_base64':pdf,'shared_with_patient':False})[0],200)
  docs=therapist('care')[1]['documents'];doc=next(d for d in docs if d['title']=='Intern testdocument')
  self.assertNotIn(doc['id'],[d['id'] for d in patient('care')[1]['documents']])
  self.assertEqual(patient('document/'+str(doc['id']),raw=True)[0],403)
 def test_05_appointment_specific_note(self):
  therapist=self.conn('sara','OchoDemo!Therapeut2026');patient=self.conn('patient001','OchoDemo!Patient2026')
  appointment=therapist('care')[1]['appointments'][0]
  self.assertEqual(therapist('care-note',{'client_id':1,'appointment_id':appointment['id'],'title':'Zichtbare demo','body':'Alleen fictieve gegevens.','shared_with_patient':True})[0],200)
  self.assertTrue(any(n['appointment_id']==appointment['id'] and n['title']=='Zichtbare demo' for n in patient('care')[1]['notes']))
  self.assertEqual(therapist('care-note',{'client_id':1,'appointment_id':999999,'title':'X','body':'Y'})[0],400)
 def test_06_calendar_title_change_and_role_guard(self):
  therapist=self.conn('sara','OchoDemo!Therapeut2026');patient=self.conn('patient001','OchoDemo!Patient2026')
  start=(datetime.now()+timedelta(days=52)).replace(hour=10,minute=15,second=0,microsecond=0).strftime('%Y-%m-%dT%H:%M')
  self.assertEqual(therapist('availability',{'start_at':start,'duration_minutes':45})[0],200)
  slot=next(x for x in therapist('care')[1]['slots'] if x['start_at']==start)
  self.assertEqual(slot['title'],'45 minuten - Beschikbaar gesteld')
  change={'slot_id':slot['id'],'start_at':start,'duration_minutes':45,'title':'Spreekuur in de ochtend'}
  self.assertEqual(patient('availability-update',change)[0],403)
  self.assertEqual(therapist('availability-update',change)[0],200)
  self.assertEqual(next(x for x in therapist('care')[1]['slots'] if x['id']==slot['id'])['title'],'Spreekuur in de ochtend')
  self.assertEqual(patient('book',{'slot_id':slot['id']})[0],200)
  self.assertEqual(therapist('availability-update',{**change,'duration_minutes':30})[0],409)
  self.assertEqual(therapist('availability-update',{**change,'title':'Geboekt consult'})[0],200)
 def test_07_overlapping_availability_rejected(self):
  therapist=self.conn('sara','OchoDemo!Therapeut2026')
  start=(datetime.now()+timedelta(days=70)).replace(hour=13,minute=0,second=0,microsecond=0)
  fmt=lambda dt:dt.strftime('%Y-%m-%dT%H:%M')
  self.assertEqual(therapist('availability',{'start_at':fmt(start),'duration_minutes':60})[0],200)
  self.assertEqual(therapist('availability',{'start_at':fmt(start+timedelta(minutes=30)),'duration_minutes':30})[0],409)
  self.assertEqual(therapist('availability',{'start_at':fmt(start+timedelta(minutes=60)),'duration_minutes':30})[0],200)
 def test_08_wait_time_suggestion_needs_human_confirmation(self):
  # v0.8: het portaal stelt een wachttijd voor; alleen de beheerder kan die vaststellen.
  admin=self.conn('admin','OchoDemo!Admin2026');therapist=self.conn('sara','OchoDemo!Therapeut2026');patient=self.conn('patient001','OchoDemo!Patient2026')
  self.assertEqual(therapist('wait-times')[0],403);self.assertEqual(patient('wait-times')[0],403)
  self.assertEqual(therapist('wait-time',{'specialty':'Angst','weeks':3})[0],403)
  for i in range(3):self.assertEqual(admin('clients',{'name':f'Wachtende {i}','language':'Turks','specialty':'Angst'})[0],200)
  before=next(w for w in admin('wait-times')[1]['suggestions'] if w['specialty']=='Angst')
  self.assertIsNone(before['published'])
  base=(datetime.now()+timedelta(days=3)).replace(hour=8,minute=0,second=0,microsecond=0)
  for k in range(2):self.assertEqual(therapist('availability',{'start_at':(base+timedelta(hours=k)).strftime('%Y-%m-%dT%H:%M'),'duration_minutes':60})[0],200)
  angst=next(w for w in admin('wait-times')[1]['suggestions'] if w['specialty']=='Angst')
  self.assertEqual(angst['free_slots'],before['free_slots']+2)
  expected=-(-angst['waiting']*4//angst['free_slots'])
  self.assertEqual(angst['suggested_weeks'],expected)
  self.assertIsNone(angst['published'])
  self.assertEqual(admin('wait-time',{'specialty':'Angst','weeks':105})[0],400)
  self.assertEqual(admin('wait-time',{'specialty':'Angst','weeks':'3'})[0],400)
  self.assertEqual(admin('wait-time',{'specialty':'Onbekend','weeks':3})[0],404)
  self.assertEqual(admin('wait-time',{'specialty':'Angst','weeks':expected+1})[0],200)
  after=admin('wait-times')[1]
  angst=next(w for w in after['suggestions'] if w['specialty']=='Angst')
  self.assertEqual(angst['published']['published_weeks'],expected+1);self.assertEqual(angst['published']['suggested_weeks'],expected)
  self.assertEqual(after['history'][0]['username'],'admin')
 def test_09_wait_time_without_capacity_is_left_to_human(self):
  admin=self.conn('admin','OchoDemo!Admin2026')
  self.assertEqual(admin('therapists',{'name':'Dr. Test Leeg','languages':'Nederlands','specialty':'Verslaving','available':True})[0],200)
  self.assertEqual(admin('clients',{'name':'Wachtende V','language':'Nederlands','specialty':'Verslaving'})[0],200)
  w=next(x for x in admin('wait-times')[1]['suggestions'] if x['specialty']=='Verslaving')
  self.assertEqual(w['waiting'],1);self.assertEqual(w['free_slots'],0);self.assertIsNone(w['suggested_weeks'])
  self.assertEqual(admin('wait-time',{'specialty':'Verslaving','weeks':6})[0],200)
if __name__=='__main__':unittest.main(verbosity=2)
