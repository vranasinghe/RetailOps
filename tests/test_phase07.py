"""Phase 07 replay, drift, metrics, retraining, and recovery tests."""

from __future__ import annotations

import json
from datetime import UTC, datetime
from pathlib import Path

import pandas as pd
import pytest
from fastapi.testclient import TestClient
from ml.forecasting.features import numeric_feature_columns
from ml.monitoring.performance import score_forecast
from ml.monitoring.policy import load_policy
from ml.monitoring.quality import data_quality
from ml.monitoring.reports import build_report, persist_report
from ml.monitoring.store import MonitoringStore
from ml.monitoring.triggers import consider_retrain
from ml.replay.engine import FutureSalesBlocked, ReplayEngine
from ml.replay.scenarios import SCENARIOS, apply_overlay, start_scenario
from ml.tracking.gates import evaluate_gates
from ml.tracking.policy import load_policy as load_acceptance
from mlflow.tracking import MlflowClient
from tests.conftest import ChampionStore

from app.core.config import Settings
from app.db.base import Base
from app.main import create_app
from app.services.cache import ChampionCache
from app.services.deployments import DeploymentController
from app.services.identity import create_user
from app.services.registry import ActivationError, ModelVersion

ROOT = Path(__file__).resolve().parents[1]
POLICY = ROOT / "configs" / "monitoring" / "policy.yaml"
ACCEPTANCE = ROOT / "configs" / "registry" / "acceptance.yaml"
DASHBOARD = ROOT / "infrastructure" / "grafana" / "dashboards" / "retailops.json"


def _history(days: int = 80) -> pd.DataFrame:
    start = pd.Timestamp("2011-02-01")
    rows: list[dict[str, object]] = []
    for offset in range(days):
        day = start + pd.Timedelta(days=offset)
        rows.append(
            {
                "item_id": "FOODS_001",
                "store_id": "CA_1",
                "cat_id": "FOODS",
                "date": day,
                "unit_sales": float(1 + (offset % 7)),
                "sell_price": 2.0 + (offset % 3),
            }
        )
    return pd.DataFrame(rows)


class MemoryRegistry:
    def __init__(self) -> None:
        self.champion = "3"

    def champion_version(self, model_name: str) -> str | None:
        del model_name
        return self.champion

    def list_versions(self, model_name: str) -> list[ModelVersion]:
        return [ModelVersion(model_name, self.champion, ("champion",), "run")]

    def verify_health(self, model_name: str, version: str) -> None:
        del model_name, version

    def promote(self, model_name: str, version: str) -> None:
        del model_name
        self.champion = version

    def load_champion(self, model_name: str) -> object:
        del model_name
        return object()


def test_replay_clock_refuses_a_future_sale() -> None:
    frame = _history(10)
    engine = ReplayEngine(
        frame,
        start="2011-02-03",
        scenario="stable",
        overlay_id="synthetic:stable",
    )
    with pytest.raises(FutureSalesBlocked):
        engine.sale_on("2011-02-04")
    visible = engine.visible()
    assert pd.to_datetime(visible["date"]).max() == pd.Timestamp("2011-02-03")
    assert "2011-02-04" not in set(pd.to_datetime(visible["date"]).dt.date.astype(str))
    engine.advance()
    released = engine.sale_on("2011-02-04")
    assert not released.empty


def test_replay_is_deterministic_and_can_pause() -> None:
    frame = _history(20)
    first = ReplayEngine(frame, start="2011-02-01", step="weekly", speed=0.0)
    second = ReplayEngine(frame, start="2011-02-01", step="weekly", speed=0.0)
    for _ in range(3):
        assert first.advance() == second.advance()
    first.pause()
    held = first.state().clock
    assert first.advance() == held
    first.resume()
    assert first.advance() != held


