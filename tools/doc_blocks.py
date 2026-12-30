#!/usr/bin/env python3
"""Google Docs HTML export -> flat list of blocks: {'k': 'h', 'l': level, 't': text} | {'k': 'p', 'h': html} | {'k': 'img', 'f': file}.
Bold comes from the export's css classes; Google redirect links are unwrapped. Usage: doc_blocks.py <dir> prints them."""
import html, json, re, sys
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import parse_qs, urlparse

class P(HTMLParser):
    def __init__(s, bold):
        super().__init__(); s.bold = bold; s.o = []; s.b = []; s.h = None; s.st = []; s.imgs = []; s.li = False
    def flush(s):
        t = ''.join(s.b).strip(); plain = html.unescape(re.sub('<[^>]+>', '', t)).replace('\xa0', ' ').strip()
        if plain: s.o.append({'k': 'h', 'l': s.h, 't': plain, 'h': t} if s.h else {'k': 'p', 'h': t, 'li': s.li})
        s.o += s.imgs; s.b = []; s.imgs = []
    def handle_starttag(s, t, a):
        a = dict(a); c = (a.get('class') or '').split()
        if t in ('p', 'li') or re.fullmatch('h[1-6]', t): s.flush(); s.h = int(t[1]) if t[0] == 'h' else None; s.li = t == 'li'
        elif t == 'span': b = any(x in s.bold for x in c) and not s.h; s.st.append(b); s.b.append('<b>' if b else '')
        elif t == 'a' and a.get('href', '').startswith('http'):
            u = a['href']; q = parse_qs(urlparse(u).query).get('q') if 'google.com/url' in u else None
            s.b.append(f'<a href="{html.escape(q[0] if q else u)}">'); s.st.append('a')
        elif t == 'a': s.st.append('x')
        elif t == 'img': s.imgs.append({'k': 'img', 'f': a.get('src', '')})
        elif t == 'br': s.b.append('<br>')
    def handle_endtag(s, t):
        if t in ('p', 'li') or re.fullmatch('h[1-6]', t): s.flush(); s.h = None
        elif t == 'span' and s.st: s.b.append('</b>' if s.st.pop() is True else '')
        elif t == 'a' and s.st: s.b.append('</a>' if s.st.pop() == 'a' else '')
    def handle_data(s, d): s.b.append(html.escape(d, quote=False))

def blocks(d):
    t = next(Path(d).glob('*.html')).read_text()
    css = ''.join(re.findall(r'<style[^>]*>(.*?)</style>', t, re.S))
    bold = {m[0] for m in re.findall(r'\.(c\d+)\{([^}]*)\}', css) if re.search(r'font-weight:(700|800|900)', m[1])}
    p = P(bold); p.feed(t[t.find('<body'):]); p.flush()
    for b in p.o:
        if 'h' in b: b['h'] = re.sub(r'</b>(\s*)<b>', r'\1', re.sub(r'<b>\s*</b>', '', b['h']))
    return p.o

if __name__ == '__main__':
    for i, b in enumerate(blocks(sys.argv[1])): print(i, 'IMG ' + b['f'] if b['k'] == 'img' else ('#' * b['l'] + ' ' + b['t'] if b['k'] == 'h' else b['h']))
