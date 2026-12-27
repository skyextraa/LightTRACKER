"""Local Riot development tests. Never import this module from the hosted app."""
import os
from getpass import getpass
from flask import abort, request

def configure(tracker, token):
    if os.getenv('VERCEL') or tracker.ready or not token:
        raise RuntimeError('Use an isolated development environment with a fresh development key.')
    tracker.app.config['LOCAL_RIOT_TEST']=True
    tracker.key=token
    tracker.cache.clear()

    @tracker.app.before_request
    def local_only():
        if (request.host!='127.0.0.1:8770' or request.remote_addr!='127.0.0.1'
            or request.headers.get('Sec-Fetch-Site') in ('same-site','cross-site')):
            abort(403)
        if request.endpoint in ('profile','ladder','act') and request.headers.get('X-Kawai')!='dashboard':
            abort(403)

if __name__=='__main__':
    import webbrowser
    import tracker
    from waitress import create_server
    configure(tracker,getpass('Fresh Riot development key (hidden, memory only): ').strip())
    server=create_server(tracker.app,host='127.0.0.1',port=8770,threads=2)
    print('Open http://127.0.0.1:8770/ | Press Ctrl+C to stop.')
    webbrowser.open('http://127.0.0.1:8770/')
    server.run()