def test_nine_scenarios_are_labeled_synthetic() -> None:
    frame = _history()
    shocks = set()
    for name in SCENARIOS:
        engine = start_scenario(frame, name, start="2011-03-01")
        state = engine.state()
        assert state.synthetic is True
        assert state.overlay_id == f"synthetic:{name}"
        assert state.scenario == name
        visible = engine.visible()
        assert set(visible["synthetic_scenario"]) == {name}
        assert set(visible["synthetic_overlay"]) == {f"synthetic:{name}"}
        shocks.add(state.shock)
    assert "weekend_sales_multiplied" in shocks
    assert "level_shift_last_14_days" in shocks
    assert "negative_unit_sales" in shocks
    assert "predictions_set_to_zero" in shocks


def test_invalid_overlay_fails_quality_and_drift_report_has_required_fields() -> None:
    frame = _history()
    invalid, _overlay, shock = apply_overlay(frame, "validation_failure")
    quality = data_quality(invalid, as_of=str(pd.to_datetime(invalid["date"]).min().date()))
    assert shock == "negative_unit_sales"
    assert quality["passed"] is False
    assert quality["invalid_sales"] == 1
    shifted, _overlay, shift = apply_overlay(frame, "distribution_shift")
    report = build_report(
        shifted,
        as_of="2011-04-21",
        policy=load_policy(POLICY),
        scenario="distribution_shift",
        synthetic=True,
    )
    assert shift == "level_shift_last_14_days"
    assert report["synthetic"] is True
    assert report["label"] == "synthetic scenario distribution_shift"
    reference = report["reference_window"]
    current = report["current_window"]
    assert isinstance(reference, dict)
    assert isinstance(current, dict)
    assert reference["start"]
    assert current["end"] == "2011-04-21"
    assert int(str(report["sample_size"])) > 0
    assert report["method"]
    assert report["threshold"] == 0.1
    assert report["concept_drift_claimed"] is False
    assert report["data_drift_detected"] is True


def test_forecast_without_actuals_is_pending_in_the_api(tmp_path: Path) -> None:
    pending = score_forecast(None, None, clock="2011-04-23")
    assert pending["status"] == "pending"
    predictions = pd.DataFrame(
        {
            "item_id": ["FOODS_001"],
            "store_id": ["CA_1"],
            "target_date": ["2011-04-23"],
            "prediction": [2.0],
        }
    )
    actuals = pd.DataFrame(
        {
            "item_id": ["FOODS_001"],
            "store_id": ["CA_1"],
            "date": ["2011-04-23"],
            "unit_sales": [3.0],
        }
    )
    scored = score_forecast(predictions, actuals, clock="2011-04-23")
    assert scored["status"] == "scored"
    withheld = score_forecast(predictions, actuals, clock="2011-04-22")
    assert withheld["status"] == "pending"
    url = "sqlite:///" + (tmp_path / "app.sqlite").as_posix()
    application = create_app(Settings(app_database_url=url, data_root=str(tmp_path / "data")))
    Base.metadata.create_all(application.state.engine)
    database = application.state.sessions()
    try:
        create_user(database, "vic", "viewer-pass-ok", "viewer")
    finally:
        database.close()
    client = TestClient(application)
    logged = client.post(
        "/api/v1/auth/login",
        json={"username": "vic", "password": "viewer-pass-ok"},
    )
    assert logged.status_code == 200
    body = client.get("/api/v1/monitoring/performance").json()
    assert body["status"] == "pending"


def test_prometheus_exposition_has_no_product_id_label(tmp_path: Path) -> None:
    application = create_app(Settings(data_root=str(tmp_path)))
    client = TestClient(application)
    assert client.get("/health/live").status_code == 200
    text = client.get("/metrics").text
    assert "product_id" not in text
    assert "retailops_http_requests_total" in text
    assert "retailops_process_memory_bytes" in text
    assert 'route="/health/live"' in text


def test_grafana_dashboard_json_loads() -> None:
    document = json.loads(DASHBOARD.read_text(encoding="utf-8"))
    assert document["title"] == "RetailOps operations"
    assert document["panels"]
    raw = DASHBOARD.read_text(encoding="utf-8")
    assert "product_id" not in raw
    assert "retailops_http_requests_total" in raw


