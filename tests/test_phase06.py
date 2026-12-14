"""Phase 06 API, permission, migration, and serving tests."""

from __future__ import annotations

import time
from pathlib import Path
from typing import cast

import mlflow
import pandas as pd
from alembic.config import Config
from fastapi import FastAPI
from fastapi.testclient import TestClient
from ml.ingestion.pipeline import IngestConfig, IngestRequest, ingest
from ml.ingestion.synthetic import SYNTHETIC_LICENSE, SYNTHETIC_SOURCE, write_synthetic_fixture
from ml.serving.forecast import generate_forecast
from ml.tracking.registry import load_checked
from ml.training_gate import load_training_frame
from mlflow.tracking import MlflowClient
from sqlalchemy import create_engine, inspect
from tests.conftest import ChampionStore

from alembic import command
from app.core.config import Settings
from app.core.security import hash_password
from app.db.base import Base
from app.db.tables import ForecastJobRow, ForecastRow
from app.main import create_app
from app.services.cache import ChampionCache
from app.services.deployments import DeploymentController
from app.services.identity import create_user
from app.services.inventory import decide
from app.services.registry import ActivationError, ModelVersion

ROOT = Path(__file__).resolve().parents[1]


class EchoModel:
    def predict(self, frame: pd.DataFrame) -> pd.DataFrame:
        return pd.DataFrame({"prediction": [1.25] * len(frame)})


class MemoryRegistry:
    def __init__(self) -> None:
        self.champion = "3"
        self.promoted: list[str] = []

    def champion_version(self, model_name: str) -> str | None:
        del model_name
        return self.champion

    def list_versions(self, model_name: str) -> list[ModelVersion]:
        return [ModelVersion(model_name, self.champion, ("champion",), "run")]

    def verify_health(self, model_name: str, version: str) -> None:
        del model_name, version

    def promote(self, model_name: str, version: str) -> None:
        del model_name
        self.promoted.append(version)
        self.champion = version

    def load_champion(self, model_name: str) -> EchoModel:
        del model_name
        return EchoModel()


def _app(tmp_path: Path, registry: MemoryRegistry | None = None) -> TestClient:
    url = "sqlite:///" + (tmp_path / "app.sqlite").as_posix()
    application = create_app(
        Settings(
            app_database_url=url,
            data_root=str(tmp_path / "data"),
            pipeline_db=str(tmp_path / "runs.sqlite"),
            login_limit=5,
        ),
        registry=registry,
    )
    Base.metadata.create_all(application.state.engine)
    database = application.state.sessions()
    try:
        create_user(database, "ada", "administrator-pass", "administrator")
        create_user(database, "mia", "engineer-pass-ok", "ml_engineer")
        create_user(database, "bea", "analyst-pass-ok", "business_analyst")
        create_user(database, "vic", "viewer-pass-ok", "viewer")
    finally:
        database.close()
    return TestClient(application)


def _login(client: TestClient, username: str, password: str) -> str:
    response = client.post("/api/v1/auth/login", json={"username": username, "password": password})
    assert response.status_code == 200, response.text
    token = response.json()["csrf_token"]
    assert isinstance(token, str)
    return token


def test_passwords_are_argon2_hashes() -> None:
    stored = hash_password("not-the-hash")
    assert stored.startswith("$argon2")
    assert "not-the-hash" not in stored


def test_login_rate_limit_and_csrf(tmp_path: Path) -> None:
    client = _app(tmp_path)
    for _ in range(5):
        denied = client.post(
            "/api/v1/auth/login",
            json={"username": "ada", "password": "wrong-password"},
        )
        assert denied.status_code == 401
    limited = client.post(
        "/api/v1/auth/login",
        json={"username": "ada", "password": "administrator-pass"},
    )
    assert limited.status_code == 429
    assert limited.json()["detail"]["code"] == "rate_limited"
    root = tmp_path / "csrf"
    root.mkdir()
    fresh = _app(root)
    token = _login(fresh, "ada", "administrator-pass")
    missing = fresh.post(
        "/api/v1/users",
        json={"username": "new-user", "password": "long-enough", "role": "viewer"},
    )
    assert missing.status_code == 403
    assert missing.json()["detail"]["code"] == "csrf_rejected"
    created = fresh.post(
        "/api/v1/users",
        json={"username": "new-user", "password": "long-enough", "role": "viewer"},
        headers={"x-csrf-token": token},
    )
    assert created.status_code == 201


