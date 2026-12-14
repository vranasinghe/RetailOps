"""Baseline forecasts. Each one reads sales at or before the origin only."""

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


SeriesKey = tuple[str, str]


def _series_arrays(history: pd.DataFrame) -> dict[SeriesKey, tuple[np.ndarray, np.ndarray]]:
    """Dates (ascending, as datetime64) and unit sales for every item-store series."""
    arrays: dict[SeriesKey, tuple[np.ndarray, np.ndarray]] = {}
    frame = history.loc[:, ["item_id", "store_id", "date", "unit_sales"]].copy()
    frame["date"] = pd.to_datetime(frame["date"])
    for key, part in frame.groupby(["item_id", "store_id"], sort=False):
        item_id, store_id = key
        ordered = part.sort_values("date")
        arrays[(str(item_id), str(store_id))] = (
            ordered["date"].to_numpy(dtype="datetime64[ns]"),
            ordered["unit_sales"].to_numpy(dtype=float),
        )
    return arrays


def _row_keys(rows: pd.DataFrame) -> list[tuple[SeriesKey, np.datetime64, pd.Timestamp]]:
    return [
        (
            (str(item_id), str(store_id)),
            np.datetime64(pd.Timestamp(origin), "ns"),
            pd.Timestamp(target),
        )
        for item_id, store_id, origin, target in zip(
            rows["item_id"], rows["store_id"], rows["origin_date"], rows["target_date"], strict=True
        )
    ]


def moving_average_predict(rows: pd.DataFrame) -> np.ndarray:
    """Mean of the 28 days ending at the origin, repeated for every horizon."""
    return np.asarray(rows["roll_mean_28"].to_numpy(dtype=float), dtype=float)


def weekday_mean_predict(rows: pd.DataFrame, history: pd.DataFrame, weeks: int = 4) -> np.ndarray:
    """Mean of the last `weeks` observations, at or before T, on the target date's weekday.

    With fewer matching days in the history the mean uses the days that exist.
    """
    if weeks < 1:
        raise ValueError("weeks must be positive")
    by_weekday: dict[SeriesKey, dict[int, tuple[np.ndarray, np.ndarray]]] = {}
    for key, (dates, values) in _series_arrays(history).items():
        weekday = pd.DatetimeIndex(dates).day_of_week.to_numpy()
        by_weekday[key] = {day: (dates[weekday == day], values[weekday == day]) for day in range(7)}
    predictions = np.full(len(rows), np.nan, dtype=float)
    for position, (key, origin, target) in enumerate(_row_keys(rows)):
        dates, values = by_weekday[key][int(target.day_of_week)]
        visible = int(np.searchsorted(dates, origin, side="right"))
        recent = values[max(0, visible - weeks) : visible]
        if recent.size:
            predictions[position] = float(recent.mean())
    return predictions


def tsb_states(values: np.ndarray, alpha: float, beta: float) -> np.ndarray:
    """TSB (Teunter, Syntetos, Babai) forecast after each day of one series.

    `p` smooths the chance of a sale on any day and is updated every day. `z`
    smooths the size of a sale and is updated only on days with a sale. The
    forecast is p * z. The first day sets p to 1 or 0, and the first sale sets z.
    """
    forecasts = np.zeros(len(values), dtype=float)
    probability = 0.0
    size: float | None = None
    for index, value in enumerate(values):
        sold = value > 0
        if index == 0:
            probability = 1.0 if sold else 0.0
        else:
            probability += beta * ((1.0 if sold else 0.0) - probability)
        if sold:
            size = float(value) if size is None else size + alpha * (float(value) - size)
        forecasts[index] = 0.0 if size is None else probability * size
    return forecasts


def tsb_predict(
    rows: pd.DataFrame, history: pd.DataFrame, alpha: float = 0.1, beta: float = 0.1
) -> np.ndarray:
    """TSB forecast for intermittent demand, from the state at the origin."""
    if not (0 < alpha <= 1 and 0 < beta <= 1):
        raise ValueError("alpha and beta must be in (0, 1]")
    states: dict[SeriesKey, tuple[np.ndarray, np.ndarray]] = {
        key: (dates, tsb_states(values, alpha, beta))
        for key, (dates, values) in _series_arrays(history).items()
    }
    predictions = np.full(len(rows), np.nan, dtype=float)
    for position, (key, origin, _) in enumerate(_row_keys(rows)):
        dates, forecasts = states[key]
        last = int(np.searchsorted(dates, origin, side="right")) - 1
        if last >= 0:
            predictions[position] = float(forecasts[last])
    return predictions
