# Product

<!-- impeccable:product-schema 1 -->

## Platform

web

## Users

Two audiences, weighted equally:

- **Football recruitment and data teams** (heads of football, recruitment analysts, data leads at companies like Marquee, and club analysis departments). They open a project, test it on players they know, and probe depth. They need to see real recruitment tools on real data, and the engineering behind them.
- **Recruiters and HR screeners.** They scan in seconds for role fit, availability, core skills and a CV. They need the headline facts and a CV download without hunting.

The top of the page serves the screener; scrolling serves the hiring manager.

## Product Purpose

Ram Shiri's personal portfolio. It exists to get him a role in football: recruitment / football analyst first, data operations or data engineering also welcome. Success is an employer reaching out, or a hiring manager opening a live project and staying.

## Positioning

A third-year Data Engineering student who does football recruitment analysis on data he collects and models he trains: a 12-league player-scouting engine (Scout Finder), live analytics for four competitions (RSoccer) and his own xG model, checked on a season it never saw. The pitch is "give me anything in this field and I will learn it and do it properly", backed by the volume and finish of what is already live.

## Operating Context

- Static site on GitHub Pages (`rshiri.github.io`), no build step; plain HTML/CSS/JS.
- Visitors arrive from a CV link, LinkedIn, or a direct message, often on a phone.
- Projects live on sibling GitHub Pages sites (`/RSoccer/`, which brings together the XLALIGA, XEPL, XUCL and XSERIEA pipelines, `/XWORLDCUPTWIT/...`, `/nba-dashboard/`) and in sub-folders of this repo (`scout-finder/`, `xg-model/`, `winprob-model/`). `live-pipeline/` (MatchFeed), `/F1Visualized/` and `/BCNFINAL/` still run but are no longer linked from the home page (Dec 2026).

## Capabilities and Constraints

- Interactive analytics embedded on the homepage (Lamine Yamal xG shot map and take-on map, Argentina WC2026 match centre with goal replay and win-probability, a live Scout Finder player comparison) are kept and featured.
- Main projects, in order: Scout Finder, RSoccer, the xG model, AMB (AI agent that designs LEGO models; private repo, so a card without a link).
- Smaller projects (shown compactly): World Cup 2026, the win-probability model, NBA analytics.
- Removed from the page (Dec 2026, Ram's call): MatchFeed (built for LSports, confuses the recruitment story), F1 Visualized and the F1 race chart, Barça xG Lab (duplicates RSoccer's La Liga). Their repos and folders stay.
- Light/dark theme toggle with the `theme` localStorage key is shared with sub-pages.
- Must work at phone width and stay fast on GitHub Pages (no framework).
- Private study material (CV bootcamp, LSports prep) does not belong on the public site.

## Brand Commitments

- Name: Ram Shiri. Contact: puzik7399@gmail.com, GitHub `rshiri`, LinkedIn.
- Voice: direct, confident, honest. No inflated claims; skills listed are ones he can defend in an interview.

## Evidence on Hand

- Live project sites and screenshots in `assets/img/` (`scout-finder.png`, `rsoccer.png`, `xg-model.png`, `nba.png`, `wc2026.png`, `og.png`), portrait `assets/img/ram.jpg`.
- `assets/data/sf_compare.json` (home-page player comparison) is built from Scout Finder by `assets/data/build_sf_compare.py`; rerun it when the 2025-26 universe changes.
- Match and model data in `assets/data/` driving the homepage charts.
- CV at `assets/Ram_Shiri_CV.pdf`.
- No testimonials, employers, press or metrics exist; none may be invented.

## Product Principles

1. Show, don't claim: every capability on the page links to something that runs.
2. Ten seconds for the screener, ten minutes for the engineer.
3. Passion is the differentiator, and the proof is volume and finish of shipped work.
4. Honest over impressive: nothing on the page that can't be defended in an interview.
