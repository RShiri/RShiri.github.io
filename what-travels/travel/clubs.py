"""Which club is it? Until 27 December 2026 stints.csv kept four digits of FotMob's club id, so Newcastle (10261) and Manchester
United (10260) became one club, and Parma and Queens Park Rangers another. This list of names and whole ids, from Scout Finder's
universe files, was the way round it. The file now holds the same ids; the list stays because the published forecasts used it.

  python -m travel.clubs          # writes data/clubs.csv
"""
import json

import duckdb
import pandas as pd

from .settings import ROOT, STINTS

CLUBS = ROOT / "data" / "clubs.csv"


def main():
    rows = []
    for f in sorted(STINTS.parent.glob("universe_*.json")):
        d = json.loads(f.read_text(encoding="utf-8"))
        rows += [(p["league"], p["team"], int(p["team_id"])) for p in d["players"]]
    clubs = pd.DataFrame(rows, columns=["league", "team", "club_id"]).drop_duplicates()
    out = duckdb.sql("SELECT DISTINCT strip_accents(team) AS team, club_id FROM clubs ORDER BY ALL").df()
    two = out[out.duplicated("team", keep=False)]
    if len(two):
        raise SystemExit(f"one name, two clubs: {two.to_dict('records')}")
    out.to_csv(CLUBS, index=False)
    print(len(out), "names,", out.club_id.nunique(), "clubs")


if __name__ == "__main__":
    main()
