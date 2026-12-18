"""Wide-to-long conversion and calendar/price joins."""

from __future__ import annotations

import re
from dataclasses import dataclass, field

import pandas as pd

from ml.ingestion.profiles import select_sales

DAY_COLUMN = re.compile(r"^d_(\d+)$")
ID_COLUMNS = ["item_id", "dept_id", "cat_id", "store_id", "state_id"]
REQUIRED_SALES_COLUMNS = ID_COLUMNS
REQUIRED_CALENDAR_COLUMNS = [
    "d",
    "date",
    "wm_yr_wk",
    "weekday",
    "month",
    "year",
    "event_name_1",
    "event_type_1",
    "snap_CA",
    "snap_TX",
    "snap_WI",
]
REQUIRED_PRICE_COLUMNS = ["store_id", "item_id", "wm_yr_wk", "sell_price"]
OBSERVATION_COLUMNS = [
    "item_id",
    "dept_id",
    "cat_id",
    "store_id",
    "state_id",
    "d",
    "date",
    "unit_sales",
    "wm_yr_wk",
    "weekday",
    "month",
    "year",
    "event_name_1",
    "event_type_1",
    "snap",
    "sell_price",
]


@dataclass
class TransformResult:
    """Joined observations plus quality evidence collected before the outcome."""

    frame: pd.DataFrame
    reasons: list[str] = field(default_factory=list)
    row_count_before_price_join: int = 0
    join_row_delta: int = 0
    unmapped_day_count: int = 0
    duplicate_price_identical: int = 0
    duplicate_price_conflicting: int = 0


def day_columns(frame: pd.DataFrame) -> list[str]:
    """Return day columns sorted by day number, not lexicographic text."""
    found = [column for column in frame.columns if DAY_COLUMN.fullmatch(str(column))]
    return sorted(found, key=lambda column: int(str(column).split("_", 1)[1]))


def _missing(frame: pd.DataFrame, columns: list[str]) -> list[str]:
    return [column for column in columns if column not in frame.columns]


def transform_sales(
    sales: pd.DataFrame,
    calendar: pd.DataFrame,
    prices: pd.DataFrame,
    profile: str,
) -> TransformResult:
    """Filter a profile, melt day columns, and join calendar and price."""
    reasons: list[str] = []
    missing_sales = _missing(sales, REQUIRED_SALES_COLUMNS)
    if missing_sales or not day_columns(sales):
        reasons.append("missing_column")
    missing_calendar = _missing(calendar, REQUIRED_CALENDAR_COLUMNS)
    if missing_calendar:
        reasons.append("missing_column")
    missing_prices = _missing(prices, REQUIRED_PRICE_COLUMNS)
    if missing_prices:
        reasons.append("missing_column")
    if reasons:
        return TransformResult(frame=pd.DataFrame(columns=OBSERVATION_COLUMNS), reasons=reasons)

    selected = select_sales(sales, profile)
    if selected.duplicated(subset=["item_id", "store_id"]).any():
        reasons.append("duplicate_series_rows")
        return TransformResult(frame=pd.DataFrame(columns=OBSERVATION_COLUMNS), reasons=reasons)

    melted = selected.melt(
        id_vars=ID_COLUMNS,
        value_vars=day_columns(selected),
        var_name="d",
        value_name="unit_sales",
    )
    melted["unit_sales"] = pd.to_numeric(melted["unit_sales"], errors="coerce")

    calendar_keys = calendar.loc[:, ["d"]].copy()
    if calendar_keys.duplicated().any():
        reasons.append("duplicate_calendar_key")
    calendar_dates = pd.to_datetime(calendar["date"], errors="coerce")
    calendar_work = calendar.copy()
    calendar_work["date"] = calendar_dates
    calendar_work["day_index"] = calendar_work["d"].map(
        lambda label: int(str(label).split("_", 1)[1])
    )
    ordered = calendar_work.sort_values("day_index")
    if ordered["date"].duplicated().any():
        reasons.append("duplicate_calendar_date")
    if not bool(ordered["date"].is_monotonic_increasing):
        reasons.append("temporal_order")
    if reasons:
        return TransformResult(frame=pd.DataFrame(columns=OBSERVATION_COLUMNS), reasons=reasons)

    joined = melted.merge(calendar_work, on="d", how="left", validate="many_to_one")
    unmapped = int(joined["date"].isna().sum())
    if unmapped:
        reasons.append("unmapped_day")
        return TransformResult(
            frame=pd.DataFrame(columns=OBSERVATION_COLUMNS),
            reasons=reasons,
            row_count_before_price_join=len(melted),
            unmapped_day_count=unmapped,
        )

    state = joined["state_id"].astype(str)
    store_prefix = joined["store_id"].astype(str).str.split("_").str[0]
    if not bool((state == store_prefix).all()):
        reasons.append("store_state_mismatch")

    price_key = ["store_id", "item_id", "wm_yr_wk"]
    price_keys = prices.duplicated(subset=price_key)
    if bool(price_keys.any()):
        # Identical rows and rows that disagree on the price are both refused; neither
        # is dropped silently. The counts say which kind was found.
        identical = int(prices.duplicated(subset=[*price_key, "sell_price"]).sum())
        distinct = prices.drop_duplicates(subset=[*price_key, "sell_price"])
        conflicting = int(distinct.duplicated(subset=price_key).sum())
        reasons.append("duplicate_price_key")
        return TransformResult(
            frame=pd.DataFrame(columns=OBSERVATION_COLUMNS),
            reasons=reasons,
            duplicate_price_identical=identical,
            duplicate_price_conflicting=conflicting,
        )

    before = len(joined)
    priced = joined.merge(
        prices,
        on=["store_id", "item_id", "wm_yr_wk"],
        how="left",
        validate="many_to_one",
    )
    delta = len(priced) - before
    if delta != 0:
        reasons.append("join_cardinality")
        return TransformResult(
            frame=pd.DataFrame(columns=OBSERVATION_COLUMNS),
            reasons=reasons,
            row_count_before_price_join=before,
            join_row_delta=delta,
        )

    snap_ca = priced["state_id"].eq("CA")
    snap_tx = priced["state_id"].eq("TX")
    snap_wi = priced["state_id"].eq("WI")
    priced["snap"] = False
    priced.loc[snap_ca, "snap"] = priced.loc[snap_ca, "snap_CA"].astype(int).eq(1)
    priced.loc[snap_tx, "snap"] = priced.loc[snap_tx, "snap_TX"].astype(int).eq(1)
    priced.loc[snap_wi, "snap"] = priced.loc[snap_wi, "snap_WI"].astype(int).eq(1)
    for column in ("event_name_1", "event_type_1"):
        priced[column] = priced[column].replace("", pd.NA)
    priced["sell_price"] = pd.to_numeric(priced["sell_price"], errors="coerce")
    observations = priced.loc[:, OBSERVATION_COLUMNS].copy()
    if reasons:
        return TransformResult(
            frame=observations,
            reasons=reasons,
            row_count_before_price_join=before,
            join_row_delta=delta,
        )
    return TransformResult(
        frame=observations,
        reasons=[],
        row_count_before_price_join=before,
        join_row_delta=delta,
    )
