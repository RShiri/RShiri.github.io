"""A club id must reach the file whole. At four significant digits Newcastle (10261) and Manchester United (10260) were one club."""
import json
import re
from pathlib import Path

import pandas as pd
import pytest

from pipeline import export_stints
from pipeline.sources import fotmob

DATA = export_stints.DATA
PAGE = Path(__file__).resolve().parent.parent
FILES = [("stints.csv", "team", "team_id"), ("transfers.csv", "prev_team", "prev_team_id"), ("transfers.csv", "new_team", "new_team_id")]


@pytest.fixture(scope="module")
def club_of():
    """Club name -> FotMob's id, from the universe files, which never went through the CSV writer."""
    out = {}
    for f in DATA.glob("universe_*.json"):
        for p in json.loads(f.read_text(encoding="utf-8"))["players"]:
            out.setdefault(p["team"], set()).add(str(p["team_id"]))
    return out


def test_the_writer_keeps_every_digit(tmp_path):
    clubs = {"Newcastle United": 10261, "Manchester United": 10260, "Aldosivi": 161728, None: None}
    rows = pd.DataFrame([{"match_id": i, "date": "2025-09-01", "league": "ENG1", "team": t, "teamId": c, "player_id": i,
                          "player": f"P{i}", "position": "DC", "minutes": 90} for i, (t, c) in enumerate(clubs.items())])
    for c in fotmob.SUM_COLS:
        rows[c] = 1234.5678
    out = export_stints.stints(fotmob.from_match_rows(rows))
    export_stints.write_csv(out, tmp_path / "s.csv", ids=("team_id",))
    back = pd.read_csv(tmp_path / "s.csv", dtype=str, keep_default_na=False)
    assert dict(zip(back["name"], back["team_id"])) == {"P0": "10261", "P1": "10260", "P2": "161728", "P3": ""}
    assert set(back["goals"]) == {"1235"}                      # measurements stay at four digits


def test_a_lost_digit_stops_the_export_and_keeps_the_old_file(tmp_path, monkeypatch):
    path = tmp_path / "s.csv"
    path.write_text("the old file")
    real = pd.DataFrame.to_csv
    monkeypatch.setattr(pd.DataFrame, "to_csv", lambda self, p, **kw: real(self.astype(float), p, **kw))
    with pytest.raises(SystemExit):
        export_stints.write_csv(pd.DataFrame({"team_id": [10260, 10261]}), path, ids=("team_id",))
    assert path.read_text() == "the old file" and len(list(tmp_path.iterdir())) == 1


@pytest.mark.parametrize("name, team, col", FILES)
def test_the_shipped_files_hold_whole_ids(name, team, col, club_of):
    d = pd.read_csv(DATA / name, usecols=[team, col], dtype=str, keep_default_na=False).drop_duplicates()
    d = d[d[team] != ""]
    assert d[col].str.fullmatch(r"\d+").all()
    known = d[d[team].isin(club_of)]
    assert len(known) > 0.9 * len(d) and all({i} == club_of[t] for t, i in known.itertuples(index=False))


def test_moved_means_two_different_clubs():
    t = pd.read_csv(DATA / "transfers.csv", usecols=["prev_team_id", "new_team_id", "status"])
    t = t[t["status"] != "gone"]
    assert ((t["prev_team_id"] != t["new_team_id"]) == (t["status"] == "moved")).all()


def test_what_the_pages_say_about_the_back_test():
    r = json.loads((DATA / "backtest_train.json").read_text(encoding="utf-8"))
    m = json.loads((DATA / "transfer_model.json").read_text(encoding="utf-8"))
    auc = {k: r["metrics"][k]["auc"] for k in ("model", "prev_share")}
    assert (m["auc"], m["auc_prev_share"]) == (auc["model"], auc["prev_share"])
    gap = r["model_minus_prev_share"]
    includes_zero = all(gap[k][0] < 0 < gap[k][1] for k in ("auc", "brier"))
    test_page, index, readme = ((PAGE / f).read_text(encoding="utf-8") for f in ("backtest.html", "index.html", "README.md"))
    assert includes_zero and "That gain could be chance" in test_page          # if this fails, rewrite the sentence, not the test
    assert index.count("a gain that could be chance") == 2
    assert f"AUC {auc['model']:.2f} against {auc['prev_share']:.2f}" in index
    assert f"AUC {auc['model']:.3f} against {auc['prev_share']:.3f}" in re.sub(r"\s+", " ", readme)


def test_movers_and_stayers_with_900_minutes_twice():
    def main_club(season):
        ps = json.loads((DATA / f"universe_{season}.json").read_text(encoding="utf-8"))["players"]
        return {p["id"].split("@")[0]: p for p in sorted(ps, key=lambda p: p["minutes"])}
    a, b = main_club("2024-25"), main_club("2025-26")
    under = {moved: [b[i]["team_share"] < 0.5 for i in a if i in b and (a[i]["team_id"] != b[i]["team_id"]) == moved] for moved in (True, False)}
    moved, stayed = (round(100 * sum(under[k]) / len(under[k])) for k in (True, False))
    assert f"{moved}% of movers played under half the minutes the next season, against {stayed}% of players who stayed" in (PAGE / "backtest.html").read_text(encoding="utf-8")
