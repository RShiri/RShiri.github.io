"""The page's hand-written logistic formula must give sklearn's own probabilities."""
import math

import numpy as np
import pandas as pd

from backtest.evaluate import DATA, TRAIN_SEASON, full_model, prepare
from backtest.export_model import export


def by_hand(model: dict, row: pd.Series) -> float:
    z = model["intercept"]
    for f, c in model["numeric"].items():
        v = row[f]
        miss = v is None or (isinstance(v, float) and math.isnan(v))
        x = c["median"] if miss else v
        z += c["w"] * (x - c["mean"]) / c["scale"]
        if "miss_w" in c:
            z += c["miss_w"] * ((1.0 if miss else 0.0) - c["miss_mean"]) / c["miss_scale"]
    z += model["pos_group"].get(row["pos_group"], 0.0)
    return 1 / (1 + math.exp(-z))


def test_formula_matches_sklearn():
    rows = pd.read_csv(DATA / "transfers.csv")
    df = prepare(rows[rows["season_t"] == TRAIN_SEASON])
    model = export(df)
    want = full_model().fit(df, df["success"].astype(int)).predict_proba(df)[:, 1]
    got = np.array([by_hand(model, r) for _, r in df.iterrows()])
    assert np.abs(got - want).max() < 1e-9
