"""Charts measured from frames passed in by the caller."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import pandas as pd


def _save(figure: Any, path: Path) -> None:
    figure.tight_layout()
    figure.savefig(path, dpi=120)
    plt.close(figure)


def write_dataset_charts(frame: pd.DataFrame, output_dir: Path, label: str) -> dict[str, str]:
    """Sales, weekday seasonality, category, and price charts from `frame`."""
    output_dir.mkdir(parents=True, exist_ok=True)
    data = frame.copy()
    data["date"] = pd.to_datetime(data["date"])
    paths: dict[str, str] = {}

    daily = data.groupby("date", as_index=False)["unit_sales"].sum()
    figure, axis = plt.subplots(figsize=(9, 4.2))
    axis.plot(daily["date"], daily["unit_sales"], color="#0F766E", linewidth=1.6)
    axis.set_title(f"{label}: daily unit sales")
    axis.set_xlabel("Date")
    axis.set_ylabel("Units")
    sales_path = output_dir / "sales_daily.png"
    _save(figure, sales_path)
    paths["sales_daily"] = sales_path.name

    season = (
        data.assign(dow=data["date"].dt.day_name())
        .groupby("dow", as_index=False)["unit_sales"]
        .mean()
    )
    order = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
    season["dow"] = pd.Categorical(season["dow"], categories=order, ordered=True)
    season = season.sort_values("dow")
    figure, axis = plt.subplots(figsize=(8, 4.2))
    axis.bar(season["dow"].astype(str), season["unit_sales"], color="#0369A1")
    axis.set_title(f"{label}: mean unit sales by weekday")
    axis.set_xlabel("Weekday")
    axis.set_ylabel("Mean units")
    season_path = output_dir / "seasonality_weekday.png"
    _save(figure, season_path)
    paths["seasonality_weekday"] = season_path.name

    categories = data.groupby("cat_id", as_index=False)["unit_sales"].sum()
    figure, axis = plt.subplots(figsize=(7, 4.2))
    axis.bar(categories["cat_id"].astype(str), categories["unit_sales"], color="#7C3AED")
    axis.set_title(f"{label}: unit sales by product category")
    axis.set_xlabel("Category")
    axis.set_ylabel("Units")
    category_path = output_dir / "category_sales.png"
    _save(figure, category_path)
    paths["category_sales"] = category_path.name

    prices = data["sell_price"].dropna().astype(float)
    figure, axis = plt.subplots(figsize=(7, 4.2))
    bins = min(12, max(4, prices.nunique()))
    axis.hist(prices, bins=bins, color="#B45309", edgecolor="white")
    axis.set_title(f"{label}: selling-price distribution")
    axis.set_xlabel("Selling price")
    axis.set_ylabel("Observations")
    price_path = output_dir / "price_distribution.png"
    _save(figure, price_path)
    paths["price_distribution"] = price_path.name
    return paths


def write_validation_chart(
    summary: dict[str, dict[str, object]], output_dir: Path, label: str
) -> str:
    """Bar chart of validation WAPE. Null WAPE is omitted."""
    output_dir.mkdir(parents=True, exist_ok=True)
    names: list[str] = []
    values: list[float] = []
    for name, row in summary.items():
        wape = row.get("wape")
        if isinstance(wape, (int, float)):
            names.append(name)
            values.append(float(wape))
    figure, axis = plt.subplots(figsize=(7.5, 4.2))
    axis.bar(names, values, color="#0F766E")
    axis.set_title(f"{label}: mean validation WAPE")
    axis.set_ylabel("WAPE")
    path = output_dir / "validation_wape.png"
    _save(figure, path)
    return path.name


def write_forecast_chart(predictions: pd.DataFrame, output_dir: Path, label: str) -> str:
    """Mean actual and predicted units by horizon for the selected model."""
    output_dir.mkdir(parents=True, exist_ok=True)
    grouped = (
        predictions.groupby("horizon", as_index=False)[["target", "prediction"]]
        .mean()
        .sort_values("horizon")
    )
    positions = range(len(grouped))
    width = 0.36
    figure, axis = plt.subplots(figsize=(7.5, 4.2))
    axis.bar(
        [position - width / 2 for position in positions],
        grouped["target"],
        width=width,
        label="Actual",
        color="#334155",
    )
    axis.bar(
        [position + width / 2 for position in positions],
        grouped["prediction"],
        width=width,
        label="Forecast",
        color="#0F766E",
    )
    axis.set_xticks(list(positions), [str(int(value)) for value in grouped["horizon"]])
    axis.set_title(f"{label}: holdout mean units by horizon")
    axis.set_xlabel("Horizon (days)")
    axis.set_ylabel("Mean units")
    axis.legend()
    path = output_dir / "holdout_forecast.png"
    _save(figure, path)
    return path.name
