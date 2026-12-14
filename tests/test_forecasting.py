"""Feature leakage, splits, metrics, and a small Profile A training run."""

from pathlib import Path

import numpy as np
import pandas as pd
import pytest
from ml.forecasting.baselines import seasonal_naive_predict
from ml.forecasting.contract import PREDICTION_COLUMN
from ml.forecasting.features import (
    CategoryCodes,
    build_at_origin,
    build_direct_rows,
    history_features,
    numeric_feature_columns,
)
from ml.forecasting.leakage import LeakageError, assert_features_ignore_future_sales
from ml.forecasting.metrics import grouped_rmsse, regression_metrics, series_rmsse
from ml.forecasting.splits import rolling_origin_folds
from ml.forecasting.train import (
    cross_validate,
    finish_selected,
    select_candidate,
    validate_candidates,
)
from ml.ingestion.pipeline import IngestRequest, ingest
from ml.ingestion.synthetic import SYNTHETIC_LICENSE, SYNTHETIC_SOURCE, write_synthetic_fixture
from ml.serving.forecast import generate_forecast
from ml.training_gate import load_training_frame


def _panel(days: int = 90, items: int = 2) -> pd.DataFrame:
    start = pd.Timestamp("2011-01-29")
    rows: list[dict[str, object]] = []
    for item in range(items):
        for day in range(days):
            current = start + pd.Timedelta(days=day)
            rows.append(
                {
                    "item_id": f"FOODS_{item:03d}",
                    "dept_id": "FOODS_1",
                    "cat_id": "FOODS",
                    "store_id": "CA_1",
                    "state_id": "CA",
                    "date": current,
                    "unit_sales": float((item + day) % 5),
                    "sell_price": 2.0 + item,
                    "event_name_1": "SyntheticHoliday" if day == 9 else "",
                    "snap": float(day % 11 == 0),
                }
            )
    return pd.DataFrame(rows)


def _tiny_config() -> dict[str, object]:
    tree = {
        "n_estimators": 5,
        "learning_rate": 0.1,
        "n_jobs": 1,
        "random_state": 42,
        "verbosity": -1,
    }
    return {
        "n_folds": 6,
        "horizons": [7, 14, 28],
        "min_history_days": 28,
        "seasonal_period": 7,
        "probe": {"n_folds": 1, "horizons": [7], "n_estimators": 3},
        "lightgbm": {**tree, "num_leaves": 7, "min_child_samples": 1, "force_col_wise": True},
        "xgboost": {**tree, "max_depth": 3, "tree_method": "hist", "verbosity": 0},
    }


def test_future_sales_do_not_change_origin_features() -> None:
    panel = _panel()
    origin = pd.Timestamp("2011-03-20")
    codes = CategoryCodes.fit(panel)

    def builder(frame: pd.DataFrame) -> pd.DataFrame:
        return build_at_origin(frame, origin, [7, 14], codes)

    assert_features_ignore_future_sales(builder, panel, origin, numeric_feature_columns())


def test_unshifted_rolling_that_includes_the_target_day_is_rejected() -> None:
    panel = _panel()
    origin = pd.Timestamp("2011-03-20")

    def leaky(frame: pd.DataFrame) -> pd.DataFrame:
        target_day = origin + pd.Timedelta(days=7)
        visible = frame.loc[pd.to_datetime(frame["date"]) <= target_day, "unit_sales"]
        value = float(visible.astype(float).tail(7).mean())
        return pd.DataFrame({"leaky_roll": [value]})

    with pytest.raises(LeakageError):
        assert_features_ignore_future_sales(leaky, panel, origin, ["leaky_roll"])


def test_rolling_window_ends_on_the_origin() -> None:
    panel = _panel(days=40, items=1)
    featured = history_features(panel)
    origin = pd.Timestamp("2011-02-20")
    row = featured.loc[featured["date"] == origin].iloc[0]
    window = panel.loc[pd.to_datetime(panel["date"]) <= origin, "unit_sales"].astype(float).tail(7)
    assert row["roll_mean_7"] == pytest.approx(float(window.mean()))
    assert row["lag_1"] == pytest.approx(
        float(panel.loc[panel["date"] == origin, "unit_sales"].iloc[0])
    )
    assert row["lag_7"] == pytest.approx(
        float(panel.loc[panel["date"] == origin - pd.Timedelta(days=6), "unit_sales"].iloc[0])
    )


def test_training_and_serving_feature_rows_match() -> None:
    panel = _panel()
    origin = pd.Timestamp("2011-03-20")
    codes = CategoryCodes.fit(panel)
    history = panel.loc[pd.to_datetime(panel["date"]) <= origin]
    served = build_direct_rows(
        history,
        horizons=[7],
        calendar=panel,
        codes=codes,
        sales_for_targets=None,
        origins=[origin],
    )
    trained = build_direct_rows(
        history,
        horizons=[7],
        calendar=panel,
        codes=codes,
        sales_for_targets=panel,
        origins=[origin],
    )
    columns = numeric_feature_columns()
    pd.testing.assert_frame_equal(
        served.loc[:, columns].reset_index(drop=True),
        trained.loc[:, columns].reset_index(drop=True),
    )


