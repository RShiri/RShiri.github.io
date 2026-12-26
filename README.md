# rshiri.github.io

The portfolio of Ram Shiri, a third-year Data Engineering student at Ben-Gurion University who builds football
recruitment tools on data he collects and models he trains. Live at **<https://rshiri.github.io/>**.

Plain HTML, CSS and JavaScript on GitHub Pages. No framework, no build step, no server: every chart on the home page
runs in the browser from JSON files in this repo.

## What is here

| Part | What it does | Where |
| --- | --- | --- |
| Home page | The projects, with charts that run on the page | `index.html`, `main.js` |
| Scout Finder | 3,880 players in 12 leagues: percentiles, look-alikes, squad fit, a back-test on 1,469 real transfers | [`scout-finder/`](scout-finder/) ([live](https://rshiri.github.io/scout-finder/)) |
| Data warehouse | RSoccer's match files as SQL tables | [`data-platform/`](data-platform/) ([live](https://rshiri.github.io/data-platform/)) |
| xG and xA model | How a shot gets its value, step by step, and how that held up on a new season | [`xg-model/`](xg-model/) ([live](https://rshiri.github.io/xg-model/)) |
| Win-probability model | The fit on 3,272 matches and its blind test on 864 | [`winprob-model/`](winprob-model/) ([live](https://rshiri.github.io/winprob-model/)) |
| Barcelona report | A pilot of a full club report | [`reports/barcelona/`](reports/barcelona/) ([live](https://rshiri.github.io/reports/barcelona/)) |
| MatchFeed | A message feed with sequence numbers, gap recovery and in-play prices | [`live-pipeline/`](live-pipeline/) ([live](https://rshiri.github.io/live-pipeline/)) |

[RSoccer](https://github.com/RShiri/RSoccer), [RSFootEconomy](https://github.com/RShiri/RSFootEconomy) and the
competition pipelines ([XLALIGA](https://github.com/RShiri/XLALIGA), [XEPL](https://github.com/RShiri/XEPL),
[XUCL](https://github.com/RShiri/XUCL), [XSERIEA](https://github.com/RShiri/XSERIEA)) have repos of their own.

## How it fits together

```mermaid
flowchart LR
  subgraph Sources
    WS[WhoScored events]
    FM[FotMob pages]
  end
  subgraph Pipelines["Pipelines (own repos)"]
    PL["one per competition<br/>collect, merge, check"]
  end
  subgraph Models
    XG["xG and xA"]
    WP["win probability"]
    LS["league strength,<br/>similarity, transfers"]
  end
  WS --> PL
  FM --> PL
  FM --> SFP["scout-finder/pipeline"]
  PL --> XG --> RS[RSoccer]
  PL --> WP --> RS
  RS --> DW["data-platform<br/>SQL warehouse"]
  SFP --> LS --> SF["Scout Finder"]
  RS --> REP["reports/barcelona"]
  SF --> REP
  RS & SF & DW & REP --> HOME["home page"]
```

## Run it

```bash
python -m http.server 8000      # from the repo root, then open http://localhost:8000
```

Any static server works. Opening `index.html` as a file shows the page, but browsers block the chart data that way.

## Tests

```bash
pip install numpy pandas scikit-learn pytest
python -m pytest tests                      # headline numbers and internal links
python -m pytest live-pipeline/tests        # the message feed and the in-play model
(cd scout-finder && python -m pytest tests) # the scouting pipeline and the back-test

npm install --no-save jsdom@31
node tests/pages_smoke.js                   # every page's scripts, in all three designs
```

`.github/workflows/site-checks.yml` runs all of it on every push to `main` and on every pull request.

### One place for the numbers

`assets/data/site_facts.json` holds every headline number and says where it comes from. The home page shows them from
that file, and `tests/test_site_facts.py` fails when a number on the home page or in a CV source disagrees with it, or
when the data in this repo no longer gives that number. To change a number: change the data, then the file, then the
sentences the test points at. A number that is not known yet is `null`, and the page leaves it out.

## Structure

```
index.html, main.js      the home page
styles.css               design C, "HUD" (default)
style-a.css              design A, "Matchday"
style-d.css              design D, "Daylight": loaded on top of A
sampler.css              what the three designs share: phone menu, hero sampler, needs, data flow, filter
404.html, sitemap.xml    for GitHub Pages and search engines
assets/brand/            the bar and colours that every project site loads from here (keep paths and behaviour stable)
assets/data/             chart data, site_facts.json and the scripts that build them
assets/fonts/            the fonts, self-hosted (SIL Open Font License)
assets/img/              card/ and smp/ and thumb/ are the WebP files the pages use; the PNGs are the originals
cv-src/                  CV sources, printed to assets/*.pdf
tests/                   the checks above
PRODUCT.md, DESIGN.md    who the site is for, and how it looks
```

The switch in the bar turns the design; `?style=c`, `?style=a` or `?style=d` opens one directly. A page downloads only
the sheets of the design it shows.

Data for the charts is rebuilt with `assets/data/build_argentina.py` (from the XWORLDCUPTWIT repo),
`assets/data/build_sf_compare.py` (from Scout Finder) and `live-pipeline/tradepipe/build_timelines.py`.

## Data

Match events come from WhoScored (Opta) and FotMob. The analysis, models and charts are this project's. Not affiliated
with any club, league or data provider.
