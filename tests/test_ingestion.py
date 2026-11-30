"""Ingestion, validation, idempotency, and holdout access."""

from pathlib import Path

import pandas as pd
import pytest
from ml.ingestion.catalog import DatasetCatalog, IngestionReport
from ml.ingestion.paths import DataPathError, resolve_inside_root, sha256_file
from ml.ingestion.pipeline import IngestRequest, ingest
from ml.ingestion.profiles import ProfileSelectionError
from ml.ingestion.synthetic import (
    MISSING_PRICE_ITEM,
    SYNTHETIC_LICENSE,
    SYNTHETIC_SOURCE,
    SYNTHETIC_START,
    write_synthetic_fixture,
)
from ml.training_gate import (
    TrainingRefused,
    load_replay_frame,
    load_training_frame,
    require_training_allowed,
)


def _ingest(root: Path, fixture: dict[str, Path], profile: str = "smoke") -> IngestionReport:
    return ingest(
        IngestRequest(
            data_root=root,
            profile=profile,
            sales=fixture["sales"].relative_to(root),
            calendar=fixture["calendar"].relative_to(root),
            prices=fixture["prices"].relative_to(root),
            source=SYNTHETIC_SOURCE,
            license_note=SYNTHETIC_LICENSE,
        )
    )


def _copy_fixture(root: Path) -> dict[str, Path]:
    return write_synthetic_fixture(root / "raw" / "synthetic")


def test_smoke_ingest_is_idempotent_and_keeps_raw_bytes(tmp_path: Path) -> None:
    root = tmp_path / "data"
    fixture = _copy_fixture(root)
    before = {name: sha256_file(path) for name, path in fixture.items()}
    first = _ingest(root, fixture)
    second = _ingest(root, fixture)
    after = {name: sha256_file(path) for name, path in fixture.items()}
    catalog = DatasetCatalog(root / "catalog" / "datasets.sqlite")
    try:
        assert catalog.count() == 1
    finally:
        catalog.close()
    assert first.dataset_version == second.dataset_version
    assert first.outcome == "PASS"
    assert before == after
    assert first.file_checksums["sales"] == before["sales"]
    assert first.missing_price_count > 0
    assert first.zero_sales_count > 0
    assert first.training_allowed is True


def test_zero_sales_stay_zero_and_missing_prices_stay_null(tmp_path: Path) -> None:
    root = tmp_path / "data"
    fixture = _copy_fixture(root)
    report = _ingest(root, fixture)
    frame = load_training_frame(root, report)
    first_day = frame.loc[
        (frame["item_id"] == "FOODS_001") & (frame["d"] == "d_1"),
        "unit_sales",
    ]
    assert int(first_day.iloc[0]) == 0
    missing = frame.loc[frame["item_id"] == MISSING_PRICE_ITEM, "sell_price"]
    assert int(missing.isna().sum()) > 0
    assert pd.Timestamp(frame["date"].min()).date().isoformat() == SYNTHETIC_START.isoformat()


def test_training_and_replay_do_not_read_the_locked_holdout(tmp_path: Path) -> None:
    root = tmp_path / "data"
    report = _ingest(root, _copy_fixture(root))
    assert report.holdout_start is not None
    assert report.parquet_holdout is not None
    holdout_file = root / report.parquet_holdout
    assert holdout_file.is_file()
    holdout_file.unlink()
    training = load_training_frame(root, report)
    assert pd.to_datetime(training["date"]).max() < pd.Timestamp(report.holdout_start)
    replay = load_replay_frame(root, report, str(pd.to_datetime(training["date"]).max().date()))
    assert pd.to_datetime(replay["date"]).max() < pd.Timestamp(report.holdout_start)
    with pytest.raises(TrainingRefused, match="locked holdout"):
        load_replay_frame(root, report, report.holdout_start)


def test_negative_sales_are_refused_for_training(tmp_path: Path) -> None:
    root = tmp_path / "data"
    fixture = _copy_fixture(root)
    sales = pd.read_csv(fixture["sales"])
    sales.loc[0, "d_1"] = -3
    sales.to_csv(fixture["sales"], index=False)
    report = _ingest(root, fixture)
    assert report.outcome == "FAIL"
    assert "negative_sales" in report.reasons
    with pytest.raises(TrainingRefused):
        require_training_allowed(report)


def test_duplicate_series_rows_fail(tmp_path: Path) -> None:
    root = tmp_path / "data"
    fixture = _copy_fixture(root)
    sales = pd.read_csv(fixture["sales"])
    sales = pd.concat([sales, sales.iloc[[0]]], ignore_index=True)
    sales.to_csv(fixture["sales"], index=False)
    report = _ingest(root, fixture)
    assert report.outcome == "FAIL"
    assert "duplicate_series_rows" in report.reasons
    with pytest.raises(TrainingRefused):
        require_training_allowed(report)


def test_duplicate_price_keys_fail(tmp_path: Path) -> None:
    root = tmp_path / "data"
    fixture = _copy_fixture(root)
    prices = pd.read_csv(fixture["prices"])
    prices = pd.concat([prices, prices.iloc[[0]]], ignore_index=True)
    prices.to_csv(fixture["prices"], index=False)
    report = _ingest(root, fixture)
    assert report.outcome == "FAIL"
    assert "duplicate_price_key" in report.reasons


