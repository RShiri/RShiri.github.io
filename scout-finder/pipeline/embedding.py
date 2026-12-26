"""A learned player embedding, tested on one question: can it find the same player a year later?

The page's first look-alike search ("same numbers", pipeline/similarity.py) treats every metric
of a position as equally telling. This module learns which statistics identify a player and which
are mostly noise, from players seen in two seasons:

  1. Features. About 45 season statistics per 90 (15 for goalkeepers) from data/stints.csv,
     square-rooted (counts are skewed), z-scored inside the position and the season, and pulled
     toward average when few minutes stand behind them, by n / (n + k), k fitted per statistic.
  2. Two covariances. W: how a player differs from himself a season later (noise, form, role).
     T: how players of the position differ from each other. W is shrunk toward the pooled
     outfield W, then toward a multiple of the identity, because AM has only about 60 pairs.
  3. Projection. The directions where T is largest relative to W: linear discriminant analysis
     with one class per player. After it, one unit in any direction = one standard deviation of
     a player's own season-to-season change.
  4. Score. The log-likelihood ratio "same player" against "two different players of this
     position" when both are Gaussian (PLDA, as used in speaker recognition). It is a weighted
     dot product minus a weighted length, so the browser computes it from short vectors.

Club, league, league strength, minutes share, age, value, name and id are never features.
A team's style still leaks into its players' numbers (passes, touches), which flatters any
method on players who stayed. So players who changed club or league are reported separately.

Protocol: every choice (method, dimensions, shrinkage) is made by 5-fold cross-validation on
2024-25 -> 2025-26. 2025-26 -> 2026-27 is scored once, after the choice is written down.

  python -m pipeline.embedding --tune   # cross-validate, write the choice to data/embedding_eval.json
  python -m pipeline.embedding --test   # score the later pair once with that choice
  python -m pipeline.embedding --ship   # fit on the training pair, write data/embedding.json
"""
from __future__ import annotations

import argparse
import itertools
import json
from pathlib import Path

import numpy as np
import pandas as pd

from . import similarity

DATA = Path(__file__).resolve().parent.parent / "data"
TRAIN = ("2024-25", "2025-26")
TEST = ("2025-26", "2026-27")
GROUPS = ["GK", "CB", "FB", "DM", "CM", "AM", "W", "FW"]
TOP_N = 8
FOLDS = 5

OUTFIELD = ["goals", "assists", "npxg", "xa", "xgot", "shots", "shots_on_target",
            "big_chances_missed", "key_passes", "big_chances_created", "passes",
            "final_third_passes", "crosses", "crosses_accurate", "long_balls",
            "long_balls_accurate", "touches", "box_touches", "dribbles", "dribbles_attempted",
            "dispossessed", "was_fouled", "tackles", "interceptions", "tackles_padj",
            "interceptions_padj", "recoveries", "clearances", "blocks", "dribbled_past", "fouls",
            "ground_duels", "ground_duels_won", "aerials_won", "aerials"]
KEEPER = ["passes", "long_balls", "long_balls_accurate", "touches", "recoveries", "clearances",
          "saves", "saves_inside_box", "goals_conceded", "xgot_faced", "goals_prevented",
          "sweeper_actions", "high_claims", "aerials_won"]
RATIOS = {"pass_pct": ("passes_accurate", "passes"), "npxg_per_shot": ("npxg", "shots"),
          "aerial_pct": ("aerials_won", "aerials"),
          "ground_duel_pct": ("ground_duels_won", "ground_duels"),
          "dribble_pct": ("dribbles", "dribbles_attempted"),
          "long_ball_pct": ("long_balls_accurate", "long_balls"),
          "cross_pct": ("crosses_accurate", "crosses"),
          "final_third_share": ("final_third_passes", "passes"),
          "long_share": ("long_balls", "passes"), "box_share": ("box_touches", "touches")}
KEEPER_RATIOS = ["pass_pct", "long_ball_pct", "long_share"]
SIGNED = {"goals_prevented"}            # can be negative: no square root
MIN_ATTEMPTS_P90 = 0.5                  # below this a ratio is noise and counts as average
FORBIDDEN = {"team", "team_id", "league", "team_share", "age", "value_eur", "name", "player_id",
             "minutes", "matches", "starts", "rating", "league_factor"}


# ---------------------------------------------------------------- data

def feature_names(group: str) -> list[str]:
    return KEEPER + KEEPER_RATIOS if group == "GK" else OUTFIELD + list(RATIOS)


