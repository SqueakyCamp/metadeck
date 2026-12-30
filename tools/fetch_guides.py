#!/usr/bin/env python3
"""Download the guide pages once into cache/. Usage: fetch_guides.py plonkit|rmrg [--refresh]

Plonk It is fetched one page at a time, slowly (it allows 30 requests per window), and the
script stops when the site refuses. --refresh re-fetches only guides whose updatedAt changed."""
import json, re, sys, time, urllib.request, urllib.error
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
UA = 'Mozilla/5.0 (compatible; personal-study-tool/1.0; one-time fetch)'
SKIP = {'middle-earth', 'maps', 'beginners-guide'}

def get(url):
    with urllib.request.urlopen(urllib.request.Request(url, headers={'User-Agent': UA}), timeout=40) as r:
        return r.read(), r.headers

def preload(html):
    return json.loads(re.search(r'__PRELOADED_DATA__" type="application/json">\s*(.*?)</script>', html, re.S).group(1))['data']

def plonkit(refresh):
    d = ROOT / 'cache/plonkit'
    if refresh or not (d / '_index.html').exists():
        (d / '_index.html').write_bytes(get('https://www.plonkit.net/guide')[0])
    for g in preload((d / '_index.html').read_text()):
        f = d / (g['slug'] + '.html')
        if g['slug'] in SKIP: continue
        if f.exists():
            if not refresh or preload(f.read_text())['public'].get('updatedAt') >= g['updatedAt']: continue
        for attempt in range(4):
            try:
                body, h = get('https://www.plonkit.net/' + g['slug']); break
            except urllib.error.HTTPError as e:
                if e.code != 429: sys.exit(f"stopped: {g['slug']} -> HTTP {e.code}")
                time.sleep(65)
        else: sys.exit('stopped: still rate limited')
        preload(body.decode()); f.write_bytes(body); print(g['slug'], h.get('x-ratelimit-remaining'), flush=True)
        time.sleep(2.5)

def rmrg(refresh):
    d = ROOT / 'cache/rmrg'
    sm = get('https://rmrg.me/sitemap.xml')[0].decode()
    slugs = [s for s in re.findall(r'<loc>https://rmrg\.me/([a-z-]+)/</loc>', sm) if s != 'dailychallenge'] + ['sumatra', 'java', 'kalimantan', 'sulawesi-maluku', 'nusa-islands']  # Indonesia's island guides, not in the sitemap
    slugs = list(dict.fromkeys(slugs))
    def one(s):
        f = d / (s + '.html')
        if refresh or not f.exists(): f.write_bytes(get(f'https://rmrg.me/{s}/')[0])
        return s, f.stat().st_size
    with ThreadPoolExecutor(4) as ex: print(*ex.map(one, slugs), sep='\n')

{'plonkit': plonkit, 'rmrg': rmrg}[sys.argv[1]]('--refresh' in sys.argv)
