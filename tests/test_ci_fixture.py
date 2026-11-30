"""The committed CI fixture is synthetic, small, and schema-valid."""

from pathlib import Path

import pandas as pd
from ml.ingestion.transform import transform_sales

FIXTURE = Path(__file__).resolve().parents[1] / "tests" / "fixtures" / "ci"


def test_ci_fixture_transforms_fifteen_items() -> None:
    sales = pd.read_csv(FIXTURE / "sales.csv")
    calendar = pd.read_csv(FIXTURE / "calendar.csv")
    prices = pd.read_csv(FIXTURE / "prices.csv")
    result = transform_sales(sales, calendar, prices, "smoke")
    assert result.reasons == []
    assert len(result.frame) == 45
    assert set(result.frame["store_id"]) == {"CA_1"}
    assert int((result.frame["unit_sales"] == 0).sum()) == 1


def test_ci_fixture_missing_day_columns_is_invalid() -> None:
    sales = pd.read_csv(FIXTURE / "sales.csv").drop(columns=["d_1", "d_2", "d_3"])
    calendar = pd.read_csv(FIXTURE / "calendar.csv")
    prices = pd.read_csv(FIXTURE / "prices.csv")
    result = transform_sales(sales, calendar, prices, "smoke")
    assert "missing_column" in result.reasons
    assert result.frame.empty
