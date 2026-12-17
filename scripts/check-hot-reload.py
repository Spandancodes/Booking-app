"""Exercise watchers on disposable source copies, never on the working tree."""
import json
import shutil
import subprocess
import tempfile
import time
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
import os, re
project=os.environ['PHASE3_PROJECT']
if not re.fullmatch('campus-phase3-[0-9a-f]{32}',project): raise ValueError('Expected isolated project')
BASE=['docker','compose','-p',project,'-f',str(ROOT/'compose.test.yaml')]

def run(args): subprocess.run(args,cwd=ROOT,check=True)

def wait_for(url,marker):
    # Poll a real observable condition with a deadline; not a fixed startup sleep.
    code='import urllib.request; print(urllib.request.urlopen('+repr(url)+',timeout=3).read().decode())'
    deadline=time.monotonic()+45
    while time.monotonic()<deadline:
        result=subprocess.run(BASE+['exec','-T','backend','python','-c',code],capture_output=True,text=True)
        if result.returncode==0 and marker in result.stdout: return
        time.sleep(.5)
    raise RuntimeError('Hot reload condition not observed before deadline')

with tempfile.TemporaryDirectory(prefix='campus-hot-reload-',dir=ROOT/'.artifacts') as folder:
    temporary=Path(folder)
    shutil.copytree(ROOT/'backend/app',temporary/'app',ignore=shutil.ignore_patterns('__pycache__'))
    shutil.copytree(ROOT/'frontend/src',temporary/'src')
    override=temporary/'override.json'
    override.write_text(json.dumps({'services':{
        'backend':{'command':['uvicorn','app.main:app','--host','0.0.0.0','--port','8000','--reload','--no-access-log'],'volumes':[str(temporary/'app')+':/app/app']},
        'frontend':{'image':project+'-frontend-watch:local','build':{'context':str(ROOT/'frontend'),'target':'build'},'command':['npm','run','dev','--','--hostname','0.0.0.0','--webpack'],'volumes':[str(temporary/'src')+':/app/src']}
    }}))
    try:
        run(BASE+['-f',str(override),'up','--build','-d','backend','frontend'])
        wait_for('http://backend:8000/health','ok')
        wait_for('http://frontend:3000/','Explore campus events')
        main=temporary/'app/main.py'
        text=main.read_text()
        assert 'return {"status":"ok"}' in text
        main.write_text(text.replace('return {"status":"ok"}','return {"status":"reload-observed"}'))
        page=temporary/'src/app/page.tsx'
        text=page.read_text()
        assert 'Explore campus events' in text
        page.write_text(text.replace('Explore campus events','Reload observed campus account'))
        wait_for('http://backend:8000/health','reload-observed')
        wait_for('http://frontend:3000/','Reload observed campus account')
        print('Both development watchers observed temporary source changes')
    finally:
        # Restore isolated runtime services before removing the mounted copies.
        run(BASE+['up','-d','--force-recreate','--wait','backend','frontend'])
