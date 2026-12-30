#!/usr/bin/env python3
"""Numbered contact sheets of a document's pictures, for whoever writes content/docs/*.json. doc_sheets.py <doc> -> cache/docs/<doc>/sheets/NN.jpg"""
import sys
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont
sys.path.insert(0, str(Path(__file__).parent))
D = Path(__file__).resolve().parent.parent / 'cache/docs' / sys.argv[1]; (D / 'sheets').mkdir(exist_ok=True)
if (D / 'images').exists():
    from doc_blocks import blocks
    it = [(str(n), D / b['f'], None) for n, b in enumerate(blocks(D)) if b['k'] == 'img']
else:
    from slide_blocks import slides
    it = [(f'{n}:{k}', D / 'ppt/media' / i['f'], i['crop']) for n, s in enumerate(slides(D), 1) for k, i in enumerate(x for x in s if x['k'] == 'img') if i['box'] and i['box'][2] * i['box'][3] > .008]
F = ImageFont.load_default(20)
for p in range(0, len(it), 20):
    S = Image.new('RGB', (1500, 1180), 'white'); d = ImageDraw.Draw(S)
    for j, (lab, f, crop) in enumerate(it[p:p + 20]):
        try: im = Image.open(f).convert('RGBA')
        except Exception: continue
        if crop: l, t, r, b = (max(0, c) for c in crop); im = im.crop((int(l * im.width), int(t * im.height), int((1 - r) * im.width), int((1 - b) * im.height)))
        im.thumbnail((294, 262)); x, y = j % 5 * 300, j // 5 * 295; S.paste(im, (x, y + 26), im); d.text((x + 4, y + 2), lab, fill='red', font=F)
    S.save(D / f'sheets/{p // 20:02}.jpg', quality=80)
print(sys.argv[1], len(it))