def test_unmapped_calendar_day_fails(tmp_path: Path) -> None:
    root = tmp_path / "data"
    fixture = _copy_fixture(root)
    calendar = pd.read_csv(fixture["calendar"])
    calendar = calendar.loc[calendar["d"] != "d_5"]
    calendar.to_csv(fixture["calendar"], index=False)
    report = _ingest(root, fixture)
    assert report.outcome == "FAIL"
    assert "unmapped_day" in report.reasons
    assert report.unmapped_day_count == 15


def test_temporal_order_failure(tmp_path: Path) -> None:
    root = tmp_path / "data"
    fixture = _copy_fixture(root)
    calendar = pd.read_csv(fixture["calendar"])
    first = calendar.loc[calendar["d"] == "d_1", "date"].iloc[0]
    second = calendar.loc[calendar["d"] == "d_2", "date"].iloc[0]
    calendar.loc[calendar["d"] == "d_1", "date"] = second
    calendar.loc[calendar["d"] == "d_2", "date"] = first
    calendar.to_csv(fixture["calendar"], index=False)
    report = _ingest(root, fixture)
    assert report.outcome == "FAIL"
    assert "temporal_order" in report.reasons or "duplicate_calendar_date" in report.reasons


def test_missing_column_fails_schema(tmp_path: Path) -> None:
    root = tmp_path / "data"
    fixture = _copy_fixture(root)
    sales = pd.read_csv(fixture["sales"])
    sales = sales.drop(columns=["item_id"])
    sales.to_csv(fixture["sales"], index=False)
    report = _ingest(root, fixture)
    assert report.outcome == "FAIL"
    assert "missing_column" in report.reasons


def test_gap_quarantine_blocks_training(tmp_path: Path) -> None:
    root = tmp_path / "data"
    fixture = _copy_fixture(root)
    sales = pd.read_csv(fixture["sales"])
    sales.loc[0, "d_2"] = pd.NA
    sales.loc[1, "d_2"] = pd.NA
    sales.to_csv(fixture["sales"], index=False)
    report = _ingest(root, fixture)
    assert report.outcome == "QUARANTINED"
    assert report.gap_series_count >= 2
    with pytest.raises(TrainingRefused):
        require_training_allowed(report)


def test_negative_price_fails(tmp_path: Path) -> None:
    root = tmp_path / "data"
    fixture = _copy_fixture(root)
    prices = pd.read_csv(fixture["prices"])
    prices.loc[0, "sell_price"] = -1
    prices.to_csv(fixture["prices"], index=False)
    report = _ingest(root, fixture)
    assert report.outcome == "FAIL"
    assert "negative_price" in report.reasons


def test_extreme_sales_warn_and_remain_in_the_frame(tmp_path: Path) -> None:
    root = tmp_path / "data"
    fixture = _copy_fixture(root)
    sales = pd.read_csv(fixture["sales"])
    sales.loc[0, "d_3"] = 2500
    sales.to_csv(fixture["sales"], index=False)
    report = _ingest(root, fixture)
    assert report.outcome == "PASS_WITH_WARNINGS"
    assert "extreme_sales" in report.warnings
    training = load_training_frame(root, report)
    assert int(training.loc[training["d"] == "d_3", "unit_sales"].max()) == 2500


def test_cwd_relative_fixture_resolves_inside_the_data_root(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.chdir(tmp_path)
    data_root = Path("data")
    fixture = write_synthetic_fixture(data_root / "synthetic" / "smoke")
    resolved = resolve_inside_root(data_root, fixture["sales"])
    assert resolved.is_file()
    assert resolved.name == "sales.csv"


def test_path_traversal_is_rejected(tmp_path: Path) -> None:
    root = tmp_path / "data"
    root.mkdir()
    outside = tmp_path / "secret.csv"
    outside.write_text("item_id\n", encoding="utf-8")
    with pytest.raises(DataPathError):
        resolve_inside_root(root, Path("..") / "secret.csv")
    with pytest.raises(DataPathError):
        resolve_inside_root(root, outside)


def test_mvp_profile_does_not_pad_the_smoke_fixture(tmp_path: Path) -> None:
    root = tmp_path / "data"
    fixture = _copy_fixture(root)
    with pytest.raises(ProfileSelectionError, match="found 0"):
        _ingest(root, fixture, profile="mvp")


def test_failed_ingest_is_still_idempotent(tmp_path: Path) -> None:
    root = tmp_path / "data"
    fixture = _copy_fixture(root)
    sales = pd.read_csv(fixture["sales"])
    sales.loc[0, "d_1"] = -1
    sales.to_csv(fixture["sales"], index=False)
    first = _ingest(root, fixture)
    second = _ingest(root, fixture)
    catalog = DatasetCatalog(root / "catalog" / "datasets.sqlite")
    try:
        assert catalog.count() == 1
    finally:
        catalog.close()
    assert first.dataset_version == second.dataset_version