def table(season: str, data: Path = DATA) -> pd.DataFrame:
    """One row per universe entry (position, club, minutes) with its season totals from stints."""
    u = similarity.load(season, data)
    keep = ("id", "name", "team", "team_id", "league", "group", "minutes", "score")
    df = pd.DataFrame([{k: p[k] for k in keep} for p in u["players"]])
    df["base"] = df["id"].str.split("@").str[0]      # a mid-season league change has two entries
    st = pd.read_csv(data / "stints.csv")
    st = st[st["season"] == season].rename(columns={"player_id": "base"})
    cols = sorted({*OUTFIELD, *KEEPER, *(c for ab in RATIOS.values() for c in ab)})
    return df.merge(st[["base", "league", *cols]], on=["base", "league"], how="left")


def rates(df: pd.DataFrame, group: str) -> np.ndarray:
    """Raw features of one position: root per-90 counts and ratios. Missing stays NaN."""
    n90 = df["minutes"].to_numpy() / 90
    out = []
    for f in feature_names(group):
        if f in RATIOS:
            num, den = (df[c].to_numpy(float) for c in RATIOS[f])
            with np.errstate(divide="ignore", invalid="ignore"):
                out.append(np.where(den >= MIN_ATTEMPTS_P90 * n90, num / np.where(den > 0, den, np.nan), np.nan))
        else:
            r = df[f].to_numpy(float) / n90
            out.append(r if f in SIGNED else np.sqrt(np.clip(r, 0, None)))
    return np.column_stack(out)


def zscore(x: np.ndarray) -> np.ndarray:
    """z inside one position and season; missing = average; one odd stat is capped at 4 sd."""
    sd = np.nanstd(x, 0)
    return np.nan_to_num(np.clip((x - np.nanmean(x, 0)) / np.where(sd > 0, sd, 1), -4, 4))


class Season:
    """The z-scored features of every position of one season."""

    def __init__(self, season: str, data: Path = DATA):
        self.season = season
        df = table(season, data)
        self.rows = {g: df[df["group"] == g].reset_index(drop=True) for g in GROUPS}
        self.z = {g: zscore(rates(r, g)) for g, r in self.rows.items()}
        self.n90 = {g: r["minutes"].to_numpy() / 90 for g, r in self.rows.items()}
        # A player with two entries is searched for by the one with more minutes.
        self.main = df.sort_values("minutes").groupby("base").last()


def pairs(a: Season, b: Season) -> pd.DataFrame:
    """Players in both seasons at the same position: row numbers in a and b, and who moved."""
    both = a.main.join(b.main, lsuffix="_a", rsuffix="_b", how="inner")
    both = both[both["group_a"] == both["group_b"]].sort_index()
    out = []
    for base, r in both.iterrows():
        g = r["group_a"]
        out.append({"base": base, "group": g,
                    "ia": int(np.flatnonzero(a.rows[g]["id"] == r["id_a"])[0]),
                    "ib": int(np.flatnonzero(b.rows[g]["id"] == r["id_b"])[0]),
                    "club_changed": r["team_id_a"] != r["team_id_b"],
                    "league_changed": r["league_a"] != r["league_b"],
                    "minutes_b": int(r["minutes_b"])})
    return pd.DataFrame(out)


# ---------------------------------------------------------------- model

def fit_k(za, zb, na, nb) -> np.ndarray:
    """Minutes shrinkage per feature (same rule as similarity.fit_k): k = n (1 - r) / r."""
    r = np.array([np.corrcoef(za[:, j], zb[:, j])[0, 1] if za[:, j].std() and zb[:, j].std() else 0
                  for j in range(za.shape[1])])
    r = np.clip(np.nan_to_num(r), 0.05, 0.99)
    return np.clip(np.median(np.sqrt(na * nb)) * (1 - r) / r, 0.3, 60)


def shrink(z, n90, k):
    return z * (n90[:, None] / (n90[:, None] + k))


def moments(a: Season, b: Season, p: pd.DataFrame) -> dict:
    """Per position: k, within-player covariance W, total covariance T, number of pairs."""
    out = {}
    for g in GROUPS:
        q = p[p["group"] == g]
        ia, ib = q["ia"].to_numpy(), q["ib"].to_numpy()
        k = fit_k(a.z[g][ia], b.z[g][ib], a.n90[g][ia], b.n90[g][ib])
        za, zb = shrink(a.z[g], a.n90[g], k), shrink(b.z[g], b.n90[g], k)
        d = za[ia] - zb[ib]
        out[g] = {"k": k, "W": d.T @ d / (2 * len(d)), "T": np.cov(np.vstack([za, zb]).T), "n": len(q)}
    return out


