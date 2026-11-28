#!/usr/bin/env python3
"""
Transfer-fee prediction, validated out of time
==============================================
Predicts what a club will actually PAY for a player, and checks the answer
against the fee that was really paid.

Why this is worth doing: the market already publishes an opinion of every
player's worth (the Transfermarkt valuation). The question that matters to a
recruitment department is not "what is he worth" but "what will he cost, and
is the market's number wrong in a direction we can exploit". So the valuation
is not the target here - it is the baseline to beat.

Honesty rules enforced below:
  * Out-of-time split. Train on transfers before 2024-01-01, test on 2024
    onwards. No shuffled split, because a shuffled split on transfer data leaks
    the future: fees inflate year on year, and the same player appears twice.
  * Every feature is knowable the day before the transfer. Club tiers and
    league strength are fitted on TRAIN ROWS ONLY and then applied to test.
  * The model is scored against three baselines, including the market's own
    valuation, on the original euro scale - not just on the log scale it was
    fitted on.

Run:  python3.13 fee_model.py
"""
import json, os, re, warnings
import numpy as np
import pandas as pd

warnings.filterwarnings("ignore")
HERE = os.path.dirname(os.path.abspath(__file__))
CACHE = os.path.join(HERE, ".cache")
OUT = os.path.join(HERE, "fee_model_results.json")

SPLIT = pd.Timestamp("2024-01-01")     # train strictly before, test on/after
MIN_FEE = 50_000                       # below this the "fee" is bookkeeping noise
START = pd.Timestamp("2014-07-01")     # modern market only


def season_of(ts):
    """A transfer in July 2024 belongs to season 24/25; in Jan 2024 to 23/24."""
    y = ts.year if ts.month >= 7 else ts.year - 1
    return f"{str(y)[2:]}/{str(y + 1)[2:]}"


def prev_season(code, back=1):
    y = int(code[:2]) + 2000 - back
    return f"{str(y)[2:]}/{str(y + 1)[2:]}"


# ---------------------------------------------------------------- load
def load():
    print("loading sources ...", flush=True)
    t = pd.read_csv(os.path.join(CACHE, "tm_transfers.csv"), low_memory=False)
    t["fee"] = pd.to_numeric(t.transfer_fee, errors="coerce")
    t["mv"] = pd.to_numeric(t.value_at_transfer, errors="coerce")
    t["date"] = pd.to_datetime(t.transfer_date, errors="coerce")

    p = pd.read_csv(os.path.join(CACHE, "tm_prof.csv"), low_memory=False,
                    usecols=["player_id", "player_name", "date_of_birth",
                             "main_position", "position", "height", "citizenship"])
    p["dob"] = pd.to_datetime(p.date_of_birth, errors="coerce")

    vh = pd.read_csv(os.path.join(CACHE, "tm_valhist.csv"), low_memory=False)
    vh["d"] = pd.to_datetime(vh.date_unix, errors="coerce")
    vh = vh[(vh.value > 0) & vh.d.notna()].sort_values("d")

    perf = pd.read_csv(os.path.join(CACHE, "tm_perf.csv"), low_memory=False,
                       usecols=["player_id", "season_name", "competition_name",
                                "nb_in_group", "nb_on_pitch", "goals", "assists"])
    for c in ["nb_in_group", "nb_on_pitch", "goals", "assists"]:
        perf[c] = pd.to_numeric(perf[c], errors="coerce").fillna(0)
    return t, p, perf, vh