def test_each_role_has_one_allowed_and_one_denied_call(tmp_path: Path) -> None:
    client = _app(tmp_path)
    _login(client, "ada", "administrator-pass")
    assert client.get("/api/v1/users").status_code == 200
    denied_admin = client.post(
        "/api/v1/users",
        json={"username": "other", "password": "long-enough", "role": "viewer"},
    )
    assert denied_admin.status_code == 403
    client.cookies.clear()
    _login(client, "vic", "viewer-pass-ok")
    assert client.get("/api/v1/users").status_code == 403
    assert client.get("/api/v1/monitoring/summary").status_code == 200
    assert client.get("/api/v1/forecasts/missing/export").status_code == 403
    client.cookies.clear()
    analyst = _login(client, "bea", "analyst-pass-ok")
    assert client.get("/api/v1/monitoring/summary").status_code == 200
    denied_analyst = client.post(
        "/api/v1/pipelines/runs",
        json={"flow_name": "p08-retraining", "idempotency_key": "k", "parameters": {}},
        headers={"x-csrf-token": analyst},
    )
    assert denied_analyst.status_code == 403
    client.cookies.clear()
    engineer = _login(client, "mia", "engineer-pass-ok")
    allowed_engineer = client.post(
        "/api/v1/pipelines/runs",
        json={"flow_name": "p08-retraining", "idempotency_key": "k2", "parameters": {}},
        headers={"x-csrf-token": engineer},
    )
    denied_engineer = client.post(
        "/api/v1/deployments/missing/activate",
        headers={"x-csrf-token": engineer},
    )
    assert allowed_engineer.status_code == 202
    assert denied_engineer.status_code == 403


def test_forecast_job_records_champion_version_and_origin(tmp_path: Path) -> None:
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
            config=IngestConfig(),
        )
    )
    client = _app(tmp_path, MemoryRegistry())
    token = _login(client, "bea", "analyst-pass-ok")
    created = client.post(
        "/api/v1/forecasts",
        json={"dataset_version": report.dataset_version, "origin": "2011-04-23", "horizons": [7]},
        headers={"x-csrf-token": token},
    )
    assert created.status_code == 202, created.text
    job_id = created.json()["id"]
    payload: dict[str, object] = {}
    for _ in range(80):
        payload = client.get(f"/api/v1/forecasts/{job_id}").json()
        if payload["status"] in {"completed", "failed"}:
            break
        time.sleep(0.05)
    assert payload["status"] == "completed", payload
    rows = payload["rows"]
    assert isinstance(rows, list) and rows
    assert rows[0]["model_version"] == "3"
    assert rows[0]["origin_date"] == "2011-04-23"
    assert rows[0]["dataset_version"] == report.dataset_version


def test_inventory_without_on_hand_is_insufficient(tmp_path: Path) -> None:
    missing = decide(
        item_id="FOODS_001",
        store_id="CA_1",
        on_hand=None,
        lead_time_days=7,
        safety_stock=2,
        source="synthetic",
        daily_demand=4,
    )
    assert missing.status == "insufficient_data"
    assert missing.source == "synthetic"
    client = _app(tmp_path)
    token = _login(client, "mia", "engineer-pass-ok")
    created = client.post(
        "/api/v1/inventory",
        json={
            "item_id": "FOODS_001",
            "store_id": "CA_1",
            "on_hand": None,
            "lead_time_days": 7,
            "safety_stock": 2,
            "source": "synthetic",
            "as_of": "2011-04-30",
        },
        headers={"x-csrf-token": token},
    )
    assert created.status_code == 201
    body = client.get("/api/v1/inventory/FOODS_001/CA_1").json()
    assert body["status"] == "insufficient_data"
    assert body["source"] == "synthetic"
    assert body["order_quantity"] is None


