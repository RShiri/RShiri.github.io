"""The SQL, on a handful of made-up players."""
import pandas as pd
import pytest

from travel import tables
from travel.settings import METRICS

COLS = ["player_id", "name", "league", "season", "team", "team_id", "pos_group", "minutes", "age", "value_eur"]


def world(tmp_path, rows):
    df = pd.DataFrame([dict(zip(COLS, r)) for r in rows])
    for i, m in enumerate(METRICS):
        df[m] = (df.minutes / 90 * (i + 1)).round().astype(int)
    df.to_csv(tmp_path / "stints.csv", index=False)
    return tables.build(tmp_path / "stints.csv")


def test_a_move_from_brazil_is_a_before_and_an_after(tmp_path):
    p = world(tmp_path, [
        ("fotmob:1", "A", "BRA1", "2025-26", "Santos", 1, "W", 1800, 20, 1),     # calendar 2025
        ("fotmob:1", "A", "POR1", "2025-26", "Porto", 2, "W", 900, 20, 1),       # from August 2025
    ])["pairs"]
    assert len(p) == 1 and p.league_a[0] == "BRA1" and p.league_b[0] == "POR1" and p.moved[0] and p.new_league[0]


def test_the_latest_earlier_season_is_used(tmp_path):
    p = world(tmp_path, [
        ("fotmob:1", "A", "POR1", "2024-25", "Porto", 2, "W", 2700, 20, 1),
        ("fotmob:1", "A", "BRA1", "2025-26", "Santos", 1, "W", 900, 20, 1),
        ("fotmob:1", "A", "POR1", "2025-26", "Porto", 2, "W", 900, 20, 1),
    ])["pairs"]
    last = p[p.to_start == p.to_start.max()]
    assert list(last.team_a) == ["Santos"]


def test_two_spellings_of_a_club_are_not_a_move(tmp_path):
    p = world(tmp_path, [
        ("fotmob:1", "A", "ARG1", "2024-25", "Lanús", 9, "CB", 1800, 20, 1),
        ("fotmob:1", "A", "ARG1", "2025-26", "Lanus", 9, "CB", 1800, 20, 1),
    ])["pairs"]
    assert not p.moved[0]


def test_clubs_whose_ids_were_rounded_together_stay_apart(tmp_path):
    p = world(tmp_path, [
        ("fotmob:1", "A", "ENG1", "2024-25", "Manchester United", 10260, "W", 1800, 20, 1),
        ("fotmob:1", "A", "ENG1", "2025-26", "Newcastle United", 10260, "W", 1800, 20, 1),
    ])["pairs"]
    assert p.moved[0]


def test_every_club_has_one_name(real):
    s = real[0]["spells"]
    names = s.assign(team=s.team.str.normalize("NFKD").str.encode("ascii", "ignore")).groupby(["season", "league", "team_id"]).team.nunique()
    assert names.max() <= 2 and (names == 2).sum() <= 4      # Botafogo, Bragantino, Santos and Central Córdoba


def test_goalkeepers_and_short_seasons_are_left_out(tmp_path):
    p = world(tmp_path, [
        ("fotmob:1", "K", "ENG1", "2024-25", "X", 1, "GK", 3000, 20, 1), ("fotmob:1", "K", "ENG1", "2025-26", "X", 1, "GK", 3000, 20, 1),
        ("fotmob:2", "S", "ENG1", "2024-25", "X", 1, "FW", 400, 20, 1), ("fotmob:2", "S", "ENG1", "2025-26", "X", 1, "FW", 3000, 20, 1),
    ])["pairs"]
    assert len(p) == 0


def test_a_player_is_not_compared_with_himself(tmp_path):
    t = world(tmp_path, [
        ("fotmob:1", "A", "ENG1", "2024-25", "X", 1, "FW", 1800, 20, 1), ("fotmob:2", "B", "ENG1", "2024-25", "Y", 2, "FW", 1800, 20, 1)])
    ctx, first = tables.Context(t), t["spells"].set_index("team").team_id["X"]
    alone = ctx.club_ratio([12 * 2024 + 7], [first], ["FW"], "shots", minus=20, minus_n90=20)
    assert alone[0] == pytest.approx(1.0)                                         # nobody else there: an average club
    assert ctx.club_ratio([12 * 2024 + 7], [77], ["FW"], "shots")[0] == 1.0       # a club never seen
