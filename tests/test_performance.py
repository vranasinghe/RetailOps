"""Forecast performance monitoring: scored rows, degradation, and retraining requests."""

from __future__ import annotations

from pathlib import Path
from typing import cast

import pandas as pd
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from ml.ingestion.pipeline import IngestRequest, ingest
from ml.ingestion.synthetic import SYNTHETIC_LICENSE, SYNTHETIC_SOURCE, write_synthetic_fixture
from ml.monitoring.performance import evaluate_performance
from ml.monitoring.policy import load_policy
from ml.monitoring.store import MonitoringStore
from ml.monitoring.triggers import consider_retrain
from ml.training_gate import load_training_frame

from app.core.config import Settings
from app.db.base import Base
from app.db.tables import ForecastJobRow, ForecastRow
from app.main import create_app
from app.services.identity import create_user

ROOT = Path(__file__).resolve().parents[1]
POLICY = ROOT / "configs" / "monitoring" / "policy.yaml"


def _predictions() -> pd.DataFrame:
    return pd.DataFrame(
        {
            "item_id": ["A", "A", "B", "B"],
            "store_id": ["S1", "S1", "S2", "S2"],
            "target_date": ["2011-04-08", "2011-04-15", "2011-04-08", "2011-04-29"],
            "horizon": [7, 14, 7, 28],
            "prediction": [12.0, 10.0, 4.0, 9.0],
        }
    )


def _actuals() -> pd.DataFrame:
    return pd.DataFrame(
        {
            "item_id": ["A", "A", "B", "B"],
            "store_id": ["S1", "S1", "S2", "S2"],
            "cat_id": ["FOODS", "FOODS", "HOBBIES", "HOBBIES"],
            "date": ["2011-04-08", "2011-04-15", "2011-04-08", "2011-04-29"],
            "unit_sales": [10.0, 10.0, 2.0, 9.0],
        }
    )


def test_performance_is_grouped_and_counts_rows_after_the_clock() -> None:
    report = evaluate_performance(
        _predictions(), _actuals(), clock="2011-04-15", wape_threshold=0.8
    )
    assert report["status"] == "scored"
    assert report["scored_rows"] == 3
    assert report["pending_rows"] == 1
    metrics = cast(dict[str, float], report["metrics"])
    # Errors 2, 0, 2 over actuals 10, 10, 2.
    assert metrics["wape"] == pytest.approx(4.0 / 22.0)
    assert metrics["forecast_bias"] == pytest.approx(4.0 / 3.0)
    assert report["wape_by_store"] == {"S1": pytest.approx(0.1), "S2": pytest.approx(1.0)}
    assert report["wape_by_category"] == {
        "FOODS": pytest.approx(0.1),
        "HOBBIES": pytest.approx(1.0),
    }
    assert report["wape_by_horizon"] == {"7": pytest.approx(4.0 / 12.0), "14": 0.0}
    assert report["window"] == {"first_target": "2011-04-08", "last_target": "2011-04-15"}
    assert report["clock"] == "2011-04-15"
    assert report["wape_threshold"] == 0.8
    assert report["performance_degraded"] is False


def test_wape_above_the_threshold_is_degraded() -> None:
    report = evaluate_performance(
        _predictions(), _actuals(), clock="2011-04-30", wape_threshold=0.1
    )
    assert report["status"] == "scored"
    assert report["performance_degraded"] is True


def test_no_released_actuals_is_pending_and_not_degraded() -> None:
    report = evaluate_performance(
        _predictions(), _actuals(), clock="2011-04-01", wape_threshold=0.8
    )
    assert report["status"] == "pending"
    assert report["pending_rows"] == 4
    assert report["performance_degraded"] is False


def test_two_degraded_performance_windows_request_retraining(tmp_path: Path) -> None:
    policy = load_policy(POLICY)
    store = MonitoringStore(tmp_path / "monitor.sqlite")
    try:
        store.save_report("performance", {"performance_degraded": True})
        once = consider_retrain(
            store,
            policy,
            reason="performance_degradation",
            new_rows=policy.min_new_rows,
            already_running=False,
            manual_override=False,
        )
        store.save_report("performance", {"performance_degraded": True})
        twice = consider_retrain(
            store,
            policy,
            reason="performance_degradation",
            new_rows=policy.min_new_rows,
            already_running=False,
            manual_override=False,
        )
    finally:
        store.close()
    assert once["status"] == "not_confirmed"
    assert twice["status"] == "requested"
    assert twice["changes_champion"] == "false"


def _ingested(root: Path) -> str:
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
    return report.dataset_version


def _client(tmp_path: Path, *, monitoring: bool = True) -> tuple[TestClient, str]:
    root = tmp_path / "data"
    version = _ingested(root)
    url = "sqlite:///" + (tmp_path / "app.sqlite").as_posix()
    application = create_app(
        Settings(
            app_database_url=url,
            data_root=str(root),
            pipeline_db=str(tmp_path / "runs.sqlite"),
            monitoring_db=str(tmp_path / "monitor.sqlite") if monitoring else "",
        )
    )
    Base.metadata.create_all(application.state.engine)
    database = application.state.sessions()
    try:
        create_user(database, "mia", "engineer-pass-ok", "ml_engineer")
        create_user(database, "vic", "viewer-pass-ok", "viewer")
    finally:
        database.close()
    return TestClient(application), version


