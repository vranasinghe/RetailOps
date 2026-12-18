from pathlib import Path

import pandas as pd
import pytest
from fastapi.testclient import TestClient
from ml.monitoring.performance import evaluate_performance
from ml.monitoring.reports import stability
from ml.monitoring.store import MonitoringStore

from app.core.config import Settings
from app.main import create_app


def test_stability() -> None:
    a = pd.Series([1.0] * 100)
    assert stability(a, a) == 0
    assert stability(a, a[:12]) is None
    assert float(stability(a, a + 5) or 0) > 1


def test_delayed_and_missing() -> None:
    rows = pd.DataFrame(
        dict(
            item_id=["i"] * 3,
            store_id=["s"] * 3,
            horizon=[1, 2, 3],
            target_date=pd.date_range("2020-01-01", periods=3),
            prediction=[1.0, 2.0, 3.0],
            lower=[0] * 3,
            upper=[5] * 3,
        )
    )
    actual = rows[["item_id", "store_id", "target_date"]].rename(columns={"target_date": "date"})
    actual["unit_sales"] = [2.0, None, 9.0]
    report = evaluate_performance(rows, actual, clock="2020-01-02", wape_threshold=0.9)
    assert report["coverage"] == 1
    assert report["pending_rows"] == report["missing_rows"] == report["scored_rows"] == 1
    with pytest.raises(ValueError, match="duplicate"):
        evaluate_performance(
            rows, pd.concat([actual, actual]), clock="2020-01-02", wape_threshold=0.9
        )


def test_snapshot(tmp_path: Path) -> None:
    path = tmp_path / "m.db"
    store = MonitoringStore(path)
    store.save_report("performance", {"metrics": {"wape": 0.32}, "missing_rows": 4})
    store.close()
    settings = Settings(
        app_database_url="sqlite:///" + (tmp_path / "missing" / "db").as_posix(),
        monitoring_db=str(path),
        data_root=str(tmp_path),
    )
    body = TestClient(create_app(settings)).get("/metrics").text
    assert "retailops_db_up 0.0" in body
    assert "retailops_wape 0.32" in body
    assert "retailops_missing_rows 4.0" in body


@pytest.mark.parametrize("failure", [FileNotFoundError, ConnectionError])
def test_artifact_outage(failure: type[Exception], monkeypatch: pytest.MonkeyPatch) -> None:
    from unittest.mock import Mock

    import mlflow
    from ml.tracking.registry import _verified_load

    monkeypatch.setattr(mlflow.artifacts, "download_artifacts", Mock(side_effect=failure()))
    loader = Mock()
    monkeypatch.setattr(mlflow.pyfunc, "load_model", loader)
    with pytest.raises(failure):
        _verified_load("runs:/" + "a" * 32 + "/model", "0" * 64)
    loader.assert_not_called()


def test_secure_gate(monkeypatch: pytest.MonkeyPatch) -> None:
    from unittest.mock import Mock

    import mlflow.tracking
    from ml.forecasting.contract import FEATURE_PIPELINE_VERSION

    from app.services.registry import ActivationError, MlflowRegistry

    registry = MlflowRegistry("unused")
    client = Mock()
    monkeypatch.setattr(mlflow.tracking, "MlflowClient", Mock(return_value=client))
    monkeypatch.setattr(registry, "champion_version", lambda name: "1")
    candidate = client.get_model_version_by_alias.return_value
    candidate.version = "2"
    candidate.run_id = "test"
    client.get_run.return_value.info.status = "FINISHED"
    candidate.tags = dict(
        evaluation_status="pending_approval",
        feature_pipeline_version=FEATURE_PIPELINE_VERSION,
        dataset_version="fixture",
        dataset_checksum="a" * 64,
        evaluated_against="1",
        test_status="passed",
    )
    with pytest.raises(ActivationError):
        registry.require_candidate("m", "2")
    candidate.tags["holdout_status"] = "passed"
    registry.require_candidate("m", "2")
    candidate.tags["evaluated_against"] = "3"
    with pytest.raises(ActivationError):
        registry.require_candidate("m", "2")


def test_candidate_dispatch(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    import sys
    from unittest.mock import Mock

    from pipelines import candidate

    policy = Path("configs/monitoring/policy.yaml").read_text()
    monkeypatch.chdir(tmp_path)
    dest = Path("configs/monitoring/policy.yaml")
    dest.parent.mkdir(parents=True)
    dest.write_text(policy)
    monkeypatch.setenv("RETAILOPS_MLFLOW_TRACKING_URI", "http://mlflow:5000")
    monkeypatch.setattr(sys, "argv", ["candidate", "new_data", "fixture", "50", "W1"])
    run = Mock(return_value=0)
    monkeypatch.setattr(candidate, "launch", run)
    assert candidate.main() == 0
    assert candidate.main() == 0
    run.assert_called_once()
    assert run.call_args.args[0][0] == "retrain"
