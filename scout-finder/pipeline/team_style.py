"""Club style profiles for Squad Fit, from RSoccer's team pages (La Liga, Premier League).

RSoccer computes each club's style from every event of every match (team_pages/<season>.js,
built from Ram's WhoScored scrapes). Squad Fit groups those numbers into six traits and
scores each trait as a z-score against the rest of the club's league:

  possession  possession %, short goal kicks %, long balls per game (fewer = more)
  press       block height, high turnovers, counter-press %, PPDA (lower = more)
  aerial      aerial duels won %, headed goals per game
  crossing    crosses per game
  territory   field tilt %, box entries per game
  transition  fast-break goals per game

Usage:
  python -m pipeline.team_style                 # fetch from rshiri.github.io/RSoccer
  python -m pipeline.team_style --src DIR       # or read DIR/<league>/team_pages/<season>.js
Writes data/team_style.json.
"""
from __future__ import annotations

import argparse
import json
import urllib.request
from pathlib import Path

import numpy as np

DATA = Path(__file__).resolve().parent.parent / "data"
BASE = "https://rshiri.github.io/RSoccer"
LEAGUES = {"laliga": "ESP1", "epl": "ENG1"}

# trait: [(team metric, sign)], and the club metric shown in the sentence
TRAITS = {
    "possession": ([("poss", 1), ("gkShort", 1), ("long", -1)], "poss"),
    "press":      ([("block", 1), ("highTO", 1), ("cpress", 1), ("ppda", -1)], "ppda"),
    "aerial":     ([("aerial", 1), ("headGF", 1)], "aerial"),
    "crossing":   ([("cross", 1)], "cross"),
    "territory":  ([("tilt", 1), ("box", 1)], "tilt"),
    "transition": ([("fastGF", 1)], "fastGF"),
}


def _read(league: str, season: str, src: Path | None) -> dict | None:
    if src:
        path = src / league / "team_pages" / f"{season}.js"
        if not path.exists():
            return None
        text = path.read_text(encoding="utf-8")
    else:
        try:
            with urllib.request.urlopen(f"{BASE}/{league}/team_pages/{season}.js", timeout=60) as r:
                text = r.read().decode("utf-8")
        except Exception as e:                       # a season RSoccer doesn't have yet
            print(f"skip {league} {season}: {e}")
            return None
    key = f'window.LL_TEAMPAGE["{season}"]='
    return json.loads(text[text.index(key) + len(key):].rstrip().rstrip(";"), strict=False)


def traits(page: dict) -> dict[str, dict]:
    teams = page["teams"]
    names = [n for n in teams if teams[n].get("metrics")]
    out = {n: {"traits": {}, "shown": {}, "rank": {}, "mp": teams[n].get("mp")} for n in names}
    for trait, (metrics, shown) in TRAITS.items():
        zs = []
        for m, sign in metrics:
            v = np.array([teams[n]["metrics"].get(m, [np.nan])[0] for n in names], dtype=float)
            mu, sd = np.nanmean(v), np.nanstd(v)
            zs.append(np.nan_to_num(sign * (v - mu) / (sd or 1.0)))
        z = np.mean(zs, axis=0)
        order = (-z).argsort().argsort() + 1          # 1 = most of this trait in the league
        for i, n in enumerate(names):
            out[n]["traits"][trait] = round(float(z[i]), 2)
            out[n]["rank"][trait] = int(order[i])
            out[n]["shown"][shown] = teams[n]["metrics"].get(shown, [None])[0]
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--src", type=Path, help="local RSoccer checkout (default: the live site)")
    ap.add_argument("--data", type=Path, default=DATA)
    a = ap.parse_args()
    seasons = sorted(p.stem.split("_", 1)[1] for p in a.data.glob("universe_*.json"))
    out = {"source": "RSoccer team pages (Ram's WhoScored event data)", "traits": list(TRAITS),
           "seasons": {}}
    for s in seasons:
        clubs = {}
        for league, code in LEAGUES.items():
            page = _read(league, s, a.src)
            if not page:
                continue
            for name, v in traits(page).items():
                clubs[name] = {"league": code, "n": len(page["teams"]), **v}
        if clubs:
            out["seasons"][s] = clubs
            print(s, len(clubs), "clubs")
    (a.data / "team_style.json").write_text(json.dumps(out, ensure_ascii=False, separators=(",", ":")),
                                            encoding="utf-8")


if __name__ == "__main__":
    main()
