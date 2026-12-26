"""A tiny RSoccer: one league and the cup, seven matches, written in the same file formats as the real one.

It holds one of every trap the real data has: an own goal, a cup tie whose stored score stops at 90 minutes, a
result with no file, a club spelled three ways, a player who changed club and a points deduction.
"""
import json
import os
import sys

import pytest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))

NAMES = ["Ana", "Ben", "Cid", "Dov", "Eli", "Fay", "Gil", "Hal", "Ida", "Jon", "Kai"]


def shot(team, minute, player, xg, goal=False, sit="Open Play", x=90.0, y=50.0):
    return {"team": team, "x": x, "y": y, "min": minute, "sec": 0, "player": player, "xg": xg, "goal": goal,
            "onTarget": goal, "blocked": False, "post": False, "body": "Header", "sit": sit, "big": False}


def goal(team, minute, scorer, own=False, pen=False):
    return {"team": team, "min": minute, "scorer": scorer, "assist": None, "pen": pen, "own": own}


def one_pass(team, player, x, y, ex, ey, ok=True):
    return {"team": team, "x": x, "y": y, "ex": ex, "ey": ey, "min": 1, "sec": 0, "player": player, "recv": None, "ok": ok,
            "key": False, "assist": False, "cross": False, "through": False, "prog": False}


def pack(records, names):
    """The real files' packing: column names once, player names and booleans as numbers."""
    keys = list(records[0])
    out = []
    for r in records:
        row = []
        for k in keys:
            v = r[k]
            if k in ("player", "recv", "name") and isinstance(v, str):
                if v not in names:
                    names.append(v)
                v = names.index(v)
            elif isinstance(v, bool):
                v = int(v)
            row.append(v)
        out.append(row)
    return {"_k": keys, "_v": out}


class Source:
    def __init__(self, root):
        self.root = str(root)
        self.seasons = {}

    def write(self, path, text):
        full = os.path.join(self.root, *path.split("/"))
        os.makedirs(os.path.dirname(full), exist_ok=True)
        with open(full, "w", encoding="utf-8") as fh:
            fh.write(text)

    def league(self, key, **more):
        self.write(f"leagues/{key}/league.json", json.dumps({"key": key, "name": key.title(), "country": "X", "fotmob_id": 1, **more}))

    def match(self, comp, season, mid, home, away, hs, as_, shots=(), goals=(), passes=(), ids=(None, None), detail=True, packed=True, **more):
        sides = {"home": home, "away": away}
        xg = {s: round(sum(x["xg"] for x in shots if x["team"] == s), 3) for s in sides}
        n = [sum(x["team"] == s for x in shots) for s in sides]
        rec = {"id": mid, "date": "2026-09-01", "kickoff": "2026-09-01T18:00:00+00:00", "matchday": 1, "home": home, "away": away,
               "home_id": ids[0], "away_id": ids[1], "hs": hs, "as": as_, "played": hs is not None, "has_events": detail,
               "xg_home": xg["home"], "xg_away": xg["away"], "stats": {"shots": n}, "ppda_home": 8.0, "ppda_away": 12.0,
               "sources": ["whoscored"] if detail else [], **more}
        s = self.seasons.setdefault((comp, season), {"matches": [], "players": {}, "shots": []})
        s["matches"].append(rec)
        s["shots"] += [{"t": sides[x["team"]], "xg": x["xg"], "g": x["goal"]} for x in shots]
        if not detail:
            return
        names, lineups = [], {}
        for side, club in sides.items():
            line = []
            for i, first in enumerate(NAMES):
                name = f"{first} {club}"
                mine = [x for x in shots if x["team"] == side and x["player"] == name]
                line.append({"num": i + 1, "name": name, "photo": "", "pos": "GK" if i == 0 else "MC", "motm": False, "rating": 6.5,
                             "g": sum(x["goal"] for x in mine), "a": 0, "xg": sum(x["xg"] for x in mine), "xa": 0.0,
                             "yc": 0, "rc": 0, "on": None, "off": None, "mins": 90})
                s["players"].setdefault((name, club), f"{len(s['players']) + 1}{comp}")
            lineups[side] = {"starters": pack(line, names) if packed else line, "subs": []}
        doc = {"home": {"name": home, "score": hs, "pens": None}, "away": {"name": away, "score": as_, "pens": None},
               "date": "2026-09-01", "stage": comp, "maxMin": 90, "goals": list(goals), "lineups": lineups, "id": mid,
               "shots": pack(list(shots), names) if packed and len(shots) > 3 else list(shots),
               "passes": pack(list(passes), names) if packed and len(passes) > 3 else list(passes)}
        if packed:
            doc.update({"_n": names, "_b": ["goal", "onTarget", "blocked", "post", "big", "ok", "key", "assist", "cross", "through", "prog", "motm"],
                        "_nk": ["name", "player", "recv"]})
        self.write(f"{comp}/matches_detail/{mid}.js", "window.MATCH_DETAIL = " + json.dumps(doc) + ";\n")

    def flush(self, deductions=None):
        """Write the season files, with a table worked out from the results in the plainest way there is."""
        for (comp, season), s in self.seasons.items():
            table = {}
            for m in s["matches"]:
                if m["played"] and m.get("stage", "league") in ("league", "group"):
                    for club, f, a in ((m["home"], m["hs"], m["as"]), (m["away"], m["as"], m["hs"])):
                        r = table.setdefault(club, {"team": club, "P": 0, "GF": 0, "GA": 0, "Pts": 0, "rank": 1})
                        r["P"] += 1
                        r["GF"] += f
                        r["GA"] += a
                        r["Pts"] += 3 if f > a else 1 if f == a else 0
            for club, points in (deductions or {}).get(comp, {}).items():
                table[club]["Pts"] -= points
            players = [{"pid": pid, "name": n, "team": t, "pos": "MC", "photo": "", "mp": 1, "mins": 90, "g": 0, "shots": 0, "xg": 0}
                       for (n, t), pid in s["players"].items()]
            self.write(f"{comp}/data/{season}.js", "// generated\nwindow.LL_DATA=window.LL_DATA||{seasons:{}};\n"
                       f'window.LL_DATA.seasons["{season}"]=' + json.dumps({"matches": s["matches"], "standings": list(table.values())}) + ";\n"
                       f'window.LL_PLAYERS["{season}"]=' + json.dumps(players) + ";\n"
                       f'window.LL_SHOTS["{season}"]=' + json.dumps(s["shots"]) + ";\n")


