import csv,json,collections
from pathlib import Path
P=Path('results/task3_v2'); O=P/'review'; O.mkdir(exist_ok=True)
with (P/'property_test_results.csv').open(newline='') as f:
    reader=csv.DictReader(f); fields=reader.fieldnames; rows=list(reader)
expected='FilePath,TestCaseName,FunctionName,Status,ExpectedValue,ProvidedValue,ErrorMessage,FailureCategory,InputParamater'.split(',')
if fields!=expected: raise ValueError('Unexpected CSV schema')
ce=json.loads((P/'counterexamples.json').read_text()); index={(x['FilePath'],x['FunctionName']):x for x in ce}
def classify(r):
    e=r['ErrorMessage'].lower(); old=r['FailureCategory']
    if old in ('Timeout','PropertyViolation'): return old
    if 'timeout' in e: return 'Timeout'
    if 'regular expression too large' in e: return 'RegexSizeLimit'
    if 'invalid regular expression' in e: return 'RegexSyntaxError'
    if 'invalid string length' in e: return 'StringLengthLimit'
    if 'cannot read properties of undefined' in e: return 'UndefinedValueAccess'
    if 'enoent' in e: return 'MissingFile'
    if 'not enabled' in e or 'cannot find prettier package.json' in e: return 'MissingDependency'
    if any(s in e for s in ('invalid uri','invalid url','urierror','uri malformed','failed to parse url','valid git provider url','unable to resolve resource')): return 'URIOrResourceError'
    if 'invalid version' in e or 'invalid azure resource id' in e or 'unknown debugger type' in e or 'not correctly encoded' in e: return 'InputValidationError'
    return old or 'UnclassifiedException'
def write(name,fields,data):
    with (O/name).open('w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=fields); w.writeheader(); w.writerows(data)
groups=collections.Counter(); categories=collections.Counter(); cases=set(); failed=[]
for r in rows:
    if r['Status']!='Failed': continue
    old=r['FailureCategory']; r['FailureCategory']=classify(r); k=(r['FilePath'],r['FunctionName']); groups[(*k,old,r['FailureCategory'])]+=1; categories[r['FailureCategory']]+=1; cases.add((*k,r['TestCaseName'])); failed.append(r)
write('property_test_results_reviewed.csv',fields,rows)
a=[]
for (path,fn,old,new),count in sorted(groups.items()):
    c=index.get((path,fn),{}); a.append(dict(FilePath=path,FunctionName=fn,OriginalCategory=old,ReviewedCategory=new,FailedRows=count,Counterexample=c.get('counterexample',''),Seed=c.get('seed',''),ReplayPath=c.get('path','')))
write('failure_analysis.csv',['FilePath','FunctionName','OriginalCategory','ReviewedCategory','FailedRows','Counterexample','Seed','ReplayPath'],a)
write('failure_category_summary.csv',['FailureCategory','FailedRows'],[dict(FailureCategory=k,FailedRows=v) for k,v in categories.most_common()])
priority={'EscapePathParts','findImportModule','classWithSameName'}
d=[]
for (path,fn),c in sorted(index.items()):
    verified=path.endswith('/AlexCovizzi-vscode-sqlite/src/resultview/html/src/utils.ts') and fn=='objectEquals' and c.get('counterexample')=='[{"a":0}]'
    status='PreviouslyVerified' if verified else 'PrioritySourceReview' if fn in priority or any(x['FilePath']==path and x['FunctionName']==fn and x['ReviewedCategory']=='PropertyViolation' for x in a) else 'NeedsReview'
    d.append(dict(FilePath=path,FunctionName=fn,ReviewStatus=status,Counterexample=c.get('counterexample',''),Seed=c.get('seed',''),ReplayPath=c.get('path',''),ExpectedValue=c.get('ExpectedValue','')))
write('defect_candidates.csv',['FilePath','FunctionName','ReviewStatus','Counterexample','Seed','ReplayPath','ExpectedValue'],d)
summary='\n'.join([f'CSV rows: {len(rows)}',f'Failed rows: {len(failed)}',f'Unique failed case identifiers: {len(cases)}',f'Unique failed files: {len(set(r["FilePath"] for r in failed))}',f'Counterexample records: {len(ce)}',f'Failure categories: {dict(categories)}',f'Review statuses: {dict(collections.Counter(x["ReviewStatus"] for x in d))}','Categories describe symptoms, not proven root causes. Status values and raw files preserved. PreviouslyVerified refers to prior manual SQLite validation, not a new execution.'])+'\n'
(O/'failure_review_summary.txt').write_text(summary); print(summary)
