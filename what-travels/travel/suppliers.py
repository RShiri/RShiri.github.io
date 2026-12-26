"""Two suppliers, one player: may the second one be used to score forecasts made from the first?

The forecasts are built on FotMob's season totals, which end on 14 October 2026. The matches after that day are in
RSoccer, from WhoScored's events. Before a single forecast is scored, this file answers two questions on the weeks
that both suppliers cover:

  1. Is it the same player? The link is the FotMob id inside RSoccer's photo address. It is trusted only when the
     two count the same shots and key passes for him.
  2. Is it the same number? A metric passes when the totals agree within 2% and the players' correlation is above
     0.99. Tackles, xG and xA carry the same name in both and are not the same thing.
"""
from pathlib import Path

import numpy as np
import pandas as pd

from .settings import CUT, METRICS

LEAGUES = {"epl": "ENG1", "laliga": "ESP1", "seriea": "ITA1", "bundesliga": "GER1", "ligue1": "FRA1"}
NAMES = {"shots": "shots", "keyPasses": "key_passes", "dribbles": "dribbles", "passes": "passes",
         "interceptions": "interceptions", "aerials": "aerials_won", "clearances": "clearances",
         "touches": "touches", "fouls": "fouls", "tackles": "tackles", "xg": "xg", "xa": "xa"}
WITHIN, AT_LEAST = 0.02, 0.99


def read(rsoccer):
    """Every player-match of 2026-27 in five leagues, with the player's FotMob id."""
    parts = []
    for folder, league in LEAGUES.items():
        d = Path(rsoccer) / folder / "database"
        rows = pd.read_csv(d / "player_match_stats.csv")
        who = pd.read_csv(d / "players.csv").drop_duplicates("pid").set_index("pid")
        ids = "fotmob:" + who.photo.str.extract(r"/(\d+)\.png")[0]
        parts.append(rows.assign(league=league, player_id=rows.player_id.map(ids)))
    out = pd.concat(parts, ignore_index=True)
    return out[["league", "date", "match_id", "team", "player_id", "player", "position", "minutes"] + list(NAMES)].rename(columns=NAMES)


def totals(rows):
    keep = rows[rows.player_id.notna()]
    return keep.groupby(["player_id", "league"], as_index=False)[["minutes"] + list(NAMES.values())].sum()


def compare(rows, stints):
    """The overlap: the same players over the same weeks, one table."""
    both = totals(rows[rows.date <= CUT]).merge(stints[stints.season == "2026-27"], on=["player_id", "league"], suffixes=("_w", "_f"))
    ratio = both.minutes_w.sum() / both.minutes_f.sum()
    # A match one supplier has and the other does not is not a disagreement about counting.
    same_weeks = (both.minutes_w / ratio - both.minutes_f).abs() <= 0.08 * both.minutes_f + 5
    return both, both[same_weeks]


def agreement(both):
    rows = []
    for m in NAMES.values():
        w, f = both[f"{m}_w"].astype(float), both[f"{m}_f"].astype(float)
        ratio, r = w.sum() / f.sum(), np.corrcoef(w, f.fillna(0))[0, 1]
        rows.append({"metric": m, "ratio": round(float(ratio), 3), "r": round(float(r), 4),
                     "identical": round(float((w - f).abs().lt(0.05).mean()), 3),
                     "passes": bool(abs(ratio - 1) <= WITHIN and r >= AT_LEAST), "used": m in METRICS})
    return pd.DataFrame(rows)


def run(rsoccer, stints):
    rows = read(rsoccer)
    everyone, both = compare(rows, stints)
    agree = agreement(both)
    failed = set(agree[agree.used & ~agree.passes].metric)
    if failed:
        raise SystemExit(f"the suppliers do not count {sorted(failed)} the same way; not scoring on them")
    same_player = (both.shots_w == both.shots_f) & (both.key_passes_w == both.key_passes_f)
    minutes = float(both.minutes_w.sum() / both.minutes_f.sum())          # WhoScored counts stoppage time
    wrong = set(both[~((both.shots_w - both.shots_f).abs() + (both.key_passes_w - both.key_passes_f).abs()).le(2)].player_id)

    later = rows[rows.date > CUT]
    after = later[later.player_id.notna() & ~later.player_id.isin(wrong)]
    table = after.groupby(["player_id", "league"], as_index=False).agg(
        name=("player", "first"), team=("team", "last"), clubs=("team", "nunique"), matches=("match_id", "nunique"),
        minutes=("minutes", "sum"), **{m: (m, "sum") for m in METRICS})
    table["n90"] = (table.minutes / minutes / 90).round(3)
    info = {"cut": CUT, "last_match": str(later.date.max()), "matches_after": int(later.match_id.nunique()),
            "players_compared": int(len(both)), "players_in_both": int(len(everyone)),
            "same_shots_and_key_passes": round(float(same_player.mean()), 4), "links_refused": len(wrong),
            "rows_without_link": round(float(later.player_id.isna().mean()), 4), "minutes_ratio": round(minutes, 4),
            "metrics": agree.to_dict("records")}
    return table.drop(columns="minutes"), info
