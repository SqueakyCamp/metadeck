#!/usr/bin/env python3
"""Guides (cache/, import/, content/) -> site/data/cards.json + site/locked. Ids are stable: learning progress hangs on them.

Sources: rmrg (cache/rmrg), plonkit (pages saved by hand in import/plonkit), documents (content/docs/*.json + cache/docs).
Documents have no licence for republishing, so their texts and pictures are only published encrypted (site/locked)."""
import base64, collections, hashlib, hmac, html, io, json, re, secrets, shutil, sys
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import unquote
import numpy as np
from PIL import Image
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC
from concurrent.futures import ProcessPoolExecutor
import build_regions as reg
from doc_cards import resolve
ROOT = Path(__file__).resolve().parent.parent
SITE = ROOT / 'site'
TYPES = [  # key, label
    ('land', 'Landscape'), ('veg', 'Vegetation'), ('agri', 'Agriculture'), ('arch', 'Architecture'), ('pole', 'Utility poles'),
    ('boll', 'Bollards & barriers'), ('sign', 'Signs'), ('road', 'Roads & markings'), ('infra', 'Other infrastructure'),
    ('veh', 'Vehicles & transport'), ('lang', 'Language & culture'), ('name', 'Place names'), ('plate', 'Licence plates'),
    ('cam', 'Camera & coverage'), ('spot', 'Specific roads & spots')]
CONT = {'AF': 'Africa', 'AS': 'Asia', 'EU': 'Europe', 'NA': 'North America', 'SA': 'South America', 'OC': 'Oceania', 'AN': 'Antarctica'}
RM = {'romania': ('RO', 'Romania', 'Europe'), 'greece': ('GR', 'Greece', 'Europe'), 'italy': ('IT', 'Italy', 'Europe'), 'turkey': ('TR', 'Turkey', 'Asia'),
      'indonesia': ('ID', 'Indonesia', 'Asia'), 'bangladesh': ('BD', 'Bangladesh', 'Asia'), 'taiwan': ('TW', 'Taiwan', 'Asia'),
      'switzerland': ('CH', 'Switzerland', 'Europe'), 'czech-republic': ('CZ', 'Czechia', 'Europe'), 'lebanon': ('LB', 'Lebanon', 'Asia'),
      **{k: ('ID', 'Indonesia', 'Asia') for k in ('sumatra', 'java', 'kalimantan', 'sulawesi-maluku', 'nusa-islands')},
      'poland': ('PL', 'Poland', 'Europe'), 'georgia': ('GE', 'Georgia', 'Asia'), 'bulgaria': ('BG', 'Bulgaria', 'Europe')}

class Clean(HTMLParser):
    """Keeps b, a, ul/li, p breaks; everything else becomes text."""
    def __init__(s): super().__init__(); s.o = []; s.st = []
    def handle_starttag(s, t, a):
        a = dict(a)
        if t in ('strong', 'b', 'h2', 'h3'): s.o.append('<b>')
        elif t in ('em', 'i'): s.o.append('<i>')
        elif t == 'a' and re.match(r'https?://', a.get('href') or ''): s.o.append(f'<a href="{html.escape(a["href"])}">'); s.st.append(1)
        elif t == 'a': s.st.append(0)
        elif t in ('ul', 'li'): s.o.append(f'<{t}>')
        elif t == 'br' or (t == 'span' and 'blank-line' in (a.get('class') or '')): s.o.append('<br>')
    def handle_endtag(s, t):
        if t in ('strong', 'b'): s.o.append('</b>')
        elif t in ('h2', 'h3'): s.o.append('</b><br>')
        elif t in ('em', 'i'): s.o.append('</i>')
        elif t == 'a' and s.st and s.st.pop(): s.o.append('</a>')
        elif t in ('ul', 'li'): s.o.append(f'</{t}>')
        elif t in ('p', 'ol'): s.o.append('<br>')
    def handle_data(s, d): s.o.append(html.escape(d, quote=False))
    def out(s):
        t = ''.join(s.o)
        t = re.sub(r'<(b|i)>(\s*)</\1>', r'\2', t)
        t = re.sub(r'<b>(\s+)', r'\1<b>', t); t = re.sub(r'(\s+)</b>', r'</b>\1', t); t = re.sub(r'</b>(\s*)<b>', r'\1', t)
        t = re.sub(r'(\s*<br>\s*)+(?=</?ul>|$)', '', t); t = re.sub(r'^(<br>)+', '', t); t = re.sub(r'(<br>\s*){2,}', '<br><br>', t)
        return re.sub(r'[ \t\n]+', ' ', t).strip()