class _CapturingModel:
    """Record the frame the serving path hands to the model."""

    def __init__(self) -> None:
        self.frame: pd.DataFrame | None = None

    def predict(self, frame: pd.DataFrame) -> pd.DataFrame:
        self.frame = frame
        return pd.DataFrame({PREDICTION_COLUMN: [0.0] * len(frame)})


def test_serving_reads_the_target_date_calendar_like_training() -> None:
    panel = _panel()
    origin = pd.Timestamp("2011-03-20")
    target = origin + pd.Timedelta(days=7)
    on_target = pd.to_datetime(panel["date"]) == target
    panel.loc[on_target, "event_name_1"] = "KnownHoliday"
    panel.loc[on_target, "snap"] = 1.0
    codes = CategoryCodes.fit(panel)
    trained = build_at_origin(panel, origin, [7], codes, sales_for_targets=panel)
    model = _CapturingModel()
    generate_forecast(panel, origin.date().isoformat(), [7], model)
    assert model.frame is not None
    columns = numeric_feature_columns()
    pd.testing.assert_frame_equal(
        model.frame.loc[:, columns].reset_index(drop=True),
        trained.loc[:, columns].astype("float64").reset_index(drop=True),
    )
    assert (model.frame["target_is_event"] == 1.0).all()
    assert (model.frame["target_snap"] == 1.0).all()


def test_seasonal_naive_ignores_sales_after_the_origin() -> None:
    panel = _panel(days=40, items=1)
    origin = pd.Timestamp("2011-02-20")
    rows = pd.DataFrame(
        {
            "item_id": ["FOODS_000"],
            "store_id": ["CA_1"],
            "origin_date": [origin],
            "target_date": [origin + pd.Timedelta(days=1)],
        }
    )
    original = seasonal_naive_predict(rows, panel.loc[panel["date"] <= origin])
    mutated = panel.copy()
    mutated.loc[mutated["date"] > origin, "unit_sales"] = 500.0
    changed = seasonal_naive_predict(rows, mutated)
    assert original == pytest.approx(changed)


def test_six_folds_stay_before_the_locked_holdout() -> None:
    start = pd.Timestamp("2011-01-29")
    dates = [start + pd.Timedelta(days=offset) for offset in range(120)]
    holdout_start = dates[-28]
    folds = rolling_origin_folds(
        dates,
        n_folds=6,
        min_history_days=28,
        max_horizon=28,
        holdout_start=holdout_start.date().isoformat(),
    )
    assert len(folds) == 6
    assert folds == sorted(folds, key=lambda fold: fold.origin)
    for fold in folds:
        assert fold.origin < holdout_start
        assert fold.validation_end < holdout_start
        assert fold.validation_end > fold.origin


def test_splitter_drops_locked_dates_before_placing_origins() -> None:
    start = pd.Timestamp("2011-01-29")
    dates = [start + pd.Timedelta(days=offset) for offset in range(120)]
    with_holdout = rolling_origin_folds(
        dates,
        n_folds=6,
        min_history_days=28,
        max_horizon=28,
        holdout_start="2011-05-01",
    )
    without = rolling_origin_folds(
        [day for day in dates if day < pd.Timestamp("2011-05-01")],
        n_folds=6,
        min_history_days=28,
        max_horizon=28,
        holdout_start="2011-05-01",
    )
    assert [fold.origin for fold in with_holdout] == [fold.origin for fold in without]


def test_all_zero_series_metrics_do_not_raise() -> None:
    actual = np.zeros(4)
    predicted = np.zeros(4)
    metrics = regression_metrics(actual, predicted)
    assert metrics["wape"] == 0.0
    assert metrics["mae"] == 0.0
    assert series_rmsse(actual, predicted, np.zeros(6)) == 0.0
    undefined = regression_metrics(actual, np.ones(4))
    assert undefined["wape"] is None
    assert series_rmsse(actual, np.ones(4), np.zeros(6)) is None
    scored = pd.DataFrame(
        {
            "item_id": ["A", "A"],
            "store_id": ["CA_1", "CA_1"],
            "target": [0.0, 0.0],
            "prediction": [0.0, 0.0],
        }
    )
    history = pd.DataFrame(
        {
            "item_id": ["A", "A", "A"],
            "store_id": ["CA_1", "CA_1", "CA_1"],
            "date": pd.date_range("2011-01-01", periods=3),
            "unit_sales": [0.0, 0.0, 0.0],
        }
    )
    grouped = grouped_rmsse(scored, history)
    assert grouped["rmsse"] == 0.0
    assert grouped["rmsse_undefined_series"] == 0


def test_selection_keeps_a_baseline_when_the_booster_only_ties() -> None:
    tied = {"wape": 0.2, "mae": 1.0}
    chosen = select_candidate(
        {
            "naive": tied,
            "seasonal_naive": tied,
            "lightgbm": tied,
            "xgboost": {"wape": 0.2, "mae": 1.1},
        }
    )
    assert chosen == "naive"


