// App files and card data: cache first per version (instant start on the go); a new version installs in the background.
// Photos and maps: cached once seen, or all at once with "Save for offline".
const V = '1eff2bfd', SHELL = 'metadeck-' + V, MEDIA = 'metadeck-media';
const FILES = ['./', 'app.css', 'app.js', 'map.js', 'vendor/leaflet.js', 'vendor/leaflet.css', 'data/cards.json', 'manifest.webmanifest', 'fonts/overpass-latin.woff2', 'fonts/overpass-latin-ext.woff2', 'fonts/overpass-cyrillic.woff2', 'icons/icon.svg', 'icons/icon-192.png'];
self.addEventListener('install', e => e.waitUntil(caches.open(SHELL).then(c => c.addAll(FILES.map(f => new Request(f, { cache: 'reload' })))).then(() => self.skipWaiting())));
self.addEventListener('activate', e => e.waitUntil(caches.keys().then(k => Promise.all(k.filter(x => x.startsWith('metadeck-') && x !== SHELL && x !== MEDIA).map(x => caches.delete(x)))).then(() => self.clients.claim())));
self.addEventListener('fetch', e => {
  const u = new URL(e.request.url);
  if (e.request.method !== 'GET' || u.origin !== location.origin) return;
  const lock = /\/locked\/\w+\.webp$/.test(u.pathname); if (lock) return e.respondWith(picture(u.href.replace(/webp$/, 'bin'), e));
  const media = /\/(img|maps)\//.test(u.pathname);
  e.respondWith((async () => {
    const c = await caches.open(media ? MEDIA : SHELL);
    const hit = await c.match(e.request, { ignoreSearch: true }); if (hit) return hit;
    const r = await fetch(e.request); if (r.status === 200) e.waitUntil(c.put(e.request, r.clone()).catch(() => {})); return r;
  })());
});
// Guides without a licence are published encrypted; the page stores the key once the access code was entered.
const key = () => new Promise(ok => { const o = indexedDB.open('metadeck', 1); o.onupgradeneeded = () => o.result.createObjectStore('k'); o.onerror = () => ok(); o.onsuccess = () => { const q = o.result.transaction('k').objectStore('k').get('key'); q.onsuccess = q.onerror = () => { ok(q.result); o.result.close(); }; }; });
async function picture(url, e) {
  const c = await caches.open(MEDIA), k = await key(); let r = await c.match(url);
  if (!r) { r = await fetch(url); if (r.status !== 200) return r; e.waitUntil(c.put(url, r.clone()).catch(() => {})); }
  if (!k) return new Response(null, { status: 403 });
  const b = await r.arrayBuffer(); return new Response(await crypto.subtle.decrypt({ name: 'AES-GCM', iv: b.slice(0, 12) }, k, b.slice(12)), { headers: { 'content-type': 'image/webp' } });
}
