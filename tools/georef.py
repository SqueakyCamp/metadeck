#!/usr/bin/env python3
"""Places RMRG's drawn maps on the real map: finds, per empty map, the Mercator rectangle that fits the country outline best.
-> cache/georef.json {blank: {b: [[south, west], [north, east]], iou}}. IoU below .9 is not used."""
import json, math, sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw
ROOT = Path(__file__).resolve().parent.parent
CC = {'romania': 'RO', 'greece': 'GR', 'italy': 'IT', 'turkey': 'TR', 'bangladesh': 'BD', 'taiwan': 'TW', 'switzerland': 'CH', 'czech-republic': 'CZ', 'lebanon': 'LB', 'poland': 'PL', 'georgia': 'GE', 'bulgaria': 'BG'}
S = 'aceh bangka-belitung bengkulu jambi lampung riau riau-islands south-sumatra west-sumatra north-sumatra'.split(); J = 'banten jakarta west-java central-java yogyakarta east-java'.split()
K = [f'{x}-kalimantan' for x in ('west', 'central', 'south', 'east', 'north')]; W = [f'{x}-sulawesi' for x in ('north', 'central', 'south', 'west', 'southeast')] + ['gorontalo']; N = ['bali', 'west-nusa-tenggara', 'east-nusa-tenggara']
ISL = {'sumatra': [S], 'java': [J, J + ['bali']], 'kalimantan': [K], 'sulawesi-maluku': [W, W + ['north-maluku'], W + ['north-maluku', 'maluku'], ['north-maluku'], ['halmahera'], ['maluku', 'north-maluku']], 'nusa-islands': [N, N[1:], N[2:], N[:2], N[:1], N[1:2]],
       'indonesia': [S + J + K + W + N + ['maluku', 'north-maluku'], S + J + K + W + N + ['maluku', 'north-maluku', 'papua', 'west-papua'], S + J + K + W + N + ['north-maluku'], S + J + K + W + N, S, J, K, W, N]}
my = lambda la: math.degrees(math.log(math.tan(math.pi / 4 + math.radians(la) / 2))); iy = lambda y: math.degrees(2 * math.atan(math.exp(math.radians(y))) - math.pi / 2)

def rings(cc, ids, merc):
    if ids == ['halmahera']:  # North Maluku without the Sula and Obi islands
        return [r for r in rings(cc, ['north-maluku'], merc) if r[:, 0].min() > 126.5 and r[:, 1].min() > -1.1]
    o = []
    for f in json.loads((ROOT / f'site/geo/{cc}.json').read_text())['levels'][0]['geo']['features']:
        if ids and f['properties']['id'] not in ids: continue
        g = f['geometry']
        for p in ([g['coordinates']] if g['type'] == 'Polygon' else g['coordinates']): o.append(np.array([(x, my(y) if merc else y) for x, y in p[0]]))
    return o

def fit(land, rs):
    H, W = land.shape
    def iou(q):
        im = Image.new('1', (W, H)); d = ImageDraw.Draw(im)
        for r in rs: d.polygon([((x - q[0]) * q[2], (q[1] - y) * q[3]) for x, y in r], fill=1)
        m = np.asarray(im); return (m & land).sum() / (m | land).sum()
    ys, xs = np.nonzero(land); a = np.concatenate(rs); sx = (xs.max() - xs.min()) / np.ptp(a[:, 0]); sy = (ys.max() - ys.min()) / np.ptp(a[:, 1])
    q = [a[:, 0].min() - xs.min() / sx, a[:, 1].max() + ys.min() / sy, sx, sy]; best = iou(q); st = [8 / sx, 8 / sy, sx * .03, sy * .03]
    for _ in range(9):
        go = True
        while go:
            go = False
            for i in range(4):
                for s in (1, -1):
                    t = list(q); t[i] += s * st[i]
                    if i > 1:  # scale around the middle
                        c = (W / 2 / q[2] + q[0]) if i == 2 else (q[1] - H / 2 / q[3]); t[i - 2] = c - W / 2 / t[2] if i == 2 else c + H / 2 / t[3]
                    v = iou(t)
                    if v > best + 1e-5: best, q, go = v, t, True
        st = [x / 2 for x in st]
    return best, q

def one(p):
    im = Image.open(p).convert('RGBA'); w0, h0 = im.size; k = 420 / max(im.size); a = np.asarray(im.resize((round(w0 * k), round(h0 * k)))).astype(int)
    land = (a[..., 3] > 130) & (a[..., 2] - a[..., 0] < 12); H, W = land.shape; f = p.parent.name; res = []
    for merc in (True, False):
        for ids in ([None] if f in CC else ISL[f]):
            v, q = fit(land, rings(CC.get(f, 'ID'), ids, merc)); res.append((v, merc, len(ids or []), q))
    v, merc, n, q = max(res, key=lambda r: r[0]); y = iy if merc else (lambda z: z)
    return f'maps/{f}/{p.name}', dict(iou=round(v, 3), merc=merc, n=n, b=[[round(y(q[1] - H / q[3]), 4), round(q[0], 4)], [round(y(q[1]), 4), round(q[0] + W / q[2], 4)]]), round(max([r[0] for r in res if not r[1]]), 3)

if __name__ == '__main__':
    with ProcessPoolExecutor(3) as ex: r = list(ex.map(one, [f for f in sorted((ROOT / 'site/maps').glob('*/_blank-*.png')) if not sys.argv[1:] or f.parent.name in sys.argv[1:]]))
    for a, b, e in r: print(a, b, 'other projection', e)
    out = ROOT / 'cache/georef.json'; old = json.loads(out.read_text()) if sys.argv[1:] and out.exists() else {}  # guide names given: only those
    out.write_text(json.dumps({**old, **{a: b for a, b, _ in r}}))
