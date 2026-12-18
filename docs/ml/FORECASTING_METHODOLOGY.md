# Phase 12 forecasting protocol

## Inputs and run sequence

Use the project Python 3.12 environment from the repository root with the Phase 02 working-tree hardening files described in [the baseline](../audits/BASELINE_AUDIT.md). This local benchmark is separate from the old smoke training CLI, existing champion and raw M5 folder.

```powershell
python -m ml.forecasting.phase12.benchmark --tune-only
python -m ml.forecasting.phase12.benchmark
```

The first command runs a persistent synthetic study and stops before selection. The second reuses its trials, writes a fresh UUID folder under data/mlflow/phase12/runs and evaluates the fixed protocol. Save both paths printed as Local artifacts. Use `python -m scripts.verify_phase12 <evaluation-folder> <search-folder>` with those paths. The verifier reconstructs the final point and four quantiles from training history and the generated schedule, checks hashes, compares point metrics and queries MLflow read-only. Use only trusted local artifacts. An extra rerun checks reproducibility, not an independent sample.

The synthetic generator uses seed 712, eight invented products, four departments, two categories and three stores in two states. It generates weekly prices, schedule effects, Poisson demand, occasional fixed sales and variable-size bursts over 420 days. Product-store pairs are complete. The existing ingestion service hashes, validates and splits the panel into private Parquet files. Training uses 392 days. The later 28 are locked. The original 15-series demonstration remains separate.

For real data first follow [the guide](../data/M5_DATASET_GUIDE.md) through preparation only. **Do not run the Phase 11 evaluation on the proposed final test period before Phase 12.** Confirm the period has not already influenced design or selection. Use `python -m ml.forecasting.phase12.benchmark --real --tune-only` and then `python -m ml.forecasting.phase12.benchmark --real` when authorized. The latter opens the locked observations after selection and calibration. If any earlier work used those targets, disclose reuse and reserve new dates before claiming independent generalization. Missing real inputs raise an error. Outputs stay under data/m5/phase12. Neither mode publishes artifacts.

## Time protocol

Stage | Synthetic origins | Use
---|---|---
Optuna | 2022-08-12 and 2022-09-09 | Minimize mean of validation MAEs
Selection | 2022-10-07, 2022-11-04, 2022-12-02 | Rank candidates overall and within demand patterns
Residuals | 2022-12-30 | Estimate quantile offsets and evaluate cold starts
Final | 2023-01-27 | Score 28 daily horizons from 2023-01-28 through 2023-02-24

These seven target windows are disjoint. Histories expand and share earlier observations. Do not interpret folds as independent samples. One direct global model fits all series and horizons per tree candidate and origin. Every seventh eligible training origin is used, counting back from the cutoff. Only labels available by that cutoff are admitted. Origin weekday in this synthetic run is fixed. Validate other weekdays before changing the operating schedule. Inspect [features](FEATURE_ENGINEERING.md), [policy](MODEL_SELECTION_POLICY.md), [cold starts](COLD_START_STRATEGY.md) and [uncertainty](PROBABILISTIC_FORECASTING.md).

Two exploratory origins at 208 and 118 days before development ends use separate fits for 56 and 90 days. Their target periods do not overlap each other but can overlap other development windows. They exclude the tuned model and do not influence ranking. No long-horizon release claim.

## Baselines and diagnostics

Compare last observation, last matching weekday, 28-day trailing mean, mean of four matching weekdays, Croston, SBA and TSB. Croston initializes size with the first sale and interval with the first sale position counted from one, updating both at each later sale with smoothing 0.1. SBA multiplies this rate by 0.95. TSB smooths daily occurrence and positive size with 0.1. All-zero histories yield zero. ADI is days divided by positive days. CV² is population variance of positive sizes divided by squared mean. Use thresholds 1.32 and 0.49 respectively to split smooth, erratic, intermittent and lumpy patterns. All-zero history is inactive. Mean daily units below 1, from 1 to below 5 and at least 5 define volume bands. These are explicit heuristics.

Tree controls are the existing CPU LightGBM and XGBoost families. Additional frameworks were not justified by this small synthetic exercise. Forecast clipping rejects nonfinite predictions and records negatives before setting them to zero. Zero-sales observations remain in every score.

## Metrics and reconciliation

MAE and RMSE pool daily errors. WAPE divides absolute error sum by absolute demand sum. Bias is prediction minus actual. MASE and RMSSE use lag-one history differences per item/store/origin with respectively absolute and squared error scales. Average defined series scores and count undefined scales. Zero denominators yield null, including perfect zero demand. The legacy Phase 03 metric conventions are unchanged.

For the M5-style comparison, sum bottom-level point forecasts and actuals by horizon across total, state, store, category, department, state/category, state/department, store/category, store/department, item, item/state and item/store. Check each level against the network totals. Calculate the mean squared first difference from first positive aggregate demand onward, then divide forecast MSE by that scale and take the square root. Normalize last-28-day revenue within each level and average 12 level scores equally. Positive-sales missing prices or undefined positive-weight scales invalidate the weighted result. See the [M5 Competitors’ Guide, accuracy evaluation](https://raw.githubusercontent.com/mcgovey/kaggle-m5-lstm-predictions-2020/master/M5-Competitors-Guide_Final-1.pdf#page=6). A hand-calculated two-series test checks leading zeros, scale, weights and missing prices. Official parity needs the original hierarchy, real prices and a reference implementation comparison. Quantiles are not additive.

## Capacity

Run on CPU with one thread per fitted tree and one trial at a time. The default cap estimates two million training rows before loading a panel. Direct rows and categorical joins can require substantial additional RAM. At default stride the Phase 11 smoke profile fits the estimate, while larger M5 profiles need explicit resource review. No full-scale throughput, memory or latency claim is supported.
