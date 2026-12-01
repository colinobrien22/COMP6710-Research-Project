import argparse,csv,json,sys,subprocess,uuid,shlex
from pathlib import Path
from collections import Counter
ROOT=Path(__file__).resolve().parent.parent
sys.path.insert(0,str(ROOT/'task2'))
from verify_runnable import docker_command,install_command,read_csv
OUT=ROOT/'results/task3_v2'; REPOS=OUT/'repositories'; LOG=ROOT/'logs/task3_v2'
FIELDS='FilePath TestCaseName FunctionName Status ExpectedValue ProvidedValue ErrorMessage FailureCategory InputParamater'.split()
def write_csv(p,fields,rows):
    tmp=p.with_suffix('.tmp')
    with tmp.open('w',newline='',encoding='utf8') as f:
        w=csv.DictWriter(f,fieldnames=fields);w.writeheader();w.writerows(rows)
    tmp.replace(p)
def report():
    data=[json.loads(p.read_text()) for p in sorted(REPOS.glob('*.json'))]
    write_csv(OUT/'property_test_results.csv',FIELDS,[r for d in data for r in d['rows']])
    write_csv(OUT/'property_file_coverage.csv',['Repository','FilePath','Status','Reason','Cases'],[dict(Repository=d['Repository'],**r) for d in data for r in d['coverage']])
    write_csv(OUT/'property_execution_results.csv',['Repository','Status','Reason'],[{k:d[k] for k in ('Repository','Status','Reason')} for d in data])
    (OUT/'counterexamples.json').write_text(json.dumps([r for d in data for r in d.get('counterexamples',[])],indent=2))
    counts=Counter(r['Status'] for d in data for r in d['coverage']);cases=sum(r['Cases'] for d in data for r in d['coverage'])
    s=f'Repositories processed: {len(data)}\nTest cases: {cases}\n'+''.join(f'{k}: {v}\n' for k,v in sorted(counts.items()));(OUT/'property_summary.txt').write_text(s);print(s,flush=True)
def process(row):
    name=row['RepositoryName'];repo=ROOT/'dataset'/name;container='comp6710-pbt-'+uuid.uuid4().hex[:10];d=dict(Repository=name,Status='SetupFailure',Reason='',rows=[],coverage=[]);files=[]
    with (LOG/f'{name}.log').open('w') as log:
        def cmd(a,t=300):return docker_command(a,t,log)
        def require(a,t=300):
            s=cmd(a,t)
            if s!='Passed':raise RuntimeError(f'{s}: {a[:5]}')
        try:
            for script,args in [('discover_functions.ts',[name]),('select_functions.ts',[])]:subprocess.run(['npx','--no-install','tsx',f'task3/{script}',*args],cwd=ROOT,stdout=log,stderr=subprocess.STDOUT,check=True,timeout=300)
            files=json.loads((ROOT/'results/function_selection_coverage.json').read_text());package=json.loads((repo/'package.json').read_text());extension=bool(package.get('engines',{}).get('vscode'))
            plan=dict(name=name,root=str(repo),extension=extension,files=files);planpath=OUT/'current_plan.json';planpath.write_text(json.dumps(plan))
            require(['run','-d','--name',container,'--memory','3g','--cpus','2','--pids-limit','256','--cap-drop','ALL','--security-opt','no-new-privileges','--network','bridge','--mount',f'type=bind,source={repo.resolve()},target=/source,readonly','--mount',f'type=bind,source={ROOT}/task3,target=/tmp/property-harness,readonly','comp6710-property:1.0','sleep','infinity'],60)
            require(['exec',container,'bash','-c','set -o pipefail; tar -C /source --exclude=.git --exclude=node_modules -cf - . | tar -C /workspace -xf -'],120)
            require(['exec','-w','/workspace',container,*install_command(row['PackageManager'],repo)])
            if package.get('scripts',{}).get('postinstall','').strip()=='cd packages && npm install':require(['exec','-w','/workspace/packages',container,'npm','install','--ignore-scripts','--no-audit','--no-fund'])
            require(['network','disconnect','bridge',container],30)
            build=shlex.split(row.get('BuildCommand',''));env=[]
            if build and build[0]=='NODE_OPTIONS=--openssl-legacy-provider':env=['-e',build.pop(0)]
            if build:require(['exec',*env,'-w','/workspace',container,*build])
            if (repo/'tsconfig.json').is_file():cmd(['exec','-w','/workspace',container,'./node_modules/.bin/tsc','-p','tsconfig.json','--outDir','/workspace/.comp6710-compiled'])
            require(['cp',str(planpath),container+':/tmp/property-plan.json'],30)
            require(['exec',container,'mkdir','-p','/tmp/property-workspace'],30)
            run=['timeout','280s','node','/tmp/property-harness/automated_runner_v2.js']
            if extension:run=['timeout','280s','xvfb-run','-a','/opt/vscode/code','--no-sandbox','--disable-gpu','--disable-updates','--disable-telemetry','--disable-workspace-trust','--skip-welcome','--skip-release-notes','--user-data-dir=/tmp/property-user','--extensions-dir=/tmp/property-extensions','--extensionDevelopmentPath=/workspace','--extensionTestsPath=/tmp/property-harness/automated_runner_v2.js','/tmp/property-workspace']
            status=cmd(['exec',container,*run],300);temp=OUT/'current_result.json';temp.unlink(missing_ok=True)
            if cmd(['cp',container+':/tmp/comp6710-auto-results.json',str(temp)],30)=='Passed':d.update(json.loads(temp.read_text()))
            d['Status']='Completed' if status=='Passed' and len(d['coverage'])==len(files) else 'Incomplete';d['Reason']='Runner exit: '+status
        except Exception as e:d['Reason']=str(e)
        finally:
            cmd(['rm','-f','-v',container],60)
    seen={r['FilePath'] for r in d['coverage']}
    d['coverage'] += [dict(FilePath=f['filePath'],Status='NotExecuted',Reason=d['Reason'],Cases=0) for f in files if f['filePath'] not in seen]
    p=REPOS/f'{name}.json';tmp=p.with_suffix('.tmp');tmp.write_text(json.dumps(d,indent=2));tmp.replace(p)
def main():
    p=argparse.ArgumentParser();p.add_argument('--limit',type=int);p.add_argument('--resume',action='store_true');p.add_argument('--retry-failed',action='store_true');a=p.parse_args()
    for x in (OUT,REPOS,LOG):x.mkdir(parents=True,exist_ok=True)
    rows=read_csv(ROOT/'results/runnable_repositories.csv');pending=[]
    for r in rows:
        f=REPOS/(r['RepositoryName']+'.json')
        if not f.exists() or (a.retry_failed and json.loads(f.read_text())['Status']!='Completed'):pending.append(r)
    for r in pending[:a.limit]:print('Testing '+r['RepositoryName'],flush=True);process(r);report()
    report()
if __name__=='__main__':main()