def clean(h): c = Clean(); c.feed(h); c.close(); return c.out()
def plain(h): return html.unescape(re.sub(r'<[^>]+>', ' ', h))

def md(lines):
    o, ul = [], False
    for l in lines:
        li = re.match(r'\s*[-•]\s+', l)
        if li: l = l[li.end():]
        l = html.escape(l, quote=False)
        l = re.sub(r'\[((?:[^\[\]]|\[[^\]]*\])*)\]\((https?://(?:[^()\s]|\([^()]*\))+|/[^)\s]*)\)',
                   lambda m: f'<a href="{m[2] if m[2][0] != "/" else "https://www.plonkit.net" + m[2]}">{m[1]}</a>', l)
        l = re.sub(r'\*\*(.*?)\*\*', r'<b>\1</b>', l).replace('**', ''); l = re.sub(r'(?<![\w*])\*([^*]+)\*(?![\w*])', r'<i>\1</i>', l)
        if li and not ul: o.append('<ul>'); ul = True
        if not li and ul: o.append('</ul>'); ul = False
        o.append(f'<li>{l}</li>' if li else f'<p>{l}</p>')
    if ul: o.append('</ul>')
    return clean(''.join(o)).replace('NOTE:', '<i>Note:</i>')

RULES = [('plate', r'licen[cs]e plate|number plate'), ('boll', r'bollard|guard ?rail|delineator|barrier'), ('pole', r'\bpoles?\b|insulator|pylon|transformer'),
         ('cam', r'\bgen(eration)? ?[1-4]\b|google car|follow car|coverage|camera|trekker|antenna|\bblur|rift|\bcar meta|snorkel|roof rack'),
         ('sign', r'\bsigns?\b|signpost|chevron|shield'), ('name', r'\bsuffix|prefix|town names?|place names?|area codes?|phone (number|code)|toponym'),
         ('lang', r'language|alphabet|letters?\b|spoken|script|relig|church|mosque|flag'), ('veh', r'\btaxi|\bbus(es)?\b|tuk|rickshaw|tram\b|truck|motorcycl'),
         ('road', r'road ?lines?|outer line|cent(re|er) line|asphalt|pavement|road surface|road marking|\bkerb|\bcurb|highway|interstate'),
         ('agri', r'crop|plantation|farm|field|vineyard|agricultur|orchard'), ('arch', r'house|building|roof|architect|wall|fence'),
         ('veg', r'\btrees?\b|palm|vegetation|bush|shrub|cact|forest|pine|grass'), ('land', r'landscape|mountain|hill|flat|soil|desert|coast|valley|terrain|sand')]
PTAG = {'license plates': 'plate', 'bollard': 'boll', 'guardrail': 'boll', 'pole': 'pole', 'chevron/sign': 'sign', 'roadline': 'road', 'landscape': 'land',
        'vegetation': 'veg', 'architecture': 'arch', 'language': 'lang', 'coverage': 'cam', 'car': 'cam', 'moving info': 'cam'}

def rtype(path):
    p = path.lower(); last = p.split('/')[-1]
    for k, r in [('spot', r'recogni[sz]e?able roads'), ('name', r'topon|suffix|localities|surname|province-abbrev'), ('pole', r'poles|pole-markers'),
                 ('boll', r'bollard|guard-rails|barriers|fences(?!.)'), ('sign', r'sign|chevron|house numbers'), ('veh', r'rickshaw|jeep|boat|bus|taxi|tram|public'),
                 ('road', r'road|highway|pavement')]:
        if re.search(r, last.replace('-', ' ') if k == 'spot' else last) and not (k == 'boll' and p.startswith('arch')): return k
    for k, r in [('land', r'^landscape|^topo|^general'), ('arch', '^arch'), ('infra', '^infra'), ('lang', r'^(culture|linguist)'), ('agri', '^agri'), ('veg', '^veg')]:
        if re.search(r, p): return 'agri' if k == 'veg' and last == 'agriculture' else 'veg' if last == 'trees' else k
    return 'name' if 'topon' in p else 'infra'

