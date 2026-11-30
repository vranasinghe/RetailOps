# ML methodology

**Date:** 2026-11-30

The target is unit sales at a product-store grain for horizons 7, 14, and 28. The feature row may use information known at origin `T`. The leakage tests fail a feature that includes `y(T+1)` or a rolling window that was not shifted.

Validation is rolling origin. The selection splitter does not open the locked holdout. After a model is chosen by mean validation WAPE and then MAE, that model is refit and scored on the holdout. Ties stay with the simpler baseline.

Metrics are MAE, RMSE, WAPE, RMSSE, and forecast bias. WAPE and RMSSE are null when the denominator is zero and the error is not. An all-zero series with zero error scores 0.

The four implemented families are naive, seasonal naive, LightGBM, and XGBoost. A 5-tree probe must return a finite MAE before the 40-tree run. Optuna is configured as a later budget and was not executed.

Measured values are in [docs/MODEL_CARD.md](MODEL_CARD.md) and [docs/milestones/PHASE_03_REPORT.md](milestones/PHASE_03_REPORT.md). Serving uses the same feature columns as training and checks them before prediction.
