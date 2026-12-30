#!/usr/bin/env python3
"""Everything about "where" for build_cards.py:
- Region maps in RMRG's style, drawn from the subdivisions a meta names (documents, Plonk It): draw(cc, r, r2)
- The subdivisions under RMRG's coloured areas: rmrg_regions(card, maps entry)
- The hit grid of a meta in its country's main map: main_grid()"""
import base64, functools, hashlib, json, math
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFilter
from georef import my, iy
ROOT = Path(__file__).resolve().parent.parent; SITE = ROOT / 'site'
LAND, LINE, HALO, DARK, LIGHT = (255, 255, 232, 255), (70, 70, 70, 255), (201, 236, 255, 255), (143, 16, 246, 255), (192, 128, 255, 255)
GEOREF = {k: v for k, v in json.loads((ROOT / 'cache/georef.json').read_text()).items() if v['iou'] >= .9}

@functools.cache
def level(cc):
    out = {}
    for f in json.loads((SITE / f'geo/{cc}.json').read_text())['levels'][0]['geo']['features']:
        g = f['geometry']; out[f['properties']['id']] = [[np.array([(x, my(y)) for x, y in r]) for r in p] for p in ([g['coordinates']] if g['type'] == 'Polygon' else g['coordinates'])]
    return out

@functools.cache
def frame(cc):
    """Mercator rectangle of the drawn map. Far-off islands would make the country tiny, so they are cut off."""
    skip = {'IN': {'andaman-and-nicobar', 'lakshadweep'}, 'JP': {'okinawa'}}.get(cc, set())
    a = np.concatenate([p[0] for k, v in level(cc).items() if k not in skip for p in v]); x0, y0 = a.min(0); x1, y1 = a.max(0)
    if cc == 'JP': y0 = my(30); x0 = 128.5; x1 = 146
    if cc == 'MX': x0 = -117.3
    m = max(x1 - x0, y1 - y0) * .02; x0, y0, x1, y1 = x0 - m, y0 - m, x1 + m, y1 + m; k = 760 / max(x1 - x0, y1 - y0)
    return x0, y1, k, round((x1 - x0) * k), round((y1 - y0) * k)

def paint(polys, x0, y1, kx, ky, size, s=1):
    im = Image.new('L', (size[0] * s, size[1] * s)); d = ImageDraw.Draw(im)
    for p in polys:
        for i, r in enumerate(p): d.polygon([((x - x0) * kx * s, (y1 - y) * ky * s) for x, y in r], fill=0 if i else 255)
    return im

