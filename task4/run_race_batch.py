import csv,json,subprocess,tempfile
from pathlib import Path
from collections import Counter
ROOT=Path(__file__).resolve().parent.parent
OUT=ROOT/'results/task4/runtime_batch_v2';OUT.mkdir(parents=True,exist_ok=True)
NAMES={'LanguageCompletionItems','loadToolchains','loadConfigurationTargetMap','getProcessTree','wrapVSCodeFSAsApi'}
plans=[p for p in json.loads((ROOT/'results/task4/runtime_candidates.json').read_text()) if p['status']=='ExportedReview' and p['functionName'] in NAMES]
if len(plans)!=5:raise SystemExit(f'Expected 5 candidates, found {len(plans)}')
results=[]
for p in plans:
    name=p['functionName']; print('Testing',name,flush=True)
    with tempfile.TemporaryDirectory() as tmp:
        t=Path(tmp);(t/'plan.json').write_text(json.dumps(p))
        try:
            src=ROOT/'dataset'/p['repository']/p['relativePath']
            subprocess.run(['node',str(ROOT/'task4/transpile_race.cjs'),str(src),str(t/'source.js')],cwd=ROOT,check=True,timeout=60,capture_output=True,text=True)
            cmd=['docker','run','--rm','--network','none','--memory','1g','--cpus','1','--pids-limit','128','--cap-drop','ALL','--security-opt','no-new-privileges','--mount',f'type=bind,source={t},target=/input,readonly','--mount',f'type=bind,source={ROOT}/task4/runtime_batch.js,target=/runner.js,readonly','comp6710-property:1.0','timeout','60s','node','/runner.js']
            t.chmod(0o755)
            r=subprocess.run(cmd,capture_output=True,text=True,timeout=90);(OUT/(name+'.log')).write_text(r.stdout+'\n'+r.stderr)
            if r.returncode:raise RuntimeError(f'Runner exit {r.returncode}')
            if not r.stdout.strip():raise RuntimeError('Runner exited without JSON evidence; possible unresolved asynchronous work')
            result=json.loads(r.stdout.strip().splitlines()[-1])
        except Exception as e:result={'status':'SetupFailure','setup':str(e)}
        results.append({**p,**result});(OUT/'evidence.json').write_text(json.dumps(results,indent=2));print(name,result['status'],flush=True)
with (OUT/'coverage.csv').open('w',newline='') as f:
    w=csv.writer(f);w.writerow(['FilePath','FunctionName','Status','Runs','Reason']);w.writerows([[r['filePath'],r['functionName'],r['status'],r.get('numRuns',0),r.get('setup','')] for r in results])
with (OUT/'race_condition_results.csv').open('w',newline='') as f:
    w=csv.writer(f);w.writerow(['FilePath','Found','Location','ObservedConsequence']);w.writerows([[r['filePath'],'N','NA','NA'] for r in results if r['status']=='NoRaceObserved' and all(x['status']=='NoRaceObserved' for x in results if x['filePath']==r['filePath']) and r is next(x for x in results if x['filePath']==r['filePath'])])
print(dict(Counter(r['status'] for r in results)))
