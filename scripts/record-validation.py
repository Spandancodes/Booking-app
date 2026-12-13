"""Record local validation truth even when the Docker acceptance run is blocked."""
import json
import re
import subprocess
import sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'.artifacts'
OUT.mkdir(exist_ok=True)
checks=[
 ('backend-unit',['backend/.venv/bin/python','-m','pytest','tests/unit','-q'],ROOT/'backend'),
 ('frontend-lint',['npm','run','lint'],ROOT/'frontend'),
 ('frontend-typecheck',['npm','run','typecheck'],ROOT/'frontend'),
 ('frontend-unit',['npm','test','--','--coverage','--reporter=default','--reporter=junit','--outputFile=../.artifacts/frontend.xml'],ROOT/'frontend'),
 ('compose-test-config',['docker','compose','-p','campus-acceptance','-f','compose.test.yaml','config','--quiet'],ROOT),
 ('python-syntax',[sys.executable,'-m','compileall','-q','backend','scripts'],ROOT),
 ('shell-syntax',['sh','-n','scripts/test-acceptance.sh'],ROOT),
 ('frontend-build',['npm','run','build'],ROOT/'frontend'),
 ('playwright-discovery',['npm','run','test:e2e','--','--list'],ROOT/'frontend'),
 ('python-audit',['.venv/bin/python','-m','pip_audit','--format','json'],ROOT/'backend'),
 ('npm-audit',['npm','audit','--cache','/tmp/campus-npm-cache','--json'],ROOT/'frontend'),
 ('npm-production-audit',['npm','audit','--cache','/tmp/campus-npm-cache','--omit=dev','--json'],ROOT/'frontend'),
 ('negative-control',[sys.executable,'scripts/demonstrate-refresh-regression.py'],ROOT),
 ('diff-check',['git','diff','--check'],ROOT),
]
import os
env={**os.environ,'E2E_ISOLATED':'1','E2E_URL':'http://frontend:3000','E2E_MAILPIT_URL':'http://mailpit:8025'}
results=[]
for name,command,cwd in checks:
 if name=='backend-unit': command[0]=str(ROOT/'backend/.venv/bin/python')
 try:
  run=subprocess.run(command,cwd=cwd,env=env,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,timeout=180)
  output=run.stdout;code=run.returncode
 except (OSError,subprocess.TimeoutExpired) as error:
  output=str(error);code=127
 # Source paths/counts are useful evidence; action links and cookie values are not.
 output=re.sub(r'eyJ[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+','[REDACTED JWT]',output)
 output=re.sub(r'(#token=)[^\s]+',r'\1[REDACTED]',output)
 (OUT/(name+'.log')).write_text(output)
 result={'stage':name,'exit_code':code,'status':'passed' if code==0 else 'failed','command':command,'evidence':name+'.log'}
 if code and any(reason in output for reason in ['No module named','ENOTFOUND','permission denied','No such file']):result['status']='blocked'
 results.append(result)
 print(name,result['status'],flush=True)
 (OUT/'local-results.json').write_text(json.dumps(results,indent=2))
sys.exit(0 if all(result['status']=='passed' for result in results) else 1)
