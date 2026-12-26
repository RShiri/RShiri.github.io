"""What the page loads: a few numbers at once, the real moves next, and everything else only when it is asked for."""
import json

import numpy as np
import pandas as pd

from . import evaluate as E
from . import model as M
from .settings import METRICS, MIN_AFTER_TEST, NO_HISTORY, POSITIONS, ROOT, TEST_START

FULL = 10                                           # full matches before and after, to talk about what a player keeps
SEASON = 25                                         # full matches the range of an imagined move is given for


def write(name, obj):
    path = ROOT / "out" / "page" / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, ensure_ascii=False, separators=(",", ":")) + "\n", encoding="utf-8")
    return path


def retention(train, j, out):
    """The share of a player's edge that survives, for those who stayed and those who moved, in two separate seasons."""
    res = {}
    for m in METRICS:
        res[m] = {}
        for name, moved in (("stayed", False), ("moved", True)):
            a = train[(train.moved == moved) & (train.n90_a >= FULL) & (train.n90_b >= FULL)]
            first = E.kept(a[f"{m}_own"], a[f"{m}_true"], a.n90_b)
            k = ((j.moved == moved) & (j.n90_a >= FULL) & (j.n90 >= MIN_AFTER_TEST)).to_numpy()
            # "before" against the average of the league he left, as in training
            second = E.kept(j[f"{m}_own"].to_numpy(float)[k], out["truth"][m][k], j.n90.to_numpy(float)[k])
            res[m][name] = {"learned": first, "repeat": second}
    return res


def moves(j, out, fc):
    """The real moves with the frozen forecast and what happened. The range is for the matches he has played."""
    j = j.reset_index(drop=True)
    n = j.n90.to_numpy(float)
    cols = {}
    for m in METRICS:
        base = out["base"][m]
        lo, hi = fc.spread(m, out["model"][m], base, n)
        cols[m] = np.column_stack([j[f"{m}_before"], out["model"][m] * base, lo * base, hi * base, out["truth"][m] * base]).round(2)
    order = [i for i in np.argsort(-n, kind="stable") if j.moved[i] and n[i] >= MIN_AFTER_TEST]
    return [{"id": j.player_id[i][7:], "name": j.name[i], "pos": j.pos[i], "from": [j.team_a[i], j.league_a[i]], "to": [j.team_b[i], j.league_b[i]],
             "before": round(float(j.n90_a[i]), 1), "after": round(float(n[i]), 1), "pass_share": [round(float(j.passes_old[i]), 2), round(float(j.passes_new[i]), 2)],
             "v": [cols[m][i].tolist() for m in METRICS]} for i in order]


def anyone(tables, pairs, train, fc):
    """All a browser needs to forecast any move into a club of 2026-27: totals, averages, the model, past routes."""
    s = tables["spells"]
    last = s[(s.starts_at == TEST_START - 12) & ~s.league.isin(NO_HISTORY)]
    players = last[last.n90 >= FULL].sort_values("n90", ascending=False).drop_duplicates("player_id").sort_values("name")
    now = s[(s.starts_at == TEST_START) & ~s.league.isin(NO_HISTORY)]
    clubs = now.groupby("team_id").agg(team=("team", lambda x: x.mode()[0]), league=("league", lambda x: x.mode()[0]))
    old = last.groupby("team_id").agg(team=("team", lambda x: x.mode()[0]), league=("league", lambda x: x.mode()[0]))
    both = clubs.combine_first(old)                 # clubs relegated out of these leagues are still someone's old club
    ids = list(both.sort_values("team").index)
    where = {c: i for i, c in enumerate(ids)}
    level = tables["club_level"]
    level = level[(level.starts_at == TEST_START - 12) & level.team_id.isin(ids)]
    played_in = level.sort_values("n90").groupby("team_id").tail(1).set_index("team_id").league
    work = {}
    for r in level.groupby(["team_id", "pos"])[["n90"] + METRICS].sum().reset_index().itertuples():
        work.setdefault(where[r.team_id], {})[r.pos] = [round(r.n90, 2)] + [int(getattr(r, m)) for m in METRICS]
    base = tables["league_level"]
    base = base[(base.starts_at == TEST_START - 12) & ~base.league.isin(NO_HISTORY)]
    rates = {}
    for r in base.itertuples():
        rates.setdefault(r.league, {})[r.pos] = [round(getattr(r, m) / r.n90, 5) for m in METRICS]
    gone = train[train.new_league]
    routes = {f"{a}>{b}": int(n) for (a, b), n in gone.groupby(["league_a", "league_b"]).size().items()}
    return {
        "metrics": METRICS, "positions": POSITIONS, "leagues": fc.leagues, "season": SEASON,
        "players": [[p.player_id[7:], p.name, p.pos, None if pd.isna(p.age) else int(p.age), where[p.team_id], p.league, round(p.n90, 2)]
                    + [int(getattr(p, m)) for m in METRICS] for p in players.itertuples(index=False)],
        "clubs": [[both.team[c], clubs.league.get(c), played_in.get(c), work.get(where[c], {})] for c in ids],
        "rates": rates, "routes": routes, "same_league": int((train.moved & ~train.new_league).sum()),
        "model": {m: [f["k"], round(f["intercept"], 6), [round(float(x), 6) for x in f["coef"]], round(f["real"], 6), round(f["phi"], 6),
                      round(f["q10"], 6), round(f["q90"], 6)] for m, f in fc.fits.items()},
    }