def test_alerts_persist_and_can_be_acknowledged(tmp_path: Path) -> None:
    frame = _history()
    shifted, _, _ = apply_overlay(frame, "distribution_shift")
    report = build_report(
        shifted,
        as_of="2011-04-21",
        policy=load_policy(POLICY),
        scenario="distribution_shift",
    )
    store = MonitoringStore(tmp_path / "monitor.sqlite")
    try:
        persist_report(store, report)
        alerts = store.list_alerts()
        assert alerts
        assert alerts[0]["status"] == "open"
        assert store.acknowledge(str(alerts[0]["id"]), "mia") is True
        assert store.list_alerts()[0]["status"] == "acknowledged"
        assert store.list_alerts()[0]["acknowledged_by"] == "mia"
    finally:
        store.close()


def test_sustained_drift_requests_retraining_without_moving_the_champion(
    tmp_path: Path, champion_store: ChampionStore
) -> None:
    policy = load_policy(POLICY)
    store = MonitoringStore(tmp_path / "monitor.sqlite")
    try:
        store.save_report("drift", {"data_drift_detected": True, "scenario": "synthetic drift"})
        once = consider_retrain(
            store,
            policy,
            reason="sustained_drift",
            new_rows=20,
            already_running=False,
            manual_override=False,
        )
        assert once["status"] == "not_sustained"
        store.save_report("drift", {"data_drift_detected": True, "scenario": "synthetic drift"})
        twice = consider_retrain(
            store,
            policy,
            reason="sustained_drift",
            new_rows=20,
            already_running=False,
            manual_override=False,
        )
        assert twice["status"] == "requested"
        assert twice["changes_champion"] == "false"
        single = store.save_report("drift", {"performance_degraded": True})
        del single
        unconfirmed = consider_retrain(
            store,
            policy,
            reason="performance_degradation",
            new_rows=20,
            already_running=False,
            manual_override=False,
        )
        assert unconfirmed["status"] == "not_confirmed"
        blocked = consider_retrain(
            store,
            policy,
            reason="scheduled",
            new_rows=20,
            already_running=True,
            manual_override=False,
        )
        assert blocked["status"] == "active_run"
        cooling = consider_retrain(
            store,
            policy,
            reason="scheduled",
            new_rows=20,
            already_running=False,
            manual_override=False,
            now=datetime.now(UTC),
        )
        assert cooling["status"] == "cooldown"
        override = consider_retrain(
            store,
            policy,
            reason="scheduled",
            new_rows=20,
            already_running=False,
            manual_override=True,
            now=datetime.now(UTC),
        )
        assert override["status"] == "requested"
    finally:
        store.close()
    client = MlflowClient(tracking_uri=champion_store.uri)
    version = client.get_model_version_by_alias("retailops-demand", "champion")
    assert str(version.version) == champion_store.version


def test_rejected_candidate_and_failed_activation_recovery() -> None:
    policy = load_acceptance(ACCEPTANCE)
    rejected = evaluate_gates(
        policy,
        dataset_outcome="FAIL",
        feature_pipeline_version="phase03.1",
        feature_columns=numeric_feature_columns(),
        leakage_passed=True,
        contract_passed=True,
        serialization_passed=True,
        schema_passed=True,
        candidate_wape=9.0,
        baseline_wape=0.2,
        folds_exclude_holdout=True,
        champion_wape=0.2,
        category_wapes={},
        champion_category_wapes={},
        latency_p95_ms=10.0,
        lockfile_matches=True,
    )
    assert rejected.passed is False
    registry = MemoryRegistry()
    controller = DeploymentController(registry, ChampionCache())
    controller.activate("retailops-demand", "4")
    assert registry.champion == "4"
    with pytest.raises(ActivationError):
        controller.activate("retailops-demand", "5", force_fail=True)
    assert registry.champion == "4"
    controller.rollback("retailops-demand", "3")
    assert registry.champion == "3"