@pytest.fixture
def source(tmp_path):
    s = Source(tmp_path / "src")
    s.league("alpha", deductions={"2026-27": {"Reds": 2}})
    s.league("ucl", format="cup")
    ids = {"Reds": "1", "Blues": "2", "Málaga": "3"}
    s.match("alpha", "2026-27", "a1", "Reds", "Blues", 2, 1, ids=(ids["Reds"], ids["Blues"]),
            shots=[shot("home", 10, "Kai Reds", 0.3, True), shot("away", 10, "Jon Blues", 0.1), shot("home", 30, "Kai Reds", 0.2, sit="Corner"),
                   shot("away", 60, "Jon Blues", 0.5, True), shot("home", 70, "Kai Reds", 0.1)],
            goals=[goal("home", 10, "Kai Reds"), goal("away", 60, "Jon Blues"), goal("home", 80, "Ana Blues", own=True)],
            passes=[one_pass("home", "Ben Reds", 70, 50, 90, 50), one_pass("home", "Ben Reds", 99.5, 0.5, 92, 50),
                    one_pass("home", "Ben Reds", 88, 50, 92, 50), one_pass("home", "Ben Reds", 70, 50, 90, 50, ok=False)])
    s.match("alpha", "2026-27", "a2", "Blues", "Málaga", 0, 0, ids=(ids["Blues"], ids["Málaga"]), packed=False,
            shots=[shot("home", 5, "Kai Blues", 0.05), shot("away", 50, "Kai Málaga", 0.4)])
    s.match("alpha", "2026-27", "a3", "Málaga", "Reds", None, None, ids=(ids["Málaga"], ids["Reds"]), detail=False,
            kickoff="2026-09-02T18:00:00+00:00")
    s.match("ucl", "2026-27", "u1", "Reds", "Malaga", 1, 1, ids=(ids["Reds"], None), stage="SF", aet=True,
            shots=[shot("home", 20, "Kai Reds", 0.2, True), shot("away", 40, "Kai Malaga", 0.2, True), shot("home", 105, "Kai Reds", 0.2, True)],
            goals=[goal("home", 20, "Kai Reds"), goal("away", 40, "Kai Malaga"), goal("home", 105, "Kai Reds")])
    s.match("ucl", "2026-27", "u2", "AC Milan", "Reds", 1, 0, detail=False, stage="group")
    s.match("ucl", "2026-27", "u3", "Milan", "Reds", 0, 0, ids=("9", ids["Reds"]), stage="group",
            shots=[shot("home", 5, "Kai Milan", 0.05), shot("away", 50, "Kai Reds", 0.4)])
    s.flush({"alpha": {"Reds": 2}})
    return s
