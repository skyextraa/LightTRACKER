import appearance
import json, os, secrets, sqlite3, time
from urllib.parse import urlencode, quote
from pathlib import Path
import requests
from flask import Flask, request, session, redirect, abort, jsonify, send_file, render_template

app = Flask(__name__)
env = os.getenv
client, secret, key, callback = [env(x) for x in ('RIOT_CLIENT_ID','RIOT_CLIENT_SECRET','RIOT_API_KEY','RIOT_REDIRECT_URI')]
# RIOT_API_KEY is reserved for the approved production key.
app.config['MATCH_ACCESS']=env('RIOT_MATCH_ACCESS')=='1'
def standings_enabled():
    return bool(key or app.config.get('LOCAL_RIOT_TEST'))

ready = bool(client and secret and key and callback and env('SESSION_SECRET'))
app.secret_key = env('SESSION_SECRET') or secrets.token_hex(32)
app.config.update(SESSION_COOKIE_HTTPONLY=True, SESSION_COOKIE_SAMESITE='Lax',
                  SESSION_COOKIE_SECURE=bool(callback and callback.startswith('https:')))
db = Path(__file__).with_name('profiles.sqlite')
url=env('DATABASE_URL') or env('POSTGRES_URL')
def connect():
    if url:
        import psycopg
        return psycopg.connect(url,prepare_threshold=None)
    return sqlite3.connect(db)
def query(c,sql,args):
    return c.execute(sql.replace('?', '%s') if url else sql,args)
def team_table(c):
    c.execute("""CREATE TABLE IF NOT EXISTS shared_teams(
        uid TEXT NOT NULL, game TEXT NOT NULL, side TEXT NOT NULL,
        position INTEGER NOT NULL, PRIMARY KEY(game,side,uid))""")
    c.execute("CREATE INDEX IF NOT EXISTS shared_player ON shared_teams(uid)")

def clear_teams(c,uid):
    team_table(c)
    query(c,'DELETE FROM shared_teams WHERE uid=?',(uid,))

def attach_teammates(c,uid,matches):
    rows=query(c,"""SELECT a.position,p.data FROM shared_teams a
        JOIN shared_teams b ON a.game=b.game AND a.side=b.side AND a.uid<>b.uid
        JOIN profiles p ON p.uid=b.uid WHERE a.uid=?""",(uid,))
    for pos,raw in rows:
        other=json.loads(raw)
        if other.get('matches') and 0<=pos<len(matches):
            matches[pos].setdefault('teammates',[]).append(other['player'])

if env('VERCEL') and not url:
    ready=False
else:
    with connect() as c:
        team_table(c)
        c.execute('CREATE TABLE IF NOT EXISTS profiles(uid TEXT PRIMARY KEY, tag TEXT UNIQUE, data TEXT)')

@app.after_request
def protect(r):
    r.headers.update({'Cache-Control':'no-store','Referrer-Policy':'no-referrer','X-Frame-Options':'DENY'})
    return r

@app.get('/riot.txt')
def riot_verification():
    return send_file('templates/riot.txt', mimetype='text/plain')

@app.get('/pass-art.png')
def pass_art():
    return send_file('templates/pass-art.png', mimetype='image/png')

@app.get('/example-card.png')
def example_card():
    return send_file('templates/example-card.png', mimetype='image/png')

@app.get('/downloads/KawaiStats-Native-9-Setup.exe')
def windows_installer():
    return send_file('public/downloads/KawaiStats-Native-9-Setup.exe', as_attachment=True)

@app.get('/logo.svg')
def logo():
    return send_file('templates/logo.svg', mimetype='image/svg+xml')

@app.get('/player')
@app.get('/')
def home():
    return render_template('index.html',sign_in_ready=ready,guest_ready=ready or app.config.get('LOCAL_RIOT_TEST'))

@app.get('/privacy')
@app.get('/terms')
@app.get('/contact')
def legal():
    page=request.path[1:]
    titles={'privacy':'Privacy Policy','terms':'Terms of Service','contact':'Contact & support'}
    return render_template('legal.html',page=page,title=titles[page],ready=ready)

@app.post('/appearance')
def profile_appearance():
    return appearance.handle(connect,query,ready)

@app.get('/status')
def status():
    return jsonify(ready=ready, player=session.get('player'),standings=standings_enabled(),matches=bool(ready and app.config['MATCH_ACCESS'] and session.get('match_consent')))

