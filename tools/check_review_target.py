"""Read-only Convex function-spec comparison. Never grants permission to cut over."""
import json
import sys
from pathlib import Path
from convex_review_reader import DEPLOYMENT

CONTROLS = {
    'bootstrap': ('Mutation', {'startFenced'}),
    'read': ('Query', set()),
    'snapshot': ('Query', {'expectedEpoch'}),
    'workflowSnapshot': ('Query', {'expectedEpoch'}),
    'transition': ('Mutation', {'expectedEpoch', 'state'}),
}

def inspect(snapshot, candidate):
    if snapshot['url'] != f'https://{DEPLOYMENT}.convex.cloud':
        raise ValueError('Unexpected review deployment')
    def index(spec):
        entries = {f['identifier']: f for f in spec['functions']}
        if not entries or len(entries) != len(spec['functions']):
            raise ValueError('Missing or duplicate functions')
        return entries
    current, proposed = index(snapshot), index(candidate)
    controls = set()
    for name, (kind, fields) in CONTROLS.items():
        key = 'reviewWriteAuthority.js:' + name
        controls.add(key)
        f = proposed[key]
        if (f['functionType'] != kind or f['visibility']['kind'] != 'internal'
                or set(f['args']['value']) != fields):
            raise ValueError('Unexpected writer control contract')
    if any(proposed.get(k) != v for k, v in current.items()):
        raise ValueError('Existing contract would change')
    missing = proposed.keys() - current.keys()
    setup = {'reviewWriteAuthority.js:bootstrap', 'reviewWriteAuthority.js:read'}
    if missing == controls - setup:
        return 'bootstrap only'
    if missing and missing != controls:
        raise ValueError('Partial controls or unrelated additions')
    return 'controls absent' if missing else 'contracts match'

if __name__ == '__main__':
    if len(sys.argv) != 3:
        raise SystemExit('Pass current function-spec JSON and trusted candidate JSON')
    result = inspect(*(json.loads(Path(p).read_text()) for p in sys.argv[1:]))
    print(result)
    sys.exit(0 if result == 'contracts match' else 2)
