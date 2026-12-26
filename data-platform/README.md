# Football data warehouse

RSoccer publishes every match as a file: shots, passes, goals and line-ups of 4,374 matches in seven competitions. Good
for a web page that shows one match, useless for a question about all of them. This turns the files into tables you can
query, and checks that the tables are right.

Python, DuckDB and SQL. Page with the results: https://rshiri.github.io/data-platform/

| | |
|---|---|
| Matches | 4,625 played, 4,374 with every shot and pass |
| Shots | 114,104 |
| Passes | 4,286,808 |
| Goals | 12,711 (416 own goals) |
| Players, clubs | 4,750 and 161 |
| First load | about 45 s for 4,401 files (348 MB) |
| After one update (392 files) | about 8 s |
| Nothing changed | under 1 s |

Counts up to 21 December 2026, times on a 4-core Linux machine. `out/run.json` and `out/counts.json` hold the exact ones.

## How the data flows

```mermaid
flowchart LR
  subgraph files[RSoccer files]
    M[one per match]
    S[one per season]
    C[one per competition]
  end
  subgraph bronze[Bronze: as it came]
    BM[match_headers, match_shots, match_goals,<br/>match_lineups, match_passes]
    BS[season_matches, season_standings,<br/>season_players, season_shots]
    BC[competitions]
  end
  subgraph silver[Silver: typed, one id each]
    T[team_names, teams]
    MA[matches]
    A[appearances, players]
    SH[shots, goals, passes]
  end
  subgraph gold[Gold: ready to answer]
    TM[team_matches, team_seasons]
    P[player_seasons, player_finishing]
    G[game_states, xg_calibration]
  end
  M --> BM --> MA --> A --> SH
  S --> BS --> T --> MA
  C --> BC --> A
  SH --> TM & P & G
  gold --> Q[8 questions]
  silver & gold --> K[28 checks]
  K & Q --> J[out/*.json] --> W[the page]
```

## Run it

```
git clone https://github.com/RShiri/RSoccer          # the source, only read
pip install -r requirements.txt
python run.py --source ../RSoccer                    # load what changed, build, check, write out/*.json
python run.py --source ../RSoccer --full             # from an empty database
python -m pytest                                     # 32 tests on a tiny source, no download
```

The database is `warehouse.duckdb` (git-ignored). Exit code 1 means a check failed, 2 that the run stopped.

## How it works

* **`sql/bronze`** creates the tables. `warehouse/load.py` fills them: a file is known by its path and the SHA-256 of its
  content, so only new and changed files are read. Each batch is one transaction; a broken file leaves the last good rows.
* **`sql/silver`, `sql/gold`**: one file is one `SELECT` and becomes one table. `warehouse/models.py` finds a model's
  inputs in its SQL, orders the models, and skips the ones whose SQL and inputs did not change.
* **`sql/checks`**: one file is one query that returns the rows that break a rule.
* **`sql/questions`**: the SQL behind the page. The numbers in each answer are filled in from the result.

| Table | One row per | What it is for |
|---|---|---|
| `silver.matches` | match | who, when, the score, whether its events exist |
| `silver.team_names`, `silver.teams` | spelling, club | 166 spellings, 161 clubs |
| `silver.appearances`, `silver.players` | player in a match, player | a line-up has names and no ids: the id is looked up in four steps, and the step is kept |
| `silver.shots`, `silver.goals`, `silver.passes` | event | typed, with ids for the club and the player |
| `silver.points_deductions` | club and season | three deductions, two of them missing from the source |
| `gold.team_matches`, `gold.team_seasons` | side of a match, club and season | the table rebuilt from results, next to xG |
| `gold.player_seasons` | player, club and season | totals counted from line-ups, split when a player moves |
| `gold.player_finishing` | player | goals against xG, with how unusual the gap is |
| `gold.game_states` | side and state | minutes and shots while ahead, level and behind |

## Checks

A check is `error` (the warehouse would be wrong, no row allowed) or `warn` (the source says something odd). A warning
keeps the number of rows already explained; one row more fails the run. Of 28 checks, 16 are clean and 12 have known
findings. The ones that matter most:

* 74 season totals sit under the wrong club. Past seasons keep one row for a player who moved: Cole Palmer's 22 goals of
  2023-24 are listed under Manchester City. The warehouse counts from line-ups instead.
* The published Premier League table of 2023-24 leaves out the points taken from Everton and Nottingham Forest.
* Four cup ties that went to extra time keep the score after 90 minutes. Inter 4-3 Barcelona is stored as 3-3.
* 65 match files of 2025-26 have the planned date of the round and not the day of the match, up to 53 days off.
* Ligat HaAl scored 279 goals from 335 xG. Its events come from another source than the ones the xG model was trained on.

## Decisions

* **DuckDB and not a server.** 350 MB and one user. The whole warehouse is a file, and most of the SQL is standard.
* **A small runner and not dbt or Airflow.** The part that orders models and skips work is about 100 lines here. With more
  people or more sources, dbt for the models and a scheduler around it would be the better choice.
* **Bronze is JSON, passes are columns.** JSON keeps fields nothing uses yet. Four million passes in JSON would be mostly
  key names.
* **Load by file, rebuild tables whole.** Building all of silver and gold takes three seconds, so row-by-row updates would
  add bugs and save nothing.
* **Unknown is null, never 0.** A match without events has no xG. A side without a shot has 0.
* **Two id spaces.** Players of Ligat HaAl have Sofascore ids and all others WhoScored ids. Nothing stops the two from
  using the same number, so ids carry a prefix.

## Limits

* The source is RSoccer's published files. The xG model and the definitions of a shot and a pass are RSoccer's.
* Run by hand. The page shows the last run and says when it was.
* Champions League 2022-23 and 2023-24 have results only.
* Assist totals are not used: seasons before 2026-27 count too few.
* A goal in first-half stoppage time has a minute above 45, so it can overlap with the start of the second half in
  `gold.game_states`. The minutes for each state are close, not exact.
* Ligat HaAl is loaded and checked, and left out of answers that compare leagues.