@app.get('/profile')
def profile():
    name, _, tag = request.args.get('id','').strip().partition('#')
    if not name or not tag or '#' in tag or len(name)+len(tag)>39 or any(
            '/' in part or part in ('.','..') for part in (name,tag)):
        return jsonify(error='Enter a Riot ID in Name#Tag format.'),400
    local=app.config.get('LOCAL_RIOT_TEST',False)
    region=request.args.get('region','auto')
    if region!='auto' and region not in REGIONS:
        return jsonify(error='Unknown region.'),400
    cluster={'ap':'asia','kr':'asia','eu':'europe'}.get(region,'americas')
    if local and region=='auto':
        cluster='asia'
    if not ready and not local:
        return jsonify(error='Real player lookup is awaiting Riot access. You can explore a demo without signing in.'),503
    path = '/'.join(quote(part,safe='') for part in (name,tag))
    missing = 'No public profile found. Check the spelling or ask the player to opt in.'
    if local:
        missing='Riot ID not found. Check the name and tag.'
    try:
        response = requests.get(
            f'https://{cluster}.api.riotgames.com/riot/account/v1/accounts/by-riot-id/'+path,
            headers={'X-Riot-Token':key}, timeout=8)
        if local and response.status_code in (401,403):
            return jsonify(error='Key expired or access denied. Restart the test with a fresh key.'),response.status_code
        if response.status_code==404:
            return jsonify(error=missing),404
        if response.status_code==429:
            return jsonify(error='Riot is limiting requests. Try again later.'),429
        response.raise_for_status()
        account=response.json()
        if local:
            return jsonify(lookupOnly=True,player=account['gameName']+'#'+account['tagLine'])
        uid = account['puuid']
        if not isinstance(uid,str) or not uid:
            raise ValueError()
    except (requests.RequestException,KeyError,TypeError,ValueError):
        return jsonify(error='Riot lookup failed. Try again later.'),502
    with connect() as c:
        row = query(c,'SELECT data FROM profiles WHERE uid=?',(uid,)).fetchone()
    if not row:
        return jsonify(error=missing),404
    data=json.loads(row[0])
    if region!='auto' and data.get('region')!=region:
        return jsonify(error='No public profile in this region. Try All or check the Riot ID.'),404
    with connect() as c:
        style=appearance.read(c,query,uid)
    if not app.config['MATCH_ACCESS'] or not data.get('matches'):
        return jsonify(player=data['player'],region=data['region'],lookupOnly=True,**({'style':style} if style else {}))
    if style:
        data['style']=style
    with connect() as c:
        team_table(c)
        attach_teammates(c,uid,data['matches'])
    return jsonify(data)

@app.post('/login')
def login():
    shard=request.form.get('region')
    remove=request.form.get('remove')=='yes'
    publish=request.form.get('publish')=='yes'
    if not ready or remove==publish or (publish and shard not in ('na','eu','ap','kr','br','latam')):
        abort(400)
    session.update(android=request.form.get('android')=='1',match_opt_in=app.config['MATCH_ACCESS'] and request.form.get('stats')=='yes',removing=remove,state=secrets.token_urlsafe(), region=shard, start=time.time())
    return redirect('https://auth.riotgames.com/authorize?'+urlencode(dict(
        client_id=client, redirect_uri=callback,response_type='code',scope='openid',state=session['state'])))

REGIONS=('ap','na','eu','br','kr','latam')
cache={}

def riot(region,path):
    if region not in REGIONS:
        abort(400)
    r=requests.get(f'https://{region}.api.riotgames.com/val/'+path,
                   headers={'X-Riot-Token':key},timeout=10)
    r.raise_for_status()
    return r.json()

def content(region):
    if cache.get(region,(0,))[0]<time.time():
        raw=riot(region,'content/v1/contents?locale=en-US')
        labels={item['id'].lower():item['name'] for group in ('characters','equips','maps')
                for item in raw.get(group,[]) if item.get('id') and item.get('name')}
        labels.update({m['assetPath'].lower():m['name'] for m in raw.get('maps',[]) if m.get('assetPath')})
        cache[region]=(time.time()+3600,labels,raw.get('acts',[]))
    return cache[region][1:]

def active_act(region):
    _,acts=content(region)
    return next(a for a in acts if a['type'].lower()=='act' and a['isActive'])

