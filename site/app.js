'use strict';
/* MetaDeck: vanilla JS, hash routes. Data: data/cards.json (tools/build_cards.py). Progress: localStorage 'metadeck1'.
   Documents without a licence come encrypted (locked/) and are added after the access code was entered once. */
const $ = (s, e = document) => e.querySelector(s), $$ = (s, e = document) => [...e.querySelectorAll(s)];
const app = $('#app'), sheet = $('#sheet'), zoom = $('#zoom'), mapdlg = $('#mapdlg');
const esc = s => String(s ?? '').replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
const norm = s => s.normalize('NFD').replace(/[\u0300-\u036f]/g, '').replace(/ı/g, 'i').toLowerCase();
const shuffle = a => { for (let i = a.length - 1; i > 0; i--) { const j = Math.random() * (i + 1) | 0;[a[i], a[j]] = [a[j], a[i]]; } return a; };
const today = () => { const d = new Date(); return Math.floor((d - d.getTimezoneOffset() * 6e4) / 864e5); };
const plural = (n, w) => `${n.toLocaleString('en')} ${w}${n === 1 ? '' : 's'}`;
const flag = c => /^[A-Z]{2}(-|$)/.test(c) ? String.fromCodePoint(...[...c.slice(0, 2)].map(x => 127397 + x.charCodeAt())) : '🏳';

/* ---------- state ---------- */
const STATUS = ['Not sorted', "Don't know", 'Practise', 'Know it', 'Hidden'];
const KEY = 'metadeck1';
const FDEF = { mode: 'cards', c: [], r: [], y: [], st: [1, 2], q: 0, src: [], n: 20, blind: false, spot: null };
let S = { r: {}, f: { ...FDEF }, days: {}, geo: {} };
try { const o = JSON.parse(localStorage.getItem(KEY)); if (o?.r) S = { ...S, ...o, f: { ...FDEF, ...o.f } }; } catch { }
const save = () => { try { localStorage.setItem(KEY, JSON.stringify(S)); } catch { toast('Progress could not be saved on this device.'); } };
// r[id] = [status, due day, streak, changed at]
const st = c => S.r[c.id]?.[0] || 0;
const STEP = { 2: [2, 4, 7, 12, 20, 30], 3: [30, 60, 120, 240] };
function rate(c, s) {
  const o = S.r[c.id], n = o && o[0] === s ? o[2] + 1 : 0, d = STEP[s];
  S.r[c.id] = [s, today() + (d ? d[Math.min(n, d.length - 1)] : s === 1 ? 1 : 0), n, Date.now()];
  S.days[today()] = (S.days[today()] || 0) + 1; save();
}
const isDue = c => { const o = S.r[c.id]; return !!o && o[0] < 4 && o[1] <= today(); };

let D, BY = {}, CO = {}, TY = {};
const src = c => D.sources[c.s].n;

/* ---------- filters ---------- */
const spotHit = (c, s) => {
  if (c.c !== s.c || !c.z) return false;
  c._z ||= Uint8Array.from(atob(c.z), x => x.charCodeAt());
  const X = Math.floor(s.x * 32), Y = Math.floor(s.y * 32);
  for (let y = Math.max(0, Y - 1); y <= Math.min(31, Y + 1); y++) for (let x = Math.max(0, X - 1); x <= Math.min(31, X + 1); x++)
    if (c._z[y * 4 + (x >> 3)] >> (7 - (x & 7)) & 1) return true;
  return false;
};
const inReg = (f, c) => !f.r.length || f.r.some(x => c.r?.includes(x) || c.r2?.includes(x));
const usable = { cards: () => true, map: c => c.tap && c.p, photo: c => c.p, country: c => c.p };
function pool(f, ignoreStatus) {
  return D.cards.filter(c => usable[f.mode](c) && (!f.c.length || f.c.includes(c.c)) && inReg(f, c) && (!f.y.length || f.y.includes(c.y)) && (!f.src.length || f.src.includes(c.s))
    && (!f.q || (c.q || 0) >= f.q) && (!f.spot || spotHit(c, f.spot)) && (ignoreStatus ? st(c) < 4 : f.st.includes(st(c))));
}
const tally = cs => { const t = [0, 0, 0, 0, 0]; for (const c of cs) t[st(c)]++; return t; };
const bar = t => { const n = t[0] + t[1] + t[2] + t[3] || 1; return `<div class="bar" role="img" aria-label="${t[3]} known, ${t[2]} to practise, ${t[1]} not known, ${t[0]} not sorted">${[3, 2, 1].map(i => t[i] ? `<i class="b${i}" style="width:${t[i] / n * 100}%"></i>` : '').join('')}</div>`; };

/* ---------- shared card pieces ---------- */
const media = c => c.p ? `<button class="photo" data-zoom="${c.p}" aria-label="Enlarge photo"><img src="${c.p}" width="${c.ps[0]}" height="${c.ps[1]}" alt="Street View photo for this meta"></button>` : '';
const mapHTML = (c, blank, pin) => `<div class="map${blank ? ' tap' : ''}"><div><img ${blank ? 'draggable="false"' : ''} src="${blank ? c.b : c.m}" width="${c.ms[0]}" height="${c.ms[1]}" alt="${blank ? 'Empty map of ' + esc(CO[c.c].name) : 'Map: where this meta occurs'}">${pin ? `<i class="pin" style="left:${pin.x * 100}%;top:${pin.y * 100}%"></i>` : ''}</div></div>`;
const text = c => `<div class="txtc">${c.x.replace(/<a href/g, '<a target="_blank" rel="noopener" href')}</div>`;
const cloze = c => /<b>/.test(c.x) ? `<div class="txtc" aria-label="Text with gaps">${c.x.replace(/<a [^>]*>|<\/a>/g, '').replace(/<b>(.*?)<\/b>/g, (_, t) => `<span class="gap" style="width:${Math.min(13, Math.max(2.5, t.replace(/<[^>]+>/g, '').length * .5))}em"></span>`)}</div>` : '';
const tagline = (c, hide) => `<div class="tagline">${hide ? '' : `<b>${flag(c.c)} ${esc(CO[c.c].name)}</b>`}<span>${esc(TY[c.y])}</span></div>`;
const drawn = c => c.gen ? '<p class="sm mut">Map drawn for MetaDeck from the regions the guide gives.</p>' : '';
const USE = ['', 'Situational', 'Supporting', 'Strong', 'Distinctive'];
const back = (c, o = {}) => `${c.pa ? media({ p: c.pa[0], ps: c.pa[1] }) : o.noPhoto ? '' : media(c)}${tagline(c)}${c.t ? `<h2>${esc(c.t)}</h2>` : ''}${text(c)}${(c.pp || []).map(([u, z, m]) => `<button class="photo" data-zoom="${u}" aria-label="Enlarge"><img loading="lazy" src="${u}" width="${z[0]}" height="${z[1]}" alt="${m ? 'Map or extra picture from the guide' : 'Another photo of this meta'}"></button>`).join('')}${c.m && !o.noMap && !c.pp?.some(x => x[2]) ? mapHTML(c, false, o.pin) + drawn(c) : ''}
  <div class="src">${c.u ? `<a href="${esc(c.u)}" target="_blank" rel="noopener">Source: ${esc(src(c))}, ${esc(CO[c.c].name)}${c.sec ? ` (${esc(c.sec)})` : ''}</a>` : `<span style="padding:7px 0">Source: ${esc(src(c))}, ${esc(CO[c.c].name)}${c.sec ? ` (${esc(c.sec)})` : ''}</span>`}${c.g ? `<a href="${esc(c.g)}" target="_blank" rel="noopener">Open in Street View</a>` : ''}${c.q ? `<span style="padding:7px 0">Usefulness: ${USE[c.q]} (${c.q}/4)</span>` : ''}<button class="link" data-map="${c.id}">Show on the real map</button><button class="link" data-hide>${st(c) === 4 ? 'Show again' : 'Hide this meta'}</button></div>`;
