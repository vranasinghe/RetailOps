"""Point-forecast metrics. Zero demand stays in the data and can leave a score undefined."""

from __future__ import annotations

import math

import numpy as np
import pandas as pd


def _finite_mean(values: list[float | None]) -> float | None:
    present = [value for value in values if value is not None and math.isfinite(value)]
    if not present:
        return None
    return float(sum(present) / len(present))


def regression_metrics(actual: np.ndarray, predicted: np.ndarray) -> dict[str, float | int | None]:
    """MAE, RMSE, WAPE, and forecast bias. WAPE is null when demand is zero and error is not."""
    y = np.asarray(actual, dtype=float)
    yhat = np.asarray(predicted, dtype=float)
    if y.shape != yhat.shape:
        raise ValueError("actual and predicted shapes differ")
    if y.size == 0:
        return {"mae": None, "rmse": None, "wape": None, "forecast_bias": None, "n": 0}
    absolute = np.abs(y - yhat)
    denominator = float(np.sum(np.abs(y)))
    if denominator == 0.0:
        wape: float | None = 0.0 if float(np.sum(absolute)) == 0.0 else None
    else:
        wape = float(np.sum(absolute) / denominator)
    return {
        "mae": float(np.mean(absolute)),
        "rmse": float(np.sqrt(np.mean((y - yhat) ** 2))),
        "wape": wape,
        "forecast_bias": float(np.mean(yhat - y)),
        "n": int(y.size),
    }


def series_rmsse(
    actual: np.ndarray, predicted: np.ndarray, history_sales: np.ndarray
) -> float | None:
    """RMSSE against in-sample naive differences. A zero scale with nonzero error is null."""
    y = np.asarray(actual, dtype=float)
    yhat = np.asarray(predicted, dtype=float)
    history = np.asarray(history_sales, dtype=float)
    numerator = float(np.mean((y - yhat) ** 2)) if y.size else 0.0
    if history.size < 2:
        scale = 0.0
    else:
        diffs = np.diff(history)
        scale = float(np.mean(diffs**2))
    if scale == 0.0:
        return 0.0 if numerator == 0.0 else None
    return float(math.sqrt(numerator / scale))


def grouped_rmsse(scored: pd.DataFrame, history: pd.DataFrame) -> dict[str, float | int | None]:
    """Mean RMSSE across series. All-zero series with zero error score 0."""
    scores: list[float] = []
    undefined = 0
    for key, part in scored.groupby(["item_id", "store_id"], sort=False):
        item_id, store_id = key
        series = history.loc[
            (history["item_id"] == item_id) & (history["store_id"] == store_id)
        ].sort_values("date")
        score = series_rmsse(
            part["target"].to_numpy(dtype=float),
            part["prediction"].to_numpy(dtype=float),
            series["unit_sales"].to_numpy(dtype=float),
        )
        if score is None:
            undefined += 1
        else:
            scores.append(score)
    return {
        "rmsse": None if not scores else float(np.mean(scores)),
        "rmsse_defined_series": len(scores),
        "rmsse_undefined_series": undefined,
    }


def mean_metric(rows: list[dict[str, float | int | None]], name: str) -> float | None:
    values: list[float | None] = []
    for row in rows:
        raw = row.get(name)
        values.append(None if raw is None else float(raw))
    return _finite_mean(values)
