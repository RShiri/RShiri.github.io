"""Look-alike quality: hit rate@8 and per-metric minutes shrinkage.

Hit rate@8: take every player who is in two seasons, search for his look-alikes in the
other season (same position group), and count how often his own other season is among
the top 8. A look-alike search that cannot find the same player a year apart is not
finding style.

Shrinkage: a per-90 rate from 400 minutes is mostly noise, so each metric's z-score is
pulled toward the group average by n / (n + k), n = 90s played. k is per metric: a
stable metric (passes) gets a small k, a noisy one (big chances created) a large one.
k comes from the season-to-season correlation r of players in both seasons:
reliability n / (n + k) = r at their typical n, so k = n * (1 - r) / r.

Because k differs between metrics, shrinking changes the shape of a player's vector and
so the cosine similarity; a single k for every metric would not change it at all.

Usage:
  python -m pipeline.similarity            # fit k, measure, write data/shrink_k.json + data/hit_rate.json
  python -m pipeline.similarity --apply    # also put meta.shrink / meta.hit_rate and the shrunk
                                           # similar lists into every data/universe_*.json
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import numpy as np

from .league_strength import ADJUSTED

DATA = Path(__file__).resolve().parent.parent / "data"
TOP_N = 8
K_MIN, K_MAX = 1.0, 60.0      # in 90s; keeps one odd metric from being ignored or frozen


def load(season: str, data: Path = DATA) -> dict:
    return json.loads((data / f"universe_{season}.json").read_text(encoding="utf-8"))


def _matrix(u: dict, group: str, cols: list[str]):
    f = u["meta"].get("league_factor", {})
    adjusted = set(u["meta"].get("adjusted") or ADJUSTED)
    ps = [p for p in u["players"] if p["group"] == group]
    x = np.array([[np.nan if p["per90"].get(m) is None else
                   p["per90"][m] * (f.get(p["league"], 1.0) if m in adjusted else 1.0)
                   for m in cols] for p in ps], dtype=float)
    n90 = np.array([p["minutes"] / 90 for p in ps], dtype=float)
    return ps, x, n90


def shared_cols(*us: dict, group: str) -> list[str]:
    cols = us[0]["meta"]["groups"].get(group, {}).get("metrics", [])
    return [m for m in cols if all(m in u["meta"]["groups"].get(group, {}).get("metrics", []) for u in us)]


def fit_k(a: dict, b: dict) -> dict[str, dict[str, float]]:
    """k per group and metric from the players in both seasons a and b."""
    out = {}
    for g in a["meta"]["groups"]:
        cols = shared_cols(a, b, group=g)
        if not cols:
            continue
        pa, xa, na = _matrix(a, g, cols)
        pb, xb, nb = _matrix(b, g, cols)
        ib = {p["id"]: i for i, p in enumerate(pb)}
        pairs = [(i, ib[p["id"]]) for i, p in enumerate(pa) if p["id"] in ib]
        if len(pairs) < 20:
            continue
        nbar = float(np.median([np.sqrt(na[i] * nb[j]) for i, j in pairs]))
        ks = {}
        for c, m in enumerate(cols):
            x = np.array([xa[i, c] for i, _ in pairs]); y = np.array([xb[j, c] for _, j in pairs])
            ok = ~np.isnan(x) & ~np.isnan(y)
            r = np.corrcoef(x[ok], y[ok])[0, 1] if ok.sum() > 10 else np.nan
            r = 0.3 if not np.isfinite(r) else max(r, 0.05)
            ks[m] = round(float(np.clip(nbar * (1 - r) / r, K_MIN, K_MAX)), 2)
        out[g] = ks
    return out


def vectors(x: np.ndarray, n90: np.ndarray, cols: list[str], k: dict[str, float] | None,
            mu: np.ndarray | None = None, sd: np.ndarray | None = None) -> np.ndarray:
    """z-scored (missing = average), optionally shrunk, unit-length rows."""
    if mu is None:
        mu, sd = np.nanmean(x, 0), np.nanstd(x, 0)
    sd = np.where(sd > 0, sd, 1.0)
    z = np.nan_to_num((x - mu) / sd)
    if k:
        kk = np.array([k.get(m, 0.0) for m in cols])
        z = z * (n90[:, None] / (n90[:, None] + kk[None, :]))
    return z / np.linalg.norm(z, axis=1, keepdims=True).clip(min=1e-9)


def hit_rate(a: dict, b: dict, k: dict | None, n: int = TOP_N) -> dict:
    """For each player in a who is also in b: is his b season among his top-n look-alikes in b?"""
    hits = total = 0
    by_group, by_minutes = {}, {}
    pool = []
    for g in a["meta"]["groups"]:
        cols = shared_cols(a, b, group=g)
        if not cols:
            continue
        pa, xa, na = _matrix(a, g, cols)
        pb, xb, nb = _matrix(b, g, cols)
        both = np.vstack([xa, xb])
        mu, sd = np.nanmean(both, 0), np.nanstd(both, 0)
        kg = (k or {}).get(g)
        va, vb = vectors(xa, na, cols, kg, mu, sd), vectors(xb, nb, cols, kg, mu, sd)
        sim = va @ vb.T
        ib = {p["id"]: i for i, p in enumerate(pb)}
        h = t = 0
        for i, p in enumerate(pa):
            j = ib.get(p["id"])
            if j is None:
                continue
            hit = int((sim[i] > sim[i, j]).sum() + 1 <= n)
            h += hit; t += 1
            band = "<900" if p["minutes"] < 900 else "900-1799" if p["minutes"] < 1800 else "1800+"
            by_minutes.setdefault(band, [0, 0]); by_minutes[band][0] += hit; by_minutes[band][1] += 1
        if t:
            by_group[g] = {"hit": round(h / t, 3), "n": t}
            pool.append(len(pb))
        hits += h; total += t
    return {"hit": round(hits / total, 3) if total else None, "n": total,
            "random": round(float(np.mean([n / p for p in pool])), 3) if pool else None,
            "by_group": by_group,
            "by_minutes": {b: {"hit": round(v[0] / v[1], 3), "n": v[1]} for b, v in by_minutes.items()}}


def similar_lists(u: dict, k: dict | None, n: int = TOP_N) -> dict[str, list[dict]]:
    """The pipeline's similar lists for one season, with shrinkage (same math as build.similar)."""
    out = {}
    for g, info in u["meta"]["groups"].items():
        cols = info["metrics"]
        ps, x, n90 = _matrix(u, g, cols)
        v = vectors(x, n90, cols, (k or {}).get(g))
        sim = v @ v.T
        np.fill_diagonal(sim, -np.inf)
        top = np.argsort(-sim, axis=1)[:, :n]
        for i, p in enumerate(ps):
            out[p["id"]] = [{"id": ps[j]["id"], "score": round(float(sim[i, j]), 3)} for j in top[i]]
    return out


