import csv
import json
from pathlib import Path
root = Path(__file__).resolve().parent.parent
rows = json.loads((root / 'results/property_pilot.json').read_text())
for row in rows:
    row['FilePath'] = str(root / 'dataset/aaron-bond-better-comments/src/parser.ts')
fields = ['FilePath','TestCaseName','FunctionName','Status','ExpectedValue','ProvidedValue','ErrorMessage','FailureCategory','InputParamater']
with (root / 'results/property_pilot.csv').open('w', newline='', encoding='utf-8') as f:
    writer = csv.DictWriter(f, fieldnames=fields)
    writer.writeheader()
    writer.writerows(rows)
print('Total:', len(rows))
print('Passed:', sum(r['Status']=='Passed' for r in rows))
print('Failed:', sum(r['Status']=='Failed' for r in rows))
