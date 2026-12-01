import csv
import json
from pathlib import Path
from collections import defaultdict, Counter

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / 'results/task4/runtime_batch_v2'
rows = json.loads((OUT / 'evidence.json').read_text())
groups = defaultdict(list)
for row in rows:
    groups[row['filePath']].append(row)
report = []
for path, tests in sorted(groups.items()):
    positive = []
    for r in tests:
        w = r.get('witness') or {}
        a = w.get('actual') or {}
        if (r['status'] == 'RaceCandidate' and r['functionName'] == 'LanguageCompletionItems'
                and w.get('valid') is False and a.get('calls') == 2
                and isinstance(a.get('dictionary'), list) and isinstance(a.get('cache'), list)
                and a['dictionary'] != a['cache'] and len(w.get('schedule', [])) >= 2):
            positive.append(r)
    if positive:
        r = positive[0]
        # Resolve the actual await line from the unchanged source, not stale inventory.
        src = ROOT / 'dataset' / r['repository'] / r['relativePath']
        lines = [i for i, line in enumerate(src.read_text().splitlines(), 1) if 'await getLanguageWords()' in line]
        if len(lines) != 1:
            raise ValueError(f'Ambiguous race location: {src}')
        a = r['witness']['actual']
        report.append([path, 'Y', lines[0], f'Overlapping initialization under controlled responses left dictionary {a["dictionary"]} inconsistent with cache {a["cache"]}.'])
    elif all(r['status'] == 'NoRaceObserved' for r in tests):
        report.append([path, 'N', 'NA', 'NA'])
with (OUT / 'race_condition_results.csv').open('w', newline='') as f:
    w = csv.writer(f)
    w.writerow(['FilePath','Found','Location','ObservedConsequence'])
    w.writerows(report)
print('File-level results:', dict(Counter(r[1] for r in report)))
print('Files omitted pending review:', len(groups)-len(report))
