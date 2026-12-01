import csv,json,subprocess,tempfile
from pathlib import Path
from collections import Counter
ROOT=Path(__file__).resolve().parent.parent
OUT=ROOT/'results/task4/runtime_batch3';OUT.mkdir(parents=True,exist_ok=True)
specs=[('redhat-developer-vscode-yaml','src/json-schema-cache.ts','putSchema'),('microsoft-vscode-react-native','src/extension/exponent/exponentHelper.ts','lazilyInitialize'),('streetsidesoftware-vscode-spell-checker','packages/__utils/src/logFile.ts','close'),('misogi-vscode-ruby-rubocop','src/taskQueue.ts','kick')]
plans=[dict(repository=r,relativePath=f,functionName=n,filePath=str(ROOT/'dataset'/r/f)) for r,f,n in specs]
results=[]
for p in plans:
    name=p['functionName']; print('Testing',name,flush=True)
    with tempfile.TemporaryDirectory() as tmp:
        t=Path(tmp);(t/'plan.json').write_text(json.dumps(p))
        try:
            src=ROOT/'dataset'/p['repository']/p['relativePath']
            subprocess.run(['node',str(ROOT/'task4/transpile_race.cjs'),str(src),str(t/'source.js')],cwd=ROOT,check=True,timeout=60,capture_output=True,text=True)
            cmd=['docker','run','--rm','--network','none','--memory','1g','--cpus','1','--pids-limit','128','--cap-drop','ALL','--security-opt','no-new-privileges','--mount',f'type=bind,source={t},target=/input,readonly','--mount',f'type=bind,source={ROOT}/task4/runtime_batch3.js,target=/runner.js,readonly','comp6710-property:1.0','timeout','60s','node','/runner.js']
            t.chmod(0o755)
            r=subprocess.run(cmd,capture_output=True,text=True,timeout=90);(OUT/(name+'.log')).write_text(r.stdout+'\n'+r.stderr)
            if r.returncode:raise RuntimeError(f'Runner exit {r.returncode}')
            if not r.stdout.strip():raise RuntimeError('Runner exited without JSON evidence; possible unresolved asynchronous work')
            result=json.loads(r.stdout.strip().splitlines()[-1])
        except Exception as e:result={'status':'SetupFailure','setup':str(e)+' '+str(getattr(e,'stderr',''))}
        results.append({**p,**result});(OUT/'evidence.json').write_text(json.dumps(results,indent=2));print(name,result['status'],flush=True)
with (OUT/'coverage.csv').open('w',newline='') as f:
    w=csv.writer(f);w.writerow(['FilePath','FunctionName','Status','Runs','Reason']);w.writerows([[r['filePath'],r['functionName'],r['status'],r.get('numRuns',0),r.get('setup','')] for r in results])
print(dict(Counter(r['status'] for r in results)))
