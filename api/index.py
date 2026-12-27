from urllib.parse import parse_qs
from tracker import app

# Some Vercel runtimes supply the rewritten function path to Flask.
original = app.wsgi_app

def route_request(environ, start_response):
    if environ.get('PATH_INFO') in ('/api/index','/api/index.py'):
        query = parse_qs(environ.get('QUERY_STRING', ''))
        route = query.get('_route', ['home'])[0]
        environ['PATH_INFO'] = '/' if route == 'home' else '/' + route
    return original(environ, start_response)

app.wsgi_app = route_request
