#!/usr/bin/env python3
"""Guides (cache/, import/, content/) -> site/data/cards.json. Ids are stable: learning progress hangs on them.

Sources: rmrg (cache/rmrg), plonkit (cache/plonkit, plus pages saved by hand in import/plonkit, which win and
bring photos), extra (content/*.json, format in CLAUDE.md)."""
import collections, hashlib, html, json, re, shutil, sys
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import unquote
from PIL import Image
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
        c['src']['rmrg'] = dict(url=f'https://rmrg.me/{slug}/', by=people)
        c['maps'] = [dict(name=html.unescape(n), url=u) for n, u in re.findall(r'learnable-map-name">([^<]*).*?href="(https://www\.geoguessr\.com/maps/[^"]+)"', t, re.S)]
        blank = {}
        for art in re.findall(r'<article id="[^"]+".*?</article>', t, re.S):
            i = html.unescape(re.search(r'id="([^"]+)"', art)[1])
            if i in seen: continue
            seen.add(i)
            text = clean(re.search(r'meta-description\s*">(.*?)</div><div class="meta-actions', art, re.S)[1])
            if not text: continue
            path = '/'.join(i.split('/')[:-1]) or i
            card = dict(id='r' + hashlib.sha1(f'{slug}/{i}'.encode()).hexdigest()[:9], c=code, s='rmrg', y=rtype(path), t=rtitle(re.search(r'data-title="([^"]*)"', art)[1]),
                        x=text, u=f'https://rmrg.me/{slug}/#{i}', sec=path.split('/')[-1].replace('-', ' ').capitalize())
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
        if blank: b = max(blank, key=blank.get); c['blank'] = b; c['bs'] = blanks[b]

def plonk_pages():
    pages = {f.stem: (f, None) for f in (ROOT / 'cache/plonkit').glob('[a-z]*.html')}
    for f in (ROOT / 'import/plonkit').rglob('*.htm*'):  # saved by hand: "Webpage, complete"
        m = re.search(r'__PRELOADED_DATA__" type="application/json">\s*(.*?)</script>', f.read_text(errors='replace'), re.S)
        try: slug = json.loads(m[1])['data']['public']['slug']
        except Exception: print('  not a Plonk It guide page (reload the guide before saving it):', f.name); continue
        pages[slug] = (f, {unquote(i.name): i for i in f.parent.rglob('*') if i.suffix.lower() in ('.png', '.jpg', '.jpeg', '.webp', '.avif')})
    return pages

def plonkit(cards, countries):
    for slug, (f, imgs) in sorted(plonk_pages().items()):
        d = json.loads(re.search(r'__PRELOADED_DATA__" type="application/json">\s*(.*?)</script>', f.read_text(errors='replace'), re.S)[1])['data']['public']
        code = {'IL': 'IL'}.get(d['code'], d['code']); cont = (d['cat'] or ['Other'])[0]
        c = countries.setdefault(code, dict(code=code, name=d['title'], cont=cont, src={}))
        c['src']['plonkit'] = dict(url=f'https://www.plonkit.net/{slug}', updated=d['updatedAt'][:10])
        for st in d['steps']:
            if st['kind'] != 'tip': continue
            sec = re.sub(r'^Step [\d.]+\s*[-–]\s*', '', st['title'])
            for it in st['items']:
                if it['kind'] in ('divider', 'subsection'): sub = it['title']
                if it['kind'] != 'tip': continue
                text = md(it['data']['text']); tags = it.get('tags') or []; first = plain(md(it['data']['text'][:1])).lower()
                if not text: continue
                y = next((PTAG[x] for x in tags if x in PTAG), None)
                if not y and re.match(r'spotlight|trekker|pinpointable|(land|boat) coverage|non-pinpoint', sec.lower()): y = 'spot'
                if not y: y = next((k for k, r in RULES if re.search(r, first)), 'spot')
                b = re.search(r'<b>(.*?)</b>', text); im = it['data'].get('image') or {}
                title = plain(b[1]).strip(' .,:') if b else ''
                card = dict(id=f'p{code}-{it["id"]}', c=code, s='plonkit', y=y, t=title[:1].upper() + title[1:60], x=text, sec=sec, u=f'https://www.plonkit.net/{slug}#{it["id"]}')
                if 'goo' in (im.get('imageLink') or ''): card['g'] = im['imageLink']
                src = imgs and imgs.get(unquote((im.get('imageUrl') or '').split('/')[-1]))
                if src: card['p'] = f'img/plonkit-{slug}/{card["id"]}.webp'; card['ps'] = photo(src, SITE / card['p'])
                if 'important' in tags: card['q'] = 4
                cards.append(card)

def extra(cards, countries):
    for f in sorted((ROOT / 'content').glob('*.json')):
        d = json.loads(f.read_text()); key = f.stem
        for n, i in enumerate(d['metas']):
            code = i.get('c', d.get('c'))
            assert code in countries or 'country' in d, f'{f.name}: country {code} unknown, add "country": {{name, cont}}'
            c = countries.setdefault(code, dict(code=code, **d.get('country', {}), src={}))
            c['src'][key] = dict(url=d.get('url'), name=d['name'])
            card = dict(id=f'x{key}-{i["id"]}', c=code, s=key, y=i['y'], t=i['t'], x=md(i['x']), sec=i.get('page', ''), u=i.get('u', d.get('url')))
            if i.get('photo'): card['p'] = f'img/{key}/{card["id"]}.webp'; card['ps'] = photo(f.parent / i['photo'], SITE / card['p'])
            cards.append(card)
        EXTRA[key] = d['name']

EXTRA = {}
if __name__ == '__main__':
    cards, countries = [], {}
    rmrg(cards, countries); plonkit(cards, countries); extra(cards, countries)
    ids = collections.Counter(c['id'] for c in cards); dup = [i for i, n in ids.items() if n > 1]; assert not dup, dup
    assert all(c['y'] in dict(TYPES) for c in cards)
    out = dict(types=TYPES, countries=sorted(countries.values(), key=lambda c: c['name']), cards=cards,
               sources={'rmrg': 'RMRG', 'plonkit': 'Plonk It', **EXTRA})
    (SITE / 'data').mkdir(exist_ok=True, parents=True)
    (SITE / 'data/cards.json').write_text(json.dumps(out, ensure_ascii=False, separators=(',', ':')))
    h = hashlib.sha1(b''.join((SITE / f).read_bytes() for f in ('index.html', 'app.css', 'app.js', 'data/cards.json'))).hexdigest()[:8]
    sw = SITE / 'sw.js'; sw.write_text(re.sub(r"const V = '[^']*'", f"const V = '{h}'", sw.read_text()))
    print(len(cards), 'cards,', len(countries), 'countries,', sum('p' in c for c in cards), 'photos,', sum('tap' in c for c in cards), 'map-guess')
    print(collections.Counter((c['s'], c['y']) for c in cards))
