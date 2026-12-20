"""Phase 12 invariants using generated data and independently computed examples."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import numpy as np
import pandas as pd
import pytest
from ml.forecasting.phase12.demand import cold_backtest, constrain, describe, fallback
from ml.forecasting.phase12.design import COLUMNS, design, schedule
from ml.forecasting.phase12.fixture import synthetic
from ml.forecasting.phase12.models import choose, route
from ml.forecasting.phase12.scores import correct, hierarchy, intervals, point
from ml.serving.forecast import generate_forecast
from ml.training_gate import load_training_frame


@pytest.fixture(scope="module")
def history(tmp_path_factory: pytest.TempPathFactory) -> pd.DataFrame:
    root = tmp_path_factory.mktemp("phase12")
    report = synthetic(root, 712)
    assert report.source == "synthetic:phase12"
    assert report.locked_row_count == 672
    frame = load_training_frame(root, report)
    frame.date = pd.to_datetime(frame.date)
    return frame


def test_disjoint(history: pd.DataFrame) -> None:
    plan = schedule(history.date.max())
    assert len(plan) == 6
    assert all((b - a).days == 28 for a, b in zip(plan[:-1], plan[1:], strict=True))
    assert plan[-1] + pd.Timedelta(days=28) == history.date.max()


def test_temporal_contract(history: pd.DataFrame) -> None:
    origin = schedule(history.date.max())[1]
    f = design(history, origin, [7, 14, 28, 56, 90])
    altered = history.copy()
    altered.loc[altered.date > origin, ["unit_sales", "sell_price"]] = 99999
    g = design(altered, origin, [7, 14, 28, 56, 90])
    assert f.train.target_date.max() <= origin
    assert (f.train.origin_date < f.train.target_date).all()
    pd.testing.assert_frame_equal(f.train, g.train)
    pd.testing.assert_frame_equal(f.test[COLUMNS], g.test[COLUMNS])
    assert not f.test.target.equals(g.test.target)
    row = f.test.iloc[0]
    s = history[
        (history.date <= origin)
        & (history.item_id == row.item_id)
        & (history.store_id == row.store_id)
    ].sort_values("date")
    assert row.low28 == s.unit_sales.tail(28).min()
    assert row.high28 == s.unit_sales.tail(28).max()
    assert row.zero28 == pytest.approx(s.unit_sales.tail(28).eq(0).mean())
    assert row.price_change == pytest.approx(s.sell_price.diff().iloc[-1])
    assert row.day_of_month == row.target_date.day


def test_bad_panel(history: pd.DataFrame) -> None:
    origin = schedule(history.date.max())[0]
    with pytest.raises(ValueError):
        design(history[history.date != history.date.min() + pd.Timedelta(days=1)], origin, [7])
    with pytest.raises(ValueError):
        design(history, origin, [0])


def test_croston_and_sba() -> None:
    result = describe(np.array([0, 2, 0, 0, 4, 0]), 0.2)
    assert result["croston"] == pytest.approx(2.4 / 2.2)
    assert result["sba"] == pytest.approx(0.9 * 2.4 / 2.2)
    assert result["adi"] == 3 and result["pattern"] == "intermittent"
    assert describe(np.zeros(10))["sba"] == 0
    assert describe(np.array([0, 1, 0, 0, 30, 0]))["pattern"] == "lumpy"
    with pytest.raises(ValueError):
        describe(np.array([]))


@pytest.mark.parametrize("bad", [np.inf, -np.inf, np.nan])
def test_nonfinite_refused(bad: float) -> None:
    with pytest.raises(ValueError):
        constrain([bad])


def test_extremes() -> None:
    result, count = constrain([-1e8, 0, 1e-10, 1e12])
    assert count == 1
    np.testing.assert_equal(result, [0, 0, 1e-10, 1e12])


def test_serving_guard(history: pd.DataFrame) -> None:
    class Fake:
        def predict(self, rows: pd.DataFrame) -> pd.DataFrame:
            return pd.DataFrame({"prediction": np.full(len(rows), -3.0)})

    rows = generate_forecast(history, str(history.date.max()), [7], Fake())
    assert len(rows) == 24 and all(row["prediction"] == 0 for row in rows)


def test_cold_scenarios(history: pd.DataFrame) -> None:
    f = design(history, schedule(history.date.max())[1], [7])
    results = cold_backtest(f.history, f.test)
    assert set(results.scenario) == {"product", "store", "pair", "short"}
    assert results.confidence.eq("low").all() and results.prediction.ge(0).all()
    assert results[results.scenario == "product"].policy.ne("item_id").all()
    q = f.test.iloc[0].to_dict()
    assert fallback(history.iloc[:0], q, history.date.max())["status"] == "insufficient_data"


def test_zero_denominators() -> None:
    scored = pd.DataFrame(
        [
            dict(
                origin_date="a",
                item_id="a",
                store_id="s",
                prediction=0.0,
                target=0.0,
                abs_scale=0.0,
                sq_scale=0.0,
            )
        ]
    )
    stats = point(scored)
    assert stats["wape"] is stats["rmsse"] is stats["mase"] is None
    assert stats["undefined_series"] == 1


def test_policy_ties() -> None:
    rows = pd.DataFrame(
        [
            dict(
                origin_date="a",
                horizon=7,
                item_id="a",
                store_id="s",
                prediction=2.0,
                target=2.0,
                pattern="unseen",
                model=m,
            )
            for m in ["lightgbm", "naive"]
        ]
    )
    assert choose(rows) == "naive"
    assert route(rows, {"default": "naive"}).component.tolist() == ["naive"]
    with pytest.raises(ValueError):
        route(rows, {"default": "missing"})


def test_quantile_rearrangement() -> None:
    values, crossings, clipped = correct(np.array([[4.0, 3.0, -1.0, 5.0]]))
    assert (crossings, clipped) == (1, 1)
    np.testing.assert_equal(values, [[0, 3, 4, 5]])
    cal = pd.DataFrame(dict(horizon=[1, 1], target=[0, 10], prediction=[5, 5]))
    scored, metrics = intervals(cal, cal.iloc[:1])
    assert scored.p10.iloc[0] == 1 and scored.p90.iloc[0] == 9
    assert metrics["coverage80"] == 0 and metrics["mean_width80"] == 8
    assert metrics["p10"]["pinball"] == pytest.approx(0.9)


def test_hierarchy_scale_and_weights() -> None:
    dates = pd.date_range("2022-01-01", periods=31)
    rows = []
    forecasts = []
    for name, price, miss in [("A", 1, 1), ("B", 3, 2)]:
        keys: dict[str, Any] = dict(
            item_id=name, store_id="store", cat_id="cat", dept_id="dept", state_id="state"
        )
        for d, y in zip(dates, [0, 0] + [1, 2] * 14 + [1], strict=True):
            rows.append(dict(**keys, date=d, unit_sales=y, sell_price=price))
        for h in range(1, 29):
            forecasts.append(
                dict(
                    **keys,
                    target_date=dates[-1] + pd.Timedelta(days=h),
                    horizon=h,
                    target=1,
                    prediction=1 + miss,
                )
            )
    hist, test = pd.DataFrame(rows), pd.DataFrame(forecasts)
    bottom, info = hierarchy(hist, test)
    assert len(info["levels"]) == 12
    assert info["levels"][-1]["score"] == pytest.approx(1.75)
    assert info["wrmsse_style"] == pytest.approx((9 * 1.5 + 3 * 1.75) / 12)
    assert bottom.loc[bottom.level == 1, "prediction"].eq(5).all()
    hist.loc[hist.index[-1], "sell_price"] = np.nan
    assert hierarchy(hist, test)[1]["wrmsse_style"] is None
    with pytest.raises(ValueError):
        hierarchy(hist, test.iloc[:-1])


def test_no_m5_fallback(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    from ml.forecasting.phase12.benchmark import run

    monkeypatch.chdir(tmp_path)
    with pytest.raises(ValueError, match="BLOCKED"):
        run({}, real=True)
    assert not (tmp_path / "data").exists()


def test_checksum_rejects_changes(tmp_path: Path) -> None:
    from ml.forecasting.phase12.replay import verify
    from ml.forecasting.phase12.tracking import write
    from ml.ingestion.paths import sha256_file

    artifact = tmp_path / "decision.json"
    write(artifact, {"default": "naive"})
    write(tmp_path / "checksums.json", {"decision.json": sha256_file(artifact)})
    verify(tmp_path)
    write(artifact, {"default": "xgboost"})
    with pytest.raises(ValueError, match="checksum mismatch"):
        verify(tmp_path)


def test_unlabeled_inference(history: pd.DataFrame) -> None:
    from ml.forecasting.phase12.models import predict

    origin = schedule(history.date.max())[1]
    panel = history.copy()
    normal = design(history, origin, [7, 14, 28])
    panel.loc[panel.date > origin, ["unit_sales", "sell_price"]] = np.nan
    unlabeled = design(panel, origin, [7, 14, 28], inference=True)
    assert unlabeled.train.empty and unlabeled.test.target.isna().all()
    pd.testing.assert_frame_equal(normal.test[COLUMNS], unlabeled.test[COLUMNS])
    with pytest.raises(ValueError, match="no fitted model"):
        predict("xgboost", unlabeled, {})
    with pytest.raises(ValueError, match="finite"):
        point(unlabeled.test.assign(prediction=1.0))


def test_optuna_resume_and_failure_recovery(
    history: pd.DataFrame, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    import json

    import yaml
    from ml.forecasting.phase12 import experiment
    from ml.forecasting.phase12.tracking import Ledger

    config = yaml.safe_load(Path("configs/models/phase12.yaml").read_text(encoding="utf-8"))
    config["trials"] = 2
    meta = {
        "config": config,
        "source": "synthetic",
        "dataset_version": "test",
        "commit": "fixture",
        "schema": "test",
    }
    ledger = Ledger(tmp_path, tmp_path, meta)
    fold = design(history, schedule(history.date.max())[0], [7])
    from ml.forecasting.phase12.models import predict as real

    count = 0

    def fail_once(*args: Any, **kwargs: Any) -> Any:
        nonlocal count
        count += 1
        if count == 1:
            raise ValueError("controlled invalid trial")
        return real(*args, **kwargs)

    monkeypatch.setattr(experiment, "predict", fail_once)
    base = {"n_jobs": 1, "verbosity": -1, "bagging_freq": 1}
    first = experiment.optimize(tmp_path, ledger, [fold], base)
    assert experiment.optimize(tmp_path, ledger, [fold], base) == first
    assert count == 2
    config["trials"] = 3
    experiment.optimize(tmp_path, ledger, [fold], base)
    trials = json.loads((tmp_path / "trials.json").read_text(encoding="utf-8"))
    assert [t["state"] for t in trials] == ["FAIL", "COMPLETE", "COMPLETE"]
    assert trials[1]["params"] != trials[2]["params"]
    config["trials"] = 1
    with pytest.raises(ValueError, match="exceeds"):
        experiment.optimize(tmp_path, ledger, [fold], base)