def test_selection_promotes_a_booster_only_when_validation_is_better() -> None:
    chosen = select_candidate(
        {
            "naive": {"wape": 0.4, "mae": 2.0},
            "seasonal_naive": {"wape": 0.3, "mae": 1.5},
            "lightgbm": {"wape": 0.25, "mae": 1.2},
            "xgboost": {"wape": 0.22, "mae": 1.1},
        }
    )
    assert chosen == "xgboost"


def test_profile_a_candidates_score_on_rolling_origins_without_the_holdout(tmp_path: Path) -> None:
    root = tmp_path / "data"
    fixture = write_synthetic_fixture(root / "raw" / "synthetic")
    report = ingest(
        IngestRequest(
            data_root=root,
            profile="smoke",
            sales=fixture["sales"].relative_to(root),
            calendar=fixture["calendar"].relative_to(root),
            prices=fixture["prices"].relative_to(root),
            source=SYNTHETIC_SOURCE,
            license_note=SYNTHETIC_LICENSE,
        )
    )
    history = load_training_frame(root, report)
    tree = {"n_jobs": 1, "random_state": 42}
    result = cross_validate(
        history,
        horizons=[7, 14, 28],
        n_folds=6,
        min_history_days=28,
        seasonal_period=7,
        lightgbm_params={
            **tree,
            "n_estimators": 4,
            "num_leaves": 7,
            "min_child_samples": 1,
            "verbosity": -1,
            "force_col_wise": True,
        },
        xgboost_params={
            **tree,
            "n_estimators": 4,
            "max_depth": 3,
            "tree_method": "hist",
            "verbosity": 0,
        },
        holdout_start=report.holdout_start,
    )
    assert len(result["folds"]) == 6
    holdout_start = pd.Timestamp(report.holdout_start)
    for fold in result["folds"]:
        assert pd.Timestamp(fold["validation_end"]) < holdout_start
    for name in ("naive", "seasonal_naive", "lightgbm", "xgboost"):
        assert result["models"][name]["mae"] is not None
        assert result["models"][name]["n"] > 0
    assert report.parquet_holdout is not None
    with pytest.raises(ValueError, match="locked holdout"):
        leaked = pd.concat(
            [history, pd.read_parquet(root / report.parquet_holdout)], ignore_index=True
        )
        cross_validate(
            leaked,
            horizons=[7],
            n_folds=1,
            min_history_days=28,
            seasonal_period=7,
            lightgbm_params={"n_estimators": 2, "verbosity": -1, "n_jobs": 1, "random_state": 1},
            xgboost_params={
                "n_estimators": 2,
                "max_depth": 2,
                "tree_method": "hist",
                "verbosity": 0,
                "n_jobs": 1,
                "random_state": 1,
            },
            holdout_start=report.holdout_start,
        )


def test_holdout_is_scored_after_selection(tmp_path: Path) -> None:
    root = tmp_path / "data"
    fixture = write_synthetic_fixture(root / "raw" / "synthetic")
    report = ingest(
        IngestRequest(
            data_root=root,
            profile="smoke",
            sales=fixture["sales"].relative_to(root),
            calendar=fixture["calendar"].relative_to(root),
            prices=fixture["prices"].relative_to(root),
            source=SYNTHETIC_SOURCE,
            license_note=SYNTHETIC_LICENSE,
        )
    )
    history = load_training_frame(root, report)
    config = _tiny_config()
    dataset = {
        "dataset_version": report.dataset_version,
        "profile": report.profile,
        "source": report.source,
        "holdout_start": report.holdout_start,
    }
    prepared = validate_candidates(
        history, config=config, dataset=dataset, figure_dir=tmp_path / "figures"
    )
    assert prepared["winner"] in {"naive", "seasonal_naive", "lightgbm", "xgboost"}
    assert report.parquet_holdout is not None
    holdout = pd.read_parquet(root / report.parquet_holdout)
    payload = finish_selected(
        history,
        holdout,
        prepared,
        config=config,
        dataset=dataset,
        output_dir=tmp_path / "models",
        figure_dir=tmp_path / "figures",
    )
    assert payload["selected_model"] == prepared["winner"]
    assert payload["holdout"]["n"] == 15 * 3
    assert (tmp_path / "figures" / "sales_daily.png").exists()
    assert (tmp_path / "figures" / "seasonality_weekday.png").exists()
    assert (tmp_path / "figures" / "category_sales.png").exists()
    assert (tmp_path / "figures" / "price_distribution.png").exists()
    assert (tmp_path / "models" / "metrics.json").exists()


def test_metrics_change_when_predictions_change() -> None:
    actual = np.array([1.0, 2.0, 3.0])
    calm = regression_metrics(actual, np.array([1.0, 2.0, 3.0]))
    wild = regression_metrics(actual, np.array([4.0, 0.0, 9.0]))
    assert calm["mae"] == 0.0
    assert wild["mae"] != calm["mae"]
