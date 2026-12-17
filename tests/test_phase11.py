"""Synthetic-only checks. No Kaggle files or persistent model registry needed."""

import json
import shutil
from pathlib import Path

import pandas as pd
import pytest
import yaml
from ml.forecasting.features import CategoryCodes, build_at_origin
from ml.ingestion.m5 import discover_m5_files
from ml.ingestion.panel import LIMITS, check_prices, choose, inspect_sales
from ml.ingestion.phase11 import prepare
from tests.test_forecasting import _panel
from tests.test_m5_ingestion import write_m5_shaped


@pytest.fixture
def source(tmp_path: Path) -> Path:
    raw = tmp_path / "data/raw/m5"
    write_m5_shaped(raw)
    prices = pd.read_csv(raw / "sell_prices.csv")
    prices = prices[~((prices.store_id == "TX_2") & (prices.item_id == "HOBBIES_1_001"))]
    prices.to_csv(raw / "sell_prices.csv", index=False)
    return raw


def test_smoke_replay_and_pinning(source: Path, tmp_path: Path) -> None:
    (tmp_path / "configs/models").mkdir(parents=True)
    for name in ["params.yaml", "configs/models/phase03.yaml"]:
        shutil.copyfile(name, tmp_path / name)
    (tmp_path / "configs/m5.local.yaml").write_text(
        "m5: {profile: smoke, accepted_rules_on: '2020-01-01'}", encoding="utf-8"
    )
    with pytest.raises(ValueError, match="30490 original"):
        prepare(tmp_path)
    (tmp_path / "configs/m5.local.yaml").write_text(
        "m5: {profile: smoke, accepted_rules_on: '2020-01-01', synthetic_fixture: true}",
        encoding="utf-8",
    )
    prepare(tmp_path)
    prepare(tmp_path)
    out = tmp_path / "data/m5/phase11"
    report = json.loads((out / "validation.json").read_text())["extract"]
    model = json.loads((out / "training.json").read_text())
    assert report["series_count"] == 30
    assert report["training_row_count"] == 30 * 1913
    assert report["locked_row_count"] == 30 * 28
    assert model["dataset_version"] == report["dataset_version"]
    assert model["expected_source"].startswith("synthetic:phase11:smoke:")


def test_missing_files_never_trigger_fallback(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="M5_DATASET_GUIDE"):
        prepare(tmp_path)
    assert not (tmp_path / "data/m5").exists()


def test_future_sales_do_not_change_sampling(source: Path) -> None:
    files = discover_m5_files(source.parent, source)
    first = inspect_sales(files, 28)
    sales = pd.read_csv(files.sales)
    sales["d_1941"] = 8888
    sales.to_csv(files.sales, index=False)
    pd.testing.assert_frame_equal(first, inspect_sales(files, 28))
    with pytest.raises(ValueError, match="holdout"):
        inspect_sales(files, 1900)


@pytest.mark.parametrize("field,bad", [("store_id", "CA_9"), ("item_id", "bad"), ("d_1", -1)])
def test_bad_input(source: Path, field: str, bad: str | int) -> None:
    files = discover_m5_files(source.parent, source)
    sales = pd.read_csv(files.sales)
    sales.loc[0, field] = bad
    sales.to_csv(files.sales, index=False)
    with pytest.raises(ValueError):
        inspect_sales(files, 28)


def test_unpriced_sales_are_refused(source: Path) -> None:
    files = discover_m5_files(source.parent, source)
    prices = pd.read_csv(files.prices)
    prices.iloc[1:].to_csv(files.prices, index=False)
    with pytest.raises(ValueError, match="missing price"):
        check_prices(files, inspect_sales(files, 28))


def test_profile_sizes_order_invariance_and_no_truncation() -> None:
    ids = pd.Series(range(30490))
    panel = pd.DataFrame(
        {
            "id": ids.astype(str),
            "item_id": ids // 10,
            "store_id": ids % 10,
            "cat_id": ids % 3,
            "dept_id": ids % 7,
            "band": (ids // 10) % 4,
        }
    )
    for profile, n in LIMITS.items():
        result = choose(panel, profile)
        assert len(result) == n
        assert result.store_id.nunique() == 10
        pd.testing.assert_frame_equal(result, choose(panel.iloc[::-1], profile))
    for bad in [panel.iloc[1:], pd.concat([panel, panel.iloc[:1]])]:
        with pytest.raises(ValueError):
            choose(bad, "full")


def test_future_price_invariance() -> None:
    panel = _panel()
    origin = panel.date.max() - pd.Timedelta(days=28)
    codes = CategoryCodes.fit(panel[panel.date <= origin])
    before = build_at_origin(panel, origin, [7, 14, 28], codes)
    assert len(before) == 6
    panel.loc[panel.date > origin, "sell_price"] = 99999
    pd.testing.assert_frame_equal(before, build_at_origin(panel, origin, [7, 14, 28], codes))


def test_private_outputs() -> None:
    stages = yaml.safe_load(Path("phase11/dvc.yaml").read_text())["stages"]
    for stage in stages.values():
        for out in stage["outs"]:
            for path, settings in out.items():
                assert path.startswith("data/m5/phase11/")
                assert settings == {"cache": False, "push": False, "persist": True}


@pytest.mark.parametrize(
    "mutation, message",
    [
        ("zero", "finite and positive"),
        ("duplicate", "duplicate weekly price"),
        ("foreign", "unknown price series"),
        ("snap", "invalid SNAP"),
        ("week", "invalid retail week"),
    ],
)
def test_rejects_invalid_price_and_calendar_keys(source: Path, mutation: str, message: str) -> None:
    files = discover_m5_files(source.parent, source)
    panel = inspect_sales(files, 28)
    if mutation in {"snap", "week"}:
        calendar = pd.read_csv(files.calendar)
        calendar.loc[0, "snap_CA" if mutation == "snap" else "wm_yr_wk"] = -1
        calendar.to_csv(files.calendar, index=False)
    else:
        prices = pd.read_csv(files.prices)
        if mutation == "zero":
            prices.loc[0, "sell_price"] = 0
        elif mutation == "foreign":
            prices.loc[0, "store_id"] = "WI_2"
        else:
            prices = pd.concat([prices, prices.iloc[:1]])
        prices.to_csv(files.prices, index=False)
    with pytest.raises(ValueError, match=message):
        check_prices(files, panel)


def test_cli_reports_missing_inputs_as_json(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    from ml.ingestion.phase11 import main

    monkeypatch.chdir(tmp_path)
    assert main() == 1
    status = json.loads(capsys.readouterr().out)
    assert status["status"] == "BLOCKED"
    assert "data/raw/m5" in status["error"]
