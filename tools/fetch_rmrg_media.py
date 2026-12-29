#!/usr/bin/env python3
"""Download RMRG photos and map overlays referenced by cache/rmrg/*.html (skips existing files)."""
import re, urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
UA = 'Mozilla/5.0 (compatible; personal-study-tool/1.0; one-time fetch)'
urls = {}
for f in (ROOT / 'cache/rmrg').glob('*.html'):
    for u in re.findall(r' src="(https://assets\.rmrg\.me/r/[^"]+/(?:images|vectors)-optimized/[^"]+)"', f.read_text()):
        c, rest = re.search(r'/r/[^/]+/([^/]+)/(.+)$', u).groups()
        urls[u] = ROOT / 'cache/rmrg_media' / c / rest
def one(kv):
    u, p = kv
    if p.exists(): return 0
    p.parent.mkdir(parents=True, exist_ok=True)
    for a in range(3):
        try:
            b = urllib.request.urlopen(urllib.request.Request(u, headers={'User-Agent': UA}), timeout=40).read()
            p.write_bytes(b); return 1
        except Exception as e: err = e
    print('FAIL', u, err, flush=True); return 0
with ThreadPoolExecutor(6) as ex: n = sum(ex.map(one, urls.items()))
print('total', len(urls), 'new', n)