@app.get('/act')
def act():
    if not standings_enabled():
        return jsonify(demo=True)
    region=request.args.get('region','ap')
    if region not in REGIONS:
        abort(400)
    try:
        a=active_act(region)
        return jsonify(name=a['name'],id=a['id'])
    except (requests.RequestException,KeyError,ValueError,TypeError,StopIteration):
        return jsonify(error='Act lookup unavailable. Check your development key and region.'),502

@app.get('/ladder')
def ladder():
    region=request.args.get('region','ap')
    if region not in REGIONS:
        abort(400)
    if not standings_enabled():
        return jsonify(demo=True)
    try:
        k='board-'+region
        if cache.get(k,(0,))[0]<time.time():
            act=active_act(region)
            raw=riot(region,'ranked/v1/leaderboards/by-act/'+quote(act['id'],safe='')+'?size=50&startIndex=0')
            rows=[dict(place=p['leaderboardRank'],name='Anonymous' if p.get('isAnonymized',True)
                       else p.get('gameName') or 'Anonymous',rr=p['rankedRating'],wins=p['numberOfWins'])
                  for p in raw['players']]
            cache[k]=(time.time()+300,dict(act=act['name'],rows=rows))
        return jsonify(cache[k][1])
    except (requests.RequestException,KeyError,ValueError,TypeError,StopIteration):
        abort(502)

@app.post('/session-matches')
def session_matches():
    uid=session.get('uid')
    if not app.config['MATCH_ACCESS'] or not ready or not session.get('match_consent') or not uid or request.headers.get('X-Session')!='refresh':
        abort(403)
    with connect() as c:
        row=query(c,'SELECT data FROM profiles WHERE uid=?',(uid,)).fetchone()
    if not row:
        abort(403)
    data=json.loads(row[0])
    if not data.get('matches'):
        abort(403)
    region=data['region']
    try:
        start=max(int(request.args['since']),int((time.time()-86400)*1000))
        history=riot(region,'match/v1/matchlists/by-puuid/'+quote(uid,safe=''))['history']
        pending=[m for m in history if m['queueId']=='competitive' and m['gameStartTimeMillis']>=start]
        out=[]
        for item in sorted(pending,key=lambda m:m['gameStartTimeMillis'])[:5]:
            game=riot(region,'match/v1/matches/'+quote(item['matchId'],safe=''))
            if not game['matchInfo']['isCompleted']:
                break
            labels,acts=content(region)
            m=summary(game,uid,labels)
            if m.get('actId'):
                m['actName']=next((a.get('name') for a in acts
                                   if str(a.get('id')).lower()==m['actId'].lower()),None)
            if m['rounds']:
                out.append(m)
        return jsonify(player=data['player'],matches=out)
    except (requests.RequestException,ValueError,KeyError,TypeError,StopIteration):
        abort(502)

def summary(game,uid,labels=None):
    labels=labels or {}
    weapons={}
    info=game['matchInfo']
    p=next(p for p in game['players'] if p['puuid']==uid)
    team=next(t for t in game['teams'] if t['teamId']==p['teamId'])
    s=p['stats']
    head=hits=first=0
    for rnd in game['roundResults']:
        stats=rnd['playerStats']
        events=[k for a in stats for k in a['kills'] if k['killer']!=k['victim'] and k['killer']]
        if events and min(events,key=lambda k:k['timeSinceRoundStartMillis'])['killer']==uid:
            first+=1
        for a in stats:
            if a['puuid']==uid:
                for kill in a['kills']:
                    finish=kill.get('finishingDamage') or {}
                    if finish.get('damageType','').lower()=='weapon' and kill['victim']!=uid:
                        weapon=labels.get(finish.get('damageItem','').lower(),'Other weapon')
                        weapons[weapon]=weapons.get(weapon,0)+1
                for d in a['damage']:
                    head+=d['headshots']
                    hits+=d['headshots']+d['bodyshots']+d['legshots']
    return dict(agent=labels.get(p.get('characterId','').lower(),'Unknown'),
                weaponKills=weapons,started=info.get('gameStartMillis',0),
                map=labels.get(info['mapId'].lower(),info['mapId'].split('/')[-1]),result='Win' if team['won'] else
                ('Loss' if any(t['won'] for t in game['teams']) else 'Draw'),
                acs=s['score']/s['roundsPlayed'] if s.get('score') is not None and s['roundsPlayed'] else None,
                kills=s['kills'],assists=s['assists'],deaths=s['deaths'],rounds=s['roundsPlayed'],
                firstKills=first,headHits=head,hits=hits,tier=p.get('competitiveTier') or 0,
                actId=info.get('seasonId'),playerCard=p.get('playerCard'))