const rateHTML = (cur, sug) => `<div class="rate">${[1, 2, 3].map(s => `<button class="r${s}${(sug ?? cur) === s ? ' cur' : ''}" data-rate="${s}">${STATUS[s]}${cur === s ? '<small>current</small>' : ''}</button>`).join('')}</div>`;
const rowHTML = c => `<button data-open="${c.id}">${c.p || c.pp ? `<img class="thumb" loading="lazy" src="${c.p || c.pp[0][0]}" alt="">` : `<span class="thumb no">Text only</span>`}<span class="g"><span class="nm">${esc(c.t || c.sec || TY[c.y])}</span><span class="sm mut clip">${c.x.replace(/<[^>]+>/g, ' ')}</span></span><i class="dot d${st(c)}" role="img" aria-label="${STATUS[st(c)]}"></i></button>`;

/* ---------- pages ---------- */
function home() {
  const t = tally(D.cards), due = D.cards.filter(isDue), work = due.filter(c => st(c) < 3).length, done = S.days[today()] || 0;
  const groups = {}; for (const c of D.countries) (groups[c.cont] ||= []).push(c);
  const closed = !unlocked && D.locked;
  app.innerHTML = `<section class="signhead"><div><h1>MetaDeck</h1>
    <p>${t[1] + t[2] + t[3] === 0 ? 'Start by sorting: swipe right if you know a meta, left if you don’t.' : due.length ? `${plural(due.length, 'meta')} due today${done ? `, ${done} done` : ''}.` : `Nothing due today${done ? `, ${done} done` : ''}.`}</p>
    <div class="btns"><button class="btn" data-go="due" ${due.length ? '' : 'disabled'}>Practise due</button><button class="btn alt" data-go="sort" ${t[0] ? '' : 'disabled'}>Sort new metas</button></div></div></section>
  <section class="counts">${[1, 2, 3, 0].map(s => `<a href="#/browse?st=${s}"><b class="t${s}">${t[s].toLocaleString('en')}</b>${STATUS[s]}</a>`).join('')}</section>
  ${Object.entries(groups).sort((a, b) => b[1].length - a[1].length || (a[0] < b[0] ? -1 : 1)).map(([g, cs]) => `<section class="stack"><h2>${esc(g)}</h2><div class="list">${cs.map(c => { const own = D.cards.filter(x => x.c === c.code), y = tally(own); return `<a href="#/c/${c.code}"><span class="flag">${flag(c.code)}</span><span class="g"><span class="row"><span class="nm g">${esc(c.name)}</span><span class="sm mut">${own.length || 'Map only'}</span></span>${bar(y)}</span></a>`; }).join('')}</div></section>`).join('')}
  ${closed ? `<p class="sm mut">${D.locked} more metas from guides for Mexico, Peru, New Zealand and India are locked. <a href="#/more">Enter the access code</a></p>` : ''}`;
  app.onclick = e => {
    const g = e.target.closest('[data-go]')?.dataset.go; if (!g) return;
    if (g === 'due') start(shuffle(due.filter(c => st(c) < 3)).concat(shuffle(due.filter(c => st(c) === 3))).slice(0, 30), { mode: 'cards' });
    else sortNew(D.cards);
  };
}
function sortNew(cards, name) {
  const by = {}; for (const c of cards) if (!st(c)) (by[c.c] ||= []).push(c);
  // keep one country together: easier to judge than a wild mix
  const q = shuffle(Object.values(by)).sort((a, b) => !!b[0].p - !!a[0].p).flat();
  q.length ? start(q, { mode: 'sort' }) : toast(`Everything ${name ? 'in ' + name : ''} is sorted.`);
}

