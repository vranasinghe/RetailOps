"""Forecast scores. Accuracy stays pending until the actual day has been released."""

from __future__ import annotations

import pandas as pd

from ml.forecasting.metrics import regression_metrics


def score_forecast(
    predictions: pd.DataFrame | None,
    actuals: pd.DataFrame | None,
    *,
    clock: str,
) -> dict[str, object]:
    """Score rows whose target date is on or before the clock. Otherwise return pending."""
    if predictions is None or actuals is None or predictions.empty or actuals.empty:
        return {"status": "pending", "detail": "actual sales for this forecast are not available"}
    predicted = predictions.copy()
    observed = actuals.copy()
    predicted["target_date"] = pd.to_datetime(predicted["target_date"])
    observed["date"] = pd.to_datetime(observed["date"])
    limit = pd.Timestamp(clock)
    predicted = predicted.loc[predicted["target_date"] <= limit]
    if predicted.empty:
        return {"status": "pending", "detail": "actual sales for this forecast are not available"}
    merged = predicted.merge(
        observed,
        left_on=["item_id", "store_id", "target_date"],
        right_on=["item_id", "store_id", "date"],
        how="inner",
    )
    if merged.empty:
        return {"status": "pending", "detail": "actual sales for this forecast are not available"}
    metrics = regression_metrics(
        merged["unit_sales"].to_numpy(),
        merged["prediction"].to_numpy(),
    )
    by_store: dict[str, float | None] = {}
    for store, group in merged.groupby("store_id"):
        store_metrics = regression_metrics(
            group["unit_sales"].to_numpy(),
            group["prediction"].to_numpy(),
        )
        wape = store_metrics["wape"]
        by_store[str(store)] = None if wape is None else float(wape)
    return {"status": "scored", "metrics": metrics, "wape_by_store": by_store}
