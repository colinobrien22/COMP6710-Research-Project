import json
from collections import Counter, defaultdict
from pathlib import Path

root = Path(__file__).resolve().parents[1]
functions = json.loads((root / 'results/function_inventory.json').read_text())
candidates = json.loads((root / 'results/task4/prioritized_candidates.json').read_text())
def key(x):
    return (x['repository'], x['relativePath'], x['functionName'], x['line'])
index = defaultdict(list)
for fn in functions:
    index[key(fn)].append(fn)
matched = []
unmatched = []
ambiguous = []
for candidate in candidates:
    hits = index[key(candidate)]
    if len(hits) == 1:
        matched.append(hits[0])
    elif hits:
        ambiguous.append(candidate)
    else:
        unmatched.append(candidate)
print('Inventory repositories:', len({f['repository'] for f in functions}))
print('Race candidate repositories:', len({c['repository'] for c in candidates}))
print('Total candidates:', len(candidates))
print('Matched:', len(matched))
print('Unmatched:', len(unmatched))
print('Ambiguous:', len(ambiguous))
print('\nMatched function kinds:')
for kind, count in Counter(f['functionKind'] for f in matched).most_common():
    print(kind, count)
print('\nExported matched functions:', sum(f['exported'] for f in matched))
print('\nSimple exported async functions:')
selected = [f for f in matched if f['exported'] and f['async'] and len(f['parameters']) <= 2 and all(p['type'] in {'string','number','boolean'} and not p.get('rest') for p in f['parameters'])]
print('Count:', len(selected))
for f in selected:
    print(f['repository'], f['relativePath'], f['functionName'], f['parameters'])
