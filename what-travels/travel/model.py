"""The forecast: a player's numbers per 90 at a new club, with a range.

Everything is a multiple of what an average player does in the same position and league, so 1.30 means "30% more
than usual there". Four things go in, and `level` says how many of them a version may use:

  0  his own numbers, pulled towards average when they rest on few minutes, and his age
  1  + which league he left and which he joined: the gap between two leagues is learned from the players who
       crossed it before
  2  + what his position does at the old club and at the new one

Ridge regression, one per metric, written out in numpy so that the browser can repeat it exactly.
"""
from dataclasses import dataclass, field

import numpy as np
import pandas as pd

from .settings import METRICS, POSITIONS

KS = [1, 2, 4, 6, 9, 13, 20, 30, 45]                # candidates: 90s of average play added to the player's own



def attach(pairs, ctx):
    """Add the raw material of every metric to the pairs: the player's own multiple of his league's average, how much
    his position does at the old and the new club, both leagues' averages, and what happened (as a multiple too).

    The new club and league are taken from the season before he arrives. A player's own numbers are taken out of the
    averages of his old club, and of his new one when he stays."""
    p = pairs.reset_index(drop=True).copy()
    before = p.to_start - 12
    own = ~p.moved & (p.from_start == before)
    new = {}
    for m in METRICS:
        base_a = ctx.league_rate(p.from_start, p.league_a, p.pos, m)
        base_b = ctx.league_rate(before, p.league_b, p.pos, m)
        new[f"{m}_own"] = p[f"{m}_a"] / p.n90_a / base_a
        new[f"{m}_old"] = ctx.club_ratio(p.from_start, p.team_id_a, p.pos, m, p[f"{m}_a"], p.n90_a)
        new[f"{m}_new"] = ctx.club_ratio(before, p.team_id_b, p.pos, m, np.where(own, p[f"{m}_a"], 0), np.where(own, p.n90_a, 0))
        new[f"{m}_base_a"], new[f"{m}_base_b"] = base_a, base_b
        new[f"{m}_true"] = p[f"{m}_b"] / p.n90_b / base_b
    return pd.concat([p, pd.DataFrame(new, index=p.index)], axis=1)


def shrink(own, n, k):
    return (own * n + k) / (n + k)


def design(pairs, m, leagues, k, level):
    own = shrink(pairs[f"{m}_own"].to_numpy(float), pairs.n90_a.to_numpy(float), k)
    age = (pairs.age.fillna(25).to_numpy(float) - 25) / 5
    cols = [own, age, age ** 2] + [(pairs.pos.to_numpy() == g) * 1.0 for g in POSITIONS]
    names = ["own", "age", "age2"] + [f"pos_{g}" for g in POSITIONS]
    if level >= 1:
        a, b = pairs.league_a.to_numpy(), pairs.league_b.to_numpy()
        cols += [(b == g) * 1.0 - (a == g) * 1.0 for g in leagues]
        names += [f"league_{g}" for g in leagues]
    if level >= 2:
        mv = pairs.moved.to_numpy(float)
        old, new = pairs[f"{m}_old"].to_numpy(float), pairs[f"{m}_new"].to_numpy(float)
        cols += [old, new, mv * own, mv * old, mv * new]
        names += ["old", "new", "moved_own", "moved_old", "moved_new"]
    return np.column_stack(cols), names


def weight(n90_after, half=8.0):
    """A season of 30 matches says more than one of 5, but not six times more."""
    n = np.asarray(n90_after, float)
    return n / (n + half)


def ridge(X, y, w, alpha):
    """Standardised, weighted ridge. Returns the intercept and coefficients in the original units."""
    mu = np.average(X, axis=0, weights=w)
    sd = np.sqrt(np.average((X - mu) ** 2, axis=0, weights=w))
    keep = sd > 1e-9
    Z = np.where(keep, (X - mu) / np.where(keep, sd, 1), 0)
    my = np.average(y, weights=w)
    A = (Z * w[:, None]).T @ Z + alpha * np.eye(Z.shape[1])
    b = np.linalg.solve(A, (Z * w[:, None]).T @ (y - my))
    coef = np.where(keep, b / np.where(keep, sd, 1), 0)
    return float(my - coef @ mu), coef


@dataclass
class Forecaster:
    level: int = 2
    alpha: float = 20.0
    stay_weight: float = 1.0
    leagues: list = field(default_factory=list)
    fits: dict = field(default_factory=dict)        # metric -> k, intercept, coef, names, and the range's numbers

    def fit(self, pairs):
        self.leagues = sorted(set(pairs.league_a) | set(pairs.league_b))
        for m in METRICS:
            y, own, n = (pairs[c].to_numpy(float) for c in (f"{m}_true", f"{m}_own", "n90_a"))
            w = weight(pairs.n90_b) * np.where(pairs.moved, 1.0, self.stay_weight)
            k = min(KS, key=lambda k: np.average((shrink(own, n, k) - y) ** 2, weights=w))
            X, names = design(pairs, m, self.leagues, k, self.level)
            b0, b = ridge(X, y, w, self.alpha)
            self.fits[m] = {"k": k, "intercept": b0, "coef": b, "names": names}
        return self

    def ratio(self, pairs, m):
        f = self.fits[m]
        X, _ = design(pairs, m, self.leagues, f["k"], self.level)
        return np.maximum(f["intercept"] + X @ f["coef"], 0.02)

    # The range -----------------------------------------------------------------------------------------------
    def learn_spread(self, errors):
        """errors: {metric: (forecast multiple, true multiple, average per 90, matches after)} from held-out movers.

        Two sources of error: the player is not what we thought (does not shrink with time) and luck over few
        matches (does). Their sizes are fitted, then the middle 80% of the scaled errors sets the range."""
        for m, (p, y, base, n) in errors.items():
            luck = p / (base * n)
            e2 = (y - p) ** 2
            best = None
            for real in np.linspace(0.0, 1.0, 81) ** 2:
                for phi in np.geomspace(0.5, 60, 41):
                    v = real + phi * luck
                    nll = np.sum(np.log(v) + e2 / v)
                    if best is None or nll < best[0]:
                        best = (nll, real, phi)
            _, real, phi = best
            z = np.sort((y - p) / np.sqrt(real + phi * luck))
            n_ = len(z)                              # the conformal correction: a little wider when movers are few
            lo = z[max(int(np.floor(0.10 * (n_ + 1))) - 1, 0)]
            hi = z[min(int(np.ceil(0.90 * (n_ + 1))) - 1, n_ - 1)]
            self.fits[m].update(real=float(real), phi=float(phi), q10=float(lo), q90=float(hi))

    def spread(self, m, p, base, n90_after):
        f = self.fits[m]
        s = np.sqrt(f["real"] + f["phi"] * p / (base * np.asarray(n90_after, float)))
        return np.maximum(p + f["q10"] * s, 0), p + f["q90"] * s
