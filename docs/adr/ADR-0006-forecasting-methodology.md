# ADR-0006: Direct forecasts, shifted features, and a locked holdout

- **Status:** Accepted for planning
- **Date:** 2026-11-30
- **Implementation status:** Implemented in Phase 03 for the direct strategy, shifted history features, and a locked holdout. No M5 file has been scored.

## Context

The platform forecasts daily unit demand at 7, 14, and 28 days. Retail series are intermittent, seasonal, and hierarchical. A random train-test split leaks future demand. Rolling features that include the prediction target, or future prices treated as if they were known, also leak.

The M5 labeled history available in the public sales files ends at day `d_1941` in `sales_train_evaluation`. The competition's private horizon `d_1942`–`d_1969` is not a labeled column in that file. Dates below are the published M5 chronology and must be checked against `calendar.csv` after an authorized download (Milestone 02).

## Decision

Use a **direct** strategy. For forecast origin date `T` (the last observed day), each model predicts `y(T+h)` for a fixed horizon `h` in `{1..28}`. The first release trains one gradient-boosted model per family (LightGBM and XGBoost) with `h` as a feature, plus the two baselines. It does not implement recursive multi-step forecasting in the MVP.

Feature rules:

- Lag and rolling statistics are computed from sales at or before `T`. Rolling windows are shifted by at least one observation before aggregation so the target day does not enter its own features.
- Calendar fields, holidays, events, and SNAP indicators on `T+1..T+h` may be used. They are known before the day arrives.
- The selling price feature is the last price known at `T` (`price_at_origin`). A future price or promotion is used only when the request supplies an explicit price plan and the feature view flags that plan as known-at-origin.
- The same feature function builds training rows and serving rows. A contract test compares both paths on a fixture.

Validation rules:

- Model selection and Optuna trials use rolling-origin backtests on days through `d_1913` only.
- The locked report window is `d_1914`–`d_1941`. It is scored after selection and is not used to choose hyperparameters, features, or the champion.
- If only `sales_train_validation.csv` is available, the labeled history ends at `d_1913`. The locked window is then the last 28 days of that file, and the shorter history is recorded on the dataset version. Missing private-leaderboard labels are not invented.

Metrics are MAE, RMSE, WAPE, RMSSE, and forecast bias, with explicit handling when the denominator is zero. WRMSSE is deferred until the M5 weighting hierarchy is implemented and tested. Intermittent all-zero series stay in the data and are reported separately. Zero sales are not treated as missing.

Baselines required before any booster can be promoted: naive (last observed value, repeated) and seasonal naive (lag 7). Since 2026-12-15, three more baselines are scored next to them: a 28-day moving average, a 4-week same-weekday mean, and TSB for intermittent demand. The acceptance gate still compares against seasonal naive. See [the forecasting guide](../FORECASTING_GUIDE.md).

## Alternatives considered

| Alternative | Why it was not selected |
|---|---|
| Recursive forecasting | Error accumulates, and lag generation differs between train and serve unless a second code path is maintained. Possible later as a comparison. |
| One model per horizon step with no shared feature code | More artifacts and a higher chance of train-serve drift. |
| Random K-fold | Leaks future demand into training. |
| LSTM or Transformer | Not required for the MVP and expensive on CPU. |
| WRMSSE as a gate now | Incorrect weights would fabricate an M5-comparable score. |

## Consequences

- Promotion gates compare backtest metrics, not a score that was tuned on the locked window.
- The model card must state intermittent-demand and cold-start limits.
- A leakage test is a merge blocker from Milestone 03 onward.
