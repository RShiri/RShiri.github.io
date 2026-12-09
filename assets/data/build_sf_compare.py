"""Build assets/data/sf_compare.json for the home page's live player comparison.

A small slice of Scout Finder's 2025-26 universe: the 25 highest-scored players of each
position group (minutes >= 1,350) plus the 10 best of each group in the Israeli league,
with their percentiles and the group's metric labels (taken from scout-finder/index.html).

    py assets/data/build_sf_compare.py
"""
import json
import os
import re

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
U = json.load(open(os.path.join(ROOT, "scout-finder", "data", "universe_2025-26.json"), encoding="utf-8"))
html = open(os.path.join(ROOT, "scout-finder", "index.html"), encoding="utf-8").read()
LAB = {k: [en, he] for k, en, he in re.findall(r'(\w+): \["([^"]+)", "([^"]+)", \d', html)}

groups = U["meta"]["groups"]


def level(p):
    """The overall level before it is re-ranked to 0-100: mean of the group's percentiles.
    The 0-100 score saturates at the top (the best 1% all read 100), so the page shows the
    rank inside the group instead, ordered by score and then by this mean."""
    v = [p["pct"].get(k) for k in groups[p["group"]]["metrics"]]
    v = [x for x in v if x is not None]
    return sum(v) / len(v) if v else 0


RANK, OF = {}, {}
for g in groups:
    ranked = sorted((p for p in U["players"] if p["group"] == g and p["minutes"] >= 1350),
                    key=lambda p: (-(p["score"] or 0), -level(p), -p["minutes"]))
    OF[g] = len(ranked)
    for i, p in enumerate(ranked, 1):
        RANK[p["id"]] = i
keep = {}
for g in groups:
    pool = [p for p in U["players"] if p["group"] == g and p["minutes"] >= 1350]
    pool.sort(key=lambda p: (-p["score"], -p["minutes"]))
    for p in pool[:25]:
        keep[p["id"]] = p
    isr = [p for p in pool if p["league"] == "ISR1"][:10]
    for p in isr:
        keep[p["id"]] = p

players = [{"id": p["id"], "n": p["name"], "t": p["team"], "l": p["league"], "g": p["group"],
            "m": p["minutes"], "s": p["score"], "r": RANK[p["id"]], "a": p.get("age"),
            "p": [p["pct"].get(k) for k in groups[p["group"]]["metrics"]]}
           for p in sorted(keep.values(), key=lambda p: (p["group"], RANK[p["id"]]))]
out = {"season": U["meta"]["season"], "universe": len(U["players"]),
       "of": OF, "min_minutes": 1350,
       "groups": {g: [[k, *LAB.get(k, [k, k])] for k in v["metrics"]] for g, v in groups.items()},
       "players": players}
dst = os.path.join(ROOT, "assets", "data", "sf_compare.json")
json.dump(out, open(dst, "w", encoding="utf-8"), ensure_ascii=False, separators=(",", ":"))
print(len(players), "players,", os.path.getsize(dst) // 1024, "KB")