let spot = null;
function country(code) {
  const c = CO[code]; if (!c) return location.hash = '#/';
  const own = D.cards.filter(x => x.c === code), t = tally(own), types = D.types.filter(([k]) => own.some(x => x.y === k));
  if (spot?.c !== code) spot = null;
  const draw = () => {
    const hits = spot ? own.filter(x => spotHit(x, spot) && st(x) < 4) : [];
    $('#spot').innerHTML = !spot ? '<p class="sm mut">Tap the map to see which metas occur at that spot.</p>' : hits.length ? `<div class="row"><p class="g"><b>${plural(hits.length, 'meta')}</b> around here</p><button class="link" data-a="clear">Clear</button></div><button class="btn pri wide" data-a="spot">Practise this area</button><div class="list">${hits.sort((a, b) => (b.q || 0) - (a.q || 0)).map(rowHTML).join('')}</div>` : '<p class="sm mut">No metas marked here. Try a nearby spot.</p>';
    const h = $('.map>div'); $('.pin', h)?.remove(); if (spot) h.insertAdjacentHTML('beforeend', `<i class="pin" style="left:${spot.x * 100}%;top:${spot.y * 100}%"></i>`);
  };
  app.innerHTML = `<section class="signhead"><div><h1>${flag(code)} ${esc(c.name)}</h1><p>${!own.length ? 'Map and quizzes for now.' : `${plural(own.length, 'meta')}: ${t[3]} known, ${t[2]} to practise, ${t[1]} not known, ${t[0]} not sorted.`}</p>
    <div class="btns"><button class="btn" data-a="prac" ${own.length ? '' : 'disabled'}>Practise</button><button class="btn alt" data-a="sort" ${t[0] ? '' : 'disabled'}>Sort new</button></div></div></section>
  <a class="btn wide" href="#/map/${code}">Real map, regions and cities quiz</a>
  ${c.lock && !unlocked ? `<p>${plural(c.lock, 'meta')} for ${esc(c.name)} are locked. <a href="#/more">Enter the access code</a></p>` : ''}
  ${c.blank && own.length ? `<section class="stack"><h2>By region</h2><div class="map tap" id="cmap"><div><img draggable="false" src="${c.blank}" width="${c.bs[0]}" height="${c.bs[1]}" alt="Map of ${esc(c.name)}"></div></div><div id="spot" class="stack"></div></section>` : ''}
  ${own.length ? `<section class="stack"><h2>By type</h2><div class="list">${types.map(([k, l]) => { const o = own.filter(x => x.y === k); return `<a href="#/browse?c=${code}&y=${k}"><span class="g"><span class="row"><span class="nm g">${esc(l)}</span><span class="sm mut">${o.length}</span></span>${bar(tally(o))}</span></a>`; }).join('')}</div></section>` : ''}
  <section class="stack"><h2>Sources</h2>${Object.entries(c.src).flatMap(([k, a]) => a.map(v => `<p><a href="${esc(v.url)}" target="_blank" rel="noopener">${esc(D.sources[k].n)}${D.sources[k].lock ? '' : `: ${esc(v.n || c.name)} guide`}</a>${v.by?.length ? `<br><span class="sm mut">By ${esc(v.by.join(', '))}</span>` : ''}</p>`)).join('')}
  ${(c.maps || []).map(m => `<p><a href="${esc(m.url)}" target="_blank" rel="noopener">Play on GeoGuessr: ${esc(m.name)}</a></p>`).join('')}</section>
  ${own.some(x => x.p) && 'caches' in window && isSecureContext ? `<button class="btn wide" data-a="off">Save photos for offline</button>` : ''}`;
  if (c.blank && own.length) draw();
  app.onclick = e => {
    const m = e.target.closest('#cmap img'), a = e.target.closest('[data-a]')?.dataset.a;
    if (m) { const r = m.getBoundingClientRect(); spot = { c: code, x: (e.clientX - r.left) / r.width, y: (e.clientY - r.top) / r.height }; draw(); }
    if (a === 'clear') { spot = null; draw(); }
    if (a === 'spot') { S.f = { ...S.f, c: [code], r: [], y: [], spot, st: [0, 1, 2] }; save(); location.hash = '#/practise'; }
    if (a === 'prac') { S.f = { ...S.f, c: [code], r: [], y: [], spot: null, st: t[1] + t[2] ? [1, 2] : [0, 1, 2] }; save(); location.hash = '#/practise'; }
    if (a === 'sort') sortNew(own, c.name);
    if (a === 'off') offline(own, e.target.closest('button'));
  };
}
async function offline(cs, b) {
  b.disabled = true; const c = await caches.open('metadeck-media'), urls = [...new Set(cs.flatMap(x => [x.p, x.pa?.[0], x.m, x.b, ...(x.pp || []).map(y => y[0])]).filter(Boolean))]; let n = 0, bad = 0;
  await Promise.all([...Array(6)].map(async (_, k) => { for (let i = k; i < urls.length; i += 6) { try { const u = urls[i].replace(/^(locked\/.*)webp$/, '$1bin'); if (!await c.match(u)) await c.add(u); } catch { bad++; } b.textContent = `Saving ${++n} of ${urls.length}`; } }));
  b.textContent = bad ? `${bad} files missing, try again` : 'Saved for offline'; b.disabled = !bad;
}

