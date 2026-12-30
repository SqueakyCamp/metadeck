#!/usr/bin/env python3
"""check_doc.py <key>: errors and unused pictures of content/docs/<key>.json"""
import collections, json, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent)); from doc_cards import resolve, ROOT, plain
spec, metas, errs, unused = resolve(sys.argv[1], json.loads((ROOT / 'cache/geo/regions.json').read_text()))
print(len(metas), 'metas,', sum(bool(m['p']) for m in metas), 'with photo,', sum(bool(m.get('r')) for m in metas), 'with regions;', dict(collections.Counter(m['y'] for m in metas)))
print('unused pictures:', ' '.join(unused)); print(len(errs), 'ERRORS'); print('\n'.join(errs))
if '-v' in sys.argv:
    for m in metas: print(f"\n[{m['id']}] {m['t']} | {plain(m['x'])[:400]}")
