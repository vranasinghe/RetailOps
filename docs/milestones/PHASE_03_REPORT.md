# Phase 03 report

**Phase:** 03 — Machine learning development  
**Date:** 2026-11-30  
**Status:** CONDITIONAL PASS  
**Workspace:** `C:\Users\LENOVO\OneDrive\Desktop\RetailOps AI`

Mandatory forecasting checks M03-01 through M03-06 pass on Profile A. M03-07 (Optuna) was not implemented. The catalog still has one trainable version, synthetic smoke `b3e3c82959344c99`. An M5 MVP extract was not produced in Phase 02, so every chart and score below is from that synthetic version. Nothing was committed or pushed.

## 1. Inspection

| Check | Result |
|---|---|
| Git | Still not a repository. No commit and no push. |
| Runtime | CPython 3.12.13 through `uv run` |
| Dataset used | Catalog version `b3e3c82959344c99`, profile `smoke`, source `synthetic`, holdout start `2011-05-01` |
| M5 MVP | `m5_mvp` is false in `models/phase03/metrics.json`. The MVP profile needs 200 item ids in both CA_1 and TX_2. This fixture has 15 items and one store. |
| Prior tests | Phase 01 health tests and Phase 02 ingestion tests still pass inside the 40-test run. |

## 2. What was implemented

- Direct forecasts for horizons 7, 14, and 28. A row is one series, one origin `T`, and one horizon `h`. The target is unit sales on `T+h`.
- Lag features at `T`: `lag_1 = y(T)`, `lag_7 = y(T-6)`, `lag_14 = y(T-13)`, `lag_28 = y(T-27)`. Rolling mean and population standard deviation use windows of 7, 14, and 28 observations ending on `T`.
- Target-date features are weekday, month, ISO week, weekend flag, event flag, and SNAP. `price_at_origin` is the selling price on `T`. Category codes are fit on the training history and reused for the holdout rows.
- Six rolling-origin folds are placed only on dates before the locked holdout. On this 92-day trainable span the valid origins run from 2011-03-25 through 2011-04-02, so the 28-day validation windows overlap.
- Candidates are naive (repeat `y(T)`), seasonal naive (latest same weekday at or before `T`), LightGBM, and XGBoost. A 5-tree, horizon-7 probe must return a finite MAE for every candidate before the 40-tree run starts.
- Selection uses mean validation WAPE, then MAE. An equal score stays with the simpler baseline. The locked holdout file is opened after that choice. Only the selected model is refit on the pre-holdout labels and scored on the holdout.
- Metrics are MAE, RMSE, WAPE, RMSSE, and forecast bias (`mean(prediction - actual)`). WAPE and RMSSE are null when the denominator is zero and the error is not. An all-zero series with zero error scores 0.
- Charts in `docs/eda/phase03/` and artifacts in `models/phase03/` were written by the training command.

On horizons 7, 14, and 28 the seasonal-naive forecast equals the naive forecast, because each horizon is a multiple of the 7-day season and the latest matching weekday is `T`. The two rows in the comparison are the same measured values.

## 3. Commands and results

| Command | Exit | Observed result |
|---|---|---|
| `uv lock` / `uv sync --all-groups` | 0 | Added `lightgbm==4.7.0`, `xgboost==3.4.1`, `scikit-learn==1.9.1`, `joblib==1.6.0` |
| `uv run ruff check .` | 0 | `All checks passed!` |
| `uv run ruff format --check .` | 0 | `71 files already formatted` |
| `uv run mypy` | 0 | `Success: no issues found in 35 source files` |
| `uv run pytest -q` | 0 | `40 passed in 14.93s` |
| `uv run python -m ml.forecasting.cli --data-root data --config configs/models/phase03.yaml --output models/phase03 --figures docs/eda/phase03` | 0 | About 6 seconds. Printed `selected_model` `lightgbm` and `m5_mvp` `false`. |

The pytest count is 6 health tests, 5 profile tests, 16 ingestion tests, and 13 forecasting tests.

## 4. Measured validation

Mean across the six folds in `models/phase03/metrics.json`. Each candidate has `n = 270` (6 origins × 15 series × 3 horizons). `rmsse_undefined_series` is 0 for every candidate.

| Model | MAE | RMSE | WAPE | RMSSE | Forecast bias |
|---|---:|---:|---:|---:|---:|
| naive | 3.1999999999999997 | 3.8611204229028044 | 0.8526359611151517 | 1.1982810234283439 | -0.02222222222222221 |
| seasonal_naive | 3.1999999999999997 | 3.8611204229028044 | 0.8526359611151517 | 1.1982810234283439 | -0.02222222222222221 |
| lightgbm | 0.8337244348836594 | 1.332009018053694 | 0.22279742025442464 | 0.3665409167110161 | 0.05433859188275501 |
| xgboost | 0.924863992024351 | 1.3876234218876344 | 0.2468774166725185 | 0.3937613333783081 | 0.018979706697993808 |

