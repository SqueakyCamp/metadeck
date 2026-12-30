#!/usr/bin/env python3
"""content/docs/<key>.json (which blocks form which meta) + the exported document -> resolved metas with verbatim text."""
import html, json, re, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
ROOT = Path(__file__).resolve().parent.parent
TY = 'land veg agri arch pole boll sign road infra veh lang name plate cam spot'.split()
plain = lambda h: re.sub(r'\s+', ' ', html.unescape(re.sub(r'<br>', ' ', re.sub(r'</?(?!br)[^>]+>', '', h)))).strip()

def source(doc):
    """-> {block id: ('t', html, is list item) | ('i', path, crop)}"""
    d = ROOT / 'cache/docs' / doc; o = {}
    if (d / 'ppt').exists():
        from slide_blocks import slides
        for n, s in enumerate(slides(d), 1):
            a = b = 0
            for i in s:
                if i['k'] == 'img': o[f'{n}:{a}'] = ('i', d / 'ppt/media' / i['f'], i['crop']); a += 1
                else: o[f'{n}:t{b}'] = ('t', '<br>'.join(i['p']), False); b += 1
    else:
        from doc_blocks import blocks
        for n, b in enumerate(blocks(d)): o[str(n)] = ('i', d / b['f'], None) if b['k'] == 'img' else ('t', b['h'], b.get('li'))
    return o

def bold(h, ks, err):
    """Marks key phrases bold inside html, also when tags sit in between."""
    h = re.sub(r'</?b>', '', h)
    for k in ks:
        w = r'(?:\s|&nbsp;|<br>|</?a[^>]*>)+'.join(re.escape(html.escape(x, quote=False)) for x in k.split())
        m = re.search(w, h)
        if not m: err(f'key phrase not in the text: {k!r}'); continue
        h = h[:m.start()] + re.sub(r'(</?a[^>]*>|<br>)', r'</b>\1<b>', f'<b>{m[0]}</b>').replace('<b></b>', '') + h[m.end():]
    return h

def resolve(key, regions):
    spec = json.loads((ROOT / f'content/docs/{key}.json').read_text()); src = source(spec.get('doc', key)); errs = []; out = []; used = set(); ids = set()
    for x in spec['metas']:
        err = lambda s: errs.append(f"{x.get('id')}: {s}")
        if x['id'] in ids: err('id used twice')
        ids.add(x['id'])
        if x.get('y') not in TY: err(f"unknown type {x.get('y')}")
        parts = []
        for b in x.get('b', []):
            b, sub = b if isinstance(b, list) else (b, None); s = src.get(str(b))
            if not s or s[0] != 't': err(f'{b} is not a text block'); continue
            h = s[1]
            if sub:
                if re.sub(r'\s+', ' ', sub).strip() not in plain(h): err(f'not verbatim in {b}: {sub[:60]!r}'); continue
                h = html.escape(sub.strip(), quote=False)
            h = re.sub(r'^(\s|&nbsp;|<br>|<b>\s*</b>)+|(\s|<br>)+$', '', h)
            if parts and not s[2] and not re.search(r'[.!?:;)…]\s*(</[ab]>)*$', parts[-1]) and re.match(r'(<[ab][^>]*>)*[a-z(]', h): parts[-1] += ' ' + h
            else: parts.append(('• ' if s[2] else '') + h)
        t = '<br>'.join(parts)
        if not plain(t): err('no text')
        if not 1 <= len(x.get('k', [])) <= 5: err('k needs 1 to 4 key phrases')
        t = bold(t, x.get('k', []), err)
        im = {}
        for f in 'pm':
            im[f] = []
            for b in x.get(f, []):
                s = src.get(str(b))
                if not s or s[0] != 'i': err(f'{b} is not a picture'); continue
                im[f].append(s[1:]); used.add(str(b))
        if x.get('pc'):  # front photo cut out of a bigger picture: [block, left, top, right, bottom] in shares of what is shown
            b, l, t, r, u = x['pc']; path, c = src[b][1:]; c = [max(0, v) for v in c or (0, 0, 0, 0)]; w, h = 1 - c[0] - c[2], 1 - c[1] - c[3]
            im['p'].insert(0, (path, [round(v, 5) for v in (c[0] + l * w, c[1] + t * h, c[2] + (1 - r) * w, c[3] + (1 - u) * h)]))
        for f in ('r', 'r2'):
            for r in x.get(f, []):
                if r not in regions[spec['c']]: err(f'unknown region {r}')
        out.append(dict(x, x=t, p=im['p'], m=im['m']))
    return spec, out, errs, [k for k, v in src.items() if v[0] == 'i' and k not in used]
