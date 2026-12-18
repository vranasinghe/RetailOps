"""M5 file discovery, chronology checks, license attestation, and profile-scoped reads.

The fixture below is synthetic. It has the M5 file names, columns, and published
chronology so the M5 path can be tested without the Kaggle files. Its numbers are
invented and are not Walmart observations.
"""

from __future__ import annotations

import json
from datetime import date, timedelta
from pathlib import Path

import pandas as pd
import pytest
from ml.ingestion.catalog import DatasetCatalog
from ml.ingestion.cli import main
from ml.ingestion.m5 import (
    M5_SOURCE_URL,
    M5ChronologyError,
    M5LayoutError,
    discover_m5_files,
    ingest_m5,
)
from ml.ingestion.paths import DataPathError
from ml.ingestion.profiles import ProfileSelectionError
from ml.training_gate import load_training_frame

FIRST_DAY = date(2011, 1, 29)
EVALUATION_DAYS = 1941
VALIDATION_DAYS = 1913
CALENDAR_DAYS = 1969
ITEMS = tuple(f"HOBBIES_1_{index:03d}" for index in range(1, 17))
STORES = ("CA_1", "TX_2")
ACCEPTED_ON = date(2026, 12, 1)


def _week(day_index: int) -> int:
    return 11101 + day_index // 7


def write_m5_shaped(directory: Path, *, days: int = EVALUATION_DAYS) -> None:
    """Write the four M5 files with the published day range and column order."""
    directory.mkdir(parents=True, exist_ok=True)
    variant = "evaluation" if days == EVALUATION_DAYS else "validation"
    day_names = [f"d_{index}" for index in range(1, days + 1)]
    rows = []
    for store in STORES:
        for item_index, item in enumerate(ITEMS):
            if store == "TX_2" and item_index == 0:
                continue
            identity = {
                "id": f"{item}_{store}_{variant}",
                "item_id": item,
                "dept_id": "HOBBIES_1",
                "cat_id": "HOBBIES",
                "store_id": store,
                "state_id": store.split("_")[0],
            }
            values = [(item_index + day) % 5 for day in range(days)]
            rows.append({**identity, **dict(zip(day_names, values, strict=True))})
    pd.DataFrame(rows).to_csv(directory / f"sales_train_{variant}.csv", index=False)

    calendar = []
    for day in range(CALENDAR_DAYS):
        current = FIRST_DAY + timedelta(days=day)
        calendar.append(
            {
                "date": current.isoformat(),
                "wm_yr_wk": _week(day),
                "weekday": current.strftime("%A"),
                "wday": (day % 7) + 1,
                "month": current.month,
                "year": current.year,
                "d": f"d_{day + 1}",
                "event_name_1": "",
                "event_type_1": "",
                "event_name_2": "",
                "event_type_2": "",
                "snap_CA": int(day % 30 < 10),
                "snap_TX": int(day % 30 < 10),
                "snap_WI": int(day % 30 < 10),
            }
        )
    pd.DataFrame(calendar).to_csv(directory / "calendar.csv", index=False)

    prices = []
    for store in STORES:
        for item_index, item in enumerate(ITEMS):
            for week in sorted({_week(day) for day in range(CALENDAR_DAYS)}):
                prices.append(
                    {
                        "store_id": store,
                        "item_id": item,
                        "wm_yr_wk": week,
                        "sell_price": round(1.0 + item_index * 0.25, 2),
                    }
                )
    pd.DataFrame(prices).to_csv(directory / "sell_prices.csv", index=False)
    (directory / "sample_submission.csv").write_text("id,F1\n", encoding="utf-8")


def _m5_dir(tmp_path: Path, *, days: int = EVALUATION_DAYS) -> tuple[Path, Path]:
    root = tmp_path / "data"
    m5 = root / "raw" / "m5"
    write_m5_shaped(m5, days=days)
    return root, m5


def test_discovery_prefers_the_evaluation_file(tmp_path: Path) -> None:
    root, m5 = _m5_dir(tmp_path)
    write_m5_shaped(m5, days=VALIDATION_DAYS)
    files = discover_m5_files(root, m5)
    assert files.sales.name == "sales_train_evaluation.csv"
    assert files.variant.name == "evaluation"
    assert files.calendar.name == "calendar.csv"
    assert files.prices.name == "sell_prices.csv"


def test_discovery_falls_back_to_the_validation_file(tmp_path: Path) -> None:
    root, m5 = _m5_dir(tmp_path, days=VALIDATION_DAYS)
    files = discover_m5_files(root, m5)
    assert files.sales.name == "sales_train_validation.csv"
    assert files.variant.name == "validation"


def test_discovery_names_every_missing_file(tmp_path: Path) -> None:
    root, m5 = _m5_dir(tmp_path)
    (m5 / "calendar.csv").unlink()
    (m5 / "sell_prices.csv").unlink()
    with pytest.raises(M5LayoutError, match="calendar.csv, sell_prices.csv"):
        discover_m5_files(root, m5)


def test_discovery_refuses_a_directory_outside_the_data_root(tmp_path: Path) -> None:
    root = tmp_path / "data"
    root.mkdir()
    outside = tmp_path / "elsewhere"
    write_m5_shaped(outside)
    with pytest.raises(DataPathError):
        discover_m5_files(root, outside)


