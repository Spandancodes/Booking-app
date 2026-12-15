"""Ordered acceptance orchestration with explicit, sanitized evidence and exit codes."""
import argparse
import json
import os
import re
import subprocess
import sys
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'.artifacts'
OUT.mkdir(exist_ok=True)
COMPOSE=['docker','compose','-p','campus-acceptance','-f',str(ROOT/'compose.test.yaml')]
RESULTS=[]

def redact(value):
    value=re.sub(r'eyJ[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+','[REDACTED JWT]',value)
    value=re.sub(r'(?i)((?:password|secret|token|authorization)[\w-]*[\s:=]+)[^\s,;]+',r'\1[REDACTED]',value)
    return re.sub(r'[A-Za-z0-9_-]{60,}','[REDACTED OPAQUE VALUE]',value)

def stage(name,args):
    try:
        result=subprocess.run(args,cwd=ROOT,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True,timeout=1800)
        code,output=result.returncode,result.stdout
    except OSError as error:
        code,output=127,str(error)
    except subprocess.TimeoutExpired:
        code,output=124,"Stage exceeded the 1800-second deadline"
    safe=redact(output)
    (OUT/(name+'.log')).write_text(safe)
    print(safe,end='',flush=True)
    status='passed' if code==0 else 'failed'
    if code and any(reason in output for reason in ('permission denied','ENOTFOUND','No module named','No such file')):
        status='blocked'
    RESULTS.append({'stage':name,'status':status,'exit_code':code,'evidence':name+'.log'})
    for report in OUT.glob('*.xml'):
        report.write_text(redact(report.read_text()))
    (OUT/'summary.json').write_text(json.dumps(RESULTS,indent=2))
    return code==0

parser=argparse.ArgumentParser()
parser.add_argument('--category',choices=['unit','migration','database','api','security','concurrency','storage'])
parser.add_argument('--keep',action='store_true',help='Keep only the isolated test services after debugging')
args=parser.parse_args()

def backend(category):
    command=COMPOSE+['run','--build','--rm','--user','0']
    if category=='unit': command+=['--no-deps']
    command+=['backend-tests','pytest','-q','tests/unit' if category=='unit' else 'tests','-m',category,
        '--cov=app','--cov-append','--cov-report=term-missing','--cov-report=json:/artifacts/backend-coverage.json',
        '--junitxml=/artifacts/backend-'+category+'.xml','--tb=short','--assert=plain','--show-capture=no']
    return stage('backend-'+category,command)

if not stage('docker-preflight',['docker','info','--format','{{.ServerVersion}}']):
    RESULTS[-1]['status']='blocked'
    (OUT/'summary.json').write_text(json.dumps(RESULTS,indent=2))
    sys.exit(1)

try:
    if not stage('compose-config',COMPOSE+['config','--quiet']): sys.exit(1)
    if args.category:
        sys.exit(0 if backend(args.category) else 1)
    # Start fresh, but remove only this fixed project's labeled test volume.
    if not stage('clean-test-project',COMPOSE+['down','--remove-orphans']): sys.exit(1)
    for volume in ('campus-acceptance_postgres_test_data','campus-acceptance_media_test_data'):
        inspect=subprocess.run(['docker','volume','inspect',volume],capture_output=True,text=True)
        if inspect.returncode==0:
            labels=json.loads(inspect.stdout)[0].get('Labels') or {}
            if labels.get('com.docker.compose.project')!='campus-acceptance':
                raise RuntimeError('Refusing to remove a volume without the isolated project label')
            if not stage('clean-test-volume' if 'postgres' in volume else 'clean-media-volume',['docker','volume','rm',volume]): sys.exit(1)
    # Reset accumulated coverage, not application data.
    for file in OUT.glob('.coverage*'): file.unlink()
    backend('unit')
    stage('frontend-unit',COMPOSE+['run','--build','--rm','--no-deps','frontend-tests'])
    for category in ['migration','database','api','security','concurrency','storage']:
        backend(category)
    started=stage('live-stack',COMPOSE+['up','--build','-d','--wait','backend','frontend'])
    if started:
        stage('browser',COMPOSE+['run','--build','--rm','e2e'])
        probe=COMPOSE+['exec','-T','--user','0','backend','python','-m','scripts.infrastructure_probe']
        stage('network-readiness',probe+['services','/artifacts/sentinel.json'])
        if stage('sentinel-create',probe+['create','/artifacts/sentinel.json']):
            if stage('backend-recreation',COMPOSE+['up','-d','--no-deps','--force-recreate','--wait','backend']):
                stage('backend-persistence',probe+['assert','/artifacts/sentinel.json'])
            if stage('postgres-recreation',COMPOSE+['up','-d','--no-deps','--force-recreate','--wait','postgres']):
                stage('postgres-persistence',probe+['assert','/artifacts/sentinel.json'])
        stage('hot-reload',[sys.executable,str(ROOT/'scripts/check-hot-reload.py')])
    stage('npm-audit',COMPOSE+['run','--rm','--no-deps','frontend-tests','npm','audit','--json'])
    stage('npm-production-audit',COMPOSE+['run','--rm','--no-deps','frontend-tests','npm','audit','--omit=dev','--json'])
    stage('python-audit',COMPOSE+['run','--rm','--no-deps','backend-tests','pip-audit','--format','json'])
    # The second Vitest and Playwright passes reuse their JUnit locations.
    # Keep distinct first-pass evidence even if a later regression fails.
    for suite in ("frontend", "browser"):
        if any(r["stage"] == ("frontend-unit" if suite == "frontend" else "browser")
               and r["status"] == "passed" for r in RESULTS):
            report = OUT / (suite + ".xml")
            (OUT / (suite + "-first.xml")).write_bytes(report.read_bytes())
    # Independent regression results are retained even after earlier failures.
    stage('frontend-regression',COMPOSE+['run','--rm','--no-deps','frontend-tests'])
    stage('backend-regression',COMPOSE+['run','--rm','--user','0','backend-tests','pytest','-q','--tb=short','--assert=plain','--show-capture=no','--junitxml=/artifacts/backend-regression.xml'])
    if started: stage('browser-regression',COMPOSE+['run','--rm','e2e'])
    if started:
        stage("benchmark", COMPOSE+["exec","-T","--user","0","backend","python","-m","scripts.benchmark"])
        # Only the isolated database is interrupted. Always restore it.
        try:
            if stage("database-stop", COMPOSE+["stop","postgres"]):
                stage("database-unavailable", COMPOSE+["exec","-T","backend","python","-c",
                    "import httpx; r=httpx.get('http://localhost:8000/ready',timeout=12); assert r.status_code==503 and r.json()['error']['code']=='unavailable',r.status_code"])
        finally:
            stage("database-restore", COMPOSE+["up","-d","--wait","postgres"])
            stage("database-recovery",probe+["services","/artifacts/sentinel.json"])
    if started and all(r["status"] == "passed" for r in RESULTS):
        stage("inventory", [sys.executable, str(ROOT/"scripts/compare-inventory.py")])
finally:
    if not args.keep:
        stage('test-cleanup',COMPOSE+['down','--remove-orphans'])
        # Named volume intentionally survives a debugging run; next full run validates
        # its label and removes ONLY this test volume before the fresh-start check.
# Do not collapse blocked, failed or unexecuted tests into a successful suite.
sys.exit(0 if RESULTS and all(r['status']=='passed' for r in RESULTS) else 1)