def hit_summary(report: dict) -> dict:
    """The line the page shows: the full-season pair, plain v shrunk."""
    p = report["pairs"][0]
    return {"top_n": report["top_n"], "query": p["query"], "target": p["target"],
            "plain": p["plain"]["hit"], "shrunk": p["shrunk"]["hit"],
            "n": p["plain"]["n"], "random": p["plain"]["random"]}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", type=Path, default=DATA)
    ap.add_argument("--apply", action="store_true")
    a = ap.parse_args()
    seasons = sorted(p.stem.split("_", 1)[1] for p in a.data.glob("universe_*.json"))
    if len(seasons) < 3:
        raise SystemExit("needs three seasons: k is fitted on one pair and measured on another")
    U = {s: load(s, a.data) for s in seasons}
    s0, s1, s2 = seasons[-3:]
    # Out of sample: k fitted on (s2, s1) is measured on (s1, s0), and the reverse.
    k_new, k_old = fit_k(U[s2], U[s1]), fit_k(U[s1], U[s0])
    report = {
        "top_n": TOP_N,
        "note": ("Each player in two seasons searches for look-alikes in the other one, same "
                 "position. Hit = his own other season is in the top 8. k (shrinkage) is fitted "
                 "on one pair of seasons and measured on the other, so the gain is out of sample."),
        "pairs": [
            {"query": s1, "target": s0, "k_from": f"{s2}/{s1}",
             "plain": hit_rate(U[s1], U[s0], None), "shrunk": hit_rate(U[s1], U[s0], k_new)},
            {"query": s2, "target": s1, "k_from": f"{s1}/{s0}",
             "plain": hit_rate(U[s2], U[s1], None), "shrunk": hit_rate(U[s2], U[s1], k_old)},
        ],
    }
    # Shipped k: fitted on the two most recent COMPLETE seasons (full minutes = best estimate).
    k = k_old
    (a.data / "shrink_k.json").write_text(json.dumps({"fitted_on": f"{s1}/{s0}", "k": k}, indent=1),
                                          encoding="utf-8")
    (a.data / "hit_rate.json").write_text(json.dumps(report, indent=1), encoding="utf-8")
    for p in report["pairs"]:
        print(f"{p['query']} -> {p['target']}: hit@{TOP_N} {p['plain']['hit']:.3f} -> "
              f"{p['shrunk']['hit']:.3f} (n={p['plain']['n']}, random {p['plain']['random']:.3f})")
    if a.apply:
        summary = hit_summary(report)
        for s, u in U.items():
            u["meta"]["shrink"] = k
            u["meta"]["hit_rate"] = summary
            sims = similar_lists(u, k)
            for p in u["players"]:
                if p["id"] in sims:
                    p["similar"] = sims[p["id"]]
            (a.data / f"universe_{s}.json").write_text(
                json.dumps(u, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
            print("updated", s)


if __name__ == "__main__":
    main()
