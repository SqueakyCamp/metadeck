// App files and card data: cache first per version (instant start on the go); a new version installs in the background.
// Photos and maps: cached once seen, or all at once with "Save for offline".
const V = 'e2325523', SHELL = 'metadeck-' + V, MEDIA = 'metadeck-media';
const FILES = ['./', 'app.css', 'app.js', 'data/cards.json', 'manifest.webmanifest', 'fonts/overpass-latin.woff2', 'fonts/overpass-latin-ext.woff2', 'fonts/overpass-cyrillic.woff2', 'icons/icon.svg', 'icons/icon-192.png'];
self.addEventListener('install', e => e.waitUntil(caches.open(SHELL).then(c => c.addAll(FILES.map(f => new Request(f, { cache: 'reload' })))).then(() => self.skipWaiting())));
self.addEventListener('activate', e => e.waitUntil(caches.keys().then(k => Promise.all(k.filter(x => x.startsWith('metadeck-') && x !== SHELL && x !== MEDIA).map(x => caches.delete(x)))).then(() => self.clients.claim())));
self.addEventListener('fetch', e => {
  const u = new URL(e.request.url);
  if (e.request.method !== 'GET' || u.origin !== location.origin) return;
  const media = /\/(img|maps)\//.test(u.pathname);
  e.respondWith((async () => {
    const c = await caches.open(media ? MEDIA : SHELL);
    const hit = await c.match(e.request, { ignoreSearch: true }); if (hit) return hit;
    const r = await fetch(e.request); if (r.status === 200) e.waitUntil(c.put(e.request, r.clone()).catch(() => {})); return r;
  })());
});
