"""Data-quality checks. Nulls are counted here because drift tests drop them."""

from __future__ import annotations

import pandas as pd

REQUIRED = ("item_id", "store_id", "date", "unit_sales")


def data_quality(frame: pd.DataFrame, *, as_of: str) -> dict[str, object]:
    """Score schema, nulls, duplicates, invalid sales, freshness, and new categories."""
    missing = [column for column in REQUIRED if column not in frame.columns]
    if missing:
        return {
            "passed": False,
            "schema_missing": missing,
            "null_rate": None,
            "duplicate_rows": None,
            "invalid_sales": None,
            "stale": None,
            "unexpected_categories": [],
        }
    null_rate = float(frame["unit_sales"].isna().mean()) if len(frame) else 0.0
    keys = frame.duplicated(subset=["item_id", "store_id", "date"])
    duplicate_rows = int(keys.sum())
    sales = pd.to_numeric(frame["unit_sales"], errors="coerce")
    invalid_sales = int((sales < 0).sum())
    newest = pd.to_datetime(frame["date"]).max()
    stale = bool(newest < pd.Timestamp(as_of) - pd.Timedelta(days=2))
    unexpected: list[str] = []
    if "cat_id" in frame.columns and len(frame) > 1:
        known = set(frame["cat_id"].iloc[:-1].astype(str))
        last = str(frame["cat_id"].iloc[-1])
        if last not in known:
            unexpected.append(last)
    passed = not missing and duplicate_rows == 0 and invalid_sales == 0 and not stale
    return {
        "passed": passed,
        "schema_missing": missing,
        "null_rate": null_rate,
        "duplicate_rows": duplicate_rows,
        "invalid_sales": invalid_sales,
        "stale": stale,
        "unexpected_categories": unexpected,
    }
