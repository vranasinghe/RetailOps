"""Moving-average, weekday-mean, and TSB baselines see only sales at or before the origin."""

from __future__ import annotations

import math
from pathlib import Path

import mlflow
import numpy as np
import pandas as pd
import pytest
from ml.forecasting.baselines import (
    moving_average_predict,
    tsb_predict,
    weekday_mean_predict,
)
from ml.forecasting.features import numeric_feature_columns
from ml.forecasting.train import BASELINES, CANDIDATES, _predict
from ml.tracking.experiments import ensure_experiment, log_family_run
from ml.tracking.pyfunc import DemandForecaster

ROOT = Path(__file__).resolve().parents[1]
START = pd.Timestamp("2011-01-03")  # a Monday


def _history(values: list[float], item: str = "A", store: str = "S1") -> pd.DataFrame:
    return pd.DataFrame(
        {
            "item_id": item,
            "store_id": store,
            "date": pd.date_range(START, periods=len(values), freq="D"),
            "unit_sales": values,
        }
    )


def _rows(origin: pd.Timestamp, targets: list[pd.Timestamp], **extra: float) -> pd.DataFrame:
    frame = pd.DataFrame(
        {
            "item_id": "A",
            "store_id": "S1",
            "origin_date": origin,
            "target_date": targets,
        }
    )
    for name, value in extra.items():
        frame[name] = value
    return frame


def test_moving_average_repeats_the_28_day_mean() -> None:
    rows = pd.DataFrame({"roll_mean_28": [1.5, 0.0, 4.25]})
    assert moving_average_predict(rows).tolist() == [1.5, 0.0, 4.25]