def fit(mom: dict, method: str = "plda", dims: int = 20, ridge: float = 0.3, pool: float = 100) -> dict:
    """Per position a projection V and score weights. See the module docstring."""
    outfield = [g for g in GROUPS if g != "GK"]
    total = sum(mom[g]["n"] for g in outfield)
    pooled = sum(mom[g]["W"] * mom[g]["n"] for g in outfield) / total
    model = {}
    for g, m in mom.items():
        W, p = m["W"], len(m["k"])
        if method == "cosine":
            model[g] = {"k": m["k"], "V": np.eye(p), "psi": np.ones(p), "method": method}
            continue
        if g != "GK" and pool:
            a = m["n"] / (m["n"] + pool)
            W = a * W + (1 - a) * pooled
        W = (1 - ridge) * W + ridge * np.trace(W) / p * np.eye(p)
        Li = np.linalg.inv(np.linalg.cholesky(W))
        ev, U = np.linalg.eigh(Li @ m["T"] @ Li.T)
        order = np.argsort(-ev)[:min(dims, p)]
        V = Li.T @ U[:, order]
        V = V * np.sign(V[np.abs(V).argmax(0), np.arange(V.shape[1])])     # a fixed sign
        model[g] = {"k": m["k"], "V": V, "psi": np.maximum(ev[order] - 1, 1e-3), "method": method}
    return model


def embed(model_g: dict, z: np.ndarray, n90: np.ndarray) -> np.ndarray:
    return shrink(z, n90, model_g["k"]) @ model_g["V"]


def llr_weights(psi: np.ndarray):
    """Weights (c, q) of  score = sum c x y - q (x^2 + y^2)  for between variance psi, within 1."""
    det = (psi + 1) ** 2 - psi ** 2
    return psi / det, psi ** 2 / (2 * (psi + 1) * det)


def score(model_g: dict, x: np.ndarray, y: np.ndarray) -> np.ndarray:
    """Similarity of every row of x to every row of y."""
    if model_g["method"] == "plda":
        c, q = llr_weights(model_g["psi"])
        return (x * c) @ y.T - (x ** 2 @ q)[:, None] - (y ** 2 @ q)[None]
    unit = lambda v: v / np.linalg.norm(v, axis=1, keepdims=True).clip(min=1e-9)
    return unit(x) @ unit(y).T


# ---------------------------------------------------------------- evaluation

def rank_of_self(sim: np.ndarray, own: np.ndarray) -> np.ndarray:
    """Where the player's own other season lands (1 = first). own: bool, same shape as sim."""
    best = np.where(own, sim, -np.inf).max(1, keepdims=True)
    return 1 + ((sim >= best) & ~own).sum(1)            # a tie counts against us


def own_mask(p: pd.DataFrame, rows: pd.DataFrame) -> np.ndarray:
    return p["base"].to_numpy()[:, None] == rows["base"].to_numpy()[None]


def ranks_embedding(model: dict, a: Season, b: Season, p: pd.DataFrame) -> pd.Series:
    out = pd.Series(0, index=p.index)
    for g, q in p.groupby("group"):
        x = embed(model[g], a.z[g], a.n90[g])[q["ia"]]
        out[q.index] = rank_of_self(score(model[g], x, embed(model[g], b.z[g], b.n90[g])),
                                    own_mask(q, b.rows[g]))
    return out


def ranks_current(a: Season, b: Season, p: pd.DataFrame, data: Path = DATA, k: dict | None = None) -> pd.Series:
    """The page's first method: shrunk z-scores of the position's 8 to 10 metrics, cosine."""
    ua, ub = similarity.load(a.season, data), similarity.load(b.season, data)
    k = json.loads((data / "shrink_k.json").read_text(encoding="utf-8"))["k"] if k is None else k
    out = pd.Series(0, index=p.index)
    for g, q in p.groupby("group"):
        cols = similarity.shared_cols(ua, ub, group=g)
        pa, xa, na = similarity._matrix(ua, g, cols)
        pb, xb, nb = similarity._matrix(ub, g, cols)
        # Same z-scoring as the embedding: inside each season.
        va = similarity.vectors(xa, na, cols, k.get(g))
        vb = similarity.vectors(xb, nb, cols, k.get(g))
        assert [x["id"] for x in pb] == list(b.rows[g]["id"])
        out[q.index] = rank_of_self(va[q["ia"]] @ vb.T, own_mask(q, b.rows[g]))
    return out


