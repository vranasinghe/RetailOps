"""Rollback drill on a real MLflow registry, through the API.

Version 1 is the approved champion. Version 2 is registered from the same logged
model, activated, and then rolled back. The drill reads the champion alias from
MLflow after each step rather than trusting the API's response.
"""

from __future__ import annotations

import time
from pathlib import Path

import mlflow
from fastapi.testclient import TestClient
from ml.tracking.registry import register_logged_model
from mlflow.tracking import MlflowClient
from sqlalchemy import text
from tests.conftest import MODEL_NAME, build_champion_store

from app.core.config import Settings
from app.db.base import Base
from app.main import create_app
from app.services.identity import create_user
from app.services.registry import _sample_frame


def _champion(uri: str) -> str:
    return str(
        MlflowClient(tracking_uri=uri).get_model_version_by_alias(MODEL_NAME, "champion").version
    )


def _second_version(uri: str, first: str) -> str:
    client = MlflowClient(tracking_uri=uri)
    existing = client.get_model_version(MODEL_NAME, first)
    previous = mlflow.get_tracking_uri()
    mlflow.set_tracking_uri(uri)
    try:
        return register_logged_model(
            model_name=MODEL_NAME,
            model_uri=str(existing.source),
            run_id=str(existing.run_id),
            artifact_sha256=str(existing.tags["artifact_sha256"]),
            lineage={"model_family": "naive", "dataset_version": "fixture"},
            validation_wape=0.4,
            category_wapes={"FOODS": 0.4},
        )
    finally:
        mlflow.set_tracking_uri(previous)


def test_activate_then_roll_back_on_a_real_registry(tmp_path: Path) -> None:
    store = build_champion_store(tmp_path / "mlflow")
    first = store.version
    second = _second_version(store.uri, first)
    assert _champion(store.uri) == first

    application = create_app(
        Settings(
            app_database_url="sqlite:///" + (tmp_path / "app.sqlite").as_posix(),
            data_root=str(tmp_path / "data"),
            pipeline_db=str(tmp_path / "runs.sqlite"),
            mlflow_tracking_uri=store.uri,
            registered_model=MODEL_NAME,
        )
    )
    Base.metadata.create_all(application.state.engine)
    database = application.state.sessions()
    try:
        create_user(database, "ada", "administrator-pass", "administrator")
    finally:
        database.close()
    client = TestClient(application)
    login = client.post(
        "/api/v1/auth/login", json={"username": "ada", "password": "administrator-pass"}
    )
    headers = {"x-csrf-token": str(login.json()["csrf_token"])}

    sample = _sample_frame()
    original = application.state.registry.load_champion(MODEL_NAME).predict(sample)
    requested = client.post(
        "/api/v1/deployments", json={"model_name": MODEL_NAME, "version": second}, headers=headers
    )
    deployment_id = str(requested.json()["id"])
    activated = client.post(f"/api/v1/deployments/{deployment_id}/activate", headers=headers)
    assert activated.json()["status"] == "active", activated.text
    assert activated.json()["previous_champion"] == first
    assert _champion(store.uri) == second
    assert application.state.champion_cache.version == second

    assert len(application.state.champion_cache.model.predict(sample)) == 1
    start = time.perf_counter()
    rolled = client.post(
        f"/api/v1/deployments/{deployment_id}/rollback", json={"version": first}, headers=headers
    )
    assert rolled.status_code == 200, rolled.text
    assert _champion(store.uri) == first
    assert application.state.champion_cache.version == first

    import numpy as np

    np.testing.assert_allclose(application.state.champion_cache.model.predict(sample), original)
    with application.state.engine.connect() as conn:
        assert (
            conn.execute(
                text(
                    "SELECT count(*) FROM audit_events WHERE actor='ada' "
                    "AND action='rollback' AND outcome='rolled_back'"
                )
            ).scalar()
            == 1
        )
    print("rollback_verified_seconds", time.perf_counter() - start)
    refused = client.post(
        f"/api/v1/deployments/{deployment_id}/rollback", json={"version": "999"}, headers=headers
    )
    assert refused.status_code == 409
    assert refused.json()["detail"]["code"] == "rollback_failed"
    assert _champion(store.uri) == first

    history = client.get("/api/v1/deployments").json()["items"]
    assert [(row["version"], row["status"]) for row in history] == [
        ("999", "failed"),
        (first, "rolled_back"),
        (second, "superseded"),
    ]
