# Phase 12 model benchmark • 2026-12-18

**Real M5 execution BLOCKED.** No Phase 11 real training pin exists locally. Real accuracy, Optuna gains, scale, WRMSSE parity and inventory impact remain unmeasured. This report records synthetic engineering evidence separately. It supersedes no earlier dataset result.

## Synthetic panel f05fe7407757622c

24 series × 420 days. Each candidate scored 2,016 validation points over three disjoint 28-day windows. Lower MAE selects the overall fallback. WAPE is reported for context.

Candidate | Validation MAE | Validation WAPE
---|---:|---:
Tuned LightGBM | 1.6957 | 42.81%
XGBoost | 1.7092 | 43.15%
Moving average | 1.7175 | 43.36%
LightGBM | 1.7222 | 43.48%
SBA | 1.7259 | 43.57%
TSB | 1.7265 | 43.58%
Croston | 1.7375 | 43.86%
Weekday mean | 1.8123 | 45.75%
Last value | 1.8780 | 47.41%
Seasonal naive | 2.1379 | 53.97%

Intermittent and lumpy validation MAE favored the last observation (0.4841 and 1.1349 respectively) over Croston (0.5436 and 1.6263), SBA (0.5331 and 1.5842) and TSB (0.5577 and 1.5683). Smooth demand favored XGBoost. The pooled winner is the fallback for unseen patterns. Sample frequencies and MAE sensitivity to frequent zeroes limit interpretation.

## Frozen routed holdout

672 predictions, 24 series × 28 days. MAE 1.735862, RMSE 3.030720, WAPE 41.4682%, MASE 0.858219, RMSSE 0.810024 and mean prediction minus actual −0.373819 units. All 12 levels reconciled. The M5-style weighted score is 0.710866 on the synthetic hierarchy. No official competition score is claimed. The older 13.30% smoke figure used a different population, generator and horizon set and is not comparable.

Horizon | Observations | MAE | WAPE
---|---:|---:|---:
7 | 24 | 2.0725 | 53.48%
14 | 24 | 1.1587 | 32.72%
28 | 24 | 1.5110 | 40.74%

The 56/90-day experiment used 48 targets per horizon and candidate in development only. See [experimental slices](phase12_synthetic/experimental.csv). No operational evidence exists for these horizons.

## Uncertainty and cold starts

P10–P90 covered 78.57% of actuals versus nominal 80%, mean width 4.829 units. Pinball losses at 10/50/90/95% were 0.3310, 0.8712, 0.7041 and 0.5055. No crossings occurred. 314 individual quantile values and zero selected holdout point predictions needed clipping. At P10, 49.70% of observations were at or below that bound. Discrete zero demand and clipping affect the lower tail. Do not interpret aggregate coverage as proof of calibration.

Each cold-start scenario covered 672 targets from the calibration period. New-product MAE was 7.2195. New store, new pair and short-history MAE were each 1.9343. Same-item pooling explains the identical results. Poor group similarity for wholly unseen items makes the low-confidence warning material. No automatic replenishment decision is warranted.

See [measurements](phase12_synthetic/metrics.json), [validation breakdown](phase12_synthetic/segments.csv), [selection](phase12_synthetic/decision.json) and [methodology](../ml/FORECASTING_METHODOLOGY.md).
