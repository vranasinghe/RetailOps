"""Pandera checks and quality outcome rules."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

import numpy as np
import pandas as pd
import pandera.pandas as pa
from pandera.pandas import Check, Column, DataFrameSchema

from ml.ingestion.transform import OBSERVATION_COLUMNS

PASS = "PASS"
PASS_WITH_WARNINGS = "PASS_WITH_WARNINGS"
FAIL = "FAIL"
QUARANTINED = "QUARANTINED"
TRAINABLE_OUTCOMES = frozenset({PASS, PASS_WITH_WARNINGS})


OBSERVATION_SCHEMA = DataFrameSchema(
    columns={
        "item_id": Column(str),
        "dept_id": Column(str),
        "cat_id": Column(str),
        "store_id": Column(str),
        "state_id": Column(str),
        "d": Column(str),
        "date": Column("datetime64[ns]"),
        "unit_sales": Column("int64", Check.ge(0)),
        "wm_yr_wk": Column("int64"),
        "weekday": Column(str),
        "month": Column("int64", Check.in_range(1, 12)),
        "year": Column("int64"),
        "event_name_1": Column(str, nullable=True),
        "event_type_1": Column(str, nullable=True),
        "snap": Column(bool),
        "sell_price": Column(float, Check.gt(0), nullable=True),
    },
    unique=["item_id", "store_id", "date"],
    strict=True,
    coerce=True,
)


@dataclass
class QualityAssessment:
    """Measured quality evidence. Counts come from the frame passed in."""

    outcome: str
    reasons: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    duplicate_key_count: int = 0
    negative_sales_count: int = 0
    negative_price_count: int = 0
    missing_price_count: int = 0
    zero_sales_count: int = 0
    gap_series_count: int = 0
    null_counts: dict[str, int] = field(default_factory=dict)
    details: dict[str, Any] = field(default_factory=dict)


def partition_statistics(frame: pd.DataFrame, extreme_sales: int) -> dict[str, int]:
    """Counts for one partition. Development counts drive warnings; holdout counts do not."""
    if frame.empty or "unit_sales" not in frame.columns:
        return {"rows": int(len(frame))}
    sales = pd.to_numeric(frame["unit_sales"], errors="coerce")
    prices = (
        pd.to_numeric(frame["sell_price"], errors="coerce")
        if "sell_price" in frame.columns
        else pd.Series(np.nan, index=frame.index)
    )
    missing_price = prices.isna()
    return {
        "rows": int(len(frame)),
        "observed_sales": int(sales.notna().sum()),
        "zero_sales": int(sales.eq(0).sum()),
        "extreme_sales": int(sales.gt(extreme_sales).sum()),
        "missing_price": int(missing_price.sum()),
        "missing_price_zero_sales": int((missing_price & sales.eq(0)).sum()),
        "missing_price_positive_sales": int((missing_price & sales.gt(0)).sum()),
    }


def _null_counts(frame: pd.DataFrame) -> dict[str, int]:
    counts: dict[str, int] = {}
    for column in OBSERVATION_COLUMNS:
        if column not in frame.columns:
            continue
        counts[column] = int(frame[column].isna().sum())
    return counts


def assess_quality(
    frame: pd.DataFrame,
    prior_reasons: list[str],
    *,
    quarantine_series_fraction: float,
    extreme_sales: int,
    zero_fraction_warning: float,
    statistics_frame: pd.DataFrame | None = None,
    holdout_frame: pd.DataFrame | None = None,
    details: dict[str, Any] | None = None,
) -> QualityAssessment:
    """Classify a joined frame. Invalid frames do not become trainable.

    Integrity checks (negative or non-finite values, duplicates, gaps, schema) cover
    every observed row, holdout included: a corrupt holdout blocks the version.
    Statistical warnings (zero fraction, extreme sales) use `statistics_frame`, the
    development rows, so holdout targets never change a development decision.
    Missing prices are kept as nulls and counted, split by zero and positive sales;
    they do not change the outcome, because in M5 a missing price usually means the
    item was not on sale that week.
    """
    reasons = list(dict.fromkeys(prior_reasons))
    warnings: list[str] = []
    extra: dict[str, Any] = dict(details or {})
    if frame.empty and reasons:
        return QualityAssessment(outcome=FAIL, reasons=reasons, null_counts={}, details=extra)
    statistics = frame if statistics_frame is None else statistics_frame
    development = partition_statistics(statistics, extreme_sales)
    extra["development"] = development
    if holdout_frame is not None:
        extra["holdout"] = partition_statistics(holdout_frame, extreme_sales)

    working = frame.copy()
    duplicate_key_count = 0
    negative_sales_count = 0
    negative_price_count = 0
    missing_price_count = 0
    zero_sales_count = 0
    gap_series_count = 0
    if "unit_sales" in working.columns:
        sales = pd.to_numeric(working["unit_sales"], errors="coerce")
        negative_sales_count = int(sales.lt(0).fillna(False).sum())
        zero_sales_count = int(sales.eq(0).fillna(False).sum())
        gap_mask = sales.isna()
        if gap_mask.any() and {"item_id", "store_id"}.issubset(working.columns):
            gap_series_count = int(
                working.loc[gap_mask.to_numpy(), ["item_id", "store_id"]].drop_duplicates().shape[0]
            )
        if negative_sales_count:
            reasons.append("negative_sales")
        observed = development.get("observed_sales", 0)
        if observed and (development["zero_sales"] / observed) > zero_fraction_warning:
            warnings.append("high_zero_fraction")
        if development.get("extreme_sales", 0):
            warnings.append("extreme_sales")
    if "sell_price" in working.columns:
        prices = pd.to_numeric(working["sell_price"], errors="coerce")
        negative_price_count = int(prices.lt(0).fillna(False).sum())
        missing_price_count = int(prices.isna().sum())
        non_finite = int(np.isinf(prices.to_numpy(dtype="float64", na_value=np.nan)).sum())
        extra["non_finite_price_count"] = non_finite
        if "unit_sales" in working.columns:
            observed_sales = pd.to_numeric(working["unit_sales"], errors="coerce")
            extra["missing_price_zero_sales"] = int((prices.isna() & observed_sales.eq(0)).sum())
            extra["missing_price_positive_sales"] = int(
                (prices.isna() & observed_sales.gt(0)).sum()
            )
        if negative_price_count:
            reasons.append("negative_price")
        if non_finite:
            reasons.append("non_finite_price")
    if {"item_id", "store_id", "date"}.issubset(working.columns):
        duplicate_key_count = int(working.duplicated(subset=["item_id", "store_id", "date"]).sum())
        if duplicate_key_count:
            reasons.append("duplicate_observations")

    series_count = 0
    if {"item_id", "store_id"}.issubset(working.columns) and not working.empty:
        series_count = int(working.groupby(["item_id", "store_id"], sort=False).ngroups)
    if series_count and (gap_series_count / series_count) > quarantine_series_fraction:
        reasons.append("gap_quarantine")

    null_counts = _null_counts(working)
    if any(reason != "gap_quarantine" for reason in reasons):
        blocking = [reason for reason in reasons if reason != "gap_quarantine"]
        if blocking:
            return QualityAssessment(
                outcome=FAIL,
                reasons=reasons,
                warnings=warnings,
                duplicate_key_count=duplicate_key_count,
                negative_sales_count=negative_sales_count,
                negative_price_count=negative_price_count,
                missing_price_count=missing_price_count,
                zero_sales_count=zero_sales_count,
                gap_series_count=gap_series_count,
                null_counts=null_counts,
                details=extra,
            )
    if "gap_quarantine" in reasons:
        return QualityAssessment(
            outcome=QUARANTINED,
            reasons=reasons,
            warnings=warnings,
            duplicate_key_count=duplicate_key_count,
            negative_sales_count=negative_sales_count,
            negative_price_count=negative_price_count,
            missing_price_count=missing_price_count,
            zero_sales_count=zero_sales_count,
            gap_series_count=gap_series_count,
            null_counts=null_counts,
            details=extra,
        )

    schema_frame = working.copy()
    schema_frame["date"] = pd.to_datetime(schema_frame["date"])
    schema_frame["unit_sales"] = schema_frame["unit_sales"].astype("int64")
    schema_frame["wm_yr_wk"] = schema_frame["wm_yr_wk"].astype("int64")
    schema_frame["month"] = schema_frame["month"].astype("int64")
    schema_frame["year"] = schema_frame["year"].astype("int64")
    try:
        OBSERVATION_SCHEMA.validate(schema_frame, lazy=True)
    except (pa.errors.SchemaError, pa.errors.SchemaErrors):
        reasons.append("schema")
        return QualityAssessment(
            outcome=FAIL,
            reasons=reasons,
            warnings=warnings,
            duplicate_key_count=duplicate_key_count,
            negative_sales_count=negative_sales_count,
            negative_price_count=negative_price_count,
            missing_price_count=missing_price_count,
            zero_sales_count=zero_sales_count,
            gap_series_count=gap_series_count,
            null_counts=null_counts,
            details=extra,
        )
    outcome = PASS_WITH_WARNINGS if warnings else PASS
    return QualityAssessment(
        outcome=outcome,
        reasons=reasons,
        warnings=warnings,
        duplicate_key_count=duplicate_key_count,
        negative_sales_count=negative_sales_count,
        negative_price_count=negative_price_count,
        missing_price_count=missing_price_count,
        zero_sales_count=zero_sales_count,
        gap_series_count=gap_series_count,
        null_counts=null_counts,
        details=extra,
    )