const toggle = (a, v) => a.includes(v) ? a.filter(x => x !== v) : [...a, v];
const chip = (k, v, l, on) => `<button class="chip" data-k="${k}" data-v="${v}" aria-pressed="${!!on}">${l}</button>`;
function filterHTML(f, open) {
  const base = D.cards, cs = D.countries.filter(c => f.mode === 'cards' || base.some(x => x.c === c.code && usable[f.mode](x)));
  const one = f.c.length === 1 && base.some(c => c.c === f.c[0]) && CO[f.c[0]];
  const sum = (a, m, all) => a.length ? a.length > 3 ? plural(a.length, all[1]) : a.map(m).join(', ') : all[0];
  return `<details data-d="c" ${open.has('c') ? 'open' : ''}><summary>Countries: ${esc(sum(f.c, x => CO[x].name, ['all', 'countr']).replace(/countrs?$/, 'countries'))}</summary><div><div class="chips">${chip('c', '', 'All', !f.c.length)}${cs.map(c => chip('c', c.code, `${flag(c.code)} ${esc(c.name)}`, f.c.includes(c.code))).join('')}</div></div></details>
  ${one ? `<details data-d="r" ${open.has('r') ? 'open' : ''}><summary>${esc(one.regl)}: ${esc(sum(f.r, x => one.reg.find(r => r[0] === x)?.[1] || x, ['all', 'region']))}</summary><div><div class="chips">${chip('r', '', 'All', !f.r.length)}${one.reg.filter(r => f.r.includes(r[0]) || base.some(c => c.c === one.code && (c.r?.includes(r[0]) || c.r2?.includes(r[0])))).map(r => chip('r', r[0], esc(r[1]), f.r.includes(r[0]))).join('')}</div></div></details>` : ''}
  <details data-d="y" ${open.has('y') ? 'open' : ''}><summary>Types: ${esc(sum(f.y, x => TY[x], ['all', 'type']))}</summary><div><div class="chips">${chip('y', '', 'All', !f.y.length)}${D.types.map(([k, l]) => chip('y', k, esc(l), f.y.includes(k))).join('')}</div></div></details>
  <details data-d="m" ${open.has('m') ? 'open' : ''}><summary>Usefulness and source${f.q || f.src.length ? ': set' : ''}</summary><div><div class="chips">${chip('q', 0, 'Any usefulness', !f.q)}${chip('q', 3, 'Strong and up', f.q === 3)}${chip('q', 4, 'Distinctive only', f.q === 4)}</div><p class="sm mut">Usefulness is the guide’s own rating. Most guides outside RMRG give none.</p><div class="chips">${chip('src', '', 'All sources', !f.src.length)}${Object.entries(D.sources).filter(([, l]) => !l.lock || unlocked).map(([k, l]) => chip('src', k, esc(l.n), f.src.includes(k))).join('')}</div></div></details>`;
}
function setF(f, k, v) {
  if (k === 'c' || k === 'r' || k === 'y' || k === 'src') f[k] = v ? toggle(f[k], v) : []; else if (k === 'st') f.st = toggle(f.st, +v); else if (k === 'q' || k === 'n') f[k] = +v; else f[k] = v;
  if (k === 'c') { f.spot = null; f.r = []; }
}
const openSet = () => new Set($$('details[open]', app).map(d => d.dataset.d));
const MODES = [['cards', 'Flashcards', 'See the photo, recall, check'], ['map', 'Guess on the map', 'Tap where the meta occurs'], ['photo', 'Find the photo', 'Read the meta, pick the picture'], ['country', 'Which country?', 'Photo only, four options']];
// due first, then not sorted, then the ones whose turn comes later
const queue = (cs, n) => { const k = c => isDue(c) ? 0 : st(c) ? S.r[c.id][1] - today() + 1 : .5; return shuffle([...cs]).sort((a, b) => k(a) - k(b)).slice(0, n || undefined); };
function practiseSheet(cs, name) { // exactly these cards, one tap to start
  let n = cs.length > 50 ? 20 : 0; const draw = () => { sheet.innerHTML = `<div class="pbody" style="padding-top:20px"><h2>Practise ${plural(cs.length, 'meta')}${name ? `: ${esc(name)}` : ''}</h2>${cs.length > 10 ? `<div class="chips">${[10, 20, 50, 0].filter(x => x < cs.length).map(x => chip('n', x, x || 'All', n === x)).join('')}</div>` : ''}<div class="modes">${MODES.map(([k, l, d]) => { const m = cs.filter(usable[k]).length; return `<button class="mode" data-mode="${k}" ${m ? '' : 'disabled'}><b>${l}</b><span>${m === cs.length ? d : m ? `${m} of them have what this needs` : 'Not possible with these'}</span></button>`; }).join('')}</div><button class="btn" data-close>Cancel</button></div>`; };
  draw(); sheet.onclick = e => { const m = e.target.closest('[data-mode]')?.dataset.mode, k = e.target.closest('[data-k]'); if (k) { n = +k.dataset.v; draw(); } if (m) { sheet.close(); start(queue(cs.filter(usable[m]), n), { mode: m }); } if (e.target.closest('[data-close]') || e.target === sheet) sheet.close(); };
  if (!sheet.open) sheet.showModal();
}
function practise() {
  const draw = () => {
    const open = openSet(), f = S.f, y = scrollY, all = pool(f, true), t = tally(all), n = pool(f).length;
    app.innerHTML = `<h1>Practise</h1><section class="modes">${MODES.map(([k, l, d]) => `<button class="mode" data-k="mode" data-v="${k}" aria-pressed="${f.mode === k}"><b>${l}</b><span>${d}</span></button>`).join('')}</section>
    ${f.spot ? `<div class="row"><p class="g">Only the area you tapped in <b>${esc(CO[f.spot.c].name)}</b>.</p><button class="link" data-k="spot">Whole country</button></div>` : ''}
    <section class="stack">${filterHTML(f, open)}</section>
    <section class="stack"><h2>How well you know them</h2><div class="chips">${[1, 2, 3, 0].map(s => chip('st', s, `${STATUS[s]} (${t[s]})`, f.st.includes(s))).join('')}</div></section>
    <section class="stack"><h2>Round length</h2><div class="chips">${[10, 20, 50, 0].map(x => chip('n', x, x || 'All', f.n === x)).join('')}</div>
    ${f.mode === 'cards' || f.mode === 'map' ? `<label class="check"><input type="checkbox" id="blind" ${f.blind ? 'checked' : ''} ${f.mode === 'map' ? 'disabled' : ''}>Hide the country until I check</label>` : ''}</section>
    <button class="btn pri wide go" data-start ${n ? '' : 'disabled'}>${n ? `Start (${f.n ? Math.min(f.n, n) : n} of ${n})` : 'No metas match. Change the filters.'}</button>`;
    scrollTo(0, y);
  };
  draw();
  app.onclick = e => {
    if (e.target.id === 'blind') { S.f.blind = e.target.checked; return save(); }
    const b = e.target.closest('[data-k]'); if (b) { setF(S.f, b.dataset.k, b.dataset.k === 'spot' ? null : b.dataset.v); save(); draw(); return; }
    if (e.target.closest('[data-start]')) {
      start(queue(pool(S.f), S.f.n), { mode: S.f.mode, blind: S.f.blind });
    }
  };
}