def sync(account,region):
    uid=account['puuid']
    def get(path):
        r=requests.get('https://'+region+'.api.riotgames.com/val/'+path,
                       headers={'X-Riot-Token':key},timeout=10)
        r.raise_for_status()
        return r.json()
    history=get('match/v1/matchlists/by-puuid/'+quote(uid,safe=''))['history']
    labels={}
    acts=[]
    if ready and key:
        try:
            labels,acts=content(region)
        except (requests.RequestException,ValueError,KeyError,TypeError):
            pass
    matches=[]
    for item in sorted(history,key=lambda x:x['gameStartTimeMillis'],reverse=True):
        if item['queueId']!='competitive':
            continue
        time.sleep(.65)
        game=get('match/v1/matches/'+quote(item['matchId'],safe=''))
        if game['matchInfo']['isCompleted']:
            m=summary(game,uid,labels)
            if m.get('actId'):
                m['actName']=next((a.get('name') for a in acts
                                   if str(a.get('id')).lower()==m['actId'].lower()),None)
            if m['rounds']:
                m['_game']=item['matchId']
                m['_side']=next(p['teamId'] for p in game['players'] if p['puuid']==uid)
                matches.append(m)
        if len(matches)==30:
            break
    if not matches:
        raise ValueError()
    publish_profile(account,region,matches[::-1])

def publish_profile(account,region,matches):
    uid=account['puuid']
    tag=account['gameName']+'#'+account['tagLine']
    data=dict(player=tag,matches=matches,region=region,updated=int(time.time()))
    with connect() as c:
        clear_teams(c,uid)
        for pos,m in enumerate(matches):
            game,side=m.pop('_game',None),m.pop('_side',None)
            if game and side:
                query(c,'INSERT INTO shared_teams(uid,game,side,position) VALUES(?,?,?,?)',
                      (uid,game,side,pos))
        query(c,'INSERT INTO profiles VALUES(?,?,?) ON CONFLICT(uid) DO UPDATE SET tag=excluded.tag,data=excluded.data',
                  (uid,tag.casefold(),json.dumps(data)))
    session.clear()
    session.update(uid=uid,player=tag,match_consent=bool(matches))

@app.get('/callback')
def complete():
    android=session.pop('android',False)
    state=session.pop('state',None)
    if not ready or not state or request.args.get('state')!=state or time.time()-session['start']>600:
        abort(400)
    try:
        token=requests.post('https://auth.riotgames.com/token',auth=(client,secret),
                            data=dict(grant_type='authorization_code',code=request.args['code'],redirect_uri=callback),timeout=10)
        token.raise_for_status()
        me=requests.get('https://americas.api.riotgames.com/riot/account/v1/accounts/me',
                        headers={'Authorization':'Bearer '+token.json()['access_token']},timeout=10)
        me.raise_for_status()
        account=me.json()
        if session.pop('removing',False):
            with connect() as c:
                appearance.remove(c,query,account['puuid'])
                clear_teams(c,account['puuid'])
                query(c,'DELETE FROM profiles WHERE uid=?',(account['puuid'],))
            session.clear()
            return redirect('/contact?removed=1')
        if app.config['MATCH_ACCESS'] and session.get('match_opt_in'):
            sync(account,session['region'])
        else:
            publish_profile(account,session['region'],[])
    except (requests.RequestException,ValueError,KeyError,TypeError,StopIteration,sqlite3.Error):
        return redirect('/?sync=failed')
    return redirect('/?android=1' if android else '/?mine=1')

@app.post('/logout')
def logout():
    if request.form.get('remove') and session.get('uid'):
        with connect() as c:
            appearance.remove(c,query,session['uid'])
            clear_teams(c,session['uid'])
            query(c,'DELETE FROM profiles WHERE uid=?',(session['uid'],))
    session.clear()
    return redirect('/')

if __name__=='__main__':
    from waitress import serve
    serve(app,host='127.0.0.1',port=8765)
