# Predicting what a club will actually pay

A transfer-fee model validated **out of time**, built on 64,178 real transfers.

The market already publishes an opinion of every player's worth — the Transfermarkt
valuation. So the interesting question is not "what is he worth" but **"what will he
cost, and is the market's number wrong in a direction we can exploit"**. The valuation
is therefore not the target here. It is the baseline to beat.

## Method

| | |
| --- | --- |
| Target | `log1p(transfer fee)` for completed, paid transfers since 2014 |
| Split | **Out of time** — train on transfers before 2024-01-01, test on 2024 onwards |
| Train / test | 59,652 / 4,526 transfers |
| Model | XGBoost, 19 features, recency-weighted training |
| Baselines | the market's own valuation · train-median fee · linear fit on the valuation |

**Why out of time, not a random split.** A shuffled split leaks the future on this
dataset twice over: fees inflate year on year, and the same player appears in several
rows. Every number below comes from transfers the model never saw, in seasons it was
never trained on.

**Leakage control.** Every feature is knowable the day before the deal. Club tiers and
league strength are fitted on *training rows only* and then applied to test. Valuation
momentum is joined with a backwards `merge_asof`, so a transfer can only ever see
valuation revisions published before it happened.

## Results — 2024-2026 transfers, never seen in training

| Model | MAE (€m) | Median abs. error (€m) | Within 50% of fee | R² (log) |
| --- | --- | --- | --- | --- |
| Market valuation (baseline) | 1.82 | 0.600 | 51.0% | 0.696 |
| Train-median fee | 4.19 | 0.866 | 21.8% | −0.03 |
| Linear on valuation | 2.51 | 0.540 | 51.1% | 0.702 |
| **XGBoost** | **1.81** | **0.520** | **57.4%** | **0.777** |

The model prices **57.4%** of transfers within half the real fee against the market's
**51.0%**, cuts median error by **13%**, and lifts R² on log fee from 0.70 to 0.78.

## The finding: the edge is in the mid-market, not the headlines

Median absolute error by deal size, model against the market:

| Deal size | n | Market | Model | Model better by |
| --- | --- | --- | --- | --- |
| €0.05–1m | 1,987 | €0.27m | €0.16m | **+41.9%** |
| €1–5m | 1,511 | €0.90m | €0.81m | +9.8% |
| €5–20m | 754 | €3.00m | €3.40m | −13.3% |
| €20m+ | 274 | €7.50m | €8.17m | −9.0% |

The model is **42% more accurate than the market on sub-€1m deals** — and *worse* on
headline transfers. That is the honest and, commercially, the more useful result: elite
transfers are watched by everybody and priced efficiently, while the thousands of
small deals that actually fill a squad are where a model can beat the consensus.

## Decision output: deals priced far above their comparables

| Player | To | Paid | Model | Gap |
| --- | --- | --- | --- | --- |
| Alexander Isak | Liverpool | €145.0m | €105.0m | €40.0m |
| Florian Wirtz | Liverpool | €125.0m | €82.8m | €42.2m |
| Victor Osimhen | Galatasaray | €75.0m | €34.3m | €40.7m |
| Nick Woltemade | Newcastle | €75.0m | €33.7m | €41.3m |
| Nico González | Man City | €60.0m | €22.5m | €37.5m |

**Read this with the band table above in mind.** The model systematically under-predicts
at the top end, so this list is not proof of overpayment — it is a list of deals priced
far above what the player's statistical comparables support, which is a prompt for a
human to look, not a verdict.

## What drives the prediction

`log_mv` 0.52 · `to_tier` 0.07 · `age` 0.06 · `window` 0.04 · `mom_18m` 0.03 ·
`yrs_since_first_move` 0.03 · `n_revisions` 0.03 · `step_up` 0.03

The valuation carries half the signal, as expected. The rest comes from who is buying,
age, whether it is a summer or winter window, and how the player's valuation has been
trending over the previous 18 months.

## Limitations

- Fees are Transfermarkt's reported figures; add-ons and sell-on clauses are not separated.
- Loans and free transfers are excluded, so this predicts the price of *paid* deals only.
- Performance features are appearances, goals and assists. There is no event or tracking
  data outside the big five leagues, so a mid-market player's quality is only partly observed.
- The model under-predicts at the top of the market and should not be used to price elite deals.

## Run it

```
python3 fee_model.py      # needs pandas, numpy, scikit-learn, xgboost
```

Downloads cache into `.cache/`; results are written to `fee_model_results.json`.