def grid(mask):
    h, w = mask.shape; ys, xs = np.nonzero(mask); c = np.zeros((32, 32)); np.add.at(c, (ys * 32 // h, xs * 32 // w), 1)
    g = c > .12 * h * w / 1024
    if mask.any() and not g.any(): g[np.unravel_index(c.argmax(), c.shape)] = True
    return base64.b64encode(np.packbits(g).tobytes()).decode()

@functools.cache
def draw(cc, r, r2):
    """-> dict(m, ms, b, z, tap): region map file, size, empty map, hit grid, usable for guessing"""
    x0, y1, k, w, h = frame(cc); L = level(cc); S = 2; name = '_blank' if not (r or r2) else hashlib.sha1(('|'.join(r) + '#' + '|'.join(r2)).encode()).hexdigest()[:10]
    out = SITE / f'maps/gen/{cc}/{name}.png'; allp = [p for v in L.values() for p in v]; col = lambda ids: paint([p for i in ids for p in L[i]], x0, y1, k, k, (w, h), 1)
    if not out.exists():
        out.parent.mkdir(parents=True, exist_ok=True); land = paint(allp, x0, y1, k, k, (w, h), S); im = Image.new('RGBA', land.size)
        im.paste(HALO, mask=land.filter(ImageFilter.MaxFilter(13))); im.paste(LAND, mask=land)
        for ids, c in ((r2, LIGHT), (r, DARK)):
            if ids: im.paste(c, mask=paint([p for i in ids for p in L[i]], x0, y1, k, k, (w, h), S))
        d = ImageDraw.Draw(im)
        for p in allp:
            for q in p: d.line([((x - x0) * k * S, (y1 - y) * k * S) for x, y in q], fill=LINE, width=2)
        im.resize((w, h), Image.LANCZOS).quantize(48, method=Image.Quantize.FASTOCTREE).save(out, compress_level=9)
    res = dict(m=str(out.relative_to(SITE)), ms=[w, h])
    if name != '_blank':
        z = np.asarray(col(r + r2)) > 0; land = np.asarray(col(tuple(L))) > 0
        res.update(b=draw(cc, (), ())['m'], z=grid(z), tap=bool(z.any() and z.sum() < .6 * land.sum()))
    return res

def violet(a):
    r, g, b, al = (a[..., i].astype(int) for i in range(4)); v = (al > 110) & (b > 165) & (b - g > 55) & (r - g > 22) & (b >= r)
    return v & (g < 75), v

def parts(v):
    """Connected areas -> [(ys, xs)], joined from horizontal runs"""
    par = []; runs = []; prev = []
    def root(i):
        while par[i] != i: par[i] = par[par[i]]; i = par[i]
        return i
    for y in np.nonzero(v.any(1))[0]:
        d = np.diff(np.concatenate(([0], v[y].astype('int8'), [0]))); row = []
        for x0, x1 in zip(np.nonzero(d == 1)[0], np.nonzero(d == -1)[0]):
            i = len(par); par.append(i); runs.append((y, x0, x1)); row.append((x0, x1, i))
            for a, b, j in (prev if prev and runs[prev[0][2]][0] == y - 1 else ()):
                if a <= x1 and b >= x0: par[root(i)] = root(j)
        prev = row
    g = {}
    for i, q in enumerate(runs): g.setdefault(root(i), []).append(q)
    return [(np.concatenate([np.full(b - a, y) for y, a, b in q]), np.concatenate([np.arange(a, b) for _, a, b in q])) for q in g.values()]

def pins(v):
    """RMRG marks towns with a map pin: a violet drop with a light hole. -> (mask without pins, tips)"""
    v = v.copy(); tips = []; H, W = v.shape
    for ys, xs in parts(v):
        w, h = np.ptp(xs) + 1, np.ptp(ys) + 1
        if not (12 < h < H * .22 and .55 < w / h < .85): continue
        t, l = ys.min(), xs.min(); hole = ~v[int(t + h * .3):int(t + h * .45) + 1, l + int(w * .4):l + int(w * .6) + 1]
        if hole.mean() > .6: tips.append((int(xs[ys == ys.max()].mean()), int(ys.max()))); v[ys, xs] = False
    return v, tips

def rmrg_regions(cc, src, blank, main):
    """-> (r, r2, z in the main map) for one RMRG map, or None if the map could not be placed"""
    g = GEOREF.get(blank)
    if not g: return None
    a = np.asarray(Image.open(SITE / src).convert('RGBA')); H, W = a.shape[:2]; dark, v = violet(a); area, tips = pins(v)
    (s, w), (n, e) = g['b']; kx = W / (e - w); ky = H / (my(n) - my(s)); r, r2 = [], []; land = area.sum(); most = (0, '')
    for i, P in lookup(cc, W, H, w, my(n), kx, ky).items():
        t = P.sum() or 1; c = (area & P).sum(); d = (dark & area & P).sum(); most = max(most, (int(c), i))
        if any(P[min(H - 1, y), min(W - 1, x)] for x, y in tips): r.append(i)
        elif d > .3 * t or (d > .25 * land and d > .04 * t): r.append(i)
        elif c > .25 * t or (c > .2 * land and c > .04 * t): r2.append(i)
    if not r and not r2 and most[0]: r = [most[1]]
    z = None; G = GEOREF.get(main)
    if G and (land or tips):
        (s2, w2), (n2, e2) = G['b']; q = area.copy()
        for x, y in tips: q[max(0, y - 4):y + 5, max(0, x - 4):x + 5] = True
        ys, xs = np.nonzero(q); X = (w + xs / kx - w2) / (e2 - w2) * 32; Y = (my(n2) - (my(n) - ys / ky)) / (my(n2) - my(s2)) * 32; ok = (X >= 0) & (X < 32) & (Y >= 0) & (Y < 32)
        c = np.zeros((32, 32)); np.add.at(c, (Y[ok].astype(int), X[ok].astype(int)), 1); u = c > .12 * (kx * (e2 - w2) / 32) * (ky * (my(n2) - my(s2)) / 32)
        if c.any() and not u.any(): u[np.unravel_index(c.argmax(), c.shape)] = True
        z = base64.b64encode(np.packbits(u).tobytes()).decode()
    return r, r2, z

@functools.cache
def lookup(cc, W, H, x0, y1, kx, ky): return {i: np.asarray(paint(P, x0, y1, kx, ky, (W, H))) > 0 for i, P in level(cc).items()}