const B = { ...FDEF, st: [], text: '', max: 60 };
function browse(q) {
  if (q) { Object.assign(B, { c: [], r: [], y: [], st: [], src: [], q: 0, text: '', max: 60 }); for (const [k, v] of new URLSearchParams(q)) if (k === 'st') B.st = [+v]; else if (B[k] !== undefined) B[k] = [v]; history.replaceState(null, '', '#/browse'); }
  app.innerHTML = `<h1>Browse</h1><input type="search" id="q" placeholder="Search text, e.g. Muğla or bollard" aria-label="Search metas" value="${esc(B.text)}"><section class="stack" id="fl"></section><section class="stack" id="res"></section>`;
  const found = () => { const w = norm(B.text).split(/\s+/).filter(Boolean); return D.cards.filter(c => (!B.c.length || B.c.includes(c.c)) && inReg(B, c) && (!B.y.length || B.y.includes(c.y)) && (!B.src.length || B.src.includes(c.s)) && (!B.q || (c.q || 0) >= B.q) && (B.st.length ? B.st.includes(st(c)) : st(c) < 4) && (!w.length || (c._n ||= norm(`${c.t} ${CO[c.c].name} ${TY[c.y]} ${c.x.replace(/<[^>]+>/g, '')}`), w.every(x => c._n.includes(x))))); };
  const filters = () => { const o = openSet(); $('#fl').innerHTML = `<div class="chips">${[1, 2, 3, 0, 4].map(s => chip('st', s, STATUS[s], B.st.includes(s))).join('')}</div>${filterHTML(B, o)}`; };
  const list = () => {
    const r = found();
    $('#res').innerHTML = `<div class="row"><p class="g"><b>${plural(r.length, 'meta')}</b></p>${r.length ? '<button class="link" data-a="bulk">Set all to…</button>' : ''}</div>${r.length ? `<div class="list">${r.slice(0, B.max).map(rowHTML).join('')}</div>` : '<p class="empty">Nothing found. Try fewer filters.</p>'}${r.length > B.max ? '<button class="btn wide" data-a="more">Show more</button>' : ''}${r.length ? `<button class="btn pri wide go" data-a="these">Practise ${r.length === 1 ? 'this meta' : `these ${plural(r.length, 'meta')}`}</button>` : ''}`;
  };
  filters(); list(); onRate = list;
  $('#q').oninput = e => { B.text = e.target.value; B.max = 60; list(); };
  app.onclick = e => {
    const b = e.target.closest('[data-k]'), a = e.target.closest('[data-a]')?.dataset.a;
    if (b) { setF(B, b.dataset.k, b.dataset.v); B.max = 60; filters(); list(); }
    if (a === 'these') practiseSheet(found(), [B.y.length === 1 && TY[B.y[0]], B.c.length === 1 && CO[B.c[0]].name].filter(Boolean).join(', '));
    if (a === 'more') { B.max += 100; list(); }
    if (a === 'bulk') {
      const r = found();
      sheet.innerHTML = `<div class="pbody" style="padding-top:20px"><h2>Set ${plural(r.length, 'meta')} to</h2><p class="mut sm">This replaces how these metas are sorted now.</p>${rateHTML(-1)}<button class="btn" data-close>Cancel</button></div>`;
      sheet.onclick = ev => { const s = ev.target.closest('[data-rate]')?.dataset.rate; if (s) { const old = JSON.stringify(S.r); for (const c of r) { S.r[c.id] = [+s, today() + (+s === 1 ? 0 : STEP[s][Math.random() * 3 | 0]), 0, Date.now()]; } save(); list(); toast(`${plural(r.length, 'meta')} set to “${STATUS[s]}”.`, 'Undo', () => { S.r = JSON.parse(old); save(); list(); }); } if (s || ev.target.closest('[data-close]') || ev.target === sheet) sheet.close(); };
      sheet.showModal();
    }
  };
}
let onRate = null;
function openCard(c) {
  const draw = () => { sheet.innerHTML = `<div class="ptop"><span class="g"></span><button class="ico" data-close aria-label="Close">×</button></div><div class="pbody">${back(c)}</div><div class="pbtn">${rateHTML(st(c))}</div>`; };
  draw(); sheet.onclick = e => {
    const s = e.target.closest('[data-rate]')?.dataset.rate;
    if (s) rate(c, +s); if (e.target.closest('[data-hide]')) hide(c);
    if (s || e.target.closest('[data-hide]')) onRate?.();
    if (s || e.target.closest('[data-close],[data-hide]') || e.target === sheet) sheet.close();
  };
  sheet.showModal(); $('.pbody', sheet).scrollTop = 0;
}
const hide = c => { if (st(c) === 4) delete S.r[c.id]; else S.r[c.id] = [4, 0, 0, Date.now()]; save(); };

function more() {
  const n = Object.keys(S.r).length, any = n || Object.keys(S.geo).length;
  app.innerHTML = `<h1>More</h1>
  <section class="stack"><h2>Your progress</h2><p>${plural(n, 'meta')} sorted. Progress is stored on this device only. To move it to another device, save a file here and load it there. Newer entries win.</p><button class="btn" data-a="exp" ${any ? '' : 'disabled'}>Save progress file</button><label class="btn" tabindex="0">Load progress file<input type="file" accept=".json,application/json" hidden id="imp"></label></section>
  <section class="stack"><h2>How practice works</h2><p>“Don’t know” comes back within the round and again the next day. “Practise” returns after 2 days, then in growing steps. “Know it” returns after a month as a check. In the quizzes, a wrong answer suggests a lower level, but you always decide.</p></section>
  ${D.locked ? `<section class="stack"><h2>Locked guides</h2>${unlocked ? '<p>Unlocked on this device.</p>' : `<p>${D.locked} metas come from documents whose authors have not released them for republishing. They are encrypted here and open with an access code.</p><form class="row" id="lock"><input type="search" class="g" name="k" placeholder="Access code" aria-label="Access code" autocapitalize="none" autocomplete="off" spellcheck="false"><button class="btn pri">Unlock</button></form>`}</section>` : ''}
  <section class="stack"><h2>Sources and licence</h2><p><a href="https://rmrg.me/" target="_blank" rel="noopener">RMRG</a> (Real Meta Research Group): ${D.cards.filter(c => c.s === 'rmrg').length} metas with photos and maps, © its contributors, who are named on each country page.</p><p><a href="https://www.plonkit.net/guide" target="_blank" rel="noopener">Plonk It</a>: ${D.cards.filter(c => c.s === 'plonkit').length} metas from ${D.countries.filter(c => c.src.plonkit).map(c => esc(c.name)).join(' and ')}, © Plonk It.</p>
  <p>Both publish under <a href="https://creativecommons.org/licenses/by-nc-sa/4.0/" target="_blank" rel="noopener">CC BY-NC-SA 4.0</a>, and their part of this collection is shared under the same licence. The wording is theirs. Changed here: metas are split into cards and sorted into types, maps are cropped, and empty maps and lists of regions are derived from them. Street View images © Google.</p>
  ${Object.values(D.sources).filter(x => x.lock).map(x => `<p><a href="${esc(x.u)}" target="_blank" rel="noopener">${esc(x.n)}</a> by ${esc(x.by)}. All rights with the author.</p>`).join('')}
  <p>Map data: tiles © Esri and its data suppliers; borders from Natural Earth (public domain) and <a href="https://www.geoboundaries.org/" target="_blank" rel="noopener">geoBoundaries</a> (CC BY 4.0); cities from <a href="https://www.geonames.org/" target="_blank" rel="noopener">GeoNames</a> (CC BY 4.0), ranked by approximate population. Maps by <a href="https://leafletjs.com/" target="_blank" rel="noopener">Leaflet</a>.</p><p>Not affiliated with GeoGuessr, Plonk It, RMRG or the authors of the documents.</p></section>
  <button class="btn" id="install" hidden>Install as app</button>`;
  $('#install').hidden = !installer; $('#install').onclick = () => installer?.prompt();
  app.onclick = e => {
    if (e.target.closest('[data-a=exp]')) { const a = document.createElement('a'); a.href = URL.createObjectURL(new Blob([JSON.stringify({ app: 'metadeck', r: S.r, days: S.days, geo: S.geo })], { type: 'application/json' })); a.download = `metadeck-${new Date().toISOString().slice(0, 10)}.json`; a.click(); setTimeout(() => URL.revokeObjectURL(a.href), 5e3); }
  };
  if ($('#lock')) $('#lock').onsubmit = async e => { e.preventDefault(); const b = $('#lock button'); b.disabled = true; if (await unlock(e.target.k.value)) { more(); toast(`${D.locked} metas unlocked.`); } else { b.disabled = false; toast('That code does not work.'); } };
  $('#imp').onchange = async e => {
    try {
      const o = JSON.parse(await e.target.files[0].text()); if (o.app !== 'metadeck') throw 0; let k = 0;
      for (const [i, v] of Object.entries(o.r)) if (Array.isArray(v) && v.length === 4 && v.every(Number.isFinite) && v[0] >= 1 && v[0] <= 4 && (!S.r[i] || S.r[i][3] < v[3])) { S.r[i] = v; k++; }
      for (const [d, v] of Object.entries(o.days || {})) S.days[d] = Math.max(S.days[d] || 0, +v || 0);
      for (const [i, v] of Object.entries(o.geo || {})) if (Array.isArray(v) && v.length === 2 && v.every(Number.isFinite) && (!S.geo[i] || S.geo[i][1] < v[1])) { S.geo[i] = v; k++; }
      save(); more(); toast(`${k} entries loaded.`);
    } catch { toast('That is not a MetaDeck progress file.'); }
  };
}

