import unittest, tempfile
from unittest.mock import patch
import tracker

class TrackerTest(unittest.TestCase):
    @patch.dict(tracker.app.config, MATCH_ACCESS=True)
    def test_sync(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(tracker,'db',tmp+'/test.sqlite'), patch.object(tracker,'ready',True), patch.object(tracker,'url',None), patch.object(tracker.requests,'get') as get, patch.object(tracker.time,'sleep'):
            with tracker.connect() as db:
                db.execute('CREATE TABLE profiles(uid TEXT PRIMARY KEY, tag TEXT UNIQUE,data TEXT)')
            browser=tracker.app.test_client()
            self.assertEqual(browser.get('/callback?state=bad').status_code,400)
            self.assertEqual(browser.post('/login',data={'region':'eu'}).status_code,400)
            with browser.get('/') as page:
                self.assertEqual(page.status_code,200)
            get.return_value.json.side_effect=[
              dict(history=[dict(queueId='competitive',gameStartTimeMillis=1,matchId='m')]),
              dict(matchInfo=dict(isCompleted=True,mapId='/Map/Test'),players=[
                dict(puuid='u',teamId='a',competitiveTier=14,stats=dict(kills=1,deaths=0,assists=0,roundsPlayed=2,score=444))],
                teams=[dict(teamId='a',won=True)],roundResults=[dict(playerStats=[
                  dict(puuid='u',kills=[dict(killer='u',victim='v',timeSinceRoundStartMillis=5)],
                       damage=[dict(headshots=1,bodyshots=0,legshots=0)])])])]
            with tracker.app.test_request_context():
                tracker.sync(dict(puuid='u',gameName='Sky',tagLine='abc'),'eu')
            path='/profile?id=sky%23ABC'
            get.return_value.json.side_effect=None
            get.return_value.json.return_value={'puuid':'u'}
            get.return_value.status_code=200
            m=browser.get(path).json['matches'][0]
            self.assertEqual(m["acs"],222)
            self.assertEqual((m['firstKills'],m['tier'],m['headHits']),(1,14,1))
            self.assertTrue(get.call_args.args[0].endswith('/by-riot-id/sky/ABC'))
            get.return_value.json.return_value={'puuid':'other'}
            self.assertEqual(browser.get(path).status_code,404)
            get.return_value.status_code=429
            self.assertEqual(browser.get(path).status_code,429)
            get.return_value.status_code=200
            get.return_value.json.return_value={'puuid':'u'}
            with browser.session_transaction() as s:
                s['uid']='u';s['match_consent']=True
            browser.post('/logout',data={'remove':'yes'})
            self.assertEqual(browser.get(path).status_code,404)

    def test_removal_without_publication(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(tracker,'db',tmp+'/test.sqlite'), patch.object(tracker,'ready',True), patch.object(tracker,'url',None), patch.object(tracker.requests,'get') as get, patch.object(tracker.requests,'post') as post, patch.object(tracker,'sync') as sync:
            with tracker.connect() as db:
                db.execute('CREATE TABLE profiles(uid TEXT PRIMARY KEY, tag TEXT UNIQUE,data TEXT)')
                db.executemany('INSERT INTO profiles VALUES(?,?,?)',[('first','a','{}'),('other','b','{}')])
            browser=tracker.app.test_client()
            self.assertEqual(browser.post('/login',data={'remove':'yes','publish':'yes'}).status_code,400)
            self.assertEqual(browser.post('/login',data={'remove':'yes'}).status_code,302)
            with browser.session_transaction() as s:
                state=s['state']
            post.return_value.json.return_value={'access_token':'mock'}
            get.return_value.json.return_value={'puuid':'first'}
            result=browser.get('/callback',query_string={'code':'mock','state':state})
            self.assertEqual(result.location,'/contact?removed=1')
            sync.assert_not_called()
            with tracker.connect() as db:
                self.assertEqual(db.execute('SELECT uid FROM profiles').fetchall(),[('other',)])

    @patch.object(tracker,'key','mock')
    def test_board(self):
        c=tracker.app.test_client()
        tracker.cache.clear()
        with patch.object(tracker,'ready',True),patch.object(tracker,'riot') as api:
            api.side_effect=[dict(acts=[dict(type='act',name='Act',isActive=True,id='a')]),
              dict(players=[dict(isAnonymized=True,gameName='hidden',leaderboardRank=1,rankedRating=999,numberOfWins=99)])]
            self.assertEqual(c.get('/ladder?region=xx').status_code,400)
            self.assertEqual(c.get('/ladder?region=eu').json['rows'][0]['name'],'Anonymous')
            self.assertNotIn(b'hidden',c.get('/ladder?region=eu').data)
            self.assertEqual(api.call_count,2)
            self.assertEqual(c.post('/session-matches').status_code,403)
        tracker.cache.clear()
    @patch.dict(tracker.app.config, MATCH_ACCESS=True)
    def test_session(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(tracker,'db',tmp+'/test.sqlite'), patch.object(tracker,'ready',True), patch.object(tracker,'url',None), patch.object(tracker,'riot') as api:
            with tracker.connect() as db:
                db.execute('CREATE TABLE profiles(uid TEXT PRIMARY KEY, tag TEXT UNIQUE,data TEXT)')
                db.execute("""INSERT INTO profiles VALUES('u','a','{"region":"ap","player":"A","matches":[{}]}')""")
            c=tracker.app.test_client()
            with c.session_transaction() as s:
                s['uid']='u';s['match_consent']=True
            now=int(tracker.time.time()*1000)
            api.side_effect=[dict(history=[dict(queueId='competitive',gameStartTimeMillis=now,matchId='m')]),
                dict(matchInfo=dict(isCompleted=False))]
            res=c.post('/session-matches?since='+str(now-1),headers={'X-Session':'refresh'})
            self.assertEqual(res.json['matches'],[])

    @patch.object(tracker,'ready',False)
    @patch.object(tracker,'key','mock')
    def test_standings_without_signin(self):
        tracker.cache.clear()
        c=tracker.app.test_client()
        with patch.object(tracker,'riot') as api:
            api.side_effect=[dict(acts=[dict(type='act',name='Act VI',id='abc',isActive=True)]),dict(players=[])]
            self.assertEqual(c.get('/act').json['id'],'abc')
            self.assertEqual(c.get('/ladder').json['act'],'Act VI')
            self.assertEqual(c.get('/profile?id=A%23B').status_code,503)
            self.assertEqual(api.call_count,2)
        tracker.cache.clear()

    @patch.dict(tracker.app.config,MATCH_ACCESS=False)
    @patch.object(tracker,'ready',True)
    def test_account_only(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(tracker,'db',tmp+'/test.sqlite'), patch.object(tracker,'url',None), patch.object(tracker.requests,'get') as get, patch.object(tracker.requests,'post') as post, patch.object(tracker,'riot') as api:
            with tracker.connect() as db:
                db.execute('CREATE TABLE profiles(uid TEXT PRIMARY KEY,tag TEXT UNIQUE,data TEXT)')
            c=tracker.app.test_client()
            c.post('/login',data=dict(region='ap',publish='yes',stats='yes'))
            with c.session_transaction() as s:
                state=s['state']
            post.return_value.json.return_value={'access_token':'mock'}
            get.return_value.json.return_value=dict(puuid='u',gameName='A',tagLine='B')
            c.get('/callback',query_string=dict(state=state,code='example'))
            self.assertEqual(c.get('/profile?id=A%23B').json,dict(player='A#B',region='ap',lookupOnly=True))
            guest=tracker.app.test_client()
            self.assertEqual(guest.get("/profile?id=A%23B&region=ap").status_code,200)
            self.assertIn("asia.api.riotgames.com",get.call_args.args[0])
            self.assertEqual(guest.get("/profile?id=A%23B&region=eu").status_code,404)
            self.assertEqual(guest.get("/profile?id=A%23B&region=invalid").status_code,400)
            self.assertEqual(c.post('/session-matches',headers={'X-Session':'refresh'}).status_code,403)
            api.assert_not_called()
