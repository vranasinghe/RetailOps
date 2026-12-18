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


def _grouped_wape(frame: pd.DataFrame, column: str) -> dict[str, float | None]:
    grouped: dict[str, float | None] = {}
    for key, group in frame.groupby(column, sort=True):
        wape = regression_metrics(group["unit_sales"].to_numpy(), group["prediction"].to_numpy())[
            "wape"
        ]
        grouped[str(key)] = None if wape is None else float(wape)
    return grouped


def evaluate_performance(
    predictions: pd.DataFrame,
    actuals: pd.DataFrame,
    *,
    clock: str,
    wape_threshold: float,
) -> dict[str, object]:
    """Score forecast rows whose target day has been released by `clock`.

    Rows with a later target date are counted as pending and are not scored.
    WAPE above `wape_threshold` marks the window as degraded. Category comes from
    `cat_id` on the actual sales when that column is present.
    """
    limit = pd.Timestamp(clock)
    predicted = predictions.copy()
    predicted["target_date"] = pd.to_datetime(predicted["target_date"])
    released = predicted.loc[predicted["target_date"] <= limit]
    pending_rows = int(len(predicted.index) - len(released.index))
    observed = actuals.copy()
    observed["date"] = pd.to_datetime(observed["date"])
    observed = observed.loc[observed["date"] <= limit].dropna(subset=["unit_sales"])
    if observed.duplicated(["item_id", "store_id", "date"]).any():
        raise ValueError("duplicate actuals")
    merged = released.merge(
        observed,
        left_on=["item_id", "store_id", "target_date"],
        right_on=["item_id", "store_id", "date"],
        how="inner",
    )
    base: dict[str, object] = {
        "clock": limit.date().isoformat(),
        "wape_threshold": wape_threshold,
        "pending_rows": pending_rows,
        "missing_rows": len(released) - len(merged),
        "scored_rows": int(len(merged.index)),
        "performance_degraded": False,
    }
    if merged.empty:
        return {
            **base,
            "status": "pending",
            "detail": "actual sales for this forecast are not available",
        }
    metrics = regression_metrics(merged["unit_sales"].to_numpy(), merged["prediction"].to_numpy())
    if {"lower", "upper"} <= set(merged.columns):
        intervals = merged.dropna(subset=["lower", "upper"])
        if not intervals.empty:
            base["coverage"] = float(
                intervals["unit_sales"].between(intervals["lower"], intervals["upper"]).mean()
            )
    wape = metrics["wape"]
    by_category = _grouped_wape(merged, "cat_id") if "cat_id" in merged.columns else {}
    merged["horizon_key"] = merged["horizon"].astype(int)
    by_horizon = {str(key): value for key, value in _grouped_wape(merged, "horizon_key").items()}
    return {
        **base,
        "status": "scored",
        "metrics": metrics,
        "wape_by_store": _grouped_wape(merged, "store_id"),
        "wape_by_category": by_category,
        "wape_by_horizon": by_horizon,
        "window": {
            "first_target": merged["target_date"].min().date().isoformat(),
            "last_target": merged["target_date"].max().date().isoformat(),
        },
        "performance_degraded": wape is not None and float(wape) > wape_threshold,
    }
