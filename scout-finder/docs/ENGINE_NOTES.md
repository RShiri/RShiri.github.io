# Scout Finder: engine notes

The long version of the pipeline: what the sources publish, how gaps are handled, and why. The short
version, with the results, is the [README](../README.md). The plan and the diary of what went wrong are
in [PLAN.md](../PLAN.md) and [PROGRESS.md](../PROGRESS.md) (Hebrew), the transfer back-test in
[BACKTEST.md](../BACKTEST.md) (Hebrew; the page [backtest.html](../backtest.html) has it in English).

## Universe

12 leagues (`pipeline/leagues.py`): the big five; Portugal, Netherlands, Belgium,
the Championship, Brazil and Argentina as feeder leagues; and Israel's Ligat ha'Al.

Each player gets two percentiles per metric: within the same position in his
own league (`pct_league`), and across the whole universe after a league-strength
adjustment (`pct`, see `pipeline/league_strength.py`). Similar-player search runs
across the whole universe, so it can suggest a Belgian league winger for a
Premier League one.

A stat a league does not publish (xG in smaller leagues) stays empty, never 0.
FotMob itself leaves a stat out of a player's match when it is zero (no xG key
for a player who never shot), so within a match a stat anyone has is 0 for the
rest; only a stat nobody in the match has stays empty. In 2025-26 that is xG,
npxG and xA in Ligat ha'Al; every other league has them.

Positions come from the starting slot (FotMob positionId, mapped in
`fetch_fotmob.POSITION_ID`); a player's group is his most-started slot. Bench
appearances only count for players who never started. FotMob's slots do not
separate a holding midfielder from a box-to-box one (a 4-3-3's anchor sits level
with the 8s, a 4-2-3-1's pivot pair are often 8s), so every central midfielder
starts as CM. `build.dm_score` then splits the group by the shape of the numbers:
interceptions, recoveries and passes minus box touches, xA and key passes. About 80%
of 30 well-known midfielders land where people would put them. A player who changed
leagues mid-season gets one entry per league (`fotmob:<id>@<league>`).

League strength: the ClubElo API was down when `data/universe_2025-26.json` was
built (Oct 2026), so the factors come from the league averages on the clubelo.com
front page that day (2026-27 membership), Brazil and Argentina included.

## Sources

FBref lost its Opta advanced stats (xG, xA, progressive actions) in January 2026,
so the pipeline uses two free sources instead.

| Source | Season | What it adds | How we get it |
|---|---|---|---|
| FotMob | 2024-25, 2025-26, 2026-27 so far (12 leagues; no Israel in 2024-25) | xG, xA, shots, passes, key passes, take-ons, tackles, interceptions, clearances, aerials | `pipeline/fetch_fotmob.py`, one cached file per match, summed to season totals. In the Premier League and LaLiga the xG is split between players by Ram's own xG model. |
| Understat | 2025-26 (top 5 leagues) | npxG, xGChain, xGBuildup | One request per league-season (`pipeline/sources/understat.py`) |

Neither source publishes progressive passes or carries. xGBuildup (Understat) is
the closest free stand-in: the xG of possessions a player helped build, without
the shot or the assist.

## Flow

```
source adapter -> one row per player-season (schema.py)
              -> per-90 rates (and pass %, xG per shot)
              -> percentiles within position group (8 groups, positions.py)
              -> similar players, "same numbers": cosine on z-scored rates, same group
              -> data/universe_<season>.json              (everything, for other code)
stints.csv    -> learned look-alikes (embedding.py)       (45 statistics, 20 numbers a player)
              -> data/page/<season>/*.json                (page_data.py, what the page downloads)
```

Minutes floor: 900 for a finished season. Early in a season it drops to 30% of
the most-played player's minutes, so the current season is usable from about
matchday 4.

## Run

```
pip install -r requirements.txt          # + selenium if Understat blocks plain HTTP
python -m pipeline.fetch_fotmob --check                 # FotMob's name for each league id
python -m pipeline.fetch_fotmob --all --season 2025-26  # resumable; caches every match
python -m pipeline.build --fotmob --elo-date 2026-05-31
python -m pipeline.build --xepl-csv ../../XEPL/epl_dashboard/database/player_match_stats.csv
python -m pipeline.build --understat EPL:2025-26 --understat LaLiga:2025-26
python -m pytest tests
```

The Understat fetcher has not been run against the live site yet (it was written
where Understat is unreachable). It tries the JSON endpoint, then the page blob,
then a real browser.

## Data notes from the December 2026 audit

- `team_share` and `rating` were rounded to one decimal in the universe files, so a 4% share of a
  club's minutes read as 0% and the transfer-odds model saw 0.6 for anything from 0.55 to 0.65. Both
  now carry two decimals (`build._plain`), and the shipped files were corrected from `stints.csv`.
- `stints.csv` and `transfers.csv` held club ids at four significant digits (161728 as 1.617e+05), so
  68 clubs shared 19 ids. Fixed on 2026-12-27: the ids were put back by club name from the universe
  files, every one of them rounds to the value it replaced, and `export_stints.write_csv` reads the ids
  back and stops if a digit was lost. The only published result that used them was the fold grouping of
  the transfer back-test: AUC 0.632 against 0.612 became 0.625 against 0.611 (BACKTEST.md).
- 2024-25 has eleven leagues. The page used to say twelve for every season.
