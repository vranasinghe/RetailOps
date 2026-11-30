"""Profile selection rules."""

import pandas as pd
import pytest
from ml.ingestion.profiles import ProfileSelectionError, select_sales


def _row(item_id: str, store_id: str) -> dict[str, object]:
    state = store_id.split("_", 1)[0]
    return {
        "item_id": item_id,
        "dept_id": "FOODS_1",
        "cat_id": "FOODS",
        "store_id": store_id,
        "state_id": state,
        "d_1": 1,
    }


def test_smoke_keeps_the_first_fifteen_sorted_item_ids() -> None:
    items = [f"FOODS_{index:03d}" for index in range(16)]
    frame = pd.DataFrame([_row(item_id, "CA_1") for item_id in items])
    selected = select_sales(frame, "smoke")
    expected = sorted(items)[:15]
    assert selected["item_id"].drop_duplicates().tolist() == expected
    assert set(selected["store_id"]) == {"CA_1"}


def test_smoke_fails_when_fewer_than_fifteen_items_exist() -> None:
    frame = pd.DataFrame([_row(f"FOODS_{index:03d}", "CA_1") for index in range(10)])
    with pytest.raises(ProfileSelectionError, match="requires 15 qualifying item ids and found 10"):
        select_sales(frame, "smoke")


def test_mvp_fails_closed_instead_of_padding() -> None:
    rows = []
    for index in range(3):
        item_id = f"FOODS_{index:03d}"
        rows.append(_row(item_id, "CA_1"))
        rows.append(_row(item_id, "TX_2"))
    frame = pd.DataFrame(rows)
    with pytest.raises(ProfileSelectionError, match="requires 200 qualifying item ids and found 3"):
        select_sales(frame, "mvp")


def test_extended_keeps_only_items_present_in_every_requested_store() -> None:
    rows = []
    for item_id in ("A", "B", "C"):
        for store_id in ("CA_1", "TX_2", "WI_1"):
            rows.append(_row(item_id, store_id))
    rows.append(_row("D", "CA_1"))
    rows.append(_row("D", "TX_2"))
    selected = select_sales(pd.DataFrame(rows), "extended")
    assert sorted(selected["item_id"].unique()) == ["A", "B", "C"]
    assert set(selected["store_id"]) == {"CA_1", "TX_2", "WI_1"}


def test_full_keeps_every_series() -> None:
    frame = pd.DataFrame([_row("B", "TX_2"), _row("A", "CA_1")])
    selected = select_sales(frame, "full")
    assert len(selected) == 2
    assert selected["item_id"].tolist() == ["A", "B"]
