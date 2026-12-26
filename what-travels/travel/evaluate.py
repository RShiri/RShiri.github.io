"""Score forecasts against what happened, next to three simple ones.

The score is the squared error of a player's multiple of the league average, weighted by how much he then played.
Being a multiple, 1.0 is the same size of miss for passes as for shots.
"""
import numpy as np
import pandas as pd

from . import model as M
from .settings import METRICS

BASELINES = {
    "same": "He repeats last season's numbers",
    "average": "He does what an average player does there",
    "pulled": "Last season's numbers pulled towards average, plus his age",
}


def fold_of(pairs, folds=5):
    """By the club a player joins: two signings of one club never sit on both sides."""
    return (pairs.team_id_b.to_numpy(np.int64) * 2654435761 % 2**32) % folds


def predictions(train, test, level=2, alpha=20.0, stay_weight=1.0):
    """{method: {metric: multiple}} for every row of test, and the truth. All learned from train."""
    full = M.Forecaster(level, alpha, stay_weight).fit(train)
    pulled = M.Forecaster(0, alpha, stay_weight).fit(train)
    out = {k: {} for k in ("same", "average", "pulled", "model", "truth", "base")}
    for m in METRICS:
        out["model"][m] = full.ratio(test, m)
        out["pulled"][m] = pulled.ratio(test, m)
        out["same"][m] = (test[f"{m}_own"] * test[f"{m}_base_a"] / test[f"{m}_base_b"]).to_numpy()  # same number per 90
        out["average"][m] = np.ones(len(test))
        out["truth"][m] = test[f"{m}_true"].to_numpy()
        out["base"][m] = test[f"{m}_base_b"].to_numpy()
    return out, full


def cross_validate(pairs, folds=5, **spec):
    """Every mover forecast by a model that never saw his new club's signings."""
    f = fold_of(pairs, folds)
    parts, rows = [], []
    for i in range(folds):
        test = pairs[(f == i) & pairs.moved]
        out, _ = predictions(pairs[f != i], test, **spec)
        parts.append(out)
        rows.append(test)
    joined = {k: {m: np.concatenate([p[k][m] for p in parts]) for m in METRICS} for k in parts[0]}
    return joined, pd.concat(rows)


def loss(pred, true, n90):
    return float(np.average((pred - true) ** 2, weights=M.weight(n90)))


def table(out, n90, mask=None):
    """Error of each method per metric."""
    mask = np.ones(len(n90), bool) if mask is None else np.asarray(mask)
    n = np.asarray(n90)[mask]
    return pd.DataFrame({k: {m: loss(out[k][m][mask], out["truth"][m][mask], n) for m in METRICS}
                         for k in ("same", "average", "pulled", "model")})


def gain(t, over):
    """How much less error than a baseline, averaged over the metrics."""
    return float((1 - t["model"] / t[over]).mean())


def boot_gain(out, n90, over, clubs, mask=None, draws=1000, seed=7):
    """90% interval of the gain, resampling clubs and not players, since a club's signings share its context."""
    mask = np.ones(len(n90), bool) if mask is None else np.asarray(mask)
    w = M.weight(np.asarray(n90)[mask])
    ids, inv = np.unique(np.asarray(clubs)[mask], return_inverse=True)
    e = {k: np.stack([np.bincount(inv, w * (out[k][m][mask] - out["truth"][m][mask]) ** 2, len(ids)) for m in METRICS])
         for k in ("model", over)}
    rng = np.random.default_rng(seed)
    c = rng.multinomial(len(ids), np.full(len(ids), 1 / len(ids)), draws)
    g = (1 - (e["model"] @ c.T) / (e[over] @ c.T)).mean(0)
    return [float(x) for x in np.percentile(g, [5, 95])]


def held(fc, out, n90, m):
    """For every row: did the truth fall inside the 80% range?"""
    lo, hi = fc.spread(m, out["model"][m], out["base"][m], n90)
    return (out["truth"][m] >= lo - 1e-9) & (out["truth"][m] <= hi + 1e-9)


def coverage(fc, out, n90, mask=None):
    mask = np.ones(len(n90), bool) if mask is None else np.asarray(mask)
    return {m: float(held(fc, out, n90, m)[mask].mean()) for m in METRICS}


def boot_metric_gain(out, n90, over, clubs, m, mask, draws=2000, seed=7):
    """The same for one metric."""
    one = {k: {m: out[k][m]} for k in ("model", over, "truth")}
    w = M.weight(np.asarray(n90)[mask])
    ids, inv = np.unique(np.asarray(clubs)[mask], return_inverse=True)
    e = {k: np.bincount(inv, w * (one[k][m][mask] - one["truth"][m][mask]) ** 2, len(ids)) for k in ("model", over)}
    c = np.random.default_rng(seed).multinomial(len(ids), np.full(len(ids), 1 / len(ids)), draws)
    g = 1 - (c @ e["model"]) / (c @ e[over])
    point = 1 - e["model"].sum() / e[over].sum()
    return [round(float(x), 4) for x in (point, *np.percentile(g, [5, 95]))]


def slope(x, y, w):
    mx, my = np.average(x, weights=w), np.average(y, weights=w)
    return float(np.average((x - mx) * (y - my), weights=w) / np.average((x - mx) ** 2, weights=w))


def kept(own, true, n90_after, draws=1000, seed=7):
    """Of a player's edge over the average in his position and league, the share still there afterwards.

    The slope of "after" on "before", both as multiples of the average: 1 means all of it, 0 means none. It includes
    plain luck in last season's number, which is why players who stay do not keep all of it either."""
    x, y, w = np.asarray(own, float), np.asarray(true, float), M.weight(n90_after)
    rng = np.random.default_rng(seed)
    b = [slope(x[i], y[i], w[i]) for i in rng.integers(0, len(x), (draws, len(x)))]
    return {"kept": round(slope(x, y, w), 3), "low": round(float(np.percentile(b, 5)), 3),
            "high": round(float(np.percentile(b, 95)), 3), "n": len(x)}
