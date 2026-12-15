"""Write the back-test's full model as plain numbers, so the Scout Finder page can score a move.

    python -m backtest.export_model

Fits backtest.evaluate.full_model on every train transfer (the same fit as the coefficients in
backtest_train.json) and writes data/transfer_model.json: per numeric feature the imputer median,
the scaler mean and scale, and the weight of the value and of its missing-indicator; the position
weights; the intercept; and the out-of-fold numbers the page quotes next to every probability.
The page computes  p = 1 / (1 + exp(-(intercept + sum of weights * features)))  and
tests/test_export_model.py checks that this equals sklearn's predict_proba.
"""
from __future__ import annotations

import json

import numpy as np
import pandas as pd

from backtest.evaluate import DATA, NUMERIC, TRAIN_SEASON, full_model, prepare


def export(df: pd.DataFrame) -> dict:
    m = full_model().fit(df, df["success"].astype(int))
    cols, lr = m[0], m[-1]
    imp, scaler = cols.named_transformers_["num"][0], cols.named_transformers_["num"][1]
    names = [str(n).split("__")[-1] for n in cols.get_feature_names_out()]
    w = dict(zip(names, lr.coef_[0]))
    # Scaled columns: the NUMERIC values, then one indicator per feature that had gaps in training.
    flagged = [NUMERIC[i] for i in imp.indicator_.features_]
    order = NUMERIC + ["missingindicator_" + f for f in flagged]
    mean, scale = dict(zip(order, scaler.mean_)), dict(zip(order, scaler.scale_))
    num = {}
    for i, f in enumerate(NUMERIC):
        ind = "missingindicator_" + f
        num[f] = {"median": float(imp.statistics_[i]), "mean": float(mean[f]), "scale": float(scale[f]), "w": float(w[f])}
        if ind in w:
            num[f].update({"miss_mean": float(mean[ind]), "miss_scale": float(scale[ind]), "miss_w": float(w[ind])})
    pos = {c: float(w["pos_group_" + c]) for c in cols.named_transformers_["pos"].categories_[0]}
    report = json.loads((DATA / "backtest_train.json").read_text(encoding="utf-8"))
    return {
        "season_t": TRAIN_SEASON, "season_t1": report["season_t1"], "transfers": int(len(df)),
        "success_rate": float(df["success"].mean()), "success_share": 0.5,
        "auc": report["metrics"]["model"]["auc"], "auc_prev_share": report["metrics"]["prev_share"]["auc"],
        "intercept": float(lr.intercept_[0]), "numeric": num, "pos_group": pos,
        "transforms": {"log_value": "ln(1 + value_eur)", "log_prev_minutes": "ln(1 + minutes)",
                       "league_gap": "ln(factor[new league]) - ln(factor[old league])"},
    }


def main() -> None:
    rows = pd.read_csv(DATA / "transfers.csv")
    out = export(prepare(rows[rows["season_t"] == TRAIN_SEASON]))
    (DATA / "transfer_model.json").write_text(json.dumps(out, indent=1), encoding="utf-8")
    print(json.dumps({k: v for k, v in out.items() if k not in ("numeric", "pos_group")}, indent=1))


if __name__ == "__main__":
    main()
