'use strict';
/* Real country map (Leaflet + Esri tiles): layers, subdivisions, area of a meta, subdivision and city quizzes.
   mountMap(el, code, {card, back}) -> remove(). Uses helpers of app.js. Progress: S.geo['RO/main/cluj'] = [right in a row, changed at]. */
const need = src => (need[src] ||= new Promise((ok, no) => { const e = document.createElement(/css$/.test(src) ? 'link' : 'script'); if (/css$/.test(src)) { e.rel = 'stylesheet'; e.href = src; } else e.src = src; e.onload = ok; e.onerror = () => { delete need[src]; no(new Error(src)); }; document.head.append(e); }));
const geoOf = code => (geoOf[code] ||= fetch(`geo/${code}.json`).then(r => { if (!r.ok) throw 0; return r.json(); }).catch(e => { delete geoOf[code]; throw e; }));
const ESRI = 'https://server.arcgisonline.com/ArcGIS/rest/services/';
const LAYERS = { map: ['Map', 'World_Street_Map', 'Canvas/World_Light_Gray_Base', 16], ter: ['Terrain', 'World_Topo_Map', 'World_Shaded_Relief', 13], sat: ['Satellite', 'World_Imagery', 'World_Imagery', 18] };
const geoKnown = k => (S.geo[k]?.[0] || 0) > 1;

