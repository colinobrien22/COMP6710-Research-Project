import json
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
with (ROOT / 'results/function_inventory.json').open(encoding='utf-8') as f:
    functions = json.load(f)

print('FUNCTION SUMMARY')
print('=' * 50)
print('Total functions:', len(functions))
print('Exported:', sum(f['exported'] for f in functions))
print('Async:', sum(f['async'] for f in functions))
print('No parameters:', sum(not f['parameters'] for f in functions))

for heading, values in [
    ('FUNCTION KINDS', (f['functionKind'] for f in functions)),
    ('PARAMETER TYPES', (p['type'] for f in functions for p in f['parameters'])),
    ('RETURN TYPES', (f['returnType'] for f in functions)),
]:
    print('\n' + heading)
    for name, count in Counter(values).most_common():
        print(f'{name}: {count}')

print('\nFUNCTIONS BY FILE')
for f in functions:
    params = ', '.join(p['name'] + ': ' + p['type'] for p in f['parameters'])
    print(f'{f["repository"]}/{f["relativePath"]}:{f["line"]} {f["functionName"]}({params})')
