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


def coverage(fc, out, n90, mask=None):
    """How often the truth fell inside the 80% range."""
    mask = np.ones(len(n90), bool) if mask is None else np.asarray(mask)
    res = {}
    for m in METRICS:
        lo, hi = fc.spread(m, out["model"][m], out["base"][m], n90)
        ok = (out["truth"][m] >= lo - 1e-9) & (out["truth"][m] <= hi + 1e-9)
        res[m] = float(ok[mask].mean())
    return res