def _seed_job(
    client: TestClient,
    job_id: str,
    *,
    created_at: str,
    status: str,
    predictions: list[float],
) -> None:
    """Store one forecast job with a row per horizon for FOODS_001 at CA_1."""
    database = cast(FastAPI, client.app).state.sessions()
    try:
        database.add(
            ForecastJobRow(
                id=job_id,
                status=status,
                dataset_version="v",
                origin="2011-04-01",
                horizons="7,14,28",
                model_name="retailops-demand",
                model_version="3",
                feature_pipeline_version="x",
                error=None,
                created_at=created_at,
                finished_at=created_at,
            )
        )
        database.flush()
        for index, (horizon, value) in enumerate(zip((7, 14, 28), predictions, strict=True)):
            database.add(
                ForecastRow(
                    id=f"{job_id}{index}",
                    job_id=job_id,
                    item_id="FOODS_001",
                    store_id="CA_1",
                    origin_date="2011-04-01",
                    target_date=f"2011-04-{1 + horizon:02d}",
                    horizon=horizon,
                    prediction=value,
                    model_version="3",
                    dataset_version="v",
                    feature_pipeline_version="x",
                )
            )
        database.commit()
    finally:
        database.close()


def test_reorder_covers_daily_demand_over_the_lead_time() -> None:
    decision = decide(
        item_id="FOODS_001",
        store_id="CA_1",
        on_hand=20,
        lead_time_days=7,
        safety_stock=5,
        source="recorded",
        daily_demand=10,
    )
    assert decision.status == "ok"
    assert decision.order_quantity == 55


def test_inventory_uses_only_the_latest_completed_forecast(tmp_path: Path) -> None:
    client = _app(tmp_path)
    token = _login(client, "mia", "engineer-pass-ok")
    created = client.post(
        "/api/v1/inventory",
        json={
            "item_id": "FOODS_001",
            "store_id": "CA_1",
            "on_hand": 20,
            "lead_time_days": 7,
            "safety_stock": 5,
            "source": "recorded",
            "as_of": "2011-04-01",
        },
        headers={"x-csrf-token": token},
    )
    assert created.status_code == 201
    _seed_job(
        client, "older", created_at="2026-01-01T00:00:00", status="completed", predictions=[2, 2, 2]
    )
    _seed_job(
        client,
        "newer",
        created_at="2026-01-02T00:00:00",
        status="completed",
        predictions=[9, 10, 11],
    )
    _seed_job(
        client,
        "broken",
        created_at="2026-01-03T00:00:00",
        status="failed",
        predictions=[100, 100, 100],
    )
    body = client.get("/api/v1/inventory/FOODS_001/CA_1").json()
    assert body["status"] == "ok"
    assert body["order_quantity"] == 55


def test_inventory_without_a_position_row_is_insufficient(tmp_path: Path) -> None:
    client = _app(tmp_path)
    _login(client, "vic", "viewer-pass-ok")
    response = client.get("/api/v1/inventory/missing-item/missing-store")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "insufficient_data"
    assert body["source"] == "missing"
    assert body["order_quantity"] is None


def test_pipeline_store_routes_require_a_session(tmp_path: Path) -> None:
    client = _app(tmp_path)
    assert client.get("/pipelines/runs").status_code == 401
    assert client.get("/pipelines/runs/missing/logs").status_code == 401
    _login(client, "vic", "viewer-pass-ok")
    assert client.get("/pipelines/runs").status_code == 200


def test_viewer_cannot_queue_a_forecast(tmp_path: Path) -> None:
    client = _app(tmp_path)
    token = _login(client, "vic", "viewer-pass-ok")
    denied = client.post(
        "/api/v1/forecasts",
        json={"dataset_version": "none", "origin": "2011-04-23", "horizons": [7]},
        headers={"x-csrf-token": token},
    )
    assert denied.status_code == 403
    assert denied.json()["detail"]["code"] == "forbidden"


def test_forecast_export_includes_the_target_date(tmp_path: Path) -> None:
    client = _app(tmp_path)
    _seed_job(
        client, "job", created_at="2026-01-01T00:00:00", status="completed", predictions=[1, 2, 3]
    )
    _login(client, "bea", "analyst-pass-ok")
    exported = client.get("/api/v1/forecasts/job/export")
    assert exported.status_code == 200
    lines = exported.text.strip().splitlines()
    assert "target_date" in lines[0].split(",")
    assert any("2011-04-08" in line for line in lines[1:])