/* ---------- play ---------- */
let P = null;
function start(q, o) { P = { q: [...q], i: 0, again: {}, hist: [], res: [0, 0, 0, 0], total: q.length, ...o }; if (location.hash === '#/play') play(); else location.hash = '#/play'; }
const near = (c, n) => { // wrong options: same country and type first
  const o = shuffle(D.cards.filter(x => x.p && x.id !== c.id && x.c === c.c && st(x) < 4)), a = o.filter(x => x.y === c.y && x.sec !== c.sec), b = o.filter(x => x.y === c.y && x.sec === c.sec);
  return [...b.slice(0, 1), ...a, ...b.slice(1), ...o.filter(x => x.y !== c.y)].slice(0, n);
};
const violet = (d, i) => d[i + 3] > 110 && d[i + 2] > 165 && d[i + 2] - d[i + 1] > 55 && d[i] - d[i + 1] > 22 && d[i + 2] >= d[i];
async function score(c, pin) { // distance from the tap to the nearest marked area, as a share of the map's longer side
  const im = new Image(); im.src = c.m; await im.decode();
  const k = 300 / Math.max(im.width, im.height), w = Math.round(im.width * k), h = Math.round(im.height * k), v = document.createElement('canvas'); v.width = w; v.height = h;
  const x = v.getContext('2d', { willReadFrequently: true }); x.drawImage(im, 0, 0, w, h); const d = x.getImageData(0, 0, w, h).data;
  let best = 1e9, dark = 1e9; for (let j = 0; j < h; j++) for (let i = 0; i < w; i++) { const p = (j * w + i) * 4; if (violet(d, p)) { const r = Math.hypot(i - pin.x * w, j - pin.y * h); if (r < best) best = r; if (d[p + 1] < 75 && r < dark) dark = r; } }
  const T = 5; if (dark <= T || (dark > 1e8 && best <= T)) return ['ok', 'Spot on.']; if (best <= T) return ['ok', 'Right. It is less common here than in the dark area.'];
  return best < 24 ? ['mid', 'Close, just outside the area.'] : ['no', 'Not there.'];
}
function play() {
  if (!P) return location.hash = '#/';
  document.body.classList.add('play'); const c = P.q[P.i]; if (!c) return finish();
  let shown = false, pin = null, sug = null, done = false; const m = P.mode, blind = P.blind && m === 'cards' || m === 'country';
  const opts = m === 'photo' ? shuffle([c, ...near(c, 3)]) : m === 'country' ? (() => { const own = CO[c.c], o = shuffle(D.countries.filter(x => x.code !== c.c && D.cards.some(y => y.c === x.code && y.p))).sort((a, b) => (b.cont === own.cont) - (a.cont === own.cont)); return shuffle([own, ...o.slice(0, 3)]); })() : [];
  app.innerHTML = `<div class="ptop"><button class="ico" data-a="quit" aria-label="End round">×</button><div class="g"><div class="bar"><i class="b3" style="width:${P.i / P.q.length * 100}%;background:var(--vt)"></i></div></div><span class="sm mut">${P.i + 1} / ${P.q.length}</span><button class="txt" data-a="undo" ${P.hist.length ? '' : 'disabled'}>Undo</button></div><div class="pbody"></div><div class="pbtn"></div>`;
  const body = $('.pbody'), foot = $('.pbtn');
  const front = () => {
    if (m === 'photo') { body.innerHTML = `${tagline(c)}<h2>Which photo shows this?</h2>${text(c)}<div class="opts ph">${opts.map((o, i) => `<button data-o="${i}" aria-label="Photo ${i + 1}"><img src="${o.p}" alt=""></button>`).join('')}</div>`; foot.hidden = true; return; }
    if (m === 'country') { body.innerHTML = `${media(c)}<h2>Which country is this?</h2><div class="opts">${opts.map((o, i) => `<button class="btn" data-o="${i}">${flag(o.code)} ${esc(o.name)}</button>`).join('')}</div>`; foot.hidden = true; return; }
    if (m === 'map') { body.innerHTML = `<div class="small">${media(c)}</div>${tagline(c)}<h2>Where does this occur? Tap the map.</h2>${mapHTML(c, true)}`; foot.innerHTML = '<button class="btn pri wide" data-a="check" disabled>Check</button>'; return; }
    const cl = c.p ? '' : cloze(c);
    body.innerHTML = `${media(c)}${tagline(c, blind)}${c.p ? `<h2>What does this tell you?</h2>` : cl ? `<h2>Fill the gaps</h2>${cl}` : `<h2>What do you know about this?</h2><p>${esc(c.sec)}</p>`}${c.p && cloze(c) ? '<div id="hint"><button class="link" data-a="hint">Show a hint</button></div>' : ''}${!c.p && c.g ? `<p><a href="${esc(c.g)}" target="_blank" rel="noopener">Look at it in Street View</a></p>` : ''}`;
    foot.innerHTML = `<button class="btn pri wide" data-a="show" ${m === 'sort' ? 'style="margin-bottom:8px;background:var(--card);color:var(--ink);border-color:var(--line)"' : ''}>Show answer</button>${m === 'sort' ? rateHTML(0) : ''}`;
  };
  const reveal = (verdict) => {
    shown = true; foot.hidden = false; const cur = st(c);
    if (verdict) { sug = verdict[0] === 'no' ? (cur === 3 ? 2 : cur || 1) : cur || 2; }
    const v = verdict ? `<div class="verdict ${verdict[0]}" role="status">${verdict[1]}</div>` : '';
    if (m === 'photo' || m === 'country') { $('.verdict', body)?.remove(); const k = document.createElement('div'); k.className = 'stack'; k.innerHTML = v + back(c, { noPhoto: true }); (m === 'photo' ? $('.txtc', body) : $('h2', body)).remove(); $('h2', body)?.remove(); $('.tagline', body)?.remove(); body.append(k); if (m === 'photo') { $$('.opts button', body).forEach(b => b.disabled = true); } }
    else body.innerHTML = m === 'map' ? v + mapHTML(c, false, pin) + drawn(c) + back(c, { noMap: true }) : back(c);
    if (!(m === 'photo' || m === 'country')) body.scrollTop = 0;
    foot.innerHTML = rateHTML(cur, sug);
  };
  const next = s => {
    if (done) return; done = true;
    P.hist.push({ i: P.i, id: c.id, old: S.r[c.id] && [...S.r[c.id]], len: P.q.length, s, d: S.days[today()] || 0 }); if (P.hist.length > 50) P.hist.shift();
    if (s === 4) { S.r[c.id] = [4, 0, 0, Date.now()]; save(); } else { rate(c, s); P.res[s]++; }
    if (s === 1 && m !== 'sort' && (P.again[c.id] = (P.again[c.id] || 0) + 1) < 3) P.q.splice(Math.min(P.q.length, P.i + 6), 0, c);
    P.i++; play();
  };
  front();
  for (const o of P.q.slice(P.i + 1, P.i + 4)) for (const u of [o.p, m === 'map' && o.b, o.m]) if (u) new Image().src = u;
  app.onclick = async e => {
    const a = e.target.closest('[data-a]')?.dataset.a, r = e.target.closest('[data-rate]')?.dataset.rate, o = e.target.closest('[data-o]')?.dataset.o;
    if (a === 'quit') return P.res.some(Boolean) ? finish() : leave();
    if (a === 'undo') { const h = P.hist.pop(); if (h) { if (h.old) S.r[h.id] = h.old; else delete S.r[h.id]; S.days[today()] = h.d; save(); if (h.s < 4) P.res[h.s]--; if (h.len < P.q.length) { P.q.splice(P.q.findIndex((x, i) => i > h.i && x.id === h.id), 1); P.again[h.id]--; } P.i = h.i; play(); } return; }
    if (r) return next(+r);
    if (e.target.closest('[data-hide]')) return next(4);
    if (a === 'show') reveal();
    if (a === 'hint') $('#hint').innerHTML = cloze(c);
    if (o !== undefined && !shown) { const right = opts.findIndex(x => m === 'photo' ? x.id === c.id : x.code === c.c), ok = +o === right; $$('[data-o]', body).forEach((b, i) => { b.classList.add(i === right ? 'ok' : i === +o ? 'bad' : 'dim'); b.disabled = true; }); reveal(ok ? ['ok', 'Correct.'] : ['no', m === 'photo' ? 'Not that one. The right photo is outlined in green.' : `No, this is ${esc(CO[c.c].name)}.`]); }
    const im = !shown && m === 'map' && e.target.closest('.map img');
    if (im) { const b = im.getBoundingClientRect(); pin = { x: (e.clientX - b.left) / b.width, y: (e.clientY - b.top) / b.height }; $('.pin', body)?.remove(); im.parentElement.insertAdjacentHTML('beforeend', `<i class="pin" style="left:${pin.x * 100}%;top:${pin.y * 100}%"></i>`); $('[data-a=check]').disabled = false; }
    if (a === 'check' && pin) { e.target.disabled = true; try { const v = await score(c, pin); if (P?.q[P.i] === c) reveal(v); } catch { e.target.disabled = false; toast('The map could not be loaded. Check your connection.'); } }
  };
  // swipe: right = know it, left = don't know (sorting any time, flashcards after the answer)
  let s0 = null; const can = () => m === 'sort' || (m === 'cards' && shown);
  body.onpointerdown = e => { s0 = e.pointerType !== 'mouse' && e.isPrimary && can() ? { x: e.clientX, y: e.clientY, t: Date.now() } : null; };
  body.onpointermove = e => { if (!s0 || !e.isPrimary) return; const dx = e.clientX - s0.x; if (Math.abs(dx) > 14 && Math.abs(dx) > 1.5 * Math.abs(e.clientY - s0.y)) { body.style.transform = `translateX(${dx * .6}px)`; body.style.background = dx > 60 ? 'var(--s3b)' : dx < -60 ? 'var(--s1b)' : ''; s0.m = 1; } };
  const end = e => { if (!s0) return; const dx = e.clientX - s0.x, dy = e.clientY - s0.y, mv = s0.m; s0 = null; body.style.transform = body.style.background = ''; if (mv && e.type === 'pointerup' && Math.abs(dx) > 90 && Math.abs(dx) > 1.5 * Math.abs(dy)) { swallow = Date.now(); next(dx > 0 ? 3 : 1); } else if (mv) swallow = Date.now(); };
  body.onpointerup = end; body.onpointercancel = end;
  keys = e => { if (e.key === ' ' || e.key === 'Enter') { const b = $('[data-a=show],[data-a=check]'); if (b && !b.disabled && e.target.tagName !== 'BUTTON') { e.preventDefault(); b.click(); } } if (/^[123]$/.test(e.key) && $('[data-rate]')) next(+e.key); };
}
let swallow = 0, keys = null;
addEventListener('click', e => { if (Date.now() - swallow < 80) { e.stopPropagation(); e.preventDefault(); } }, true);
addEventListener('keydown', e => { if (!sheet.open && !zoom.open && !mapdlg.open && document.body.classList.contains('play')) keys?.(e); });
const leave = () => { P = null; history.length > 1 ? history.back() : location.hash = '#/'; };
function finish() {
  const r = P.res, n = r[1] + r[2] + r[3], left = P.mode === 'sort' ? P.q.length - P.i : 0; keys = null; const weak = [...new Set(P.q.slice(0, P.i))].filter(c => st(c) === 1);
  app.innerHTML = `<div class="pbody" style="padding-top:calc(32px + env(safe-area-inset-top));gap:20px"><h1>${P.mode === 'sort' ? `${plural(n, 'meta')} sorted` : `${plural(n, 'answer')} done`}</h1>
  <div class="counts" style="grid-template-columns:repeat(3,1fr)">${[1, 2, 3].map(s => `<a><b class="t${s}">${r[s]}</b>${STATUS[s]}</a>`).join('')}</div>${left ? `<p>${plural(left, 'meta')} left to sort here.</p>` : ''}${weak.length ? `<h2>Still not known</h2><div class="list">${weak.map(rowHTML).join('')}</div>` : ''}</div>
  <div class="pbtn stack">${left ? '<button class="btn wide" data-a="on">Keep sorting</button>' : ''}<button class="btn pri wide" data-a="end">Done</button></div>`;
  app.onclick = e => { const a = e.target.closest('[data-a]')?.dataset.a; if (a === 'on') play(); if (a === 'end') leave(); };
}

