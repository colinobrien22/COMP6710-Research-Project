import csv,json
from pathlib import Path
from collections import Counter,defaultdict
p=Path('results/task4'); rows=[]
for batch in ('runtime_batch_v2','runtime_expansion','runtime_batch3'):
    for r in json.loads((p/batch/'evidence.json').read_text()):
        rows.append(dict(r,batch=batch))
r=json.loads((p/'parser_race_pilot.json').read_text())
rows.append(dict(r,repository='aaron-bond-better-comments',relativePath='src/parser.ts',filePath=str(Path('dataset/aaron-bond-better-comments/src/parser.ts').resolve()),functionName='Parser.SetRegex',status='RaceCandidate' if r['failed'] else 'NoRaceObserved',batch='parser_race_pilot'))
findings={
'LanguageCompletionItems':(17,'await getLanguageWords()', 'Overlapping initialization left dictionary and completion cache inconsistent.'),
'_getServerGroupingFromWorkspace':(588,'createAndAddNewConnection','Two distinct server groupings were created for the same workspace; only one map entry remained.'),
'putSchema':(45,'delete this.cache[key]','Concurrent initialization removed schema metadata; expected tags a and b, observed a and missing b.'),
'lazilyInitialize':(488,'this.hasInitialized = true','Concurrent caller returned before dependency preload completed.'),
'close':(55,'fh?.close()','Pending log write failed when close completed first under controlled file-handle scheduling.'),
'Parser.SetRegex':(238,'GetCommentConfiguration','Overlapping language configuration requests left JavaScript delimiter with Python ignoreFirstLine flag.')}
groups=defaultdict(list)
for r in rows:
    r['filePath']=str(Path('dataset',r['repository'],r['relativePath']).resolve())
    groups[r['filePath']].append(r)
    r['testMode']='SequentialOnly' if r['functionName']=='_getServerPicks' else 'ControlledConcurrency'
    if r['status']=='RaceCandidate':
        line,needle,description=findings[r['functionName']]
        source=Path(r['filePath']).read_text().splitlines()
        if needle not in source[line-1]: raise ValueError(f'Source location mismatch: {r["filePath"]}:{line}')
        if r['functionName']=='Parser.SetRegex':
            assert r['failed'] and r['witness']['actual']['ignoreFirstLine'] is True
        else: assert r['witness']['valid'] is False
        r.update(location=line,observedConsequence=description)
report=[]
for file,rs in sorted(groups.items()):
    positive=[r for r in rs if r['status']=='RaceCandidate']
    if positive:
        report.append([file,'Y',';'.join(str(r['location']) for r in positive),'; '.join(r['observedConsequence'] for r in positive)])
    elif any(r['testMode']=='ControlledConcurrency' for r in rs) and all(r['status']=='NoRaceObserved' for r in rs): report.append([file,'N','NA','NA'])
def write(name,header,data):
    with (p/name).open('w',newline='') as f:
        w=csv.writer(f);w.writerow(header);w.writerows(data)
write('race_condition_results.csv',['FilePath','Found','Location','ObservedConsequence'],report)
write('race_test_coverage.csv',['FilePath','FunctionName','Status','Runs','TestMode','Batch'],[[r['filePath'],r['functionName'],r['status'],r.get('numRuns',0),r['testMode'],r['batch']] for r in rows])
(p/'race_evidence.json').write_text(json.dumps(rows,indent=2))
summary='\n'.join([f'Function evaluations: {len(rows)}',f'Unique files evaluated: {len(groups)}',f'Reported runs: {sum(r.get("numRuns",0) for r in rows)}',f'Controlled concurrency runs: {sum(r.get("numRuns",0) for r in rows if r["testMode"]=="ControlledConcurrency")}',f'Function statuses: {dict(Counter(r["status"] for r in rows))}',f'File results: {dict(Counter(r[1] for r in report))}',f'Files omitted from submission CSV: {len(groups)-len(report)}','Y = observed controlled race candidate; N = no race observed in tested scenarios, not proof of absence.','Untested files are not classified as N.'])+'\n'
(p/'race_summary.txt').write_text(summary);print(summary)
