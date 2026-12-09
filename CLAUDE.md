# CLAUDE.md: rshiri.github.io (portfolio)

Product and design rules: PRODUCT.md, DESIGN.md. CVs: cv-src/*.html → assets/*.pdf (Playwright page.pdf, Letter, one page). Hebrew is parked: `assets/brand/brand.js` `LANG_UI = false` (translations kept; don't add new ones for now).

## OPEN TODO in RShiri/XUCL, do this first in the next session (Ram, 2026-12-09)
**Champions League 2026-27: 34 matches saved from FotMob alone still have low xG** (70.6 xG for 106 goals;
matches with WhoScored data run 231.6 xG for 259 goals). Their shot positions were fixed by
XUCL `ucl/repair_fotmob_shots.py`, but the old scraper dropped the shot tags (header, set piece, big chance),
so every one of those shots looks like an open-play foot shot to the model. The saved files can't
rebuild the tags; only a fresh FotMob download can. On Ram's PC (FotMob is blocked from cloud sessions),
with Ram's explicit OK to download:
```bash
py ucl/backfill.py --season 2026-27 --redo-partial --fotmob-only   # FotMob only, no Chrome, ~5-10 min
py ucl_dashboard/build_site.py                                      # UCL_SKIP_DASHBOARD_REFRESH=1, build_split last
python -m pytest -q tests
git push                                                            # then in RSoccer: import_league ucl, make_pages, push
```
Check: xG for those 34 matches should come close to their 106 goals. The rshiri.github.io xg-model
hold-out chart leaves these 988 shots out; once fixed, it can include them (recompute the bins).
Remove this note when done.
