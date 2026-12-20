"""Grouped lags, shifted rolling statistics, calendar fields, and origin price."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

# lag_k at origin T is y(T-k+1): lag_1 = y(T), lag_7 = y(T-6), lag_28 = y(T-27).
LAGS = (1, 7, 14, 28)
ROLL_WINDOWS = (7, 14, 28)
CATEGORY_COLUMNS = ("item_id", "dept_id", "cat_id", "store_id", "state_id")


@dataclass(frozen=True)
class CategoryCodes:
    """Integer codes fit on the training history and reused at serve time."""

    maps: dict[str, dict[str, int]]

    @classmethod
    def fit(cls, frame: pd.DataFrame) -> CategoryCodes:
        maps: dict[str, dict[str, int]] = {}
        for column in CATEGORY_COLUMNS:
            values = sorted({str(value) for value in frame[column].dropna().unique()})
            maps[column] = {value: index for index, value in enumerate(values)}
        return cls(maps)

    def encode(self, frame: pd.DataFrame) -> pd.DataFrame:
        encoded = frame.copy()
        for column, mapping in self.maps.items():
            encoded[f"{column}_code"] = [mapping.get(str(value), -1) for value in frame[column]]
        return encoded


def numeric_feature_columns() -> list[str]:
    columns = [f"lag_{lag}" for lag in LAGS]
    for window in ROLL_WINDOWS:
        columns.append(f"roll_mean_{window}")
        columns.append(f"roll_std_{window}")
    columns.extend(
        [
            "horizon",
            "target_dow",
            "target_month",
            "target_weekofyear",
            "target_is_weekend",
            "target_is_event",
            "target_snap",
            "price_at_origin",
        ]
    )
    columns.extend(f"{column}_code" for column in CATEGORY_COLUMNS)
    return columns


def history_features(history: pd.DataFrame) -> pd.DataFrame:
    """Features on each observed date. The rolling window ends on that date."""
    grouped = history.groupby(["item_id", "store_id"], sort=False, observed=True)
    # Preserve first-seen series order while doing shifts and rolling reductions
    # in grouped pandas kernels. Small requests avoid multi-index setup costs.
    if grouped.ngroups >= 8:
        ordered = history.assign(_series=grouped.ngroup()).dropna(subset=["_series"])
        ordered = ordered.sort_values(["_series", "date"], ignore_index=True)
        group = ordered.pop("_series")
        units = ordered["unit_sales"].astype(float).groupby(group, sort=False)
        for lag in LAGS:
            ordered[f"lag_{lag}"] = units.shift(lag - 1)
        for window in ROLL_WINDOWS:
            rolling = units.rolling(window, min_periods=window)
            ordered[f"roll_mean_{window}"] = rolling.mean().to_numpy()
            ordered[f"roll_std_{window}"] = rolling.std(ddof=0).to_numpy()
        return ordered
    frames: list[pd.DataFrame] = []
    for _, part in grouped:
        ordered = part.sort_values("date").copy()
        sales = ordered["unit_sales"].astype(float)
        for lag in LAGS:
            ordered[f"lag_{lag}"] = sales.shift(lag - 1)
        for window in ROLL_WINDOWS:
            rolling = sales.rolling(window, min_periods=window)
            ordered[f"roll_mean_{window}"] = rolling.mean()
            ordered[f"roll_std_{window}"] = rolling.std(ddof=0)
        frames.append(ordered)
    if not frames:
        return history.iloc[0:0].copy()
    return pd.concat(frames, ignore_index=True)


def calendar_lookup(frame: pd.DataFrame) -> pd.DataFrame:
    """Target-date fields. Unit sales are not part of this lookup."""
    columns = ["state_id", "date", "event_name_1", "snap"]
    present = [column for column in columns if column in frame.columns]
    lookup = frame.loc[:, present].copy()
    lookup["date"] = pd.to_datetime(lookup["date"])
    return lookup.drop_duplicates(["state_id", "date"])


def _as_event_flag(values: pd.Series) -> pd.Series:
    text = values.astype("string").str.strip()
    return (text.notna() & text.ne("") & text.str.lower().ne("nan")).astype(float)


def build_direct_rows(
    history: pd.DataFrame,
    *,
    horizons: list[int],
    calendar: pd.DataFrame,
    codes: CategoryCodes,
    sales_for_targets: pd.DataFrame | None = None,
    origins: list[pd.Timestamp] | None = None,
) -> pd.DataFrame:
    """One row per series, origin, and horizon.

    `history` is the only sales input for lags, rolling statistics, and
    `price_at_origin`. `calendar` supplies event and SNAP fields for the
    target date and is not read for unit sales.
    """
    featured = history_features(history)
    if featured.empty:
        return featured
    featured["date"] = pd.to_datetime(featured["date"])
    if "sell_price" not in featured.columns:
        featured["sell_price"] = np.nan
    featured = featured.dropna(subset=[f"lag_{max(LAGS)}"]).copy()
    if origins is not None:
        allowed = {pd.Timestamp(origin) for origin in origins}
        featured = featured.loc[featured["date"].isin(allowed)].copy()
    if featured.empty:
        return featured

    identity = [
        "item_id",
        "dept_id",
        "cat_id",
        "store_id",
        "state_id",
        "date",
        "sell_price",
    ]
    identity.extend(column for column in numeric_feature_columns() if column in featured.columns)
    pieces = []
    for horizon in horizons:
        piece = featured.loc[
            :, [column for column in identity if column in featured.columns]
        ].copy()
        piece["horizon"] = int(horizon)
        piece["origin_date"] = piece["date"]
        piece["target_date"] = piece["origin_date"] + pd.to_timedelta(int(horizon), unit="D")
        pieces.append(piece)
    rows = pd.concat(pieces, ignore_index=True)
    lookup = calendar_lookup(calendar).rename(columns={"date": "target_date"})
    rows = rows.merge(lookup, on=["state_id", "target_date"], how="left")
    target_dates = pd.to_datetime(rows["target_date"])
    rows["target_dow"] = target_dates.dt.day_of_week.astype(float)
    rows["target_month"] = target_dates.dt.month.astype(float)
    rows["target_weekofyear"] = target_dates.dt.isocalendar().week.astype(float)
    rows["target_is_weekend"] = (rows["target_dow"] >= 5).astype(float)
    if "event_name_1" in rows.columns:
        rows["target_is_event"] = _as_event_flag(rows["event_name_1"])
    else:
        rows["target_is_event"] = 0.0
    if "snap" in rows.columns:
        rows["target_snap"] = rows["snap"].astype(float)
    else:
        rows["target_snap"] = np.nan
    rows["price_at_origin"] = rows["sell_price"].astype(float)
    rows = codes.encode(rows)
    if sales_for_targets is None:
        rows["target"] = np.nan
    else:
        targets = sales_for_targets.loc[:, ["item_id", "store_id", "date", "unit_sales"]].copy()
        targets["date"] = pd.to_datetime(targets["date"])
        targets = targets.rename(columns={"date": "target_date", "unit_sales": "target"})
        rows = rows.merge(targets, on=["item_id", "store_id", "target_date"], how="inner")
    rows = rows.sort_values(["item_id", "store_id", "origin_date", "horizon"]).reset_index(
        drop=True
    )
    return rows


def build_at_origin(
    panel: pd.DataFrame,
    origin: pd.Timestamp,
    horizons: list[int],
    codes: CategoryCodes,
    sales_for_targets: pd.DataFrame | None = None,
) -> pd.DataFrame:
    """Serving and leakage entry point. Sales after `origin` are dropped first."""
    origin_ts = pd.Timestamp(origin)
    observed = panel.loc[pd.to_datetime(panel["date"]) <= origin_ts].copy()
    return build_direct_rows(
        observed,
        horizons=horizons,
        calendar=panel,
        codes=codes,
        sales_for_targets=sales_for_targets,
        origins=[origin_ts],
    )
