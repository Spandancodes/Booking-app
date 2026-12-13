"""Negative control in a disposable source copy; the application is never edited."""
import hashlib
import json
import shutil
import subprocess
import tempfile
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
source=ROOT/'frontend/src/services/api.ts'
before=hashlib.sha256(source.read_bytes()).hexdigest()
with tempfile.TemporaryDirectory(prefix='campus-regression-',dir='/private/tmp' if Path('/private/tmp').exists() else None) as folder:
    temp=Path(folder).resolve()
    original=source.read_text()
    assert original.count('refreshing??=')==1
    (temp/'api.ts').write_text(original.replace('refreshing??=','refreshing='))
    shutil.copy(ROOT/'frontend/src/services/api.test.tsx',temp/'api.test.tsx')
    (temp/'node_modules').symlink_to(ROOT/'frontend/node_modules',target_is_directory=True)
    config=temp/'vitest.config.mjs'
    config.write_text('export default '+json.dumps({'root':str(temp),'test':{'environment':'jsdom','include':['*.test.tsx']}}))
    report=temp/'results.json'
    run=subprocess.run([str(ROOT/'frontend/node_modules/.bin/vitest'),'run','--config',str(config),'--reporter=json','--outputFile',str(report)],cwd=temp,capture_output=True,text=True)
    if not report.exists(): raise RuntimeError('Regression experiment could not execute')
    data=json.loads(report.read_text())
    failed=[case['fullName'] for file in data['testResults'] for case in file['assertionResults'] if case['status']=='failed']
    expected='coordinates concurrent expired requests into one refresh'
    if not (run.returncode!=0 and len(failed)==1 and expected in failed[0]):
        raise RuntimeError('Negative control did not isolate the expected failure: '+json.dumps({'exit_code':run.returncode,'failed':failed,'total':data.get('numTotalTests'),'runtime_output':run.stderr[-1200:],'messages':[f.get('message','')[-1600:] for f in data.get('testResults',[])]}))
    assert hashlib.sha256(source.read_bytes()).hexdigest()==before
    summary={'result':'passed negative control','mutant_failed':True,'expected_failed_test':expected,'production_source_unchanged':True}
    path=ROOT/'.artifacts/regression-demo.json'
    path.parent.mkdir(exist_ok=True)
    path.write_text(json.dumps(summary,indent=2))
    print('Negative control passed: removing refresh coordination breaks its regression test; production source unchanged.')