def rtitle(t):
    t = html.unescape(t).strip().strip("'")
    if re.fullmatch(r"[a-z]{1,2}-.+", t) and not re.match(r'(no|la|el|al)-', t): t = t.split('-', 1)[1]
    t = re.sub(r'[-_\s]+', ' ', t); t = re.sub(r'\s*\d+$', '', t) if not re.search(r'\b[a-zA-Z]{1,2} ?\d+$|\d{2,}$|highway|province \d', t, re.I) or re.search(r' (22|222)$', t) else t
    return (t.capitalize() if t.isupper() and len(t) > 4 else t[:1].upper() + t[1:]).strip()

def photo(src, out):
    if not out.exists():
        out.parent.mkdir(parents=True, exist_ok=True)
        if src.suffix == '.webp' and src.stat().st_size < 160_000: shutil.copy(src, out)
        else:
            im = Image.open(src).convert('RGB'); im.thumbnail((960, 960)); im.save(out, quality=74, method=4)
    with Image.open(out) as im: return list(im.size)

def rmrg(cards, countries):
    maps = json.loads((ROOT / 'cache/maps.json').read_text()); blanks = {}
    for slug, (code, name, cont) in RM.items():
        t = (ROOT / f'cache/rmrg/{slug}.html').read_text(); seen = set()
        c = countries.setdefault(code, dict(code=code, name=name, cont=cont, src={}))
        people = [html.unescape(x) for x in re.findall(r'contributor-name">([^<]*)', t)]
        part = slug.replace('-', ' ').title().replace('Sulawesi Maluku', 'Sulawesi & Maluku') if code == 'ID' and slug != 'indonesia' else ''
        c['src'].setdefault('rmrg', []).append(dict(url=f'https://rmrg.me/{slug}/', by=people, **({'n': part} if part else {})))
        c.setdefault('maps', []).extend(dict(name=html.unescape(n), url=u) for n, u in re.findall(r'learnable-map-name">([^<]*).*?href="(https://www\.geoguessr\.com/maps/[^"]+)"', t, re.S))
        blank = {}
        for art in re.findall(r'<article id="[^"]+".*?</article>', t, re.S):
            i = html.unescape(re.search(r'id="([^"]+)"', art)[1])
            if i in seen: continue
            seen.add(i)
            text = clean(re.search(r'meta-description\s*">(.*?)</div><div class="meta-actions', art, re.S)[1])
            if not text: continue
            path = '/'.join(i.split('/')[:-1]) or i
            card = dict(id='r' + hashlib.sha1(f'{slug}/{i}'.encode()).hexdigest()[:9], c=code, s='rmrg', y=rtype(path), t=rtitle(re.search(r'data-title="([^"]*)"', art)[1]),
                        x=text, u=f'https://rmrg.me/{slug}/#{i}', sec=(part + ': ' if part else '') + path.split('/')[-1].replace('-', ' ').capitalize())
            m = re.search(r'Usefulness: \w+ \((\d)/4\)', art)
            if m: card['q'] = int(m[1])
            m = re.search(r'<a href="([^"]+)" class="image-link', art)
            if m and 'goo' in m[1]: card['g'] = html.unescape(m[1])
            m = re.search(r' src="[^"]+/([^/"]+)/images-optimized/([^"]+)"', art)
            if m:
                src = ROOT / 'cache/rmrg_media' / m[1] / 'images-optimized' / m[2]
                if src.exists(): card['p'] = f'img/{slug}/{card["id"]}.webp'; card['ps'] = photo(src, SITE / card['p'])
            m = re.search(r' src="[^"]+/([^/"]+)/vectors-optimized/([^"]+)\.svgz"', art)
            mp = maps.get(unquote(f'{m[1]}/{m[2]}.png')) if m else None
            if mp:
                card['m'] = mp['src']; card['ms'] = [mp['w'], mp['h']]
                if mp['zone']: card['z'] = mp['zone']
                if mp['blank']: card['b'] = mp['blank']; blank[mp['blank']] = blank.get(mp['blank'], 0) + 1; blanks[mp['blank']] = card['ms']
                if mp['tap']: card['tap'] = 1
            cards.append(card)
        if blank and 'blank' not in c: b = max(blank, key=blank.get); c['blank'] = b; c['bs'] = blanks[b]