def _login(client: TestClient, username: str, password: str) -> str:
    response = client.post("/api/v1/auth/login", json={"username": username, "password": password})
    assert response.status_code == 200, response.text
    return str(response.json()["csrf_token"])


def _seed(client: TestClient, version: str, scale: float) -> None:
    """One completed job for FOODS_001 at CA_1. Predictions are actual sales times `scale`."""
    report_root = Path(cast(FastAPI, client.app).state.settings.data_root)
    from ml.ingestion.catalog import DatasetCatalog

    catalog = DatasetCatalog(report_root / "catalog" / "datasets.sqlite")
    try:
        report = catalog.get_by_version(version)
    finally:
        catalog.close()
    assert report is not None
    history = load_training_frame(report_root, report)
    series = history.loc[(history["item_id"] == "FOODS_001") & (history["store_id"] == "CA_1")]
    sales = {
        pd.Timestamp(day).date().isoformat(): float(v)
        for day, v in zip(series["date"], series["unit_sales"], strict=True)
    }
    targets = {7: "2011-04-08", 14: "2011-04-15", 28: "2011-04-29"}
    database = cast(FastAPI, client.app).state.sessions()
    try:
        database.add(
            ForecastJobRow(
                id="job1",
                status="completed",
                dataset_version=version,
                origin="2011-04-01",
                horizons="7,14,28",
                model_name="retailops-demand",
                model_version="3",
                feature_pipeline_version="phase03.1",
                error=None,
                created_at="2026-12-14T00:00:00+00:00",
                finished_at="2026-12-14T00:00:01+00:00",
            )
        )
        database.flush()
        for horizon, target in targets.items():
            database.add(
                ForecastRow(
                    id=f"row{horizon}",
                    job_id="job1",
                    item_id="FOODS_001",
                    store_id="CA_1",
                    origin_date="2011-04-01",
                    target_date=target,
                    horizon=horizon,
                    prediction=(sales[target] + 1.0) * scale,
                    model_version="3",
                    dataset_version=version,
                    feature_pipeline_version="phase03.1",
                )
            )
        database.commit()
    finally:
        database.close()


def test_api_scores_the_latest_forecast_against_released_sales(tmp_path: Path) -> None:
    client, version = _client(tmp_path)
    _seed(client, version, scale=1.0)
    csrf = _login(client, "mia", "engineer-pass-ok")
    before = client.get("/api/v1/monitoring/performance").json()
    assert before["status"] == "pending"
    evaluated = client.post(
        "/api/v1/monitoring/performance/evaluate",
        json={"clock": "2011-04-15"},
        headers={"X-CSRF-Token": csrf},
    )
    assert evaluated.status_code == 200, evaluated.text
    body = evaluated.json()
    assert body["status"] == "scored"
    assert body["job_id"] == "job1"
    assert body["model_version"] == "3"
    assert body["scored_rows"] == 2
    assert body["pending_rows"] == 1
    assert body["wape_by_category"].keys() == {"FOODS"}
    assert body["performance_degraded"] is False
    assert body["retraining"] is None
    stored = client.get("/api/v1/monitoring/performance").json()
    assert stored["status"] == "scored"
    assert stored["report_id"] == body["report_id"]
    summary = client.get("/api/v1/monitoring/summary").json()
    assert summary["performance"] == "scored"


def test_degraded_performance_raises_an_alert_and_asks_for_retraining(tmp_path: Path) -> None:
    client, version = _client(tmp_path)
    _seed(client, version, scale=50.0)
    csrf = _login(client, "mia", "engineer-pass-ok")
    bodies = []
    for _ in range(2):
        response = client.post(
            "/api/v1/monitoring/performance/evaluate",
            json={},
            headers={"X-CSRF-Token": csrf},
        )
        assert response.status_code == 200, response.text
        bodies.append(response.json())
    assert all(body["performance_degraded"] is True for body in bodies)
    assert bodies[0]["clock"] == "2011-04-30"
    assert bodies[0]["retraining"]["status"] == "not_confirmed"
    assert bodies[1]["retraining"]["status"] == "requested"
    assert bodies[1]["retraining"]["changes_champion"] == "false"
    alerts = client.get("/api/v1/monitoring/alerts").json()["items"]
    assert [alert["category"] for alert in alerts] == ["performance", "performance"]


def test_viewer_cannot_evaluate_performance(tmp_path: Path) -> None:
    client, _ = _client(tmp_path)
    csrf = _login(client, "vic", "viewer-pass-ok")
    response = client.post(
        "/api/v1/monitoring/performance/evaluate",
        json={},
        headers={"X-CSRF-Token": csrf},
    )
    assert response.status_code == 403


def test_evaluate_without_a_forecast_or_storage_is_refused(tmp_path: Path) -> None:
    client, _ = _client(tmp_path)
    csrf = _login(client, "mia", "engineer-pass-ok")
    missing = client.post(
        "/api/v1/monitoring/performance/evaluate",
        json={},
        headers={"X-CSRF-Token": csrf},
    )
    assert missing.status_code == 404
    assert missing.json()["detail"]["code"] == "no_forecast"
    unconfigured, version = _client(tmp_path / "other", monitoring=False)
    _seed(unconfigured, version, scale=1.0)
    csrf = _login(unconfigured, "mia", "engineer-pass-ok")
    refused = unconfigured.post(
        "/api/v1/monitoring/performance/evaluate",
        json={},
        headers={"X-CSRF-Token": csrf},
    )
    assert refused.status_code == 409
    assert refused.json()["detail"]["code"] == "not_configured"
