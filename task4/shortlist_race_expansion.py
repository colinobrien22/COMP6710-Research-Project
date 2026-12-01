import json
from pathlib import Path
from collections import Counter
ROOT=Path(__file__).resolve().parent.parent
OUT=ROOT/'results/task4'
rows=json.loads((OUT/'runtime_candidates.json').read_text())
previous=json.loads((OUT/'runtime_batch_v2/evidence.json').read_text())
seen={(r['repository'],r['relativePath'],r['functionName']) for r in previous}
rows=[r for r in rows if (r['repository'],r['relativePath'],r['functionName']) not in seen and r.get('state') and r.get('mutation') and r.get('awaits',0)>0]
rows.sort(key=lambda r:(r.get('status')!='ExportedReview',-r.get('score',0),len(r.get('parameters',[])),r['repository'],r['relativePath']))
selected=[]; counts=Counter()
for r in rows:
    if counts[r['repository']]>=2: continue
    selected.append(r);counts[r['repository']]+=1
    if len(selected)>=20: break
(OUT/'expansion_shortlist.json').write_text(json.dumps(selected,indent=2))
for r in selected:
    print(r['repository'],r['relativePath'],r['functionName'],r['line'],r['status'],r.get('parameters'),sep=' | ')