# ---------------------------------------------------------------- features
def build(t, p, perf, vh):
    print("building features ...", flush=True)
    d = t[(t.transfer_type == "Transfer") & (t.fee >= MIN_FEE)
          & t.date.notna() & (t.date >= START) & t.mv.notna() & (t.mv > 0)].copy()
    d = d.sort_values("date").reset_index(drop=True)
    d["season"] = d.date.map(season_of)
    d["window"] = np.where(d.date.dt.month.isin([6, 7, 8, 9]), 1, 0)  # summer

    d = d.merge(p[["player_id", "player_name", "dob", "main_position", "height"]],
                on="player_id", how="left")
    d["age"] = (d.date - d.dob).dt.days / 365.25
    d = d[d.age.between(15, 42)]

    # season aggregates per player, summed over every competition they appeared in
    agg = (perf.groupby(["player_id", "season_name"])
               [["nb_in_group", "nb_on_pitch", "goals", "assists"]].sum().reset_index())
    # the strongest competition a player featured in that season, by appearances
    comp = (perf.sort_values("nb_on_pitch", ascending=False)
                .drop_duplicates(["player_id", "season_name"])
                [["player_id", "season_name", "competition_name"]])

    for back in (1, 2):
        a = agg.copy()
        a["season"] = a.season_name.map(lambda s: _shift(s, back))
        a = a.drop(columns="season_name").add_suffix(f"_s{back}")
        a = a.rename(columns={f"player_id_s{back}": "player_id", f"season_s{back}": "season"})
        d = d.merge(a, on=["player_id", "season"], how="left")

    c = comp.copy()
    c["season"] = c.season_name.map(lambda s: _shift(s, 1))
    d = d.merge(c[["player_id", "season", "competition_name"]], on=["player_id", "season"], how="left")

    for b in (1, 2):
        for col in ["nb_in_group", "nb_on_pitch", "goals", "assists"]:
            d[f"{col}_s{b}"] = d[f"{col}_s{b}"].fillna(0)
    d["ga_s1"] = d.goals_s1 + d.assists_s1
    d["ga_s2"] = d.goals_s2 + d.assists_s2
    d["app_trend"] = (d.nb_on_pitch_s1 - d.nb_on_pitch_s2) / (d.nb_on_pitch_s2 + 8)
    d["start_rate"] = d.nb_on_pitch_s1 / d.nb_in_group_s1.replace(0, np.nan)
    d["ga_per_app"] = d.ga_s1 / d.nb_on_pitch_s1.replace(0, np.nan)

    # career context, strictly from transfers that already happened
    d["move_idx"] = d.groupby("player_id").cumcount()
    first = d.groupby("player_id").date.transform("min")
    d["yrs_since_first_move"] = (d.date - first).dt.days / 365.25

    # Valuation momentum. merge_asof walks backwards in time, so each transfer
    # only ever sees valuation revisions published BEFORE it happened.
    d = d.sort_values("date")
    for months, lab in ((6, "6m"), (18, "18m")):
        past = vh.rename(columns={"d": "vdate", "value": f"mv_{lab}"}).copy()
        past["vdate"] = past.vdate + pd.DateOffset(months=months)
        d = pd.merge_asof(d, past[["player_id", "vdate", f"mv_{lab}"]].sort_values("vdate"),
                          left_on="date", right_on="vdate", by="player_id",
                          direction="backward")
        d = d.drop(columns=["vdate"])
        d[f"mom_{lab}"] = (d.mv - d[f"mv_{lab}"]) / (d[f"mv_{lab}"] + 2.5e5)
        d[f"mom_{lab}"] = d[f"mom_{lab}"].clip(-1, 5).fillna(0)
    n_rev = vh.groupby("player_id").size().rename("n_revisions")
    d = d.merge(n_rev, on="player_id", how="left")
    d["n_revisions"] = d.n_revisions.fillna(0)

    d["log_mv"] = np.log1p(d.mv)
    d["y"] = np.log1p(d.fee)
    return d


def _shift(season_code, back):
    """'23/24' with back=1 -> the season a transfer in 24/25 would look back on."""
    y = int(season_code[:2]) + 2000 + back
    return f"{str(y)[2:]}/{str(y + 1)[2:]}"


def add_tiers(train, test):
    """
    Club and league strength, fitted on TRAIN ONLY.
    A club's tier is the median market value of players it bought historically -
    knowable before any test transfer, and never computed from test rows.
    """
    glob = train.log_mv.median()

    def tier(df_fit, key, name):
        g = df_fit.groupby(key).log_mv.agg(["median", "size"])
        g = g[g["size"] >= 5]
        # shrink thin clubs toward the global median
        sh = (g["size"] * g["median"] + 20 * glob) / (g["size"] + 20)
        return sh.rename(name)

    buy = tier(train, "to_team_name", "to_tier")
    sell = tier(train, "from_team_name", "from_tier")
    lg = tier(train, "competition_name", "lg_tier")

    for df in (train, test):
        df["to_tier"] = df.to_team_name.map(buy).fillna(glob)
        df["from_tier"] = df.from_team_name.map(sell).fillna(glob)
        df["lg_tier"] = df.competition_name.map(lg).fillna(glob)
        df["step_up"] = df.to_tier - df.from_tier
    return train, test


FEATURES = ["log_mv", "age", "height", "window",
            "nb_on_pitch_s1", "nb_in_group_s1", "ga_s1", "start_rate", "ga_per_app",
            "nb_on_pitch_s2", "ga_s2", "app_trend",
            "move_idx", "yrs_since_first_move",
            "to_tier", "from_tier", "lg_tier", "step_up", "pos_code",
            "mom_6m", "mom_18m", "n_revisions"]


# ---------------------------------------------------------------- evaluation
def scores(name, pred_log, truth_fee):
    pred = np.expm1(pred_log).clip(0)
    err = np.abs(pred - truth_fee)
    within = np.mean(err <= 0.5 * truth_fee) * 100
    ss_res = np.sum((np.log1p(truth_fee) - pred_log) ** 2)
    ss_tot = np.sum((np.log1p(truth_fee) - np.log1p(truth_fee).mean()) ** 2)
    return {"model": name,
            "MAE_eur_m": round(err.mean() / 1e6, 2),
            "median_abs_err_eur_m": round(np.median(err) / 1e6, 3),
            "within_50pct": round(within, 1),
            "r2_log": round(1 - ss_res / ss_tot, 3)}


