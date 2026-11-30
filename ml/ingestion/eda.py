"""Charts computed from ingested parquet. Numbers are not hardcoded."""

from __future__ import annotations

import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd


def write_eda_charts(
    *,
    trainable_path: Path,
    holdout_path: Path,
    output_dir: Path,
    source_label: str,
    holdout_start: str,
) -> dict[str, object]:
    """Write EDA figures and a summary JSON measured from the parquet files."""
    output_dir.mkdir(parents=True, exist_ok=True)
    trainable = pd.read_parquet(trainable_path)
    holdout = pd.read_parquet(holdout_path)
    full = pd.concat([trainable, holdout], ignore_index=True)
    full["date"] = pd.to_datetime(full["date"])
    daily = full.groupby("date", as_index=False)["unit_sales"].sum(numeric_only=True)
    zero_count = int(full["unit_sales"].eq(0).sum())
    missing_price = int(full["sell_price"].isna().sum())
    row_count = int(len(full))

    daily_path = output_dir / "daily_unit_sales.png"
    figure, axis = plt.subplots(figsize=(9, 4.2))
    axis.plot(daily["date"], daily["unit_sales"], color="#059669", linewidth=1.5)
    boundary = pd.Timestamp(holdout_start)
    axis.axvline(boundary, color="#D97706", linestyle="--", label="Locked holdout start")
    axis.set_title(f"{source_label}: daily unit sales")
    axis.set_xlabel("Date")
    axis.set_ylabel("Unit sales")
    axis.legend()
    figure.autofmt_xdate()
    figure.tight_layout()
    figure.savefig(daily_path, dpi=120)
    plt.close(figure)

    quality_path = output_dir / "zero_and_missing_price.png"
    figure, axis = plt.subplots(figsize=(6, 4))
    axis.bar(
        ["Zero unit sales", "Missing sell price", "Other rows"],
        [zero_count, missing_price, row_count - zero_count],
        color=["#2563EB", "#D97706", "#15803D"],
    )
    axis.set_title(f"{source_label}: measured row counts")
    axis.set_ylabel("Rows")
    figure.tight_layout()
    figure.savefig(quality_path, dpi=120)
    plt.close(figure)

    summary: dict[str, object] = {
        "source_label": source_label,
        "row_count": row_count,
        "training_row_count": int(len(trainable)),
        "locked_holdout_row_count": int(len(holdout)),
        "series_count": int(full.groupby(["item_id", "store_id"], sort=False).ngroups),
        "date_min": pd.Timestamp(full["date"].min()).date().isoformat(),
        "date_max": pd.Timestamp(full["date"].max()).date().isoformat(),
        "holdout_start": holdout_start,
        "zero_sales_count": zero_count,
        "missing_price_count": missing_price,
        "unit_sales_sum": int(full["unit_sales"].sum()),
        "charts": [daily_path.name, quality_path.name],
    }
    (output_dir / "summary.json").write_text(
        json.dumps(summary, indent=2, sort_keys=True),
        encoding="utf-8",
    )
    return summary