class Plonk(HTMLParser):
    """A Plonk It guide saved in the browser ("Webpage, complete") -> [(section, id, link, image, inner html)]"""
    def __init__(s): super().__init__(); s.o = []; s.sec = s.sub = ''; s.h = None; s.cur = None; s.depth = 0; s.txt = None
    def handle_starttag(s, t, a):
        a = dict(a)
        if t in ('h3', 'h4'): s.h = [t, '']
        if s.cur is None and t == 'div' and 'group/bk' in (a.get('class') or ''): s.cur = dict(id=a.get('id'), sec=s.sec, sub=s.sub, link=None, img=None, x=''); s.depth = 0; s.txt = None
        if s.cur is None: return
        if t == 'div': s.depth += 1
        if s.txt is None and t == 'a' and not s.cur['link']: s.cur['link'] = a.get('href')
        if t == 'img' and not s.cur['img']: s.cur['img'] = a.get('srcset') or a.get('src')
        if s.txt is None and t == 'p': s.txt = s.depth
        if s.txt is not None and t in ('p', 'strong', 'em', 'a', 'ul', 'li'): s.cur['x'] += f'<a href="{html.escape(a.get("href") or "")}">' if t == 'a' else f'<{t}>'
    def handle_endtag(s, t):
        if s.h and t == s.h[0]:
            n = re.sub(r'^Step [\d.]+\s*[-–]\s*', '', s.h[1].strip())
            if t == 'h3': s.sec, s.sub = n, ''
            else: s.sub = n
            s.h = None
        if s.cur is None: return
        if s.txt is not None and t in ('p', 'strong', 'em', 'a', 'ul', 'li'): s.cur['x'] += f'</{t}>'
        if t == 'div':
            s.depth -= 1
            if s.txt is not None and s.depth < s.txt: s.txt = -1
            if s.depth == 0: s.o.append(s.cur); s.cur = None
    def handle_data(s, d):
        if s.h: s.h[1] += d
        if s.cur is not None and s.txt not in (None, -1): s.cur['x'] += html.escape(d, quote=False)