def ranks_naive(a: Season, b: Season, p: pd.DataFrame) -> pd.Series:
    """Closest overall score: one number, no profile."""
    out = pd.Series(0, index=p.index)
    for g, q in p.groupby("group"):
        sa, sb = a.rows[g]["score"].to_numpy(float)[q["ia"]], b.rows[g]["score"].to_numpy(float)
        sim = -np.abs(sa[:, None] - sb[None])
        own = own_mask(q, b.rows[g])
        best = np.where(own, sim, -np.inf).max(1, keepdims=True)
        # Many players share a score: a tie gets the middle of its block, not the worst place.
        out[q.index] = np.round(1 + (sim > best).sum(1) + ((sim == best) & ~own).sum(1) / 2).astype(int)
    return out


def metrics(r: np.ndarray) -> dict:
    r = np.asarray(r, float)
    return {"hit1": float((r <= 1).mean()), "hit8": float((r <= TOP_N).mean()), "mrr": float((1 / r).mean())}


def random_metrics(p: pd.DataFrame, b: Season) -> dict:
    """What a random order would give, exactly."""
    n = p["group"].map({g: len(r) for g, r in b.rows.items()}).to_numpy(float)
    harmonic = {int(m): float((1 / np.arange(1, m + 1)).sum() / m) for m in set(n)}
    return {"hit1": float((1 / n).mean()), "hit8": float((TOP_N / n).mean()),
            "mrr": float(np.mean([harmonic[int(m)] for m in n]))}


def bootstrap(ranks: dict[str, np.ndarray], draws: int = 2000, seed: int = 7) -> dict:
    """95% intervals over players, the same resample for every method so gaps are paired."""
    rng = np.random.default_rng(seed)
    names = list(ranks)
    n = len(ranks[names[0]])
    idx = rng.integers(0, n, (draws, n))
    stats = {m: {"hit1": (r[idx] <= 1).mean(1), "hit8": (r[idx] <= TOP_N).mean(1), "mrr": (1 / r[idx]).mean(1)}
             for m, r in ((m, np.asarray(ranks[m], float)) for m in names)}
    ci = lambda v: [round(float(np.percentile(v, 2.5)), 3), round(float(np.percentile(v, 97.5)), 3)]
    out = {m: {k: ci(v) for k, v in s.items()} for m, s in stats.items()}
    for other in ("current", "same_stats_not_learned"):
        if {"learned", other} <= set(names):
            out[f"learned_minus_{other}"] = {k: ci(stats["learned"][k] - stats[other][k]) for k in ("hit1", "hit8", "mrr")}
    return out


def report(ranks: dict[str, pd.Series], p: pd.DataFrame, b: Season) -> dict:
    """All players, those who stayed, changed club, changed league; by position and minutes."""
    minutes = pd.cut(p["minutes_b"], [0, 450, 900, 1800, 1e5], right=False,
                     labels=["under 450", "450-899", "900-1799", "1800+"])
    cuts = {"all": np.ones(len(p), bool), "stayed": ~p["club_changed"].to_numpy(bool),
            "changed_club": p["club_changed"].to_numpy(bool), "changed_league": p["league_changed"].to_numpy(bool)}
    rnd = lambda d: {k: round(v, 3) for k, v in d.items()}
    out = {}
    for name, m in cuts.items():
        sub = {k: r[m].to_numpy() for k, r in ranks.items()}
        out[name] = {"n": int(m.sum()), "methods": {k: rnd(metrics(r)) for k, r in sub.items()},
                     "random": rnd(random_metrics(p[m], b)), "ci95": bootstrap(sub)}
    small = lambda key, values: {str(v): {"n": int((key == v).sum()),
                                          **{k: round(metrics(r[key == v])["hit8"], 3) for k, r in ranks.items()}}
                                 for v in values if (key == v).any()}
    out["hit8_by_position"] = small(p["group"], GROUPS)
    out["hit8_by_minutes_next_season"] = small(minutes, minutes.cat.categories)
    return out


def folds(p: pd.DataFrame, seed: int = 0) -> np.ndarray:
    """A player is in one fold; the assignment depends only on the sorted ids."""
    order = np.random.default_rng(seed).permutation(len(p))
    f = np.empty(len(p), int)
    f[order] = np.arange(len(p)) % FOLDS
    return f