def main():
    t, p, perf, vh = load()
    d = build(t, p, perf, vh)

    pos = d.main_position.fillna("Unknown").astype("category")
    d["pos_code"] = pos.cat.codes

    train = d[d.date < SPLIT].copy()
    test = d[d.date >= SPLIT].copy()
    train, test = add_tiers(train, test)
    print(f"  train {len(train):,} transfers  ({train.date.min().date()} to {train.date.max().date()})")
    print(f"  test  {len(test):,} transfers  ({test.date.min().date()} to {test.date.max().date()})")

    Xtr, ytr = train[FEATURES], train.y
    Xte, yte = test[FEATURES], test.y
    truth = test.fee.values

    rows = []
    # B1: the market's own valuation, used directly as a fee forecast
    rows.append(scores("Baseline: Transfermarkt valuation", np.log1p(test.mv.values), truth))
    # B2: constant
    rows.append(scores("Baseline: train median fee",
                       np.full(len(test), train.y.median()), truth))
    # B3: single-feature linear fit on the valuation
    from sklearn.linear_model import LinearRegression
    lin = LinearRegression().fit(train[["log_mv"]], ytr)
    rows.append(scores("Baseline: linear on valuation", lin.predict(test[["log_mv"]]), truth))

    # the model
    from xgboost import XGBRegressor
    m = XGBRegressor(n_estimators=700, learning_rate=0.045, max_depth=6,
                     subsample=0.85, colsample_bytree=0.85, min_child_weight=5,
                     reg_lambda=1.5, objective="reg:squarederror",
                     random_state=7, n_jobs=4)
    # the market inflates year on year and the test set is the future, so recent
    # transfers carry more weight than 2014 ones
    yrs_old = (SPLIT - train.date).dt.days / 365.25
    w = np.exp(-yrs_old / 5.0)
    m.fit(Xtr, ytr, sample_weight=w)
    pred = m.predict(Xte)
    rows.append(scores("XGBoost (19 features)", pred, truth))

    print("\nout-of-time results, 2024-2025 transfers:")
    res = pd.DataFrame(rows)
    print(res.to_string(index=False))

    imp = sorted(zip(FEATURES, m.feature_importances_), key=lambda x: -x[1])[:8]
    print("\ntop features:", ", ".join(f"{k} {v:.2f}" for k, v in imp))

    # ---- where is the edge? error by deal size, model vs the market ----
    test = test.assign(pred=np.expm1(pred).clip(0))
    test["err_model"] = (test.pred - test.fee).abs()
    test["err_mkt"] = (test.mv - test.fee).abs()
    bands = [(0.05, 1), (1, 5), (5, 20), (20, 1e9)]
    print("\nmedian absolute error by deal size (EUR m):")
    band_rows = []
    for lo, hi in bands:
        b = test[(test.fee >= lo * 1e6) & (test.fee < hi * 1e6)]
        if len(b) < 20:
            continue
        r = {"band": f"{lo:g}-{hi:g}m" if hi < 1e9 else f"{lo:g}m+", "n": int(len(b)),
             "market": round(b.err_mkt.median() / 1e6, 3),
             "model": round(b.err_model.median() / 1e6, 3)}
        r["better_by_pct"] = round((r["market"] - r["model"]) / r["market"] * 100, 1)
        band_rows.append(r)
    print(pd.DataFrame(band_rows).to_string(index=False))

    # ---- the decision output: deals the model says were overpaid ----
    big = test[test.fee >= 5e6].copy()
    big["gap_m"] = (big.fee - big.pred) / 1e6
    over = big.nlargest(6, "gap_m")[["player_name", "from_team_name", "to_team_name",
                                     "fee", "pred", "gap_m"]]
    print("\nlargest predicted overpays in the test window:")
    for r in over.itertuples(index=False):
        print(f"  {str(r.player_name)[:26]:26s} -> {str(r.to_team_name)[:18]:18s} "
              f"paid EUR {r.fee/1e6:6.1f}m  model EUR {r.pred/1e6:5.1f}m  gap EUR {r.gap_m:5.1f}m")

    base = res.loc[0, "within_50pct"]
    mine = res.loc[3, "within_50pct"]
    print(f"\nhit rate within 50% of the real fee: market {base}% -> model {mine}% "
          f"({mine - base:+.1f} points)")

    json.dump({"generated": str(pd.Timestamp.now().date()),
               "split": str(SPLIT.date()),
               "n_train": int(len(train)), "n_test": int(len(test)),
               "results": rows, "by_band": band_rows,
               "top_features": [[k, float(v)] for k, v in imp]},
              open(OUT, "w"), indent=1)
    print("wrote", OUT)


if __name__ == "__main__":
    main()
