# MetaDeck
GeoGuessr meta trainer for Daniel (experienced player). Static PWA in `site/` (vanilla JS), GitHub Pages https://squeakycamp.github.io/metadeck/ (repo SqueakyCamp/metadeck, the Action deploys `site/` on push to main). App language English. Progress only in localStorage (`metadeck1`), moved between devices with a file.

## Pipeline
1. `tools/fetch_guides.py rmrg [--refresh]` -> `cache/rmrg/*.html`; `tools/fetch_rmrg_media.py` -> photos + SVG overlays (`.svgz`, some really gzipped).
2. `node tools/render_maps.js` then `python3 tools/build_maps.py [guide ...]` (about 100 s for all, only when maps change) -> `site/maps`, `cache/maps.json`: overlays cropped to one frame per country, blank map, hit grid, `tap` = usable for map guessing.
3. `python3 tools/build_geo.py` -> `site/geo/<CC>.json` (subdivisions, 10 largest cities) + `cache/geo/regions.json`; `python3 tools/georef.py [guide ...]` -> `cache/georef.json`: where RMRG's drawn maps lie on the real map (only fits with IoU >= .9 are used).
4. Documents: Google export unzipped into `cache/docs/<doc>`; `content/docs/<key>.json` names the blocks that form each meta (text stays verbatim, format in `content/AGENT_BRIEF.md`); `python3 tools/check_doc.py <key> [-v]` must report 0 errors. New document: add it to `DOCS` in build_cards.py.
5. `python3 tools/build_cards.py` (10 s; first run a few minutes) -> `site/data/cards.json`, `site/img`, `site/maps/gen`, `site/locked`, and stamps the version in `site/sw.js`. **Run it after every change in site/**, otherwise installed apps do not update. It removes files in img/, maps/gen/ and locked/ that no card uses.
6. `node tools/test_app.js [url|-] [screenshot dir] [part of a test name]` (30 s; phone viewport, all modes, map, quizzes, offline, unlocking).
Node scripts need `NODE_PATH=~/.local/share/playwright-mcp/node_modules`.

## Card fields
id, c country, s source, y type, t title, x text (HTML subset), u source link, sec section, q usefulness 1-4, g Street View, p/ps photo+size (front), pa full picture shown after the answer instead of p (Plonk It: map inset cut off the front), pp more pictures after the answer `[url, size, 1 = map or extra]`, m/ms map, gen map drawn by us from r/r2, b blank map, z hit grid in the country's main map, tap, r/r2 subdivision ids (strong/weaker). **Never change how ids are made**: progress hangs on them.

## Front end
`app.js` pages and practice, `map.js` real map (Leaflet, Esri tiles, no key) with explore, subdivision and city quizzes; the same component opens in `#mapdlg` from a card. Quiz progress `S.geo['RO/main/cluj'] = [right in a row, changed at]`.

## Sources
- RMRG: complete, incl. the five Indonesian island guides (all country ID). No crawling limits for guides.
- Plonk It: only guides with photos (Daniel's wish), so far France and Japan from pages Daniel saved. Its image server blocks scripts (Cloudflare 403). **Do not work around that.** Way in: Daniel saves a guide as "Webpage, complete" into `import/plonkit/<any folder>/`; types, titles and regions then go into `content/plonkit_regions.json`, pictures that are maps into `PMAP`.
- Documents (Mexico, Peru, New Zealand, India, India Poles): no licence for republishing. The repo is public, so text and pictures are only published encrypted (`site/locked`, AES-GCM, code in `.docs-passphrase`, gitignored like `content/docs`). **Never commit them in clear.** Changing the code means deleting `.docs-passphrase` and rebuilding; everybody has to enter the new one. If an author agrees, the guide can become open.
- Comprehensive Canada (Davis Savage): the author switched off download and copying. Left out; do not work around that. Needs the author's OK or a file from them.
- Regions of RMRG metas are computed from the coloured areas, those of Plonk It and documents were assigned by reading text and maps (approximate at the edges).

## Rules
- Wording stays the guides' own; no invented metas. Every card shows its source.
- Licence CC BY-NC-SA 4.0 (RMRG, Plonk It): keep attribution (More page, country pages, README), non-commercial.
- Types are assigned automatically: Plonk It tags first, then keywords (`RULES`), RMRG by section (`rtype`).
