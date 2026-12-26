# Scout Finder

**A scouting tool for 12 football leagues: describe the player you need and get a ranked shortlist with
reasons, or pick a player and find who plays like him. The look-alikes, the squad fit and the transfer
odds were each tested against what really happened next.**

Live: [rshiri.github.io/scout-finder](https://rshiri.github.io/scout-finder/) ·
Tests in full: [backtest.html](https://rshiri.github.io/scout-finder/backtest.html)

## The problem

A club looks for "someone like our left winger, younger, under 10m". Three things go wrong with the usual
answer. Likeness scores are rarely checked against anything. A number from a weaker league, or from 600
minutes, is shown with the same confidence as any other. And the tool hides what it could not take into
account. Scout Finder is built around those three.

## Results

**Does the look-alike search recognise the same player a season later?** Take a player's 2025-26 numbers,
rank everyone at his position in 2026-27, and see where he himself comes up. 1,737 players; every choice
was made on the season pair before.

| | Top 8, everyone (n=1,737) | Top 8, changed club (n=396) | Top 8, changed league (n=207) | MRR, everyone |
|---|---|---|---|---|
| **Learned look-alikes** | **44.9%** (42.7 to 47.3) | **32.6%** (27.8 to 37.4) | **21.3%** (15.9 to 26.6) | **0.287** |
| Same 45 statistics, equal weights | 44.2% | 34.6% | 24.2% | 0.277 |
| First version: cosine on 8 to 10 metrics | 24.0% (22.0 to 26.1) | 16.9% (13.4 to 20.5) | 11.1% (6.8 to 15.5) | 0.130 |
| Closest overall score | 3.5% | 3.5% | 3.4% | 0.024 |
| Random order | 1.8% | 1.8% | 1.8% | 0.015 |

Brackets are 95% bootstrap intervals over players. Two things to read in it:

- The new search finds the same man about twice as often as the first version (gain 18.5 to 23.2 points).
- **Most of that comes from reading 45 statistics instead of ten, not from the learned weights.** In
  validation, on two full seasons, learning added 5.8 to 9.6 points. In the test, where the season is two
  months old, the gain is -1.2 to 2.4 points: not distinguishable from zero. It helps where the next season
  already has 900 to 1,799 minutes (69% against 59%, n=257) and hurts under 450 (29% against 34%, n=605).
  For players who changed club, equal weights were level or slightly ahead in the top 8, and behind on MRR
  (0.187 against 0.210). The learned version stays the default because it won in validation and on MRR.

**Do the numbers predict a transfer?** 1,469 real moves: AUC 0.625 against 0.611 for "how much did he play
before", a gain that could be chance (90% interval -0.005 to 0.032). A weak signal, shown on the page as a
warning light. **Does squad fit?** 182 moves into LaLiga and
the Premier League: 54% of the top half by fit became regulars, 36% of the bottom half. Details in
[backtest.html](backtest.html).

## What it does

- **Ask for a shortlist.** "Left winger under 23 in Portugal or the Netherlands, under 10m, who dribbles
  and creates chances, 1500+ minutes" becomes filters and a ranking. It is a fixed set of rules in the
  browser ([ask.js](ask.js)), **not an AI model**: the same words always give the same list. You see how it
  was read, change any part, and share the link. Words the data cannot answer (left side, pace, height,
  contracts) are listed, not guessed. Every name comes with its reason in numbers and a *thin evidence* mark
  for few minutes, a single season, or a league that does not publish a stat used.
- **Look-alikes**, learned or on the same numbers as the bars, filtered by league, age and value.
- **Profile**: percentiles in the player's position, against all leagues (adjusted for league strength) or
  his own; radar; a scouting note written only from the numbers.
- **Squad fit** for any LaLiga or Premier League club, with the back-tested odds of becoming a regular.
- Head to head, player map, best value, and a shortlist kept in the browser.

## Architecture

```mermaid
flowchart LR
  F[FotMob<br/>per-match player stats] --> S[Season totals<br/>stints.csv]
  X[Own xG model<br/>ENG1, ESP1] --> B
  C[ClubElo] --> L[League factors<br/>fitted on 765 movers]
  S --> B[build.py<br/>per 90, percentiles, score]
  L --> B
  B --> U[(universe_season.json)]
  S --> E[embedding.py<br/>shrink, LDA, likelihood ratio]
  U --> E
  E --> R[embedding_eval.json<br/>validation and test]
  E --> M[(embedding.json<br/>20 numbers a player)]
  U --> P[page_data.py<br/>index + one file per position]
  M --> P
  P --> W[index.html<br/>+ ask.js]
  R --> T[backtest.html]
```

No server and no build step: static files on GitHub Pages. The page downloads a 224 KB index first (92 KB
compressed), so search works at once, then only the position it needs. The data for the first profile is
about 146 KB compressed; it used to be 865 KB.

## How the learned look-alikes work

1. 45 season statistics per 90 (17 for goalkeepers), z-scored inside position and season, pulled toward
   average when few minutes stand behind them by n / (n + k), with k fitted per statistic.
2. From 1,814 players seen in 2024-25 and again in 2025-26: how much does each statistic move for the same
   man (W), and how much does it differ between men (T)? Linear discriminant analysis keeps the 20
   directions where T is largest against W. W is shrunk, because one position has only about 60 pairs.
3. Two profiles are scored by the log-likelihood ratio "one man" against "two men". On the page it reads as
   *match*: 60 means closer than 60% of players are to their own next season.

Club, league, league strength, minutes share, age, value, name and id are not inputs.

## How it was validated

- 49 configurations compared by 5-fold cross-validation over players, on 2024-25 to 2025-26 only; the
  smallest model within one standard error of the best was taken.
- The later pair was scored with that one model. (The script ran on it a second time, unchanged, to add one
  interval to the report.) `--test` refuses to run again by accident.
- Players who changed club or league are reported apart: a player who stays keeps his team's style in his
  numbers, which flatters any method.
- Team-mate check: 1.3% of learned look-alikes are from the same club, against 1.1% for the first version
  and 0.3% by chance.
- The test suite re-computes the published numbers, checks that a junk model scores at chance and that
  weights learned from shuffled pairs do worse, and checks that the page's JavaScript gives the same names as the Python model.

## Run it

```bash
pip install -r requirements.txt
python -m pipeline.embedding --tune      # cross-validation, writes the choice
python -m pipeline.embedding --test      # the later pair, once
python -m pipeline.embedding --ship      # data/embedding.json
python -m pipeline.page_data             # data/page/, what the page loads
python -m pytest tests                   # 39 tests
npm install jsdom && node --test tests/*.test.js    # 23 tests: the question reader and both pages
python -m http.server                    # from the repo root, then open /scout-finder/
```

Fetching new matches needs a home connection (`python -m pipeline.update`); see the
[engine notes](docs/ENGINE_NOTES.md).

## Limits

- Finding the same man is a stand-in for finding a similar one. It shows the likeness score measures
  something real about a player, not that the second name on a list would do the job.
- Only players with a profile in both seasons can be tested, and 421 who changed position group are left out.
- 2026-27 is about two months old in Europe. The test should be run again when it ends.
- The data does not have the side a player plays on, preferred foot, height, contracts, pace, pressures or
  progressive passes. Israel's league publishes no xG or xA.
- Overall score is solid for attackers. For centre-backs and goalkeepers read it as a profile, not a ranking.
- League strength is one factor per league, from one Elo snapshot (October 2026).

## Next

Train the weights on part-season samples, so they hold up in October as well as in May. That needs the
per-match files, and it follows directly from the failure above.