LightGBM validation WAPE by horizon: 7-day 0.09900331571753408, 14-day 0.1792934224573004, 28-day 0.38158813082269377.

Fold origins and validation ends:

| Fold | Origin | Validation end |
|---|---|---|
| 0 | 2011-03-25 | 2011-04-22 |
| 1 | 2011-03-27 | 2011-04-24 |
| 2 | 2011-03-28 | 2011-04-25 |
| 3 | 2011-03-30 | 2011-04-27 |
| 4 | 2011-03-31 | 2011-04-28 |
| 5 | 2011-04-02 | 2011-04-30 |

The probe (1 fold, horizon 7, 5 trees, origin 2011-04-23) returned finite MAE: naive 2.2, seasonal naive 2.2, LightGBM 1.3355654541118926, XGBoost 1.405255142847697. The 40-tree configuration ran after that.

## 5. Locked holdout

Selected model: **lightgbm**. Origin is the last pre-holdout day. The score uses the 15 series at horizons 7, 14, and 28 (`n = 45`). Other candidates were not scored on this window.

| Metric | Value |
|---|---:|
| MAE | 0.5081829876002258 |
| RMSE | 0.6577391921422219 |
| WAPE | 0.13295485140703583 |
| RMSSE | 0.1958576092529898 |
| Forecast bias | -0.04271540878832264 |

Holdout WAPE by horizon: 7-day 0.11890326830527932, 14-day 0.15452787519414565, 28-day 0.12348352863593738. All 15 series had a defined RMSSE.

These numbers describe the synthetic fixture. They are not an M5 leaderboard result and they are not a business-savings estimate.

## 6. Artifacts

| Path | Role |
|---|---|
| `configs/models/phase03.yaml` | Reproducible tree budgets, folds, and horizons |
| `models/phase03/metrics.json` | Probe, validation, holdout, and the resolved config |
| `models/phase03/config.json` | Copy of the config used for the run |
| `models/phase03/validation_comparison.csv` | Validation metric table |
| `models/phase03/model.txt` | Refit LightGBM booster |
| `models/phase03/holdout_predictions.parquet` | 45 holdout rows for the selected model |
| `docs/eda/phase03/sales_daily.png` | Daily units on the trainable window |
| `docs/eda/phase03/seasonality_weekday.png` | Mean units by weekday |
| `docs/eda/phase03/category_sales.png` | Units by category (this fixture has `FOODS` only) |
| `docs/eda/phase03/price_distribution.png` | Selling-price histogram |
| `docs/eda/phase03/validation_wape.png` | Validation WAPE by candidate |
| `docs/eda/phase03/holdout_forecast.png` | Holdout mean actual and LightGBM forecast by horizon |

## 7. Acceptance criteria

| ID | Level | Result | Evidence |
|---|---|---|---|
| M03-01 | M | Pass | `test_unshifted_rolling_that_includes_the_target_day_is_rejected` raises `LeakageError`. `test_future_sales_do_not_change_origin_features` passes for the production builder. |
| M03-02 | M | Pass | `test_training_and_serving_feature_rows_match`. |
| M03-03 | M | Pass | `test_profile_a_candidates_score_on_rolling_origins_without_the_holdout` scores naive, seasonal naive, LightGBM, and XGBoost on six folds. The CLI run records the same four candidates. |
| M03-04 | M | Pass | `rolling_origin_folds` drops dates on or after the holdout. `cross_validate` raises if the frame contains those dates. `load_locked_holdout` is called from the CLI only after `validate_candidates` returns. |
| M03-05 | M | Pass | `test_all_zero_series_metrics_do_not_raise`. WAPE is 0 when both sides are zero and null when the forecast is nonzero. |
| M03-06 | M | Pass | The tables in this report are copied from `models/phase03/metrics.json` produced by the CLI. `test_metrics_change_when_predictions_change` checks that MAE follows the prediction array. |
| M03-07 | S | Not met | Optuna is not a dependency and no study was run. |

## 8. Decisions

- LightGBM's scikit-learn wrapper required scikit-learn. The lock resolved scikit-learn 1.9.1 and joblib 1.6.0.
- The published run uses the fixed CPU config in `configs/models/phase03.yaml` (`n_jobs: 1`, 40 trees). The probe budget is 5 trees.
- The workload stayed on the 15-series smoke version after the probe. A larger profile needs a versioned dataset that the catalog does not have.
- ADR-0006 now records that the direct strategy and locked holdout are implemented. MLflow tracking remains later.

## 9. Limitations

- Scores are synthetic. They will change when an authorized M5 extract is ingested and the config's `dataset_version` points at that version.
- Six 28-day folds overlap because the pre-holdout window is 92 days.
- The holdout score is one origin and three horizons, 45 points.
- The fixture has one category, so the category chart has one bar.
- Forecasts are not clipped at zero.
- No frontend, MLflow, Optuna, or deployment work was started.

## 10. Recommended next milestone

Phase 04 can add MLflow tracking for a Profile A run once this conditional result is accepted. An M5 ingestion still has to happen before any score is described as M5.