def test_evaluation_file_locks_the_published_report_window(tmp_path: Path) -> None:
    root, m5 = _m5_dir(tmp_path)
    report = ingest_m5(root, m5, profile="smoke", accepted_rules_on=ACCEPTED_ON)
    assert report.training_allowed is True
    assert report.source == "m5:sales_train_evaluation"
    assert M5_SOURCE_URL in report.license_note
    assert ACCEPTED_ON.isoformat() in report.license_note
    assert report.date_min == "2011-01-29"
    assert report.date_max == "2016-05-22"
    assert report.holdout_start == "2016-04-25"
    assert report.store_count == 1
    assert report.series_count == 15
    assert report.row_count == 15 * EVALUATION_DAYS
    frame = load_training_frame(root, report)
    assert set(frame["store_id"]) == {"CA_1"}
    assert pd.to_datetime(frame["date"]).max() == pd.Timestamp("2016-04-24")


def test_validation_file_keeps_its_shorter_history(tmp_path: Path) -> None:
    root, m5 = _m5_dir(tmp_path, days=VALIDATION_DAYS)
    report = ingest_m5(root, m5, profile="smoke", accepted_rules_on=ACCEPTED_ON)
    assert report.source == "m5:sales_train_validation"
    assert report.date_max == "2016-04-24"
    assert report.holdout_start == (FIRST_DAY + timedelta(days=VALIDATION_DAYS - 28)).isoformat()


def test_mvp_profile_counts_items_present_in_both_stores(tmp_path: Path) -> None:
    root, m5 = _m5_dir(tmp_path)
    # The first item is missing from TX_2, so 15 items are in both stores and MVP asks for 200.
    with pytest.raises(ProfileSelectionError) as refused:
        ingest_m5(root, m5, profile="mvp", accepted_rules_on=ACCEPTED_ON)
    assert refused.value.found == 15


def test_a_shifted_calendar_is_refused_before_anything_is_written(tmp_path: Path) -> None:
    root, m5 = _m5_dir(tmp_path)
    calendar = pd.read_csv(m5 / "calendar.csv")
    calendar["date"] = (pd.to_datetime(calendar["date"]) + pd.Timedelta(days=1)).dt.strftime(
        "%Y-%m-%d"
    )
    calendar.to_csv(m5 / "calendar.csv", index=False)
    with pytest.raises(M5ChronologyError, match="d_1"):
        ingest_m5(root, m5, profile="smoke", accepted_rules_on=ACCEPTED_ON)
    assert not (root / "catalog" / "datasets.sqlite").exists()
    assert not (root / "processed").exists()


def test_a_truncated_sales_file_is_refused(tmp_path: Path) -> None:
    root, m5 = _m5_dir(tmp_path)
    sales = pd.read_csv(m5 / "sales_train_evaluation.csv")
    sales = sales.drop(columns=["d_1941"])
    sales.to_csv(m5 / "sales_train_evaluation.csv", index=False)
    with pytest.raises(M5ChronologyError, match="d_1941"):
        ingest_m5(root, m5, profile="smoke", accepted_rules_on=ACCEPTED_ON)


def test_price_rows_outside_the_profile_are_not_read(tmp_path: Path) -> None:
    root, m5 = _m5_dir(tmp_path)
    prices = pd.read_csv(m5 / "sell_prices.csv")
    other_store = prices.loc[prices["store_id"] == "TX_2"].iloc[[0]]
    pd.concat([prices, other_store], ignore_index=True).to_csv(m5 / "sell_prices.csv", index=False)
    report = ingest_m5(root, m5, profile="smoke", accepted_rules_on=ACCEPTED_ON)
    assert "duplicate_price_key" not in report.reasons
    assert report.training_allowed is True


def test_repeated_m5_ingestion_returns_one_version(tmp_path: Path) -> None:
    root, m5 = _m5_dir(tmp_path)
    first = ingest_m5(root, m5, profile="smoke", accepted_rules_on=ACCEPTED_ON)
    second = ingest_m5(root, m5, profile="smoke", accepted_rules_on=ACCEPTED_ON)
    assert first.dataset_version == second.dataset_version
    catalog = DatasetCatalog(root / "catalog" / "datasets.sqlite")
    try:
        assert catalog.count() == 1
    finally:
        catalog.close()


def test_cli_ingests_m5_and_requires_the_rules_attestation(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    root, m5 = _m5_dir(tmp_path)
    with pytest.raises(SystemExit):
        main(["ingest-m5", "--data-root", str(root), "--m5-dir", str(m5)])
    capsys.readouterr()
    code = main(
        [
            "ingest-m5",
            "--data-root",
            str(root),
            "--m5-dir",
            str(m5),
            "--profile",
            "smoke",
            "--accepted-rules-on",
            ACCEPTED_ON.isoformat(),
            "--params",
            str(tmp_path / "missing.yaml"),
        ]
    )
    payload = json.loads(capsys.readouterr().out)
    assert code == 0
    assert payload["source"] == "m5:sales_train_evaluation"
    assert payload["holdout_start"] == "2016-04-25"


def test_cli_reports_a_layout_error_as_json(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    root, m5 = _m5_dir(tmp_path)
    (m5 / "calendar.csv").unlink()
    code = main(
        [
            "ingest-m5",
            "--data-root",
            str(root),
            "--m5-dir",
            str(m5),
            "--accepted-rules-on",
            ACCEPTED_ON.isoformat(),
        ]
    )
    assert code == 2
    assert "calendar.csv" in json.loads(capsys.readouterr().out)["error"]