GRID = ([{"method": "cosine"}] +
        [{"method": m, "dims": d, "ridge": r, "pool": w} for m, d, r, w in
         itertools.product(["lda_cosine", "plda"], [10, 15, 20, 30], [0.1, 0.3, 0.5], [0, 100])])


def one_se_choice(rows: list[dict], held: dict[int, pd.Series]) -> int:
    """The simplest model that is not clearly worse: fewest dimensions within 1 se of the best MRR."""
    top = max(range(len(rows)), key=lambda i: rows[i]["mrr"])
    se = float((1 / held[top]).std() / np.sqrt(len(held[top])))
    near = [i for i, r in enumerate(rows) if r["mrr"] >= rows[top]["mrr"] - se and r["method"] == rows[top]["method"]]
    return min(near, key=lambda i: (rows[i].get("dims", 0), -rows[i]["mrr"]))


def tune(data: Path = DATA) -> dict:
    a, b = (Season(s, data) for s in TRAIN)
    p = pairs(a, b)
    f = folds(p)
    mom = [moments(a, b, p[f != i]) for i in range(FOLDS)]
    held = {}
    for i, conf in enumerate(GRID):
        r = pd.Series(0, index=p.index)
        for j in range(FOLDS):
            r[f == j] = ranks_embedding(fit(mom[j], **conf), a, b, p[f == j])
        held[i] = r
    table_ = [{**c, **{k: round(v, 4) for k, v in metrics(held[i]).items()},
               "hit8_changed_club": round(metrics(held[i][p["club_changed"]])["hit8"], 4)} for i, c in enumerate(GRID)]
    best = one_se_choice(table_, held)
    ranks = {"learned": held[best], "same_stats_not_learned": held[0],
             "current": ranks_current(a, b, p, data), "naive": ranks_naive(a, b, p)}
    return {"question": ("Each player seen in two seasons searches the next season's players of his position. "
                         "Where does he find himself?"),
            "chosen": GRID[best], "chosen_by": ("cross-validated MRR over all players; the fewest dimensions "
                                                  "within one standard error of the best"),
            "validation": {"query": TRAIN[0], "target": TRAIN[1], "folds": FOLDS,
                           "in_both_seasons": int(len(a.main.index.intersection(b.main.index))),
                           "same_position": int(len(p)), **report(ranks, p, b)},
            "grid": sorted(table_, key=lambda x: -x["mrr"])}


def trained(conf: dict, data: Path = DATA) -> dict:
    a, b = (Season(s, data) for s in TRAIN)
    return fit(moments(a, b, pairs(a, b)), **conf)


def test(conf: dict, data: Path = DATA) -> dict:
    """The later pair. The model, its shrinkage and the choice of method come from TRAIN only."""
    a, b = (Season(s, data) for s in TEST)
    p = pairs(a, b)
    ranks = {"learned": ranks_embedding(trained(conf, data), a, b, p),
             "same_stats_not_learned": ranks_embedding(trained({"method": "cosine"}, data), a, b, p),
             "current": ranks_current(a, b, p, data), "naive": ranks_naive(a, b, p)}
    return {"query": TEST[0], "target": TEST[1],
            "in_both_seasons": int(len(a.main.index.intersection(b.main.index))),
            "same_position": int(len(p)),
            "target_median_minutes": int(p["minutes_b"].median()), **report(ranks, p, b)}


def club_echo(model: dict, season: str, data: Path = DATA) -> dict:
    """Same season, top 8: how often is a look-alike simply a team-mate? High = it learned clubs."""
    s = Season(season, data)
    u = similarity.load(season, data)
    k = json.loads((data / "shrink_k.json").read_text(encoding="utf-8"))["k"]
    now = similarity.similar_lists(u, k)
    club = dict(zip((p["id"] for p in u["players"]), (p["team_id"] for p in u["players"])))
    same = {"learned": [], "current": [club[i] == club[x["id"]] for i, l in now.items() for x in l], "random": []}
    for g in GROUPS:
        x = embed(model[g], s.z[g], s.n90[g])
        sim = score(model[g], x, x)
        np.fill_diagonal(sim, -np.inf)
        t = s.rows[g]["team_id"].to_numpy()
        same["learned"] += list((t[np.argsort(-sim, 1)[:, :TOP_N]] == t[:, None]).ravel())
        same["random"] += list(((t[:, None] == t[None]).sum(1) - 1) / (len(t) - 1))
    return {"season": season, "top_n": TOP_N, **{k: round(float(np.mean(v)), 3) for k, v in same.items()}}


