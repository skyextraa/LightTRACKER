import json, os, secrets, sqlite3, time
from urllib.parse import urlencode, quote
from pathlib import Path
import requests
from flask import Flask, request, session, redirect, abort, jsonify, send_file, render_template

app = Flask(__name__)
env = os.getenv
client, secret, key, callback = [env(x) for x in ('RIOT_CLIENT_ID','RIOT_CLIENT_SECRET','RIOT_API_KEY','RIOT_REDIRECT_URI')]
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
if env('VERCEL') and not url:
    ready=False
else:
    with connect() as c:
        c.execute('CREATE TABLE IF NOT EXISTS profiles(uid TEXT PRIMARY KEY, tag TEXT UNIQUE, data TEXT)')

@app.after_request
def protect(r):
    r.headers.update({'Cache-Control':'no-store','Referrer-Policy':'no-referrer','X-Frame-Options':'DENY'})
    return r

@app.get('/riot.txt')
def riot_verification():
    return send_file('templates/riot.txt', mimetype='text/plain')

@app.get('/logo.svg')
def logo():
    return send_file('templates/logo.svg', mimetype='image/svg+xml')

@app.get('/player')
@app.get('/')
def home():
    return render_template('index.html')

@app.get('/privacy')
@app.get('/terms')
@app.get('/contact')
def legal():
    page=request.path[1:]
    titles={'privacy':'Privacy Policy','terms':'Terms of Service','contact':'Contact & support'}
    return render_template('legal.html',page=page,title=titles[page],ready=ready)

@app.get('/status')
def status():
    return jsonify(ready=ready, player=session.get('player'))

@app.get('/profile')
def profile():
    name, _, tag = request.args.get('id','').strip().partition('#')
    if not name or not tag or '#' in tag or len(name)+len(tag)>39 or any(
            '/' in part or part in ('.','..') for part in (name,tag)):
        return jsonify(error='Enter a Riot ID in Name#Tag format.'),400
    if not ready:
        return jsonify(error='Riot search is offline. The server needs Riot credentials and a profile database.'),503
    path = '/'.join(quote(part,safe='') for part in (name,tag))
    missing = 'No public profile found. Check the spelling or ask the player to opt in.'
    try:
        response = requests.get(
            'https://americas.api.riotgames.com/riot/account/v1/accounts/by-riot-id/'+path,
            headers={'X-Riot-Token':key}, timeout=8)
        if response.status_code==404:
            return jsonify(error=missing),404
        if response.status_code==429:
            return jsonify(error='Riot is limiting requests. Try again later.'),429
        response.raise_for_status()
        uid = response.json()['puuid']
        if not isinstance(uid,str) or not uid:
            raise ValueError()
    except (requests.RequestException,KeyError,TypeError,ValueError):
        return jsonify(error='Riot lookup failed. Try again later.'),502
    with connect() as c:
        row = query(c,'SELECT data FROM profiles WHERE uid=?',(uid,)).fetchone()
    if not row:
        return jsonify(error=missing),404
    return jsonify(json.loads(row[0]))

@app.post('/login')
def login():
    shard=request.form.get('region')
    remove=request.form.get('remove')=='yes'
    publish=request.form.get('publish')=='yes'
    if not ready or remove==publish or (publish and shard not in ('na','eu','ap','kr','br','latam')):
        abort(400)
    session.update(removing=remove,state=secrets.token_urlsafe(), region=shard, start=time.time())
    return redirect('https://auth.riotgames.com/authorize?'+urlencode(dict(
        client_id=client, redirect_uri=callback,response_type='code',scope='openid',state=session['state'])))

def summary(game,uid):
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
                for d in a['damage']:
                    head+=d['headshots']
                    hits+=d['headshots']+d['bodyshots']+d['legshots']
    return dict(map=info['mapId'].split('/')[-1],result='Win' if team['won'] else
                ('Loss' if any(t['won'] for t in game['teams']) else 'Draw'),
                kills=s['kills'],assists=s['assists'],deaths=s['deaths'],rounds=s['roundsPlayed'],
                firstKills=first,headHits=head,hits=hits,tier=p.get('competitiveTier',0))

def sync(account,region):
    uid=account['puuid']
    def get(path):
        r=requests.get('https://'+region+'.api.riotgames.com/val/'+path,
                       headers={'X-Riot-Token':key},timeout=10)
        r.raise_for_status()
        return r.json()
    history=get('match/v1/matchlists/by-puuid/'+quote(uid,safe=''))['history']
    matches=[]
    for item in sorted(history,key=lambda x:x['gameStartTimeMillis'],reverse=True):
        if item['queueId']!='competitive':
            continue
        time.sleep(.65)
        game=get('match/v1/matches/'+quote(item['matchId'],safe=''))
        if game['matchInfo']['isCompleted']:
            m=summary(game,uid)
            if m['rounds']:
                matches.append(m)
        if len(matches)==30:
            break
    if not matches:
        raise ValueError()
    tag=account['gameName']+'#'+account['tagLine']
    data=dict(player=tag,matches=matches[::-1],region=region,updated=int(time.time()))
    with connect() as c:
        query(c,'INSERT INTO profiles VALUES(?,?,?) ON CONFLICT(uid) DO UPDATE SET tag=excluded.tag,data=excluded.data',
                  (uid,tag.casefold(),json.dumps(data)))
    session.clear()
    session.update(uid=uid,player=tag)

@app.get('/callback')
def complete():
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
                query(c,'DELETE FROM profiles WHERE uid=?',(account['puuid'],))
            session.clear()
            return redirect('/contact?removed=1')
        sync(account,session['region'])
    except (requests.RequestException,ValueError,KeyError,TypeError,StopIteration,sqlite3.Error):
        return redirect('/?sync=failed')
    return redirect('/?mine=1')

@app.post('/logout')
def logout():
    if request.form.get('remove') and session.get('uid'):
        with connect() as c:
            query(c,'DELETE FROM profiles WHERE uid=?',(session['uid'],))
    session.clear()
    return redirect('/')

if __name__=='__main__':
    from waitress import serve
    serve(app,host='127.0.0.1',port=8765)
