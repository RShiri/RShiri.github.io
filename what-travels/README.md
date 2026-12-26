# What travels with a player?

A player's numbers are partly his own and partly his team's. This measures which part survives a transfer, forecasts
seven numbers per 90 minutes for any move between nine leagues, gives each a range, and checks the forecasts on moves
it had not learned from.

Page: https://rshiri.github.io/what-travels/

## Results

**What is left of a player's lead over others in his position and league, a season later**

| | Stayed | Changed club | Repeat, autumn 2026: stayed | changed club |
|---|---|---|---|---|
| Passes | 88% | 60% | 94% | 65% |
| Chances created | 77% | 56% | 71% | 54% |
| Shots | 71% | 60% | 91% | 58% |
| Dribbles | 64% | 54% | 71% | 66% |
| Interceptions | 54% | 45% | 68% | 66% |
| Clearances | 77% | 72% | 76% | 61% |
| Headers won | 80% | 80% | 89% | 74% |

**Forecasts against 267 moves of summer 2026**, scored on 15 October to 21 December 2026

| Less error than | All movers (n=267) | Changed league (n=173) |
|---|---|---|
| He repeats last season's numbers | 11% (6 to 16) | 13% (6 to 18) |
| An average player of his position there | 23% (18 to 27) | 18% (10 to 24) |
| **Simple rule:** last season pulled towards average, plus age | **1% (-2 to 3)** | 2% (-2 to 6) |

Brackets are 90% intervals from resampling clubs.

* The league and club context does **not** clearly beat the simple rule overall. In cross-validation on earlier moves it was 4%
  better; that did not hold up.
* On **passing** it does: 17% less error (8 to 27). The other six are between 1% better and 6% worse.
* The 80% ranges held 1,579 of 1,869 times (84%), so they are a little too wide.

## How it works

```mermaid
flowchart LR
  S[stints.csv<br/>FotMob season totals<br/>12 leagues] --> Q[SQL: spells, moves,<br/>league and club level]
  Q --> C[choose<br/>cross-validation<br/>on moves to 2025-26]
  C --> F[freeze<br/>forecasts_2026.csv<br/>+ SHA-256]
  R[RSoccer<br/>WhoScored matches<br/>after 14 October] --> A{same player?<br/>same number?}
  A --> P[score]
  F --> P
  P --> W[the page]
```

1. **SQL (DuckDB).** Every season of a player is put on one timeline. Brazil and Argentina play January to December, so a
   move to Portugal in July would otherwise look like two clubs in one season.
2. **Multiples, not raw numbers.** 1.30 means 30% more than usual for the position in that league.
3. **The model** is one ridge regression per number: the player's own multiple, pulled towards 1 when he played little;
   age; the league he left and the one he joined; and what others in his position do at both clubs. Nobody rates the
   leagues by hand: the gaps are learned from players who crossed them.
4. **The range** has two parts, a real change in the player and luck over few matches. Both are fitted on errors for moves
   the model had not seen, and the middle 80% of those errors sets the width.
5. **Frozen, then scored.** `freeze` writes the file once and stores its hash. `score` stops if the file has changed.

## Two sources, one player

The forecasts use FotMob's totals, which end on 14 October 2026. Later matches come from WhoScored through RSoccer. The code
compares them first, on 1,834 players over the same weeks. A number is used only if the totals agree within 2% and the
players' correlation is above 0.99.

| | WhoScored / FotMob | Same value for | |
|---|---|---|---|
| Shots | 1.000 | 99.8% | used |
| Passes | 1.000 | 93.3% | used |
| Tackles | 1.454 | 27.0% | left out |
| xG | 0.963 | 59.3% | left out |
| xA | 0.753 | 53.4% | left out |

WhoScored minutes include stoppage time and run 4.7% higher, so they are scaled. The link between the two is a FotMob id in
RSoccer's photo addresses; shots and key passes match exactly for 99.7% of the linked players.

## Run it

```bash
pip install -r requirements.txt
python run.py choose                                 # writes out/choice.json
python run.py freeze --again                         # writes the forecasts; refuses without --again
python run.py score                                  # uses data/after_cut.csv
python run.py score --rsoccer ../../RSoccer          # reads the matches again from a clone of RSoccer
python run.py page
python -m pytest                                     # 18 tests
node --test tests/*.test.js                          # the browser's copy of the model against the frozen file
```

Tests check that changing every 2026-27 result leaves the forecasts as they are, that a model of shuffled outcomes loses to the
average, that the published scores can be computed again, and that the numbers in the page's text are the ones in `out/`.

## Limits

* Of 422 moves into the five scored leagues, 155 players had under three full matches after the cut and were not scored. The
  forecast says what a player does if he plays, not whether he plays.
* The scored players had about six full matches each. That is short, and luck is a large part of it.
* The forecasts were computed in December 2026, from data up to the end of 2025-26. The first weeks of 2026-27 had been looked
  at while building; scoring uses only matches after them.
* Scored twice. The first run used the club ids in `stints.csv`, which then kept four digits, so some clubs shared an id (Newcastle and
  Manchester United, for one). `travel/clubs.py` restores them, and the file itself was corrected later, with the same ids. Same steps, run again from `choose`: 10%, 0% and 14% became 11%, 1%
  and 17%. No setting was changed after seeing a score.
* One pair of seasons to learn from. Loans count as moves. Injuries, a new coach and a new role are not in the data.
* Israel has one full season in the data, so no forecast is given. Argentina and Brazil teach the model and are not in the
  page's picker.
* Next: the new club for passing only, the simple rule for the rest. That idea came after the test, so it needs new matches.
