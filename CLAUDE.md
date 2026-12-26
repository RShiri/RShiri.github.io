# CLAUDE.md: rshiri.github.io (portfolio)

Product and design rules: PRODUCT.md, DESIGN.md. CVs: cv-src/*.html → assets/*.pdf (Playwright page.pdf, Letter, one page). Hebrew is parked: `assets/brand/brand.js` `LANG_UI = false` (translations kept; don't add new ones for now).

Headline numbers live in `assets/data/site_facts.json` (the page renders from it; null = left out). Before a commit:
`python -m pytest tests live-pipeline/tests` and `NODE_PATH=<node_modules with jsdom> node tests/pages_smoke.js`.
Anything new on the home page goes in `sampler.css` with the shared variables, so designs C, A and D all get it.

xG hold-out: 752 of the 14,955 shots (the non-penalty shots of La Liga's first 30 matches of 2026-27) were in the
retrain of 2026-09-03 that La Liga and Serie A use, so don't write "a season it never saw". Without those matches:
14,193 shots, 1,536.9 xG, 1,506 goals.

## OPEN TODO (updated 2026-12-09)
Champions League 2026-27: 33 of the 34 FotMob-only matches were loaded from WhoScored pages Ram saved by hand
(XUCL `ucl/import_saved_pages.py`). Only **Fenerbahçe v Slavia Prague** (MD3, 2-2) is left; its xG is FotMob's.
The xg-model hold-out chart (14,955 shots, 1,618.2 xG v 1,590 goals) leaves that match's 30 shots out by team names
(recipe: per-league `data/2026-27.js` LL_SHOTS, bins 0/.04/.08/.12/.2/.3/.45/.65/1). Once it is loaded, include it,
recompute the bins and the totals here, on the home page and in both CVs, then remove this note.