def test_weekday_mean_averages_the_last_four_matching_weekdays() -> None:
    # Mondays carry 10, 20, 30, 40, 50; every other day carries 1.
    values = [float(10 * (day // 7 + 1)) if day % 7 == 0 else 1.0 for day in range(35)]
    history = _history(values)
    origin = START + pd.Timedelta(days=34)  # the Sunday after the fifth Monday
    next_monday = origin + pd.Timedelta(days=1)
    next_tuesday = origin + pd.Timedelta(days=2)
    predicted = weekday_mean_predict(_rows(origin, [next_monday, next_tuesday]), history)
    assert predicted.tolist() == [35.0, 1.0]


def test_weekday_mean_uses_fewer_weeks_when_history_is_short() -> None:
    history = _history([4.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0, 8.0])
    origin = START + pd.Timedelta(days=7)
    predicted = weekday_mean_predict(_rows(origin, [origin + pd.Timedelta(days=7)]), history)
    assert predicted.tolist() == [6.0]


def test_tsb_on_a_constant_series_forecasts_the_constant() -> None:
    history = _history([4.0] * 30)
    origin = START + pd.Timedelta(days=29)
    predicted = tsb_predict(_rows(origin, [origin + pd.Timedelta(days=7)]), history)
    assert predicted[0] == pytest.approx(4.0)


def test_tsb_matches_a_hand_computed_update() -> None:
    history = _history([0.0, 3.0, 0.0])
    origin = START + pd.Timedelta(days=2)
    predicted = tsb_predict(
        _rows(origin, [origin + pd.Timedelta(days=1)]), history, alpha=0.5, beta=0.5
    )
    # Start: p = 0 (first day had no sale), z = 3 (first non-zero size).
    # Day 2 sells 3: p = 0 + 0.5 * (1 - 0) = 0.5, z = 3 + 0.5 * (3 - 3) = 3.
    # Day 3 sells 0: p = 0.5 + 0.5 * (0 - 0.5) = 0.25, z stays 3.
    assert predicted[0] == pytest.approx(0.75)


def test_tsb_on_a_series_with_no_sales_forecasts_zero() -> None:
    history = _history([0.0] * 10)
    origin = START + pd.Timedelta(days=9)
    assert tsb_predict(_rows(origin, [origin + pd.Timedelta(days=7)]), history)[0] == 0.0


@pytest.mark.parametrize("predict", [weekday_mean_predict, tsb_predict])
def test_sales_after_the_origin_do_not_change_the_forecast(predict) -> None:  # type: ignore[no-untyped-def]
    values = [float((day * 7) % 5) for day in range(60)]
    history = _history(values)
    origin = START + pd.Timedelta(days=40)
    rows = _rows(origin, [origin + pd.Timedelta(days=7), origin + pd.Timedelta(days=14)])
    before = predict(rows, history)
    leaked = history.copy()
    leaked.loc[leaked["date"] > origin, "unit_sales"] = 999.0
    assert np.array_equal(predict(rows, leaked), before)


def test_each_series_uses_its_own_history() -> None:
    history = pd.concat([_history([2.0] * 30, item="A"), _history([9.0] * 30, item="B")])
    origin = START + pd.Timedelta(days=29)
    rows = pd.DataFrame(
        {
            "item_id": ["A", "B"],
            "store_id": "S1",
            "origin_date": origin,
            "target_date": origin + pd.Timedelta(days=7),
        }
    )
    assert weekday_mean_predict(rows, history).tolist() == [2.0, 9.0]
    assert tsb_predict(rows, history) == pytest.approx([2.0, 9.0])


def test_the_new_baselines_are_candidates_and_baselines() -> None:
    for name in ("moving_average", "weekday_mean", "tsb"):
        assert name in CANDIDATES
        assert name in BASELINES


def test_training_and_serving_agree_on_every_baseline() -> None:
    history = _history([float(day % 4) for day in range(42)])
    origin = START + pd.Timedelta(days=41)
    rows = _rows(origin, [origin + pd.Timedelta(days=7)], roll_mean_28=1.5, lag_1=2.0)
    for name in BASELINES:
        trained = _predict(name, rows, history, 7, None)
        served = DemandForecaster(name, ["lag_1", "roll_mean_28"], "test")
        served._history = history
        assert served.predict(None, rows)["prediction"].tolist() == pytest.approx(
            trained.tolist()
        ), name
        assert all(math.isfinite(value) for value in trained), name


@pytest.mark.parametrize("family", ["seasonal_naive", "weekday_mean", "tsb"])
def test_a_logged_history_baseline_serves_the_training_forecast(
    tmp_path: Path, family: str
) -> None:
    """MLflow keeps the optional identity columns, so serving reads the right series."""
    history = pd.concat(
        [
            _history([float(day % 5) for day in range(42)], item="A"),
            _history([float((day * 3) % 7) for day in range(42)], item="B"),
        ],
        ignore_index=True,
    )
    origin = START + pd.Timedelta(days=41)
    rows = pd.DataFrame({column: 0.0 for column in numeric_feature_columns()}, index=[0, 1])
    rows["lag_1"] = 1.0
    rows["item_id"] = ["A", "B"]
    rows["store_id"] = "S1"
    rows["origin_date"] = origin
    rows["target_date"] = origin + pd.Timedelta(days=9)
    expected = _predict(family, rows, history, 7, None)

    previous = mlflow.get_tracking_uri()
    mlflow.set_tracking_uri(f"sqlite:///{(tmp_path / 'tracking.sqlite').as_posix()}")
    try:
        ensure_experiment("baselines", str(tmp_path / "artifacts"))
        logged = log_family_run(
            family=family,
            params={"seasonal_period": 7},
            validation={"mae": 1.0, "rmse": 1.0, "wape": 0.5, "rmsse": 1.0, "forecast_bias": 0.0},
            holdout=None,
            tags={"dataset_version": "fixture"},
            chart_dir=None,
            history=history,
            fitted=None,
            training_duration_seconds=0.1,
            code_paths=[str(ROOT / "ml")],
        )
        loaded = mlflow.pyfunc.load_model(logged["model_uri"])
        served = loaded.predict(rows)["prediction"].to_numpy()
    finally:
        mlflow.set_tracking_uri(previous)
    assert served == pytest.approx(expected)
    assert served[0] != pytest.approx(served[1])


def test_a_better_new_baseline_wins_over_the_older_ones() -> None:
    from ml.forecasting.train import select_candidate

    chosen = select_candidate(
        {
            "naive": {"wape": 0.5, "mae": 2.0},
            "seasonal_naive": {"wape": 0.4, "mae": 1.8},
            "moving_average": {"wape": 0.35, "mae": 1.6},
            "weekday_mean": {"wape": 0.3, "mae": 1.4},
            "tsb": {"wape": 0.32, "mae": 1.5},
            "lightgbm": {"wape": 0.3, "mae": 1.4},
            "xgboost": {"wape": 0.31, "mae": 1.3},
        }
    )
    assert chosen == "weekday_mean"
