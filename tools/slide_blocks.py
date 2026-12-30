#!/usr/bin/env python3
"""PPTX export -> per slide: text boxes (with position) and pictures (with position, crop). Usage: slide_blocks.py <unzipped dir>"""
import json, re, sys, html
import xml.etree.ElementTree as ET
from pathlib import Path
A = '{http://schemas.openxmlformats.org/drawingml/2006/main}'; Pn = '{http://schemas.openxmlformats.org/presentationml/2006/main}'
R = '{http://schemas.openxmlformats.org/officeDocument/2006/relationships}'

def slides(d):
    d = Path(d) / 'ppt'; pres = ET.parse(d / 'presentation.xml').getroot()
    rel = lambda f: {r.get('Id'): r.get('Target') for r in ET.parse(f).getroot()} if f.exists() else {}
    pr = rel(d / '_rels/presentation.xml.rels'); sz = pres.find(Pn + 'sldSz'); W, H = int(sz.get('cx')), int(sz.get('cy')); out = []
    for s in pres.find(Pn + 'sldIdLst'):
        f = d / pr[s.get(R + 'id')]; r = rel(f.parent / '_rels' / (f.name + '.rels')); root = ET.parse(f).getroot(); items = []
        def walk(n, ox=0, oy=0, sx=1, sy=1):
            for e in n:
                x = e.find(f'{Pn}spPr/{A}xfrm') if e.tag != Pn + 'grpSp' else e.find(f'{Pn}grpSpPr/{A}xfrm')
                box = None
                if x is not None and x.find(A + 'off') is not None:
                    o, t = x.find(A + 'off'), x.find(A + 'ext'); box = [ox + int(o.get('x')) * sx, oy + int(o.get('y')) * sy, int(t.get('cx')) * sx, int(t.get('cy')) * sy]
                if e.tag == Pn + 'grpSp':
                    c, ce = x.find(A + 'chOff'), x.find(A + 'chExt'); kx = box[2] / max(1, int(ce.get('cx'))); ky = box[3] / max(1, int(ce.get('cy')))
                    walk(e, box[0] - int(c.get('x')) * kx, box[1] - int(c.get('y')) * ky, kx, ky); continue
                rb = [round(box[0] / W, 3), round(box[1] / H, 3), round(box[2] / W, 3), round(box[3] / H, 3)] if box else None
                if e.tag == Pn + 'pic':
                    b = e.find(f'{Pn}blipFill/{A}blip'); c = e.find(f'{Pn}blipFill/{A}srcRect'); lk = e.find(f'{Pn}nvPicPr/{Pn}cNvPr/{A}hlinkClick')
                    items.append(dict(k='img', f=r.get(b.get(R + 'embed'), '').split('/')[-1], box=rb, crop=[int(c.get(z, 0)) / 1e5 for z in 'ltrb'] if c is not None else None, u=r.get(lk.get(R + 'id')) if lk is not None else None))
                elif e.find(Pn + 'txBody') is not None:
                    ps = []
                    for p in e.find(Pn + 'txBody').findall(A + 'p'):
                        t = ''
                        for q in p.findall(A + 'r'):
                            v = html.escape(q.find(A + 't').text or '', quote=False); rp = q.find(A + 'rPr'); h = rp.find(A + 'hlinkClick') if rp is not None else None
                            if rp is not None and rp.get('b') == '1' and v.strip(): v = f'<b>{v}</b>'
                            if h is not None and str(r.get(h.get(R + 'id'))).startswith('http'): v = f'<a href="{html.escape(r[h.get(R + "id")])}">{v}</a>'
                            t += v
                        if t.strip(): ps.append(t)
                    if ps: items.append(dict(k='txt', p=ps, box=rb))
        walk(root.find(f'{Pn}cSld/{Pn}spTree')); out.append(items)
    return out

if __name__ == '__main__':
    for n, s in enumerate(slides(sys.argv[1]), 1):
        print(f'== slide {n}'); a = b = 0
        for i in s:
            if i['k'] == 'img': print(f"  img {n}:{a}  at {i['box']}" + (' link ' + i['u'] if i['u'] else '')); a += 1
            else: print(f"  text {n}:t{b}  at {i['box']}  " + ' | '.join(i['p'])); b += 1
