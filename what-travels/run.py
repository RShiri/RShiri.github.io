"""From season totals to scored forecasts, one step at a time.

  python run.py choose                     pick the settings by cross-validation on moves up to 2025-26
  python run.py freeze                     fit, forecast every summer 2026 move, write data/forecasts_2026.csv
  python run.py score --rsoccer ../../RSoccer   compare the frozen file with matches after 14 October 2026
  python run.py page                       what the page loads
  python run.py all --rsoccer ...          everything, in that order

`freeze` refuses to overwrite an existing forecast file without --again, so a forecast cannot follow its result.
`score` works without --rsoccer once data/after_cut.csv exists.
"""
import argparse
import hashlib
import itertools
import json

import numpy as np
import pandas as pd

from travel import evaluate as E
from travel import export, suppliers, tables
from travel import model as M
from travel.settings import CUT, METRICS, MIN_AFTER_TEST, MIN_AFTER_TRAIN, NO_HISTORY, ROOT, STINTS, TEST_START, TRAIN_UNTIL

OUT, DATA = ROOT / "out", ROOT / "data"
FROZEN = DATA / "forecasts_2026.csv"
LEVELS, ALPHAS, STAYS = (1, 2), (5, 20, 60, 150), (1.0, 0.4)


def save(name, obj):
    (OUT / name).write_text(json.dumps(obj, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    return obj


def load(name):
    return json.loads((OUT / name).read_text(encoding="utf-8"))


def everything(stints=STINTS):
    t = tables.build(stints)
    ctx = tables.Context(t)
    known = ~t["pairs"].league_a.isin(NO_HISTORY) & ~t["pairs"].league_b.isin(NO_HISTORY)
    first = t["spells"].starts_at.min() + 12                              # the new club's season before must exist
    return t, ctx, M.attach(t["pairs"][known & (t["pairs"].to_start >= first)], ctx)


def training(pairs):
    return pairs[(pairs.to_start <= TRAIN_UNTIL) & (pairs.n90_b >= MIN_AFTER_TRAIN)].reset_index(drop=True)


def choose(pairs):
    train = training(pairs)
    tried = []
    for level, alpha, stay in itertools.product(LEVELS, ALPHAS, STAYS):
        out, test = E.cross_validate(train, level=level, alpha=alpha, stay_weight=stay)
        t = E.table(out, test.n90_b)
        tried.append({"level": level, "alpha": alpha, "stay_weight": stay,
                      "gain_over_pulled": round(E.gain(t, "pulled"), 4), "gain_over_same": round(E.gain(t, "same"), 4)})
    best = max(tried, key=lambda r: r["gain_over_pulled"])
    spec = {k: best[k] for k in ("level", "alpha", "stay_weight")}
    out, test = E.cross_validate(train, **spec)
    nl = test.new_league.to_numpy()
    report = {"spec": spec, "tried": tried, "learned_from": {"pairs": len(train), "moved": int(train.moved.sum()),
              "new_league": int(train.new_league.sum())}}
    for name, mask in (("movers", None), ("new_league", nl)):
        t = E.table(out, test.n90_b, mask)
        report[name] = {"n": int(len(test) if mask is None else mask.sum()), "error": t.round(4).to_dict("index"),
                        **{f"gain_over_{b}": [round(E.gain(t, b), 4)] + [round(x, 4) for x in E.boot_gain(out, test.n90_b, b, test.team_id_b, mask)]
                           for b in ("pulled", "same", "average")}}
    print(json.dumps({k: report[k]["gain_over_pulled"] for k in ("movers", "new_league")}), spec)
    return save("choice.json", report)


def fitted(pairs, spec):
    train = training(pairs)
    fc = M.Forecaster(**spec).fit(train)
    out, test = E.cross_validate(train, **spec)
    n = test.n90_b.to_numpy(float)
    fc.learn_spread({m: (out["model"][m], out["truth"][m], out["base"][m], n) for m in METRICS})
    return fc, train


def freeze(pairs, again=False):
    if FROZEN.exists() and not again:
        raise SystemExit(f"{FROZEN.name} exists. Forecasts are made once; --again starts over.")
    spec = load("choice.json")["spec"]
    fc, train = fitted(pairs, spec)
    pulled = M.Forecaster(0, spec["alpha"], spec["stay_weight"]).fit(train)
    todo = pairs[pairs.to_start == TEST_START].reset_index(drop=True)
    table = todo[["player_id", "name", "pos", "age", "league_a", "team_a", "league_b", "team_b", "team_id_a", "team_id_b", "moved", "new_league"]].copy()
    table["n90_a"] = todo.n90_a.round(2)
    for m in METRICS:
        base = todo[f"{m}_base_b"]
        table[f"{m}_before"] = (todo[f"{m}_a"] / todo.n90_a).round(3)
        table[f"{m}_forecast"] = (fc.ratio(todo, m) * base).round(3)
        table[f"{m}_pulled"] = (pulled.ratio(todo, m) * base).round(3)
        table[f"{m}_average"] = base.round(4)
    table.to_csv(FROZEN, index=False)
    save("model.json", {"spec": spec, "leagues": fc.leagues, "metrics": {m: {**f, "coef": [round(float(c), 6) for c in f["coef"]]} for m, f in fc.fits.items()}})
    sha = hashlib.sha256(FROZEN.read_bytes()).hexdigest()
    save("frozen.json", {"file": FROZEN.name, "sha256": sha, "rows": len(table), "moved": int(table.moved.sum()), "uses_matches_until": "the end of 2025-26"})
    print(len(table), "forecasts frozen,", sha[:12])


def frozen_model():
    d = load("model.json")
    fc = M.Forecaster(**d["spec"], leagues=d["leagues"])
    fc.fits = {m: {**f, "coef": np.array(f["coef"])} for m, f in d["metrics"].items()}
    return fc


def scored():
    """Frozen forecasts next to what happened after the cut, in both the forecast's and the supplier's words."""
    f = pd.read_csv(FROZEN)
    if hashlib.sha256(FROZEN.read_bytes()).hexdigest() != load("frozen.json")["sha256"]:
        raise SystemExit("the forecast file changed after it was frozen")
    a = pd.read_csv(DATA / "after_cut.csv")
    j = f.merge(a, left_on=["player_id", "league_b"], right_on=["player_id", "league"], suffixes=("", "_after"))
    return f, a, j


def as_out(j):
    o = {k: {} for k in ("same", "average", "pulled", "model", "truth", "base")}
    for m in METRICS:
        base = j[f"{m}_average"].to_numpy(float)
        o["base"][m], o["average"][m] = base, np.ones(len(j))
        o["same"][m] = j[f"{m}_before"].to_numpy(float) / base
        o["pulled"][m], o["model"][m] = j[f"{m}_pulled"].to_numpy(float) / base, j[f"{m}_forecast"].to_numpy(float) / base
        o["truth"][m] = (j[m] / j.n90).to_numpy(float) / base
    return o


def score(rsoccer=None):
    if rsoccer:
        table, info = suppliers.run(rsoccer, pd.read_csv(STINTS))
        table.to_csv(DATA / "after_cut.csv", index=False)
        save("suppliers.json", info)
    f, a, j = scored()
    big = j[(j.n90 >= MIN_AFTER_TEST)].reset_index(drop=True)
    fc = frozen_model()
    out, n = as_out(big), big.n90.to_numpy(float)
    five = set(a.league)
    due = f[f.moved & f.league_b.isin(five)]
    played = big[big.moved]
    report = {"after": CUT, "moves_into_five_leagues": len(due), "scored": len(played), "too_few_minutes": int(len(due) - len(played)),
              "median_matches": round(float(played.n90.median()), 1)}
    masks = {"movers": big.moved.to_numpy(bool), "new_league": big.new_league.to_numpy(bool),
             "same_league": (big.moved & ~big.new_league).to_numpy(bool), "stayed": (~big.moved).to_numpy(bool)}
    for name, mask in masks.items():
        t = E.table(out, n, mask)
        cov = E.coverage(fc, out, n, mask)
        report[name] = {"n": int(mask.sum()), "error": t.round(4).to_dict("index"), "coverage": {m: round(c, 3) for m, c in cov.items()},
                        "coverage_all": round(float(np.mean(list(cov.values()))), 3),
                        **{f"gain_over_{b}": [round(E.gain(t, b), 4)] + [round(x, 4) for x in E.boot_gain(out, n, b, big.team_id_b, mask)]
                           for b in ("pulled", "same", "average")}}
    mv = masks["movers"]
    held = {m: E.held(fc, out, n, m)[mv] for m in METRICS}
    report["ranges"] = {"made": int(mv.sum() * len(METRICS)), "held": int(sum(h.sum() for h in held.values()))}
    report["by_metric_over_pulled"] = {m: E.boot_metric_gain(out, n, "pulled", big.team_id_b, m, masks["movers"]) for m in METRICS}
    save("score.json", report)
    for k in masks:
        r = report[k]
        print(f"{k:12} n={r['n']:4}  v same {r['gain_over_same']}  v pulled {r['gain_over_pulled']}  v average {r['gain_over_average']}  in range {r['coverage_all']}")
    print(pd.DataFrame(report["movers"]["error"]).T.assign(cov=report["movers"]["coverage"]))
    return report


def page(tabs, pairs):
    train = training(pairs)
    f, a, j = scored()
    own = pairs[pairs.to_start == TEST_START][["player_id", "passes_old", "passes_new"] + [f"{m}_own" for m in METRICS]]
    j = j.merge(own, on="player_id", validate="one_to_one")
    out, fc = as_out(j), frozen_model()
    kept = save("retention.json", export.retention(train, j, out))
    r, c, s = load("score.json"), load("choice.json"), load("suppliers.json")
    export.write("summary.json", {"metrics": METRICS, "kept": kept, "score": r, "choice": {k: c[k] for k in ("spec", "learned_from", "movers", "new_league")},
                                  "suppliers": s, "frozen": load("frozen.json")})
    real = export.moves(j, out, fc)
    export.write("moves.json", real)
    path = export.write("anyone.json", export.anyone(tabs, pairs, train, fc))
    print(len(real), "real moves;", path.name, path.stat().st_size // 1024, "KB")
    for m, k in kept.items():
        print(f"{m:14}", {g: (v["learned"]["kept"], v["repeat"]["kept"]) for g, v in k.items()})


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("step", choices=["choose", "freeze", "score", "page", "all"])
    ap.add_argument("--rsoccer")
    ap.add_argument("--again", action="store_true")
    a = ap.parse_args()
    OUT.mkdir(exist_ok=True)
    t, ctx, pairs = everything()
    if a.step in ("choose", "all"):
        choose(pairs)
    if a.step in ("freeze", "all"):
        freeze(pairs, a.again)
    if a.step in ("score", "all"):
        score(a.rsoccer)
    if a.step in ("page", "all"):
        page(t, pairs)


if __name__ == "__main__":
    main()
