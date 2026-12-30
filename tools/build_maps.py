#!/usr/bin/env python3
"""RMRG overlays -> site/maps/<country>/<id>.png (all in one frame per country), blank maps, hit zones.

1. frames: per country, overlays with the same canvas share a frame (most common drawn area).
2. render_crop.js renders each overlay cropped to its frame (long side 900 px) into cache/maps_crop.
3. blank map = per-pixel median over all maps of a frame (>= 5 maps); zone = violet pixels as a 32x32 bit grid.
Writes cache/maps.json {file: {src, w, h, blank, zone, cover, tap}}."""
import base64, collections, hashlib, json, subprocess, sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
import numpy as np
from PIL import Image
ROOT = Path(__file__).resolve().parent.parent
PNG, CROP, OUT = ROOT / 'cache/maps_png', ROOT / 'cache/maps_crop', ROOT / 'site/maps'

def bbox(p):
    im = Image.open(p)
    b = im.getchannel('A').point(lambda v: 255 if v > 30 else 0).getbbox()
    return p, im.size, b

def violet(a):
    r, g, b, al = (a[..., i].astype(int) for i in range(4))
    base = (al > 120) & (b > 170) & (b - g > 60) & (r - g > 25) & (b >= r)
    return base & (g < 75), base & (g >= 75)

def save(a, p):
    im = Image.fromarray(a); im.thumbnail((760, 760), Image.LANCZOS)
    im.quantize(48, method=Image.Quantize.FASTOCTREE).save(p, compress_level=9)

def unviolet(a):  # violet (also its soft edges) -> land colour, so it cannot leak into the blank map
    r, g, b, al = (a[..., i].astype(int) for i in range(4))
    out = a.copy(); out[(al > 60) & (b - g > 25) & (r - g > 12)] = (255, 255, 232, 255); return out

def finish(job):
    gid, files, country = job
    arr = [np.asarray(Image.open(CROP / f)) for f in files]
    n = len(arr); blank = None
    res = {}
    if n >= 5:
        pick = [unviolet(a) for a in (arr if n <= 25 else arr[::-(-n // 25)])]
        blank = np.median(np.stack(pick), axis=0).astype('uint8')
        bp = OUT / country / f'_blank-{gid}.png'; bp.parent.mkdir(parents=True, exist_ok=True)
        save(blank, bp)
    land = (blank[..., 3] > 120) if blank is not None else None
    for f, a in zip(files, arr):
        dark, light = violet(a)
        mid = hashlib.sha1(f.encode()).hexdigest()[:10]
        p = OUT / country / f'{mid}.png'; p.parent.mkdir(parents=True, exist_ok=True)
        save(a, p)
        h, w = dark.shape; z = dark | light
        grid = np.zeros((32, 32), bool)
        ys, xs = np.nonzero(z); cnt = np.zeros((32, 32)); np.add.at(cnt, (ys * 32 // h, xs * 32 // w), 1)
        grid = cnt > 0.12 * (h / 32) * (w / 32)
        if z.any() and not grid.any(): grid[np.unravel_index(cnt.argmax(), cnt.shape)] = True
        rgb = a[..., :3].astype(int); sat = rgb.max(-1) - rgb.min(-1)
        other = ((a[..., 3] > 120) & (sat > 90) & ~z).sum()
        cover = float(z.sum() / land.sum()) if land is not None else 1
        same = float((np.abs(a.astype(int) - blank).max(-1)[~z] < 60).mean()) if blank is not None else 0
        res[f] = dict(src=f'maps/{country}/{mid}.png', w=w, h=h, cover=round(cover, 3),
                      zone=base64.b64encode(np.packbits(grid).tobytes()).decode() if z.any() and other < 0.25 * z.sum() + 200 else None,
                      blank=f'maps/{country}/_blank-{gid}.png' if blank is not None else None,
                      tap=bool(blank is not None and 60 < z.sum() and cover < .6 and other < 0.1 * z.sum() + 60 and same > .97))
    return res

if __name__ == '__main__':
    only = [a for a in sys.argv[1:] if a[0] != '-']  # build_maps.py sumatra java: just these guides
    files = sorted(p for p in PNG.rglob('*.png') if not only or p.relative_to(PNG).parts[0] in only)
    with ProcessPoolExecutor(3) as ex:
        boxes = list(ex.map(bbox, files, chunksize=40))
        groups = collections.defaultdict(list)
        for p, size, b in boxes: groups[(p.relative_to(PNG).parts[0], round(size[1] / 12))].append((p, size, b))
        jobs, frames = [], {}
        for (country, _), g in sorted(groups.items()):
            H = collections.Counter(s[1] for _, s, _ in g).most_common(1)[0][0]
            m = [collections.Counter(b[i] // 4 * 4 for _, _, b in g).most_common(1)[0][0] for i in range(4)]
            x0, y0, x1, y1 = max(0, m[0] - 8), max(0, m[1] - 8 - (H * 2 // 100)), min(1400, m[2] + 12), min(H, m[3] + 12)
            gid = f'{len([j for j in jobs if j[2] == country])}'
            names = [str(p.relative_to(PNG)) for p, _, _ in g]
            for nme in names: frames[nme] = [x0 / 1400, y0 / 1400, (x1 - x0) / 1400, (y1 - y0) / 1400]
            jobs.append((gid, names, country))
        fj = ROOT / 'cache/frames.json'; txt = json.dumps(frames)
        if not fj.exists() or fj.read_text() != txt or '--force' in sys.argv:
            fj.write_text(txt)
            subprocess.run(['node', str(ROOT / 'tools/render_crop.js')], check=True)
        allr = json.loads((ROOT / 'cache/maps.json').read_text()) if only else {}
        for r in ex.map(finish, sorted(jobs, key=lambda j: -len(j[1]))): allr.update(r)
    (ROOT / 'cache/maps.json').write_text(json.dumps(allr))
    by = collections.Counter(f.split('/')[0] for f, v in allr.items() if v['tap'])
    print(len(allr), 'maps; usable for map guessing:', sum(by.values()), dict(by))
