"""Phase 12 feature matrix and strictly chronological partitions."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

from ml.forecasting.features import CategoryCodes, build_direct_rows, numeric_feature_columns
from ml.forecasting.phase12.demand import KEY, diagnostics

SCHEMA = "phase12.1"
COLUMNS = numeric_feature_columns() + [
    "low28",
    "high28",
    "trend",
    "zero28",
    "since_sale",
    "item_rate",
    "store_rate",
    "previous_price",
    "price_mean28",
    "price_change",
    "relative_price",
    "below_mean",
    "day_of_month",
    "quarter",
    "known_holiday",
    "calendar_available",
]


def extras(history: pd.DataFrame) -> pd.DataFrame:
    f = history.sort_values(KEY + ["date"]).copy()
    by = f.groupby(KEY, sort=False)
    for name, op in [("low28", "min"), ("high28", "max")]:
        f[name] = by.unit_sales.transform(lambda x, op=op: getattr(x.rolling(28), op)())
    f["trend"] = by.unit_sales.transform(
        lambda x: x.rolling(7).mean() - x.shift(7).rolling(7).mean()
    )
    f["zero28"] = by.unit_sales.transform(lambda x: x.eq(0).rolling(28).mean())
    f["last"] = f.date.where(f.unit_sales.gt(0))
    f["since_sale"] = (f.date - by["last"].ffill()).dt.days
    f["previous_price"] = by.sell_price.shift()
    f["price_mean28"] = by.sell_price.transform(lambda x: x.rolling(28, min_periods=1).mean())
    f["price_change"] = f.sell_price - f.previous_price
    f["relative_price"] = f.sell_price / f.price_mean28.where(f.price_mean28 > 0)
    f["below_mean"] = (f.relative_price < 1).astype(float).where(f.relative_price.notna())
    for key, col in [("item_id", "item_rate"), ("store_id", "store_rate")]:
        daily = f.groupby([key, "date"]).unit_sales.mean().reset_index()
        daily[col] = daily.groupby(key).unit_sales.transform(lambda x: x.rolling(28).mean())
        f = f.merge(daily[[key, "date", col]], on=[key, "date"], validate="many_to_one")
    return f[KEY + ["date"] + COLUMNS[len(numeric_feature_columns()) : -4]]


@dataclass
class Fold:
    history: pd.DataFrame
    train: pd.DataFrame
    test: pd.DataFrame
    codes: CategoryCodes


def design(
    panel: pd.DataFrame,
    origin: pd.Timestamp,
    horizons: list[int],
    stride: int = 7,
    *,
    inference: bool = False,
) -> Fold:
    if not horizons or min(horizons) < 1 or len(set(horizons)) != len(horizons) or stride < 1:
        raise ValueError("invalid horizons or stride")
    hist = panel.loc[panel.date <= origin].copy()
    if hist.empty or hist.date.max() != origin or hist.duplicated(KEY + ["date"]).any():
        raise ValueError("missing or duplicate history")
    if not np.isfinite(hist.unit_sales).all() or (hist.unit_sales < 0).any():
        raise ValueError("invalid demand")
    if hist.groupby(KEY).size().ne((origin - hist.date.min()).days + 1).any():
        raise ValueError("history must be a balanced daily panel")
    codes = CategoryCodes.fit(hist)
    dates = sorted(hist.date.unique())[27:]
    origins = [origin] if inference else list(reversed(dates[::-stride]))
    calendar = panel[["state_id", "date", "event_name_1", "snap"]]
    rows = build_direct_rows(
        hist, horizons=horizons, calendar=calendar, codes=codes, origins=origins
    )
    if rows.empty:
        raise ValueError("insufficient history")
    rows = rows.merge(extras(hist), on=KEY + ["date"], validate="many_to_one")
    events = panel[["state_id", "date", "event_type_1"]].drop_duplicates(["state_id", "date"])
    events = events.rename(columns={"date": "target_date"}).assign(calendar_available=1.0)
    rows = rows.merge(events, on=["state_id", "target_date"], how="left", validate="many_to_one")
    rows["calendar_available"] = rows.calendar_available.fillna(0.0)
    rows["known_holiday"] = rows.event_type_1.isin(["National", "Religious", "Synthetic"]).astype(
        float
    )
    rows.loc[rows.calendar_available == 0, ["known_holiday", "target_is_event"]] = np.nan
    rows["day_of_month"] = rows.target_date.dt.day
    rows["quarter"] = rows.target_date.dt.quarter
    if inference:
        # Calendar is known in advance. No target values are required for prediction.
        test = rows.merge(diagnostics(hist), on=KEY, validate="many_to_one")
        return Fold(hist, rows.iloc[0:0], test, codes)
    targets = panel[KEY + ["date", "unit_sales"]].rename(
        columns={"date": "target_date", "unit_sales": "actual"}
    )
    rows = (
        rows.drop(columns="target")
        .merge(targets, on=KEY + ["target_date"], how="left", validate="many_to_one")
        .rename(columns={"actual": "target"})
    )
    train = rows.loc[rows.target_date <= origin].copy()
    test = rows.loc[rows.origin_date == origin].merge(
        diagnostics(hist), on=KEY, validate="many_to_one"
    )
    if (
        train.empty
        or train.target.isna().any()
        or test.target.isna().any()
        or len(test) != hist.groupby(KEY).ngroups * len(horizons)
    ):
        raise ValueError("incomplete training or target window")
    return Fold(hist, train, test, codes)


def schedule(last: pd.Timestamp, width: int = 28) -> list[pd.Timestamp]:
    """Two tuning, three selection and one residual calibration window."""
    if width < 1:
        raise ValueError("positive width required")
    return [last - pd.Timedelta(days=width * i) for i in range(6, 0, -1)]
