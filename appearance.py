"""Public visuals and scoped, revocable Android pairing."""
import hashlib
import json
import re
import secrets
import time
from flask import abort, jsonify, request, session

MODES = ('Samurai','Radiant','Clutch','Cyber','Minimal','Auto rank')
DEFAULT = dict(mode='Samurai',accent='auto',speed=1,intensity=1,react=True)

def setup(c):
    c.execute('CREATE TABLE IF NOT EXISTS looks(uid TEXT PRIMARY KEY, style TEXT NOT NULL)')
    c.execute('CREATE TABLE IF NOT EXISTS look_keys(digest TEXT PRIMARY KEY, uid TEXT NOT NULL, kind TEXT NOT NULL, expires BIGINT NOT NULL, UNIQUE(uid,kind))')

def digest(value):
    return hashlib.sha256(value.encode()).hexdigest()

def valid(s):
    return (isinstance(s,dict) and s.keys()==DEFAULT.keys() and s['mode'] in MODES
            and isinstance(s['accent'],str) and re.fullmatch('auto|#[0-9a-fA-F]{6}',s['accent'])
            and type(s['react']) is bool and all(type(s[k]) is int and 0<=s[k]<=2 for k in ('speed','intensity')))

def read(c,q,uid):
    setup(c)
    row=q(c,'SELECT style FROM looks WHERE uid=?',(uid,)).fetchone()
    return json.loads(row[0]) if row else None

def remove(c,q,uid):
    setup(c)
    q(c,'DELETE FROM looks WHERE uid=?',(uid,))
    q(c,'DELETE FROM look_keys WHERE uid=?',(uid,))

def handle(connect,q,ready):
    if not ready: return jsonify(error='Riot sign-in is not enabled yet.'),503
    if request.headers.get('X-Kawai')!='appearance' or not request.is_json: abort(403)
    if request.content_length and request.content_length>2048: abort(413)
    payload=request.get_json()
    if not isinstance(payload,dict) or set(payload)-{'action','style','code'}: abort(400)
    action=payload.get('action')
    now=int(time.time())
    auth=request.headers.get('Authorization','')
    with connect() as c:
        setup(c)
        q(c,'DELETE FROM look_keys WHERE expires<=?',(now,))
        uid=session.get('uid')
        if action=='pair' or auth:
            value=payload.get('code') if action=='pair' else auth.removeprefix('Bearer ')
            kind='code' if action=='pair' else 'device'
            if not isinstance(value,str) or not 12<=len(value)<=100: abort(401)
            row=q(c,'SELECT uid FROM look_keys WHERE digest=? AND kind=?',(digest(value),kind)).fetchone()
            if not row: abort(401)
            uid=row[0]
        if not uid: abort(401)
        row=q(c,'SELECT data FROM profiles WHERE uid=?',(uid,)).fetchone()
        if not row: abort(401)
        data=json.loads(row[0])
        if action=='unlink':
            q(c,'DELETE FROM look_keys WHERE uid=?',(uid,))
            return jsonify(ok=True)
        if action=='code':
            if auth: abort(403)
            code=secrets.token_hex(8).upper()
            q(c,"DELETE FROM look_keys WHERE uid=? AND kind='code'",(uid,))
            q(c,'INSERT INTO look_keys VALUES(?,?,?,?)',(digest(code),uid,'code',now+300))
            return jsonify(code=code)
        result=dict(player=data['player'],region=data['region'],tier=(data.get('matches') or [{}])[-1].get('tier',0))
        if action=='pair':
            if q(c,"DELETE FROM look_keys WHERE digest=? AND kind='code'",(digest(value),)).rowcount!=1: abort(401)
            token=secrets.token_urlsafe(32)
            q(c,"DELETE FROM look_keys WHERE uid=? AND kind='device'",(uid,))
            q(c,'INSERT INTO look_keys VALUES(?,?,?,?)',(digest(token),uid,'device',now+7*86400))
            result['token']=token
        elif action=='save':
            style=payload.get('style')
            if not valid(style): abort(400)
            q(c,'INSERT INTO looks VALUES(?,?) ON CONFLICT(uid) DO UPDATE SET style=excluded.style',(uid,json.dumps(style)))
        elif action!='read': abort(400)
        result['style']=read(c,q,uid) or DEFAULT
        return jsonify(result)
