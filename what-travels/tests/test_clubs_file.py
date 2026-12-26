"""The list of clubs in data/clubs.csv and the ids in Scout Finder's stints.csv are the same clubs."""
import unicodedata

import pandas as pd

from travel.settings import ROOT, STINTS


def plain(s):
    return "".join(c for c in unicodedata.normalize("NFKD", s) if not unicodedata.combining(c))


def test_the_list_and_the_file_agree():
    listed = pd.read_csv(ROOT / "data" / "clubs.csv").set_index("team").club_id
    s = pd.read_csv(STINTS, usecols=["team", "team_id"]).dropna().drop_duplicates()
    ours = s.team.map(plain).map(listed)
    known = ours.notna()                                  # a club that joins later is not in the list
    assert known.mean() > 0.9 and (ours[known] == s.team_id[known]).all()
