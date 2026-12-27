import os, webbrowser, subprocess
from urllib.parse import urlparse
url=os.getenv('LIGHT_URL')
if not url:
    from tracker import app
    from waitress import create_server
    from threading import Thread
    server=create_server(app,host='127.0.0.1',port=8765)
    Thread(target=server.run,daemon=False).start()
    url='http://127.0.0.1:8765/'
    print('Close this terminal to stop Light Tracker.')
elif urlparse(url).scheme!='https':
    raise ValueError('Use an HTTPS deployment URL')
for root in ('ProgramFiles(x86)','ProgramFiles','LOCALAPPDATA'):
    edge=os.path.join(os.getenv(root,''),'Microsoft','Edge','Application','msedge.exe')
    if os.path.isfile(edge):
        subprocess.Popen([edge,'--app='+url])
        break
else:
    webbrowser.open(url)
