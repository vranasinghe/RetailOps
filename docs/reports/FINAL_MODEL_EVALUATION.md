# Forecasting evaluation

**Synthetic evidence only.** The [benchmark](REAL_DATA_MODEL_BENCHMARK.md) used 24 series with 420 days each. Three disjoint 28-day validation windows yield 2,016 observations per candidate. The routed final holdout has 672 points. The earlier 45-point smoke WAPE cannot estimate improvement here.

| Question | Observation | Decision |
|---|---|---|
| Does tuning help? | Validation MAE 1.6957 for tuned LightGBM, 1.7222 untuned, 1.7092 XGBoost, 1.7175 moving average | Small in-panel difference. Five [trials](phase12_synthetic/trials.json), four complete and one pruned, do not establish stable superiority. |
| Are sparse sales handled? | [Intermittent validation](phase12_synthetic/segments.csv) MAE 0.544 Croston, 0.558 TSB, 0.619 seasonal naive over 504 points each | Keep sparse baselines in the comparison. |
| Can new products be ordered automatically? | New-product MAE 7.2195 versus 1.9343 for short history on calibration scenarios | Require review. The scenarios differ from the sealed evaluation. |
| How accurate is the selected policy? | [Holdout](phase12_synthetic/metrics.json) MAE 1.735862, RMSE 3.030720, WAPE 41.4682%, bias −0.373819 | Negative bias can increase shortages. No comparison to live sales. |
| Is uncertainty reliable? | P10–P90 coverage 78.57%, width 4.829. P10 observed CDF 49.70%. 314 quantile values clipped, zero selected points clipped | Aggregate coverage masks lower-tail distortion. Keep automatic promotion disabled. |

Phase 20 checked saved summaries, trial states and temporal regression tests. A fresh full panel fit and independent reconstruction from per-point residuals remain open. Freeze approved source hashes, feature availability and routing before opening a new holdout. Report item/store, horizon and demand cohorts, hierarchy weights, missing-price rates and uncertainty on real outcomes.