def test_failed_activation_restores_the_previous_champion() -> None:
    registry = MemoryRegistry()
    controller = DeploymentController(registry, ChampionCache())
    controller.activate("retailops-demand", "4")
    assert registry.champion == "4"
    try:
        controller.activate("retailops-demand", "5", force_fail=True)
    except ActivationError:
        restored = True
    else:
        restored = False
    assert restored
    assert registry.champion == "4"
    controller.rollback("retailops-demand", "3")
    assert registry.champion == "3"


def test_openapi_lists_implemented_routes(tmp_path: Path) -> None:
    document = _app(tmp_path).get("/openapi.json")
    assert document.status_code == 200
    paths = set(document.json()["paths"])
    expected = {
        "/health/live",
        "/health/ready",
        "/api/v1/auth/login",
        "/api/v1/datasets",
        "/api/v1/experiments",
        "/api/v1/models",
        "/api/v1/pipelines/runs",
        "/api/v1/forecasts",
        "/api/v1/inventory/{item_id}/{store_id}",
        "/api/v1/deployments",
        "/api/v1/monitoring/summary",
    }
    assert expected <= paths


def test_migrations_upgrade_an_empty_database_and_an_existing_revision(tmp_path: Path) -> None:
    empty = "sqlite:///" + (tmp_path / "empty.sqlite").as_posix()
    _upgrade(empty, "head")
    engine = create_engine(empty)
    assert "users" in inspect(engine).get_table_names()
    names = [index["name"] for index in inspect(engine).get_indexes("forecast_rows")]
    assert "ix_forecast_rows_job" in names
    existing = "sqlite:///" + (tmp_path / "existing.sqlite").as_posix()
    _upgrade(existing, "0001")
    midway = create_engine(existing)
    assert "users" in inspect(midway).get_table_names()
    midway_names = [index["name"] for index in inspect(midway).get_indexes("forecast_rows")]
    assert "ix_forecast_rows_job" not in midway_names
    _upgrade(existing, "head")
    finished = create_engine(existing)
    finished_names = [index["name"] for index in inspect(finished).get_indexes("forecast_rows")]
    assert "ix_forecast_rows_job" in finished_names


def test_real_champion_scores_one_origin_without_moving_the_alias(
    tmp_path: Path, champion_store: ChampionStore
) -> None:
    fixture = write_synthetic_fixture(tmp_path / "raw")
    report = ingest(
        IngestRequest(
            data_root=tmp_path,
            profile="smoke",
            sales=fixture["sales"].relative_to(tmp_path),
            calendar=fixture["calendar"].relative_to(tmp_path),
            prices=fixture["prices"].relative_to(tmp_path),
            source=SYNTHETIC_SOURCE,
            license_note=SYNTHETIC_LICENSE,
        )
    )
    uri = champion_store.uri
    previous = mlflow.get_tracking_uri()
    mlflow.set_tracking_uri(uri)
    try:
        before = MlflowClient(tracking_uri=uri).get_model_version_by_alias(
            "retailops-demand", "champion"
        )
        model = load_checked("retailops-demand", "champion")
        history = load_training_frame(tmp_path, report)
        rows = generate_forecast(history, "2011-04-23", [7], model)
        after = MlflowClient(tracking_uri=uri).get_model_version_by_alias(
            "retailops-demand", "champion"
        )
    finally:
        mlflow.set_tracking_uri(previous)
    assert str(before.version) == str(after.version) == champion_store.version
    assert rows[0]["origin_date"] == "2011-04-23"
    assert isinstance(rows[0]["prediction"], float)


def test_auth_me_reads_the_session(tmp_path: Path) -> None:
    client = _app(tmp_path)
    _login(client, "bea", "analyst-pass-ok")
    me = client.get("/api/v1/auth/me")
    assert me.status_code == 200
    assert me.json() == {"username": "bea", "role": "business_analyst"}
    bare = TestClient(client.app)
    assert bare.get("/api/v1/auth/me").status_code == 401


def _upgrade(url: str, revision: str) -> None:
    config = Config(str(ROOT / "alembic.ini"))
    config.set_main_option("sqlalchemy.url", url)
    command.upgrade(config, revision)
