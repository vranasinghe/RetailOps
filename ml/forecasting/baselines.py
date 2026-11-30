"""Naive and weekly seasonal-naive forecasts from sales at or before the origin."""

from __future__ import annotations

import numpy as np
import pandas as pd


def naive_predict(rows: pd.DataFrame) -> np.ndarray:
    """Repeat y(T) for every horizon."""
    return np.asarray(rows["lag_1"].to_numpy(dtype=float), dtype=float)


def seasonal_naive_predict(
    rows: pd.DataFrame, history: pd.DataFrame, period: int = 7
) -> np.ndarray:
    """Latest observation at or before T with the target date's weekday.

    `period` documents the weekly season. The lookup itself is the matching weekday.
    """
    if period != 7:
        raise ValueError("this baseline implements a 7-day season")
    lookup: dict[tuple[str, str], dict[int, list[tuple[pd.Timestamp, float]]]] = {}
    grouped = history.groupby(["item_id", "store_id"], sort=False)
    for key, part in grouped:
        item_id, store_id = key
        ordered = part.sort_values("date")
        by_dow: dict[int, list[tuple[pd.Timestamp, float]]] = {dow: [] for dow in range(7)}
        dates = pd.to_datetime(ordered["date"])
        sales = ordered["unit_sales"].to_numpy(dtype=float)
        for date, value in zip(dates, sales, strict=True):
            by_dow[int(pd.Timestamp(date).day_of_week)].append((pd.Timestamp(date), float(value)))
        lookup[(str(item_id), str(store_id))] = by_dow

    predictions = np.empty(len(rows), dtype=float)
    for position, row in enumerate(rows.itertuples(index=False)):
        by_dow = lookup[(str(row.item_id), str(row.store_id))]
        target_dow = int(pd.Timestamp(row.target_date).day_of_week)
        origin = pd.Timestamp(row.origin_date)
        chosen = np.nan
        for date, value in by_dow[target_dow]:
            if date <= origin:
                chosen = value
            else:
                break
        predictions[position] = chosen
    return predictions