function mountMap(el, code, { card, back }) {
  const C = CO[code]; let map, dead = false, timer = 0, G, polys, areaBox = null, quiz = null, sel = null, tile, labels, mark = {};
  const cfg = S.map ||= { l: 'map', names: true, cities: false, dots: true };
  el.innerHTML = `<div class="mtop"><button class="ico" data-m="back" aria-label="Close map">×</button><b class="g">${esc(card ? card.t || C.name : C.name)}</b><div class="seg" role="group" aria-label="Map layer">${Object.entries(LAYERS).map(([k, l]) => `<button data-l="${k}">${l[0]}</button>`).join('')}</div></div><div class="mbox"></div><div class="mpan" aria-live="polite"><p class="mut">Loading map…</p></div>`;
  const pan = $('.mpan', el);
  const base = () => {
    const [, full, plain, mz] = LAYERS[cfg.l], q = !!quiz; $$('[data-l]', el).forEach(b => b.setAttribute('aria-pressed', b.dataset.l === cfg.l)); tile?.remove();
    const t = (s, o) => L.tileLayer(`${ESRI}${s}/MapServer/tile/{z}/{y}/{x}`, { maxZoom: 18, ...o });
    tile = L.layerGroup([t(q ? plain : full, { maxNativeZoom: q ? mz : 18, attribution: 'Tiles © <a href="https://www.esri.com" target="_blank" rel="noopener">Esri</a>' })]);
    if (cfg.l === 'sat' && !q) tile.addLayer(t('Reference/World_Boundaries_and_Places', { maxNativeZoom: 18 }));
    tile.addTo(map);
  };
  const levels = { };
  const line = () => cfg.l === 'sat' ? '#fff' : '#3c2a55';
  const COL = { ok: '#1c7f50', bad: '#c5352b', ask: '#8f10f6', core: '#8f10f6', also: '#b07cff', sel: '#ff8a00' };
  const paint = () => polys.setStyle(f => { const m = mark[f.properties.id]; return { color: m && m !== 'also' && m !== 'core' ? COL[m] : line(), weight: m === 'sel' || m === 'ask' || m === 'ok' || m === 'bad' ? 3 : 1.2, opacity: .9, fillColor: COL[m] || '#fff', fillOpacity: m ? (m === 'sel' ? .15 : m === 'also' ? .4 : .5) : 0 }; });
  const setLevel = k => { polys?.remove(); polys = levels[k] ||= L.geoJSON(G.levels.find(l => l.k === k).geo, { interactive: false }); polys.addTo(map); paint(); };
  // region names: as many as fit without touching
  const names = () => {
    labels.clearLayers();
    if (!quiz && cfg.names) {
      const used = []; const fs = G.levels[0].geo.features.map(f => ({ f, a: layerOf(f.properties.id).getBounds() })).sort((a, b) => area(b.a) - area(a.a));
      for (const { f } of fs) { const p = map.latLngToContainerPoint(f.properties.p), w = f.properties.n.length * 3.4 + 4, h = 9; if (used.some(u => Math.abs(u.x - p.x) < u.w + w && Math.abs(u.y - p.y) < 2 * h)) continue; used.push({ x: p.x, y: p.y, w }); labels.addLayer(L.marker(f.properties.p, { interactive: false, keyboard: false, icon: L.divIcon({ className: 'rname', html: `<span>${esc(f.properties.n)}</span>`, iconSize: [0, 0] }) })); }
    }
    if (!quiz && cfg.cities) G.cities.forEach((c, i) => labels.addLayer(dot(c, '#ff5a1f').bindTooltip(`${i + 1}. ${esc(c.n)}`, { permanent: true, direction: 'auto', offset: [6, 0], className: 'cname' })));
  };
  const area = b => (b.getNorth() - b.getSouth()) * (b.getEast() - b.getWest());
  const layerOf = id => polys.getLayers().find(l => l.feature.properties.id === id);
  const dot = (c, col, r = 7) => L.circleMarker(c.p, { radius: r, color: '#fff', weight: 2, fillColor: col, fillOpacity: 1, interactive: false });
  const inside = (f, x, y) => { let n = false; const g = f.geometry; for (const p of g.type === 'Polygon' ? [g.coordinates] : g.coordinates) for (const r of p) for (let i = 0, j = r.length - 1; i < r.length; j = i++) if ((r[i][1] > y) !== (r[j][1] > y) && x < (r[j][0] - r[i][0]) * (y - r[i][1]) / (r[j][1] - r[i][1]) + r[i][0]) n = !n; return n; };
  const at = ll => polys.toGeoJSON().features.find(f => inside(f, ll.lng, ll.lat));
  const px = id => { const b = layerOf(id).getBounds(), a = map.latLngToContainerPoint(b.getNorthWest()), c = map.latLngToContainerPoint(b.getSouthEast()); return Math.min(c.x - a.x, c.y - a.y); };
  const near = (f, pt, lim) => { const g = f.geometry; for (const p of g.type === 'Polygon' ? [g.coordinates] : g.coordinates) { const q = p[0].map(c => map.latLngToContainerPoint([c[1], c[0]])); for (let i = 1; i < q.length; i++) if (L.LineUtil.pointToSegmentDistance(pt, q[i - 1], q[i]) < lim) return true; } return false; };
  const whole = anim => map.fitBounds(C.view, { padding: [6, 6], animate: !!anim });

  /* ---- explore ---- */
  const kinds = () => [...G.levels.map(l => ({ kind: l.k, label: l.label, n: l.geo.features.length, keys: l.geo.features.map(f => `${code}/${l.k}/${f.properties.id}`) })), { kind: 'city', label: '10 largest cities', n: G.cities.length, keys: G.cities.map(c => `${code}/city/${c.n}`) }];
  const chips = () => `<div class="chips"><button class="chip" data-m="names" aria-pressed="${cfg.names}">Names</button>${card ? '' : `<button class="chip" data-m="cities" aria-pressed="${cfg.cities}">10 largest cities</button>`}${areaBox ? '<button class="chip" data-m="zoom">Zoom to the area</button>' : ''}</div>`;
  const regionCards = id => D.cards.filter(c => c.c === code && st(c) < 4 && (c.r?.includes(id) || c.r2?.includes(id)));
  function explore() {
    quiz = null; clearTimeout(timer); mark = {}; setLevel('main'); if (card && !areaImg) { for (const i of card.r2 || []) mark[i] = 'also'; for (const i of card.r || []) mark[i] = 'core'; } if (sel) mark[sel.id] = 'sel';
    dots.clearLayers(); base(); paint(); names();
    if (card) {
      const a = areaImg || card.r || card.r2;
      pan.innerHTML = `${sel ? `<p><b>${esc(sel.n)}</b></p>` : ''}${a ? `<p class="legend"><i style="background:${COL.core}"></i>This meta<i style="background:${COL.also};margin-left:12px"></i>Also here</p>` : '<p class="mut sm">The guide gives no region for this meta.</p>'}${chips()}`;
    } else {
      const own = sel && regionCards(sel.id);
      pan.innerHTML = (sel ? `<div class="row"><p class="g"><b>${esc(sel.n)}</b><br><span class="mut sm">${own.length ? plural(own.length, 'meta') : D.cards.some(c => c.c === code) ? 'No metas here' : ''}</span></p>${own.length ? '<button class="btn" data-m="list">Show</button><button class="btn pri" data-m="prac">Practise</button>' : ''}</div>` : '<p class="mut sm">Tap the map to name a region and see its metas.</p>') + chips()
        + kinds().map(k => { const n = k.keys.filter(geoKnown).length; return `<div class="qrow"><p><b>${esc(k.label)}</b><br><span class="mut sm">${n} of ${k.n} known</span></p><button class="btn" data-q="${k.kind}" data-d="find">Find it</button><button class="btn" data-q="${k.kind}" data-d="name">Name it</button></div>`; }).join('');
    }
  }

  /* ---- quiz ---- */
  function begin(kind, dir) {
    const city = kind === 'city', lab = city ? '' : G.levels.find(l => l.k === kind).label;
    const all = city ? G.cities.map(c => ({ id: c.n, n: c.n, p: c.p })) : G.levels.find(l => l.k === kind).geo.features.map(f => ({ id: f.properties.id, n: f.properties.n, p: f.properties.p, f }));
    for (const a of all) a.key = `${code}/${kind}/${a.id}`;
    const q = shuffle([...all]).sort((a, b) => (S.geo[a.key]?.[0] || 0) - (S.geo[b.key]?.[0] || 0)).slice(0, 20);
    sel = null; quiz = { kind, dir, city, lab, all, q, i: 0, n: q.length, right: 0, miss: [] }; mark = {}; setLevel(city ? 'main' : kind); base(); names(); whole(); ask();
  }
  function ask() {
    const Q = quiz, t = Q.q[Q.i]; Q.open = false; mark = {}; dots.clearLayers(); clearTimeout(timer);
    if (!t) return done();
    if (Q.dir === 'find') {
      if (Q.city && cfg.dots) Q.all.forEach(c => dots.addLayer(dot(c, '#ff5a1f', 8)));
      if (Q.moved) whole(true); Q.moved = false;
    } else if (Q.city) dots.addLayer(dot(t, COL.ask, 11));
    else { mark[t.id] = 'ask'; whole(); if (px(t.id) < 22) map.fitBounds(layerOf(t.id).getBounds().pad(4), { animate: false }); }
    if (Q.dir === 'name') { const o = Q.all.filter(x => x !== t).map(x => [x, (x.p[0] - t.p[0]) ** 2 + (x.p[1] - t.p[1]) ** 2]).sort((a, b) => a[1] - b[1]).map(x => x[0]); Q.opts = shuffle([t, ...shuffle(o.slice(0, Q.city ? 9 : 7)).slice(0, 3)]); }
    paint(); Q.open = true; show();
  }
  function show(v) {
    const Q = quiz, t = Q.q[Q.i];
    pan.innerHTML = `<div class="row"><p class="g">${Q.dir === 'find' ? `<span class="mut sm">Tap on the map:</span><br><b class="big">${esc(t.n)}</b>` : `<b class="big">Which ${Q.city ? 'city' : 'one'} is this?</b>`}</p><span class="mut sm">${Q.i + 1} / ${Q.q.length}</span><button class="btn" data-m="stop">End</button></div>
    ${v ? `<div class="verdict ${v[0]}">${esc(v[1])}</div>` : ''}${Q.dir === 'name' ? `<div class="opts">${Q.opts.map((o, i) => `<button class="btn${v ? o === t ? ' ok' : i === v[2] ? ' bad' : ' dim' : ''}" data-o="${i}" ${v ? 'disabled' : ''}>${esc(o.n)}</button>`).join('')}</div>` : ''}
    ${v && v[0] === 'no' ? '<button class="btn pri wide" data-m="next">Next</button>' : ''}${Q.dir === 'find' && Q.city && !v ? `<label class="check"><input type="checkbox" data-m="dots" ${cfg.dots ? 'checked' : ''}>Show the cities as dots</label>` : ''}`;
  }
  function answer(ok, txt, pick) {
    const Q = quiz, t = Q.q[Q.i], again = Q.miss.includes(t); Q.open = false;
    if (ok) { if (!again) Q.right++; S.geo[t.key] = [again ? 1 : (S.geo[t.key]?.[0] || 0) + 1, Date.now()]; } else { S.geo[t.key] = [0, Date.now()]; if (!again) Q.miss.push(t); Q.q.splice(Math.min(Q.q.length, Q.i + 4), 0, t); }
    S.days[today()] = (S.days[today()] || 0) + 1; save();
    if (Q.city) { dots.addLayer(dot(t, COL[ok ? 'ok' : 'ask'], 11)); L.tooltip({ permanent: true, direction: 'top', offset: [0, -10], className: 'cname' }).setLatLng(t.p).setContent(esc(t.n)).addTo(dots); } else mark[t.id] = 'ok';
    paint(); show([ok ? 'ok' : 'no', txt, pick]); if (ok) timer = setTimeout(next, 1000);
  }
  const next = () => { if (quiz && !quiz.open) { quiz.i++; ask(); } };
  function done() {
    const Q = quiz; mark = {}; for (const t of Q.city ? [] : Q.miss) mark[t.id] = 'bad'; if (Q.city) Q.miss.forEach(t => dots.addLayer(dot(t, COL.bad).bindTooltip(esc(t.n), { permanent: true, direction: 'top', className: 'cname' }))); whole(true); paint();
    pan.innerHTML = `<p><b class="big">${Q.right} of ${Q.n} right at the first try</b></p>${Q.miss.length ? `<p>To repeat: ${esc(Q.miss.map(t => t.n).join(', '))}</p>` : ''}<div class="row"><button class="btn g" data-q="${Q.kind}" data-d="${Q.dir}">Go again</button><button class="btn pri g" data-m="stop">Done</button></div>`;
  }
  function tap(e) {
    const Q = quiz;
    if (!Q) { const f = at(e.latlng); sel = f ? { id: f.properties.id, n: f.properties.n } : null; return explore(); }
    if (!Q.open || Q.dir !== 'find') return; const t = Q.q[Q.i]; Q.moved = true;
    if (Q.city) {
      if (cfg.dots) { const c = Q.all.map(c => [c, map.latLngToContainerPoint(c.p).distanceTo(e.containerPoint)]).sort((a, b) => a[1] - b[1])[0]; if (c[1] > 45) return; if (c[0] !== t) dots.addLayer(dot(c[0], COL.bad, 9)); return answer(c[0] === t, c[0] === t ? 'Correct.' : `That is ${c[0].n}.`); }
      const km = map.distance(e.latlng, t.p) / 1e3, lim = Math.max(20, map.distance(C.view[0], C.view[1]) / 1e3 * .035); dots.addLayer(dot({ p: e.latlng }, km < lim ? COL.ok : COL.bad)); return answer(km < lim, `${km < lim ? 'Correct' : 'Not there'}, ${Math.round(km)} km away.`);
    }
    const f = at(e.latlng), id = f?.properties.id; if (id === t.id || (px(t.id) < 26 && near(t.f, e.containerPoint, 12))) return answer(true, 'Correct.');
    if (!f) return; mark[id] = 'bad'; answer(false, `That is ${f.properties.n}.`);
  }

  /* ---- area of an RMRG meta, cut out of the guide's own map ---- */
  let areaImg = null, dots;
  async function cut() {
    const b = card.b && D.geo[card.b]; if (!b || !card.m) return; const im = new Image(); im.src = card.m; await im.decode();
    const v = document.createElement('canvas'); v.width = im.width; v.height = im.height; const x = v.getContext('2d', { willReadFrequently: true }); x.drawImage(im, 0, 0); const d = x.getImageData(0, 0, im.width, im.height); let x0 = 1e9, y0 = 1e9, x1 = -1, y1 = -1;
    for (let i = 0; i < d.data.length; i += 4) if (violet(d.data, i)) { const X = i / 4 % im.width, Y = i / 4 / im.width | 0; if (X < x0) x0 = X; if (X > x1) x1 = X; if (Y < y0) y0 = Y; if (Y > y1) y1 = Y; } else d.data[i + 3] = 0;
    if (x1 < 0) return; x.putImageData(d, 0, 0); const m = L.CRS.EPSG3857, s = m.project(L.latLng(b[0])), n = m.project(L.latLng(b[1])), P = (a, c) => m.unproject(L.point(s.x + (n.x - s.x) * a / im.width, n.y + (s.y - n.y) * c / im.height));
    areaImg = [v.toDataURL(), b]; areaBox = L.latLngBounds(P(x0, y1), P(x1, y0));
  }

  el.onclick = e => {
    const m = e.target.closest('[data-m]')?.dataset.m, l = e.target.closest('[data-l]')?.dataset.l, q = e.target.closest('[data-q]'), o = e.target.closest('[data-o]')?.dataset.o;
    if (m === 'back') return quiz ? (explore(), whole()) : back(); if (!map) return;
    if (l) { cfg.l = l; save(); base(); paint(); }
    if (m === 'names' || m === 'cities') { cfg[m] = !cfg[m]; save(); explore(); }
    if (m === 'dots') { cfg.dots = !cfg.dots; save(); ask(); }
    if (m === 'zoom') map.fitBounds(areaBox.pad(.6), { maxZoom: 11 });
    if (m === 'stop') { explore(); whole(); }
    if (m === 'next') next();
    if (m === 'list') location.hash = `#/browse?c=${code}&r=${sel.id}`;
    if (m === 'prac') practiseSheet(regionCards(sel.id), sel.n);
    if (q) begin(q.dataset.q, q.dataset.d);
    if (o !== undefined && quiz?.open) { const t = quiz.q[quiz.i], c = quiz.opts[o]; answer(c === t, c === t ? 'Correct.' : `No, this is ${t.n}.`, +o); }
  };
  const ro = new ResizeObserver(() => map?.invalidateSize({ pan: false }));
  (async () => {
    try { await Promise.all([need('vendor/leaflet.css'), need('vendor/leaflet.js')]); G = await geoOf(code); if (card) await cut().catch(() => { }); } catch { pan.innerHTML = '<p>The map could not be loaded. Check your connection.</p>'; return; }
    if (dead) return;
    map = L.map($('.mbox', el), { zoomControl: false, zoomSnap: .25, minZoom: 3, attributionControl: true, fadeAnimation: !matchMedia('(prefers-reduced-motion:reduce)').matches }); map.attributionControl.setPrefix('');
    if (matchMedia('(pointer:fine)').matches) L.control.zoom({ position: 'bottomright' }).addTo(map);
    map.createPane('area').style.zIndex = 350; whole(); labels = L.layerGroup().addTo(map); dots = L.layerGroup().addTo(map);
    if (areaImg) L.imageOverlay(...areaImg, { pane: 'area', opacity: .62 }).addTo(map);
    explore(); if (card && !areaBox && (card.r || card.r2)) { areaBox = L.latLngBounds([]); for (const i of card.r || card.r2) areaBox.extend(layerOf(i).getBounds()); explore(); }
    map.on('zoomend', names); map.on('click', tap); ro.observe($('.mbox', el)); map.invalidateSize({ pan: false }); whole(); el._map = map; el._quiz = () => quiz;
  })();
  return () => { dead = true; clearTimeout(timer); ro.disconnect(); map?.remove(); el.onclick = null; el.innerHTML = ''; };
}
