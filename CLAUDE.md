# CLAUDE.md: rshiri.github.io (portfolio)

Product and design rules: PRODUCT.md, DESIGN.md. CVs: cv-src/*.html → assets/*.pdf (Playwright page.pdf, Letter, one page). Hebrew is parked: `assets/brand/brand.js` `LANG_UI = false` (translations kept; don't add new ones for now).

## OPEN TODO (updated 2026-12-09)
Champions League 2026-27: 33 of the 34 FotMob-only matches were loaded from WhoScored pages Ram saved by hand
(XUCL `ucl/import_saved_pages.py`). Only **Fenerbahçe v Slavia Prague** (MD3, 2-2) is left; its xG is FotMob's.
The xg-model hold-out chart (14,955 shots, 1,618.2 xG v 1,590 goals) leaves that match's 30 shots out by team names
(recipe: per-league `data/2026-27.js` LL_SHOTS, bins 0/.04/.08/.12/.2/.3/.45/.65/1). Once it is loaded, include it,
recompute the bins and the totals here, on the home page and in both CVs, then remove this note.
