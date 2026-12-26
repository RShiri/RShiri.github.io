"""Run the SQL and hand back data frames."""
import duckdb
import numpy as np
import pandas as pd

from .clubs import CLUBS
from .settings import METRICS, ROOT, STINTS


def build(stints=STINTS, clubs=CLUBS):
    con = duckdb.connect()
    con.execute("SET VARIABLE stints = ?", [str(stints)])
    con.execute("SET VARIABLE clubs = ?", [str(clubs)])
    for f in sorted((ROOT / "sql").glob("*.sql")):
        con.execute(f.read_text())
    return {t: con.execute(f"SELECT * FROM {t} ORDER BY ALL").df() for t in ("spells", "pairs", "league_level", "club_level")}


class Context:
    """Position averages per 90 of a league and of a club, looked up for many rows at once."""

    def __init__(self, tables, club_k=10.0):
        self.k = club_k
        self.league = tables["league_level"].set_index(["starts_at", "league", "pos"])
        self.club = tables["club_level"].groupby(["starts_at", "team_id", "pos"])[["n90"] + METRICS].sum()
        # A club is compared with the league it played in, so that a promoted club is judged by its own old league.
        c = tables["club_level"].sort_values("n90").groupby(["starts_at", "team_id"]).tail(1)
        self.club_league = c.set_index(["starts_at", "team_id"])["league"]

    def league_rate(self, start, league, pos, m):
        t = self.league.reindex(pd.MultiIndex.from_arrays([start, league, pos]))
        return (t[m] / t["n90"]).to_numpy(float)

    def club_ratio(self, start, team_id, pos, m, minus=0.0, minus_n90=0.0):
        """How much this position does at the club, as a multiple of its league. 1 when nothing is known.

        minus: the player's own part, so that he is not compared with himself."""
        start, team_id = np.asarray(start), np.asarray(team_id)
        t = self.club.reindex(pd.MultiIndex.from_arrays([start, team_id, pos]))
        lg = self.club_league.reindex(pd.MultiIndex.from_arrays([start, team_id])).to_numpy(object)
        base = self.league_rate(start, lg, pos, m)
        total = np.nan_to_num(t[m].to_numpy(float) - minus)
        n90 = np.maximum(np.nan_to_num(t["n90"].to_numpy(float) - minus_n90), 0)
        ratio = (np.maximum(total, 0) / base + self.k) / (n90 + self.k)
        return np.where(np.isnan(ratio), 1.0, ratio)
