# MetaDeck
GeoGuessr meta trainer for Daniel (experienced player). Static PWA in `site/` (vanilla JS), GitHub Pages https://squeakycamp.github.io/metadeck/ (repo SqueakyCamp/metadeck, the Action deploys `site/` on push to main). App language English. Progress only in localStorage (`metadeck1`), moved between devices with a file.

## Pipeline
1. `tools/fetch_guides.py rmrg [--refresh]` -> `cache/rmrg/*.html`; `tools/fetch_rmrg_media.py` -> photos + SVG overlays (`.svgz`, some really gzipped).
2. `node tools/render_maps.js` then `python3 tools/build_maps.py` (about 100 s, 3 processes, only when maps change) -> `site/maps`, `cache/maps.json`: overlays cropped to one frame per country, blank map (median without violet), 32x32 hit grid, `tap` = usable for map guessing.
3. `python3 tools/build_cards.py` (3 s) -> `site/data/cards.json`, `site/img`, and stamps the version in `site/sw.js`. **Run it after every change in site/**, otherwise installed apps do not update.
4. `node tools/test_app.js [url|-] [screenshot dir]` (12 s; phone viewport, all modes, offline).
Node scripts need `NODE_PATH=~/.local/share/playwright-mcp/node_modules`.

## Card fields
id, c country, s source, y type, t title, x text (HTML subset), u source link, sec section, q usefulness 1-4 (RMRG), g Street View, p/ps photo+size, m/ms map, b blank map, z hit grid, tap. **Never change how ids are made**: progress hangs on them.

## Sources
- RMRG: complete (13 countries, 29.12.2026). No crawling limits for guides.
- Plonk It: only 23 guides as text, no photos. On 29.12.2026 its image server answered with a Cloudflare challenge (403), and robots.txt is contradictory for general clients, so the fetch was stopped. **Do not work around that** (no browser disguise). `fetch_guides.py plonkit` exists but should only run again if Plonk It agrees.
  Allowed way in: Daniel opens a guide in the browser, reloads it, scrolls to the end, saves it as "Webpage, complete" into `import/plonkit/<any folder>/`; `build_cards.py` takes text + photos from there (they win over the cache, same ids).
- Own documents (Daniel will send some): `content/<key>.json` = `{"name": "Doc name", "url": optional, "c": "BR", "country": {"name","cont"} only if new, "metas": [{"id": "a1" (stable), "y": type key, "t": title, "x": ["paragraph with **key facts bold**", "- list item"], "page": "p. 3", "u": optional link, "photo": optional file next to the json}]}`. Bold parts become the gaps in text cards. Always give the document and page.
  Check that a document may be published before it goes into the public repo.

## Rules
- Wording stays the guides' own; no invented metas. Every card shows its source.
- Licence CC BY-NC-SA 4.0: keep attribution (More page, country pages, README), non-commercial.
- Types are assigned automatically: Plonk It tags first, then keywords (`RULES`), RMRG by section (`rtype`).