/* ---------- locked guides ---------- */
let unlocked = false, lockKey = null;
const idb = fn => new Promise((ok, no) => { const o = indexedDB.open('metadeck', 1); o.onupgradeneeded = () => o.result.createObjectStore('k'); o.onerror = () => no(o.error); o.onsuccess = () => { const t = o.result.transaction('k', 'readwrite'), q = fn(t.objectStore('k')); t.oncomplete = () => { ok(q.result); o.result.close(); }; t.onerror = () => no(t.error); }; });
const openBin = async (u, key) => { const r = await fetch(u); if (!r.ok) throw new Error(u); const b = await r.arrayBuffer(); return crypto.subtle.decrypt({ name: 'AES-GCM', iv: b.slice(0, 12) }, key, b.slice(12)); };
async function addLocked(key) {
  const cs = JSON.parse(new TextDecoder().decode(await openBin('locked/cards.bin', key)));
  if (!unlocked) for (const c of cs) { D.cards.push(c); BY[c.id] = c; } unlocked = true; lockKey = key;
}
async function unlock(code) {
  try {
    const m = await (await fetch('locked/meta.json')).json(), pw = await crypto.subtle.importKey('raw', new TextEncoder().encode(code.trim().toLowerCase()), 'PBKDF2', false, ['deriveKey']);
    const key = await crypto.subtle.deriveKey({ name: 'PBKDF2', hash: 'SHA-256', salt: Uint8Array.from(m.salt.match(/../g), x => parseInt(x, 16)), iterations: m.iter }, pw, { name: 'AES-GCM', length: 256 }, false, ['decrypt']);
    await addLocked(key); await idb(s => s.put(key, 'key')).catch(() => { }); return true;
  } catch { return false; }
}
// Pictures are decrypted by the service worker. Without one (first visit, private window) the page does it.
const blobs = {};
addEventListener('error', async e => { const i = e.target, u = i.tagName === 'IMG' && i.getAttribute('src'); if (!u || !/^locked\//.test(u) || !lockKey) return; try { i.src = await (blobs[u] ||= openBin(u.replace(/webp$/, 'bin'), lockKey).then(b => URL.createObjectURL(new Blob([b], { type: 'image/webp' })))); } catch { delete blobs[u]; } }, true);

/* ---------- real map ---------- */
let unmap = null, undlg = null;
function mapPage(code) { if (!CO[code]) return location.hash = '#/'; document.body.classList.add('play', 'mapon'); app.innerHTML = '<div class="mapv"></div>'; unmap = mountMap(app.firstChild, code, { back: () => { history.length > 1 && fromApp ? history.back() : location.hash = '#/c/' + code; } }); }
function openMap(c) { mapdlg.innerHTML = '<div class="mapv"></div>'; mapdlg.showModal(); undlg = mountMap(mapdlg.firstChild, c.c, { card: c, back: () => mapdlg.close() }); }
mapdlg.onclose = () => { undlg?.(); undlg = null; };
let fromApp = false;

/* ---------- plumbing ---------- */
let tt; function toast(t, act, fn) { const b = $('#toast'); b.textContent = t; if (act) { const k = document.createElement('button'); k.textContent = act; k.onclick = () => { b.hidden = true; fn(); }; b.append(k); } b.hidden = false; clearTimeout(tt); tt = setTimeout(() => b.hidden = true, act ? 9e3 : 3500); }
document.addEventListener('click', e => {
  const z = e.target.closest('[data-zoom]'); if (z) { zoom.className = ''; zoom.innerHTML = `<img src="${z.dataset.zoom}" alt="Enlarged photo, tap to zoom"><button aria-label="Close">×</button>`; zoom.showModal(); }
  const mp = e.target.closest('[data-map]'); if (mp) openMap(BY[mp.dataset.map]);
  const o = e.target.closest('[data-open]'); if (o) openCard(BY[o.dataset.open]);
});
zoom.onclick = e => { if (e.target.tagName === 'IMG') { const big = zoom.classList.toggle('big'); if (big) zoom.scrollTo((zoom.scrollWidth - innerWidth) * (e.clientX / innerWidth), 0); } else zoom.close(); };
function route() {
  const [path, q] = location.hash.slice(1).split('?'), p = path.split('/'); onRate = null; app.onclick = null; if (sheet.open) sheet.close(); if (zoom.open) zoom.close(); if (mapdlg.open) mapdlg.close(); unmap?.(); unmap = null; document.body.classList.remove('mapon');
  const v = p[1] || ''; if (v !== 'play') { document.body.classList.remove('play'); keys = null; }
  $$('#nav a').forEach(a => a.classList.toggle('on', a.getAttribute('href') === '#/' + (v === 'c' || v === 'map' ? '' : v)));
  if (v === 'play') play(); else if (v === 'map') mapPage(p[2]); else if (v === 'c') { country(p[2]); onRate = () => { const y = scrollY; country(p[2]); scrollTo(0, y); }; } else ({ practise, more })[v] ? ({ practise, more })[v]() : v === 'browse' ? browse(q) : home();
  if (v !== 'play') scrollTo(0, 0);
}
let installer = null; addEventListener('beforeinstallprompt', e => { e.preventDefault(); installer = e; const b = $('#install'); if (b) b.hidden = false; });
(async () => {
  try { D = await (await fetch('data/cards.json')).json(); } catch { app.innerHTML = '<p class="empty">The metas could not be loaded. Check your connection and reload.</p>'; return; }
  for (const c of D.cards) BY[c.id] = c; for (const c of D.countries) CO[c.code] = c; TY = Object.fromEntries(D.types);
  S.f.c = S.f.c.filter(c => CO[c]); S.f.r ||= [];
  try { const k = await idb(s => s.get('key')); if (k) await addLocked(k); } catch { }
  const code = location.hash.match(/^#key=(.+)/); if (code) { const ok = unlocked || await unlock(decodeURIComponent(code[1])); history.replaceState(null, '', '#/'); toast(ok ? `${D.locked} metas unlocked.` : 'That code does not work.'); }
  addEventListener('hashchange', () => { fromApp = true; const k = location.hash.match(/^#key=(.+)/); if (k) return unlock(decodeURIComponent(k[1])).then(ok => { toast(ok ? `${D.locked} metas unlocked.` : 'That code does not work.'); location.replace('#/'); }); route(); }); route();
  navigator.storage?.persist?.();
  if ('serviceWorker' in navigator && isSecureContext) { const had = navigator.serviceWorker.controller; navigator.serviceWorker.register('sw.js').catch(() => { }); navigator.serviceWorker.addEventListener('controllerchange', () => { if (had) toast('New version ready.', 'Reload', () => location.reload()); }); }
})();