# pictures that are the answer themselves (maps, tables): shown after the answer, the front asks with gaps
PMAP = {'JP': 'LVv4 LYWn PmSr VKyx cX54 g6M6 qIFc'.split(), 'FR': '1rIs 3Q5x AUpF RkYB XTPv cqw6 etqG xk28 0HXZ Izqw wDHB lVS8 AXar aay7'.split()}
def pphoto(src, base, code):
    """Many pictures carry the answer as a small map on the right, next to a transparent strip -> (front without map, full picture)"""
    full, front = SITE / f'{base}-a.webp', SITE / f'{base}.webp'; full.parent.mkdir(parents=True, exist_ok=True)
    with Image.open(src) as im:
        a = np.asarray(im.convert('RGBA')); h, w = a.shape[:2]
        if not (a[:max(4, h // 8), -max(4, w // 40):, 3] < 20).mean() > .9: return photo(src, front), None
        if not (full.exists() and front.exists()):
            f = im.convert('RGBA'); f.thumbnail((960, 960)); f.save(full, quality=74, method=4)
            sea = (np.abs(a[..., :3].astype(int) - (200, 233, 255)).max(2) < 9) & (a[..., 3] > 200); col = np.nonzero(sea[h // 2:].mean(0) > .35)[0]  # Okinawa: pale blue box
            x = {'JP': .635, 'FR': .665}[code]; x = min(x, col[0] / w - .005) if len(col) > w * .1 else x
            f = im.convert('RGB').crop((0, 0, int(w * x), h)); f.thumbnail((800, 800)); f.save(front, quality=74, method=4)
    with Image.open(full) as i, Image.open(front) as j: return list(j.size), list(i.size)

PSEC = {'architecture': 'arch', 'landscape': 'land', 'languages': 'lang', 'landscape and vegetation': 'land'}
def plonkit(cards, countries):
    """Only guides saved by hand, because only those have photos."""
    R = json.loads((ROOT / 'content/plonkit_regions.json').read_text())
    cat = {g['title']: g for g in json.loads(re.search(r'__PRELOADED_DATA__" type="application/json">\s*(.*?)</script>', (ROOT / 'cache/plonkit/_index.html').read_text(), re.S)[1])['data']}
    for f in sorted((ROOT / 'import/plonkit').rglob('*.htm*')):
        t = f.read_text(errors='replace'); m = re.search(r'<h1[^>]*>([^<]+)</h1>', t); g = m and cat.get(html.unescape(m[1]).strip())
        if not g: print('  not a Plonk It guide:', f.name); continue
        code, slug = g['code'], g['slug']; cont = g['cat'][0]
        c = countries.setdefault(code, dict(code=code, name=g['title'], cont=cont, src={})); c['src']['plonkit'] = [dict(url=f'https://www.plonkit.net/{slug}')]
        p = Plonk(); p.feed(t); n = 0
        for it in p.o:
            text = clean(it['x']).replace('</p>', '').replace('NOTE:', '<i>Note:</i>')
            if not text or not it['img'] or not it['id'] or 'Maps and resources' in it['sec']: continue
            best = min((x.strip().rsplit(' ', 1) for x in it['img'].split(', ')), key=lambda x: abs(int(re.sub(r'\D', '', x[-1]) or 900) - 900)) if ' ' in it['img'] else [it['img']]
            src = f.parent / unquote(best[0])
            if not src.exists(): continue
            first = plain(text.split('<br>')[0]).lower()
            y = next((k for k, r in RULES if re.search(r, first)), None)
            if 'potlight' in it['sec']: y = 'spot'
            y = y or PSEC.get(it['sub'].lower(), 'infra' if it['sub'] else 'spot')
            b = re.search(r'<b>(.*?)</b>', text); title = plain(b[1]).strip(' .,:') if b else ''
            card = dict(id=f'p{code}-{it["id"]}', c=code, s='plonkit', y=y, t=title[:1].upper() + title[1:60], x=text, sec=it['sub'] or it['sec'], u=f'https://www.plonkit.net/{slug}#{it["id"]}')
            if it['link'] and 'goo' in it['link']: card['g'] = it['link']
            base = f'img/plonkit-{slug}/{card["id"]}'
            if it['id'] in PMAP.get(code, ()): card['pp'] = [[base + '-a.webp', photo(src, SITE / f'{base}-a.webp'), 1]]
            else:
                card['p'] = base + '.webp'; card['ps'], full = pphoto(src, base, code)
                if full: card['pa'] = [base + '-a.webp', full]
            cards.append(card); n += 1
            o = R.get(card['id'])  # type, title and regions checked by hand
            if o: card.update(y=o['y'], t=o['t']); place(card, o['r'], o['r2'])
            else: print('  no regions yet:', card['id'])
        print('  Plonk It', g['title'], n, 'of', len(p.o))

def place(card, r, r2):
    """Regions of a meta + the map drawn from them"""
    if not (r or r2): return
    r, r2 = list(dict.fromkeys(r)), [x for x in dict.fromkeys(r2) if x not in r]; card.update({k: v for k, v in (('r', r), ('r2', r2)) if v})
    d = reg.draw(card['c'], tuple(sorted(r)), tuple(sorted(r2))); card.update({k: v for k, v in d.items() if k != 'tap'}, gen=1)
    if d['tap']: card['tap'] = 1

def rmrg_places(cards, countries):
    """Which subdivisions RMRG's coloured areas cover, and the hit grid in the country's main map"""
    f = ROOT / 'cache/rmrg_regions.json'; old = json.loads(f.read_text()) if f.exists() else {}; new = {}; miss = 0
    name = lambda c: f"{c['m']}|{c['b']}|{countries[c['c']]['blank']}|{reg.GEOREF.get(c['b'], {}).get('b')}"
    todo = {name(c): (c['c'], c['m'], c['b'], countries[c['c']]['blank']) for c in cards if c['s'] == 'rmrg' and 'b' in c and name(c) not in old}
    if todo:  # slow the first time
        with ProcessPoolExecutor(3) as ex: old.update(zip(todo, ex.map(reg.rmrg_regions, *zip(*todo.values()), chunksize=40)))
    for c in cards:
        if c['s'] != 'rmrg' or 'b' not in c: c.pop('z', None); continue
        main = countries[c['c']]['blank']; v = new[name(c)] = old[name(c)]
        if v is None: miss += 1; (c.pop('z', None) if c['b'] != main else None); continue
        c.update({k: x for k, x in (('r', v[0]), ('r2', v[1])) if x})
        if c['b'] != main: c.pop('z', None); (c.update(z=v[2]) if v[2] else None)
    f.write_text(json.dumps(new)); print('  RMRG maps without position:', miss)

DOCS = {'mexico': ('MX', 'Mexico', 'North America'), 'peru': ('PE', 'Peru', 'South America'), 'newzealand': ('NZ', 'New Zealand', 'Oceania'),
        'india1': ('IN', 'India', 'Asia'), 'india2': ('IN', 'India', 'Asia'), 'indiapoles': ('IN', 'India', 'Asia')}
def webp(src, crop, px):
    im = Image.open(src)
    if im.mode in ('P', 'LA', 'RGBA'): im = im.convert('RGBA'); bg = Image.new('RGB', im.size, 'white'); bg.paste(im, mask=im.getchannel('A')); im = bg
    im = im.convert('RGB'); w, h = im.size
    if crop: l, t, r, b = (max(0, x) for x in crop); im = im.crop((round(w * l), round(h * t), round(w * (1 - r)), round(h * (1 - b))))
    im.thumbnail((px, px)); o = io.BytesIO(); im.save(o, 'WEBP', quality=70, method=4); return list(im.size), o.getvalue()

class Locker:
    """AES-GCM with a key from the access code (.docs-passphrase). Same content -> same file, so git stays small."""
    def __init__(s):
        pw = ROOT / '.docs-passphrase'; s.dir = SITE / 'locked'; s.dir.mkdir(exist_ok=True); meta = s.dir / 'meta.json'; s.keep = {'meta.json'}
        if not pw.exists(): pw.write_text('-'.join(''.join(secrets.choice('abcdefghjkmnpqrstuvwxyz23456789') for _ in range(4)) for _ in range(3)) + '\n'); pw.chmod(0o600)
        m = json.loads(meta.read_text()) if meta.exists() else dict(salt=secrets.token_hex(16), iter=300_000)
        s.key = PBKDF2HMAC(hashes.SHA256(), 32, bytes.fromhex(m['salt']), m['iter']).derive(pw.read_text().strip().encode()); chk = hmac.new(s.key, b'check', 'sha256').hexdigest()[:16]
        if m.get('check') != chk:  # new code: everything again
            for f in s.dir.glob('*.bin'): f.unlink()
            meta.write_text(json.dumps(dict(m, check=chk)))
        s.sz = ROOT / 'cache/locked_sizes.json'; s.todo = {}; s.sizes = json.loads(s.sz.read_text()) if s.sz.exists() else {}
    def write(s, name, data):
        iv = hmac.new(s.key, name.encode() + hashlib.sha256(data).digest(), 'sha256').digest()[:12]; s.keep.add(name); (s.dir / name).write_bytes(iv + AESGCM(s.key).encrypt(iv, data, None))
    def image(s, src, crop, big):
        """Name and size of a picture; the files are written together in close()"""
        px = 900 if big else 800; st = src.stat(); k = f'{src.relative_to(ROOT)}|{st.st_size}|{st.st_mtime_ns}'; n = s.sizes.get(k)
        if not n: n = s.sizes[k] = hashlib.sha1(src.read_bytes()).hexdigest()
        n = hashlib.sha1(f'{n}{crop}{px}'.encode()).hexdigest()[:14]; s.keep.add(n + '.bin')
        if n not in s.sizes or not (s.dir / (n + '.bin')).exists(): s.todo[n] = (src, crop, px)
        return f'locked/{n}.webp', n
    def encode(s):
        if s.todo:
            with ProcessPoolExecutor(3) as ex:
                for n, (size, data) in zip(s.todo, ex.map(webp, *zip(*s.todo.values()), chunksize=10)): s.write(n + '.bin', data); s.sizes[n] = size
    def close(s):
        s.sz.write_text(json.dumps(s.sizes))
        for f in s.dir.iterdir():
            if f.name not in s.keep: f.unlink()

def documents(countries):
    out = []; regions = json.loads((ROOT / 'cache/geo/regions.json').read_text()); lock = Locker(); seen = {}
    for key, (code, name, cont) in DOCS.items():
        spec, metas, errs, _ = resolve(key, regions); assert not errs, (key, errs); s = spec.get('doc', key); c = countries.setdefault(code, dict(code=code, name=name, cont=cont, src={}))
        c['src'][s] = [dict(url=spec['url'], by=[spec['by']])]; SRC[s] = dict(n=spec['name'], by=spec['by'], u=spec['url'], lock=1)
        for m in metas:
            card = dict(id=f'd{s}-{m["id"]}', c=code, s=s, y=m['y'], t=m['t'], x=m['x'], sec=m.get('sec', ''), u=spec['url'])
            for k in 'qg':
                if m.get(k): card[k] = m[k]
            place(card, m.get('r', []), m.get('r2', [])); p = [lock.image(*i, False) for i in m['p']]; q = [lock.image(*i, True) for i in m['m']]
            if p: card['p'], card['ps'] = p[0]
            if p[1:] or q: card['pp'] = [[a, b] for a, b in p[1:]] + [[a, b, 1] for a, b in q]
            out.append(card)
        print('  document', key, len(metas))
    lock.encode()
    for c in out:
        if 'ps' in c: c['ps'] = lock.sizes[c['ps']]
        for i in c.get('pp', []): i[1] = lock.sizes[i[1]]
    lock.write('cards.bin', json.dumps(out, ensure_ascii=False, separators=(',', ':')).encode()); lock.close(); return out

SRC = {'rmrg': dict(n='RMRG', u='https://rmrg.me/'), 'plonkit': dict(n='Plonk It', u='https://www.plonkit.net/guide')}
if __name__ == '__main__':
    cards, countries = [], {}
    rmrg(cards, countries); rmrg_places(cards, countries); plonkit(cards, countries); locked = documents(countries); every = cards + locked
    ids = collections.Counter(c['id'] for c in every); dup = [i for i, n in ids.items() if n > 1]; assert not dup, dup
    assert all(c['y'] in dict(TYPES) for c in every)
    for code, c in countries.items():
        g = json.loads((SITE / f'geo/{code}.json').read_text())['levels']; c['reg'] = [[f['properties']['id'], f['properties']['n']] for f in g[0]['geo']['features']]; c['regl'] = g[0]['label']
        if 'blank' not in c: b = reg.draw(code, (), ()); c['blank'], c['bs'] = b['m'], b['ms']
        x0, y1, k, w, h = reg.frame(code); c['view'] = [[round(reg.iy(y1 - h / k), 3), round(float(x0), 3)], [round(reg.iy(y1), 3), round(float(x0) + w / k, 3)]]
        n = sum(x['c'] == code for x in locked)
        if n: c['lock'] = n
    used = {c.get('b') for c in cards}
    out = dict(types=TYPES, countries=sorted(countries.values(), key=lambda c: c['name']), cards=cards, sources=SRC, geo={k: v['b'] for k, v in reg.GEOREF.items() if k in used}, locked=len(locked))
    (SITE / 'data').mkdir(exist_ok=True, parents=True)
    (SITE / 'data/cards.json').write_text(json.dumps(out, ensure_ascii=False, separators=(',', ':')))
    keep = {c[k] for c in every for k in 'pmb' if k in c} | {c['pa'][0] for c in every if 'pa' in c} | {i[0] for c in every for i in c.get('pp', [])} | {c['blank'] for c in countries.values()}
    for f in [*SITE.glob('img/*/*'), *SITE.glob('maps/gen/*/*')]:
        if str(f.relative_to(SITE)) not in keep: print('  not used any more, removed:', f.relative_to(SITE)); f.unlink()
    h = hashlib.sha1(b''.join(f.read_bytes() for f in [*(SITE / x for x in ('index.html', 'app.css', 'app.js', 'map.js', 'data/cards.json', 'locked/cards.bin')), *sorted(SITE.glob('geo/*.json'))])).hexdigest()[:8]
    sw = SITE / 'sw.js'; sw.write_text(re.sub(r"const V = '[^']*'", f"const V = '{h}'", sw.read_text()))
    print(len(cards), 'open +', len(locked), 'locked cards,', len(countries), 'countries,', sum('p' in c for c in every), 'photos,', sum('tap' in c for c in every), 'map-guess,', sum('r' in c or 'r2' in c for c in every), 'with regions')
    print(collections.Counter((c['s'], c['y']) for c in every))