# ---------------------------------------------------------------- shipping

SCALE = 10          # vectors are stored as integers, tenths of a season-to-season sd


def self_quantiles(conf: dict, data: Path = DATA) -> dict:
    """Out-of-fold scores of players against their own next season, per position, 0..100%.

    The page turns a score into "closer than x% of players are to their own next season".
    """
    a, b = (Season(s, data) for s in TRAIN)
    p = pairs(a, b)
    f = folds(p)
    own = pd.Series(0.0, index=p.index)
    for j in range(FOLDS):
        m = fit(moments(a, b, p[f != j]), **conf)
        for g, q in p[f == j].groupby("group"):
            x, y = embed(m[g], a.z[g], a.n90[g])[q["ia"]], embed(m[g], b.z[g], b.n90[g])[q["ib"]]
            own[q.index] = np.diag(score(m[g], x, y))
    return {g: [round(float(v), 2) for v in np.percentile(own[p["group"] == g], np.arange(0, 101, 5))] for g in GROUPS}


def vectors(model: dict, season: str, data: Path = DATA) -> dict[str, list[int]]:
    s = Season(season, data)
    return {i: [int(v) for v in row] for g in GROUPS for i, row in
            zip(s.rows[g]["id"], np.rint(SCALE * embed(model[g], s.z[g], s.n90[g])))}


def ship(conf: dict, data: Path = DATA) -> dict:
    """data/embedding.json: what the page needs to score two vectors, and the fitted model."""
    model = trained(conf, data)
    quant = self_quantiles(conf, data)
    out = {"trained_on": list(TRAIN), "config": conf, "scale": SCALE, "groups": {}}
    for g in GROUPS:
        c, q = llr_weights(model[g]["psi"]) if conf["method"] == "plda" else (np.ones(len(model[g]["psi"])),) * 2
        out["groups"][g] = {"c": [round(float(v), 4) for v in c], "q": [round(float(v), 4) for v in q],
                            "self_quantiles": quant[g], "features": feature_names(g),
                            "k": [round(float(v), 2) for v in model[g]["k"]],
                            "V": [[round(float(v), 4) for v in row] for row in model[g]["V"]]}
    return out


def load_model(data: Path = DATA) -> dict:
    """The shipped model back from data/embedding.json, ready for embed() and score()."""
    d = json.loads((data / "embedding.json").read_text(encoding="utf-8"))
    out = {}
    for g, m in d["groups"].items():
        c = np.array(m["c"])
        out[g] = {"k": np.array(m["k"]), "V": np.array(m["V"]), "c": c, "method": d["config"]["method"]}
    return out


def _write(path: Path, obj: dict, **kw) -> None:
    path.write_text(json.dumps(obj, ensure_ascii=False, **kw), encoding="utf-8")


def _show(name: str, r: dict) -> None:
    for cut in ("all", "stayed", "changed_club", "changed_league"):
        x = r[cut]
        print(f"{name} {cut} (n={x['n']})")
        for m, v in {**x["methods"], "random": x["random"]}.items():
            print(f"   {m:24s} hit@1 {v['hit1']:.3f}  hit@8 {v['hit8']:.3f}  MRR {v['mrr']:.3f}")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", type=Path, default=DATA)
    ap.add_argument("--tune", action="store_true")
    ap.add_argument("--test", action="store_true")
    ap.add_argument("--ship", action="store_true")
    ap.add_argument("--retest", action="store_true", help="allow --test to overwrite an existing test result")
    a = ap.parse_args()
    path = a.data / "embedding_eval.json"
    if a.tune:
        out = tune(a.data)
        _write(path, out, indent=1)
        for row in out["grid"][:8]:
            print(row)
        _show("validation", out["validation"])
    if a.test:
        out = json.loads(path.read_text(encoding="utf-8"))
        if "test" in out and not a.retest:
            raise SystemExit("The test pair was already scored; it is meant to be scored once (--retest to repeat).")
        out["test"] = test(out["chosen"], a.data)
        out["club_echo"] = club_echo(trained(out["chosen"], a.data), TEST[0], a.data)
        _write(path, out, indent=1)
        _show("test", out["test"])
        print(out["club_echo"])
    if a.ship:
        _write(a.data / "embedding.json", ship(json.loads(path.read_text(encoding="utf-8"))["chosen"], a.data),
               separators=(",", ":"))
        print("wrote", a.data / "embedding.json")


if __name__ == "__main__":
    main()
