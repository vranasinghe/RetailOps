# Forecasting guide: baselines and Optuna tuning

**Date:** 2026-12-15

## Candidate families

`ml/forecasting/train.py` scores every family on the same rolling-origin folds. Each baseline reads sales at or before the forecast origin only.

| Family | Forecast for each horizon | Notes |
|---|---|---|
| `naive` | Sales on the origin day | |
| `seasonal_naive` | Latest sale on the target's weekday | Acceptance gates compare candidates against this family |
| `moving_average` | Mean of the 28 days ending at the origin | Reads the `roll_mean_28` feature |
| `weekday_mean` | Mean of the last 4 sales on the target's weekday | Uses fewer weeks when the history is shorter |
| `tsb` | Teunter–Syntetos–Babai, alpha = beta = 0.1 | For intermittent demand. Smooths the chance of a sale every day and the size of a sale on sale days. The forecast is chance × size. A series with no sale yet forecasts 0 |
| `lightgbm`, `xgboost` | Direct tree models on the shifted features | |

Selection is unchanged: the lowest mean validation WAPE wins, then MAE. If a booster only ties the best baseline, the baseline is kept. Metrics written before these baselines existed still select, because only the families present are ranked.

Publishing logs and registers every family. History-based baselines (`seasonal_naive`, `weekday_mean`, `tsb`) need each row's `item_id`, `store_id`, `origin_date` and `target_date`. The model signature declares those four columns as optional inputs, and serving passes them in. Before this change, MLflow dropped them, so a served `seasonal_naive` silently forecast like `naive`. `tests/test_baselines.py` loads each logged history baseline from MLflow and checks that it matches the training forecast. A health check without row identity gets NaN from `weekday_mean` and `tsb`, not a guess.

## Optuna tuning

The `tuning` block in `configs/models/phase03.yaml` is off by default. Turn it on for one run without editing the file:

```powershell
uv run python -m ml.forecasting.cli --data-root data --tune --n-trials 20
uv run python -m ml.tracking.cli publish --tune --n-trials 20
```

| Requirement | How it is met |
|---|---|
| Configurable budget | `n_trials` per family, plus `timeout_seconds` as a cap. `--n-trials` overrides the file |
| Reproducible | Seeded TPE sampler, one Optuna job, and boosters with fixed `random_state` and `n_jobs`. The search space may not include `n_jobs`, `random_state`, `seed` or `deterministic`. With no timeout, the same data and config give the same trials (tested) |
| Time-series validation | The objective is the mean WAPE over `tuning.n_folds` rolling-origin folds |
| Early stopping | A median pruner stops a trial after any fold where its running WAPE is worse than the median of earlier trials. Boosters train for the full `n_estimators` the trial picks |
| Experiment logging | `tuning.json` and `metrics.json` keep every trial: number, state, value, params and folds scored. MLflow runs log the tuned hyperparameters, `tuned`, `tuning_best_wape`, and the complete and pruned trial counts |
| CPU and memory | One trial at a time on one thread, and the rows are built once per study |
| No test-set leakage | History that reaches the locked holdout is refused. The tuning folds end before it (tested) |

The tuned parameters replace the base booster parameters for the selection folds, the refit, `config.json`, and publishing.

**Known bias.** The tuning folds and the selection folds cover the same pre-holdout period. A tuned booster's validation WAPE is therefore slightly optimistic against the baselines, which are not tuned. The locked holdout score is the unbiased comparison.

## A run on the synthetic smoke dataset

Version `b3e3c82959344c99`, measured on 2026-12-15. 6 selection folds, horizons 7, 14 and 28. Tuning used 15 trials per family on 3 folds.

| Family | Validation WAPE (no tuning) | Validation WAPE (tuned) |
|---|---|---|
| naive | 0.853 | 0.853 |
| seasonal_naive | 0.853 | 0.853 |
| moving_average | 0.623 | 0.623 |
| weekday_mean | 0.663 | 0.663 |
| tsb | 0.618 | 0.618 |
| lightgbm | 0.223 | 0.252 |
| xgboost | 0.247 | 0.122 |

On this data, all three new baselines beat the two old ones. Tuning improved XGBoost. LightGBM's best setting from 3 folds was worse on the 6 selection folds, so a tuned result is not automatically better.

These numbers come from a synthetic fixture whose sales follow a short formula, which tree models can learn almost exactly. They say nothing about M5 or Walmart data. Measure again after an M5 ingest.
