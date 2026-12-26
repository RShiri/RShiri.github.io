"""Small files for the page, so a phone does not download a whole season to search a name.

  data/page/<season>/index.json   every player's name, club, league, position, age, value, minutes
                                  and overall score, plus the season's meta. Loaded first.
  data/page/<season>/<GROUP>.json one position's per-90s, percentiles, season totals and learned
                                  vector (pipeline/embedding.py). Loaded when that position is opened.

Everything is columnar (one array per field), which compresses far better than one object per
player. The full universe_<season>.json files stay as the pipeline's output and other code's input;
strengths, weaknesses and the similar lists are left out because the page derives them.

  python -m pipeline.page_data
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from . import embedding

DATA = Path(__file__).resolve().parent.parent / "data"
TOTALS = ["goals", "assists", "xg", "xa", "shots", "key_passes"]
# meta the page never reads, or that lives in the group files
DROP_META = {"score_note", "xg_scale"}


def short_id(pid: str):
    """'fotmob:123' -> 123; 'fotmob:123@ENG1' -> '123@ENG1'. The page puts the prefix back."""
    s = pid.removeprefix("fotmob:")
    return int(s) if s.isdigit() else s


def lookup(values) -> tuple[list, dict]:
    uniq = sorted(set(values), key=lambda v: (v is None, str(v)))
    return uniq, {v: i for i, v in enumerate(uniq)}


def index(u: dict, seasons_seen: dict[str, int]) -> dict:
    ps = sorted(u["players"], key=lambda p: list(u["meta"]["groups"]).index(p["group"]))
    teams, ti = lookup((p["team"], p["team_id"]) for p in ps)
    countries, ci = lookup(p.get("country") for p in ps)
    leagues = u["meta"]["leagues"]
    groups = list(u["meta"]["groups"])
    return {"meta": {k: v for k, v in u["meta"].items() if k not in DROP_META},
            "teams": teams, "countries": countries, "groups": groups,
            "id": [short_id(p["id"]) for p in ps], "name": [p["name"] for p in ps],
            "team": [ti[(p["team"], p["team_id"])] for p in ps],
            "country": [ci[p.get("country")] for p in ps],
            "league": [leagues.index(p["league"]) for p in ps],
            "group": [groups.index(p["group"]) for p in ps],
            "age": [p.get("age") for p in ps], "value": [p.get("value_eur") for p in ps],
            "minutes": [p["minutes"] for p in ps], "score": [p.get("score") for p in ps],
            # In how many of the data's seasons he has a profile: one season is thinner evidence.
            "seasons": [seasons_seen[p["id"].split("@")[0]] for p in ps]}


def group_file(u: dict, group: str, vectors: dict[str, list[int]]) -> dict:
    ps = [p for p in u["players"] if p["group"] == group]
    metrics = u["meta"]["groups"][group]["metrics"]
    out = {"group": group, "n": len(ps), "first": short_id(ps[0]["id"]), "last": short_id(ps[-1]["id"]),
           "matches": [p["matches"] for p in ps], "starts": [p.get("starts") for p in ps],
           "rating": [p.get("rating") for p in ps], "team_share": [p.get("team_share") for p in ps],
           # Only a player who started in more than one position needs the split.
           "positions": {str(i): p["positions"] for i, p in enumerate(ps) if len(p.get("positions") or {}) > 1},
           "totals": {t: [p["totals"].get(t) for p in ps] for t in TOTALS},
           "extras": {str(i): p["extras"] for i, p in enumerate(ps) if p.get("extras")},
           "per90": {m: [p["per90"].get(m) for p in ps] for m in metrics},
           "pct": {m: [p["pct"].get(m) for p in ps] for m in metrics},
           "pct_league": {m: [p["pct_league"].get(m) for p in ps] for m in metrics}}
    if vectors:
        out["vec"] = [vectors[p["id"]] for p in ps]
    return out


def dump(path: Path, obj) -> int:
    path.parent.mkdir(parents=True, exist_ok=True)
    text = json.dumps(obj, ensure_ascii=False, separators=(",", ":"))
    path.write_text(text, encoding="utf-8")
    return len(text.encode())


def look_alikes(data: Path) -> dict | None:
    """What the page needs from the embedding: score weights, the scale, and the test result."""
    if not (data / "embedding.json").exists():
        return None
    m = json.loads((data / "embedding.json").read_text(encoding="utf-8"))
    out = {"scale": m["scale"], "groups": {g: {k: v[k] for k in ("c", "q", "self_quantiles")} for g, v in m["groups"].items()}}
    if (data / "embedding_eval.json").exists():
        t = json.loads((data / "embedding_eval.json").read_text(encoding="utf-8")).get("test")
        if t:
            out["test"] = {"query": t["query"], "target": t["target"], "n": t["all"]["n"], "moved_n": t["changed_club"]["n"],
                           **{f"{who}_{m_}": t[cut]["methods"][m_]["hit8"] for who, cut in (("all", "all"), ("moved", "changed_club"))
                              for m_ in ("learned", "current")}, "random": t["all"]["random"]["hit8"]}
    return out


def build(data: Path = DATA) -> dict[str, dict[str, int]]:
    seasons = json.loads((data / "seasons.json").read_text(encoding="utf-8"))["seasons"]
    us = {s: json.loads((data / f"universe_{s}.json").read_text(encoding="utf-8")) for s in seasons}
    seen: dict[str, int] = {}
    for u in us.values():
        for base in {p["id"].split("@")[0] for p in u["players"]}:
            seen[base] = seen.get(base, 0) + 1
    la = look_alikes(data)
    model = embedding.load_model(data) if la else None
    sizes = {}
    for s, u in us.items():
        vec = embedding.vectors(model, s, data) if model else {}
        ix = index(u, seen)
        if la:
            ix["meta"]["look_alikes"] = la
        folder = data / "page" / s
        sizes[s] = {"index": dump(folder / "index.json", ix)}
        for g in u["meta"]["groups"]:
            sizes[s][g] = dump(folder / f"{g}.json", group_file(u, g, vec))
    return sizes


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", type=Path, default=DATA)
    for s, files in build(ap.parse_args().data).items():
        print(s, {k: f"{v // 1024}KB" for k, v in files.items()})


if __name__ == "__main__":
    main()
