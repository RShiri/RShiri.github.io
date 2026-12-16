"""Squad Fit back-test: did players with a higher fit to the club they joined become regulars more often?

  python -m backtest.squad_fit            # train pair only (2024-25 -> 2025-26), writes data/squad_fit_backtest.json

Same move table and success rule as backtest/transfers.py (half the new club's minutes or more,
counted from the player's first appearance). The fit is the page's formula (index.html: TRAIT,
SLOTS, fitRaw), computed only from season t: that season's universe and the destination club's
style and starters in season t. Only moves into La Liga and Premier League clubs have a style
profile, and only players with a season-t profile (900+ minutes) get a fit.

Raw scores, no fitting, so it needs only pandas and numpy. 2026-27 is unfinished, so, as with
evaluate.py, the test pair is not reported yet.
"""
from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pandas as pd

DATA = Path(__file__).resolve().parent.parent / "data"
SEASON = "2024-25"
# must match TRAIT and SLOTS in scout-finder/index.html
TRAIT = {"possession": ["pass_pct", "passes", "xg_buildup"],
         "press": ["tackles_padj", "interceptions_padj", "recoveries"],
         "aerial": ["aerials_won", "aerial_pct"], "crossing": ["crosses_accurate"],
         "territory": ["box_touches", "final_third_passes", "key_passes"],
         "transition": ["dribbles", "xg_chain"]}
SLOTS = {"GK": 1, "CB": 2, "FB": 2, "DM": 1, "CM": 2, "AM": 1, "W": 2, "FW": 1}
B = 4000  # bootstrap draws


def fit_parts(p: dict, club: str, style: dict, universe: list[dict]) -> tuple[float, float, float]:
    """Style match, need and fit (half each) of player p for club, as on the page."""
    traits = style[club]["traits"]
    ws = ss = 0.0
    for k, ms in TRAIT.items():
        xs = [p["pct"][m] for m in ms if p["pct"].get(m) is not None]
        w = max(traits.get(k, 0) or 0, 0)
        if xs and w > 0:
            ws += w
            ss += w * float(np.mean(xs))
    style_match = ss / ws if ws else 50.0
    starters = sorted((q for q in universe if q["team"] == club and q["group"] == p["group"]
                       and q is not p and q.get("score") is not None),
                      key=lambda q: -q["minutes"])[:SLOTS.get(p["group"], 1)]
    if starters:
        mins = sum(q["minutes"] for q in starters)
        level = sum(q["score"] * q["minutes"] for q in starters) / mins
        need = 50 + ((p.get("score") or 0) - level) / 2
    else:
        need = 50.0
    return style_match, need, 0.5 * style_match + 0.5 * need


def auc(y: np.ndarray, s: np.ndarray) -> float:
    r = pd.Series(s).rank().to_numpy()
    n1 = y.sum(); n0 = len(y) - n1
    return float((r[y == 1].sum() - n1 * (n1 + 1) / 2) / (n1 * n0)) if n1 and n0 else 0.5


def build_rows() -> pd.DataFrame:
    universe = json.loads((DATA / f"universe_{SEASON}.json").read_text(encoding="utf-8"))["players"]
    style = json.loads((DATA / "team_style.json").read_text(encoding="utf-8"))["seasons"][SEASON]
    by_id: dict[str, list[dict]] = {}
    for p in universe:
        by_id.setdefault(p["id"].split("@")[0], []).append(p)
    moves = pd.read_csv(DATA / "transfers.csv")
    moves = moves[(moves["season_t"] == SEASON) & (moves["status"] == "moved") & moves["new_team"].isin(style)].copy()
    out = []
    for _, r in moves.iterrows():
        cand = by_id.get(r["player_id"], [])
        cand = [p for p in cand if p["team"] == r["prev_team"]] or cand
        if not cand:
            continue
        p = max(cand, key=lambda q: q["minutes"])
        st, nd, ft = fit_parts(p, r["new_team"], style, universe)
        out.append({**r.to_dict(), "fit_style": st, "fit_need": nd, "fit": ft})
    return pd.DataFrame(out)


def main() -> None:
    df = build_rows()
    y = df["success"].astype(int).to_numpy()
    rng = np.random.default_rng(0)
    idx = [rng.integers(0, len(y), len(y)) for _ in range(B)]

    def with_ci(col: str) -> dict:
        s = df[col].fillna(df[col].median()).to_numpy()
        bs = np.array([auc(y[i], s[i]) for i in idx])
        return {"auc": round(auc(y, s), 3), "ci90": [round(float(np.percentile(bs, 5)), 3), round(float(np.percentile(bs, 95)), 3)]}

    f = df["fit"].to_numpy()
    top = f > np.median(f)
    gap = [y[i][top[i]].mean() - y[i][~top[i]].mean() for i in idx]
    df["fit_q"] = pd.qcut(df["fit"], 4, labels=["Q1", "Q2", "Q3", "Q4"])
    quart = df.groupby("fit_q", observed=True)["success"].agg(["mean", "size"])
    res = {
        "season": SEASON, "moves": int(len(df)), "clubs": int(df["new_team"].nunique()),
        "success_rate": round(float(y.mean()), 3),
        "auc": {k: with_ci(c) for k, c in [("fit", "fit"), ("need", "fit_need"), ("style", "fit_style"),
                                             ("score", "score"), ("prev_share", "prev_share")]},
        "halves": {"top": {"success": round(float(y[top].mean()), 3), "n": int(top.sum())},
                   "bottom": {"success": round(float(y[~top].mean()), 3), "n": int((~top).sum())},
                   "gap_ci90": [round(float(np.percentile(gap, 5)), 3), round(float(np.percentile(gap, 95)), 3)]},
        "quartiles": {str(q): {"success": round(float(m), 3), "n": int(n)} for q, (m, n) in quart.iterrows()},
        "corr_fit_score": round(float(df[["fit", "score"]].corr().iloc[0, 1]), 3),
    }
    (DATA / "squad_fit_backtest.json").write_text(json.dumps(res, indent=1), encoding="utf-8")
    print(json.dumps(res, indent=1))


if __name__ == "__main__":
    main()
