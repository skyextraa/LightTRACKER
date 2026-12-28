import unittest,tempfile,json
from unittest.mock import patch
import tracker as t
from appearance import DEFAULT
class AppearanceTest(unittest.TestCase):
 def setUp(self):
  tmp=tempfile.TemporaryDirectory()
  self.addCleanup(tmp.cleanup)
  for p in (patch.multiple(t,ready=True,url=None,db=tmp.name+'/themes.db'),patch.dict(t.app.config,MATCH_ACCESS=True)):
   p.start()
   self.addCleanup(p.stop)
  with t.connect() as db:
   db.execute('CREATE TABLE profiles(uid TEXT PRIMARY KEY,tag TEXT UNIQUE,data TEXT)')
  self.owner=t.app.test_client()
  self.guest=t.app.test_client()
  self.account=dict(puuid='one',gameName='A',tagLine='1')
  with self.owner as c:
   with c.session_transaction() as s:s.update(uid='one',player='A#1')
  with t.app.test_request_context():t.publish_profile(self.account,'ap',[{'tier':18}])
 def post(self,c,action,token=None,**kw):
  headers={'X-Kawai':'appearance'}
  if token:headers['Authorization']='Bearer '+token
  return c.post('/appearance',headers=headers,json=dict(action=action,**kw))
 @patch.object(t.requests,'get')
 def test_public(self,get):
  get.return_value.status_code=200
  get.return_value.json.return_value={'puuid':'one'}
  self.assertNotIn(b'id="editLook"',self.guest.get('/').data)
  self.assertIn(b'id="editLook"',self.owner.get('/').data)
  self.assertEqual(self.post(self.guest,'save',style=DEFAULT).status_code,401)
  self.assertEqual(self.post(self.owner,'save',uid='two',style=DEFAULT).status_code,400)
  self.assertEqual(self.post(self.owner,'save',style=dict(DEFAULT,accent='url(x)')).status_code,400)
  style=dict(DEFAULT,mode='Clutch')
  self.assertEqual(self.post(self.owner,'save',style=style).status_code,200)
  with t.app.test_request_context():t.publish_profile(self.account,'ap',[{'tier':16}])
  self.assertEqual(self.guest.get('/profile?id=A%231').json['style'],style)
  with t.app.test_request_context():t.publish_profile(self.account,'ap',[])
  data=self.guest.get('/profile?id=A%231').json
  self.assertEqual(data['style'],style)
  self.assertNotIn('matches',data)
 def test_device(self):
  code=self.post(self.owner,'code').json['code']
  token=self.post(self.guest,'pair',code=code).json['token']
  self.assertEqual(self.post(self.guest,'pair',code=code).status_code,401)
  self.assertEqual(self.post(self.guest,'save',token,style=dict(DEFAULT,mode='Cyber')).status_code,200)
  self.assertEqual(self.post(self.owner,'read').json['style']['mode'],'Cyber')
  self.post(self.owner,'unlink')
  self.assertEqual(self.post(self.guest,'read',token).status_code,401)
  code=self.post(self.owner,'code').json['code']
  self.owner.post('/logout',data={'remove':'yes'})
  self.assertEqual(self.post(self.guest,'pair',code=code).status_code,401)
 @patch.object(t.requests,'get')
 @patch.object(t.requests,'post')
 def test_android_callback(self,post,get):
  c=self.guest
  r=c.post('/login',data=dict(region='ap',publish='yes',android='1'))
  self.assertEqual(r.status_code,302)
  with c.session_transaction() as s: state=s['state']
  post.return_value.json.return_value={'access_token':'mock'}
  get.return_value.json.return_value=self.account
  self.assertEqual(c.get('/callback',query_string=dict(state=state,code='mock')).location,'/?android=1')
  self.assertIn(b'id="editLook"',c.get('/').data)
  self.assertEqual(self.post(c,'code').status_code,200)
  c.post('/logout')
  self.assertEqual(self.post(c,'read').status_code,401)
