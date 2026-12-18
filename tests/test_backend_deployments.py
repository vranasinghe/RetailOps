"""Deployment history, recorded rollbacks, and API-started pipeline runs."""

from __future__ import annotations

import time
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient
from ml.ingestion.pipeline import IngestRequest, ingest
from ml.ingestion.synthetic import SYNTHETIC_LICENSE, SYNTHETIC_SOURCE, write_synthetic_fixture
from pipelines.store import PipelineStore

from app.core.config import Settings
from app.db.base import Base
from app.main import create_app
from app.services.identity import create_user
from app.services.orchestration import (
    LocalProcessOrchestration,
    PipelineRefused,
    RecordingOrchestration,
)
from app.services.registry import ActivationError, ModelVersion

ROOT = Path(__file__).resolve().parents[1]
VERSION_ID = "0123456789abcdef"


class EchoModel:
    def predict(self, frame: Any) -> Any:
        import pandas as pd

        return pd.DataFrame({"prediction": [1.0] * len(frame)})


class MemoryRegistry:
    """Champion alias in memory. Versions in `broken` fail the health check."""

    def __init__(self, champion: str = "3", broken: tuple[str, ...] = ()) -> None:
        self.champion: str | None = champion
        self.broken = set(broken)

    def champion_version(self, model_name: str) -> str | None:
        del model_name
        return self.champion

    def list_versions(self, model_name: str) -> list[ModelVersion]:
        return [ModelVersion(model_name, str(self.champion), ("champion",), "run")]

    def verify_health(self, model_name: str, version: str) -> None:
        del model_name
        if version in self.broken:
            raise ActivationError(f"version {version} failed its health prediction")

    def promote(self, model_name: str, version: str) -> None:
        del model_name
        self.champion = version

    def load_champion(self, model_name: str) -> EchoModel:
        del model_name
        return EchoModel()


class FakeSpawner:
    """Records the argument lists instead of starting processes."""

    def __init__(self) -> None:
        self.calls: list[list[str]] = []

    def __call__(self, argv: list[str], log_path: Path) -> int:
        log_path.parent.mkdir(parents=True, exist_ok=True)
        self.calls.append(list(argv))
        return 4242


def _settings(tmp_path: Path, **overrides: Any) -> Settings:
    values: dict[str, Any] = {
        "app_database_url": "sqlite:///" + (tmp_path / "app.sqlite").as_posix(),
        "data_root": str(tmp_path / "data"),
        "pipeline_db": str(tmp_path / "runs.sqlite"),
        "login_limit": 50,
    }
    values.update(overrides)
    return Settings(**values)


def _client(
    tmp_path: Path,
    *,
    registry: MemoryRegistry | None = None,
    orchestration: object | None = None,
    **overrides: Any,
) -> TestClient:
    application = create_app(
        _settings(tmp_path, **overrides),
        registry=registry or MemoryRegistry(),
        orchestration=orchestration,
    )
    Base.metadata.create_all(application.state.engine)
    database = application.state.sessions()
    try:
        create_user(database, "ada", "administrator-pass", "administrator")
        create_user(database, "mia", "engineer-pass-ok", "ml_engineer")
        create_user(database, "vic", "viewer-pass-ok", "viewer")
    finally:
        database.close()
    return TestClient(application)


def _login(client: TestClient, username: str, password: str) -> dict[str, str]:
    client.cookies.clear()
    response = client.post("/api/v1/auth/login", json={"username": username, "password": password})
    assert response.status_code == 200, response.text
    return {"x-csrf-token": str(response.json()["csrf_token"])}


def _deploy(client: TestClient, headers: dict[str, str], version: str) -> str:
    requested = client.post("/api/v1/deployments", json={"version": version}, headers=headers)
    assert requested.status_code == 202, requested.text
    deployment_id = str(requested.json()["id"])
    activated = client.post(f"/api/v1/deployments/{deployment_id}/activate", headers=headers)
    assert activated.status_code == 200, activated.text
    return deployment_id


# Deployment history


def test_deployment_history_lists_newest_first_for_every_reader(tmp_path: Path) -> None:
    client = _client(tmp_path)
    admin = _login(client, "ada", "administrator-pass")
    first = _deploy(client, admin, "4")
    second = _deploy(client, admin, "5")
    _login(client, "vic", "viewer-pass-ok")
    listed = client.get("/api/v1/deployments")
    assert listed.status_code == 200
    body = listed.json()
    assert body["total"] == 2
    assert [item["id"] for item in body["items"]] == [second, first]
    newest = body["items"][0]
    assert newest["version"] == "5"
    assert newest["previous_champion"] == "4"
    assert newest["status"] == "active"
    assert newest["requested_by"] == "ada"
    assert newest["decided_by"] == "ada"
    paged = client.get("/api/v1/deployments", params={"limit": 1, "offset": 1}).json()
    assert [item["id"] for item in paged["items"]] == [first]
    detail = client.get(f"/api/v1/deployments/{first}")
    assert detail.status_code == 200
    assert detail.json()["version"] == "4"
    missing = client.get("/api/v1/deployments/missing")
    assert missing.status_code == 404
    assert missing.json()["detail"]["code"] == "not_found"


def test_deployment_history_filters_by_status_and_model(tmp_path: Path) -> None:
    client = _client(tmp_path)
    admin = _login(client, "ada", "administrator-pass")
    _deploy(client, admin, "4")
    client.post("/api/v1/deployments", json={"version": "6"}, headers=admin)
    requested = client.get("/api/v1/deployments", params={"status": "requested"}).json()
    assert [item["version"] for item in requested["items"]] == ["6"]
    other = client.get("/api/v1/deployments", params={"model_name": "other-model"}).json()
    assert other["total"] == 0


def test_deployment_history_needs_a_session(tmp_path: Path) -> None:
    client = _client(tmp_path)
    assert client.get("/api/v1/deployments").status_code == 401


# Rollback


def test_rollback_is_recorded_as_its_own_deployment(tmp_path: Path) -> None:
    registry = MemoryRegistry(champion="3")
    client = _client(tmp_path, registry=registry)
    admin = _login(client, "ada", "administrator-pass")
    original = _deploy(client, admin, "4")
    rolled = client.post(
        f"/api/v1/deployments/{original}/rollback", json={"version": "3"}, headers=admin
    )
    assert rolled.status_code == 200, rolled.text
    body = rolled.json()
    assert body["status"] == "rolled_back"
    assert body["version"] == "3"
    assert body["previous_champion"] == "4"
    assert body["id"] != original
    assert registry.champion == "3"

    # The deployment that was rolled back keeps its own version and decision.
    kept = client.get(f"/api/v1/deployments/{original}").json()
    assert kept["version"] == "4"
    assert kept["status"] == "superseded"
    record = client.get(f"/api/v1/deployments/{body['id']}").json()
    assert record["rollback_of"] == original
    assert record["decided_by"] == "ada"
    assert client.get("/api/v1/deployments").json()["total"] == 2


def test_a_rollback_that_fails_its_health_check_leaves_the_champion(tmp_path: Path) -> None:
    registry = MemoryRegistry(champion="3", broken=("2",))
    client = _client(tmp_path, registry=registry)
    admin = _login(client, "ada", "administrator-pass")
    original = _deploy(client, admin, "4")
    refused = client.post(
        f"/api/v1/deployments/{original}/rollback", json={"version": "2"}, headers=admin
    )
    assert refused.status_code == 409
    assert refused.json()["detail"]["code"] == "rollback_failed"
    assert "health" in refused.json()["detail"]["detail"]
    assert registry.champion == "4"
    assert client.get(f"/api/v1/deployments/{original}").json()["status"] == "active"
    failed = client.get("/api/v1/deployments", params={"status": "failed"}).json()["items"]
    assert [item["version"] for item in failed] == ["2"]
    assert failed[0]["rollback_of"] == original


def test_rolling_back_to_the_current_champion_is_refused(tmp_path: Path) -> None:
    client = _client(tmp_path, registry=MemoryRegistry(champion="3"))
    admin = _login(client, "ada", "administrator-pass")
    original = _deploy(client, admin, "4")
    refused = client.post(
        f"/api/v1/deployments/{original}/rollback", json={"version": "4"}, headers=admin
    )
    assert refused.status_code == 409
    assert refused.json()["detail"]["code"] == "already_champion"


def test_rollback_of_a_missing_deployment_is_404(tmp_path: Path) -> None:
    client = _client(tmp_path)
    admin = _login(client, "ada", "administrator-pass")
    missing = client.post(
        "/api/v1/deployments/missing/rollback", json={"version": "3"}, headers=admin
    )
    assert missing.status_code == 404


# Pipeline launcher


def _launcher(tmp_path: Path, spawner: FakeSpawner, **overrides: Any) -> LocalProcessOrchestration:
    return LocalProcessOrchestration(_settings(tmp_path, **overrides), spawn=spawner)


def test_the_launcher_builds_a_fixed_argument_list(tmp_path: Path) -> None:
    spawner = FakeSpawner()
    launcher = _launcher(tmp_path, spawner, mlflow_tracking_uri="sqlite:///t.sqlite")
    accepted = launcher.accept(
        "p07-monitoring",
        "monitor-1",
        {"dataset_version": VERSION_ID, "window_end": "2011-04-30"},
    )
    assert accepted["status"] == "started"
    assert accepted["pid"] == "4242"
    argv = spawner.calls[0]
    assert argv[1:4] == ["-m", "pipelines.cli", "--database"]
    assert argv[4] == str(tmp_path / "runs.sqlite")
    assert argv[5:] == [
        "monitor",
        "--data-root",
        str(tmp_path / "data"),
        "--dataset-version",
        VERSION_ID,
        "--key",
        "monitor-1",
        "--window-end",
        "2011-04-30",
    ]
    retrain = launcher.command("p08-retraining", "r-1", {"dataset_version": VERSION_ID})
    assert retrain[retrain.index("--request-id") + 1] == "r-1"
    assert retrain[retrain.index("--tracking-uri") + 1] == "sqlite:///t.sqlite"


@pytest.mark.parametrize(
    ("flow", "key", "parameters", "code"),
    [
        ("p01-ingestion", "k", {"dataset_version": VERSION_ID}, "unknown_flow"),
        ("p09-deployment", "k", {}, "unknown_flow"),
        ("p02-validation", "k", {}, "invalid_parameter"),
        ("p02-validation", "k", {"dataset_version": "../../etc"}, "invalid_parameter"),
        (
            "p07-monitoring",
            "k",
            {"dataset_version": VERSION_ID, "window_end": "soon"},
            "invalid_parameter",
        ),
        (
            "p02-validation",
            "k",
            {"dataset_version": VERSION_ID, "data_root": "/"},
            "invalid_parameter",
        ),
        ("p02-validation", "../k", {"dataset_version": VERSION_ID}, "invalid_parameter"),
    ],
)
def test_the_launcher_refuses_unknown_flows_and_parameters(
    tmp_path: Path, flow: str, key: str, parameters: dict[str, str], code: str
) -> None:
    spawner = FakeSpawner()
    with pytest.raises(PipelineRefused) as refused:
        _launcher(tmp_path, spawner).accept(flow, key, parameters)
    assert refused.value.code == code
    assert spawner.calls == []


def test_retraining_needs_a_tracking_store(tmp_path: Path) -> None:
    with pytest.raises(PipelineRefused) as refused:
        _launcher(tmp_path, FakeSpawner()).accept(
            "p08-retraining", "r", {"dataset_version": VERSION_ID}
        )
    assert refused.value.code == "not_configured"


def test_the_api_starts_a_run_once_per_key(tmp_path: Path) -> None:
    spawner = FakeSpawner()
    client = _client(tmp_path, orchestration=_launcher(tmp_path, spawner))
    engineer = _login(client, "mia", "engineer-pass-ok")
    body = {
        "flow_name": "p02-validation",
        "idempotency_key": "validate-1",
        "parameters": {"dataset_version": VERSION_ID},
    }
    first = client.post("/api/v1/pipelines/runs", json=body, headers=engineer)
    second = client.post("/api/v1/pipelines/runs", json=body, headers=engineer)
    assert first.status_code == 202, first.text
    assert first.json()["status"] == "started"
    assert second.status_code == 202
    assert second.json()["id"] == first.json()["id"]
    assert second.json()["status"] == "duplicate"
    assert len(spawner.calls) == 1

    bad = client.post(
        "/api/v1/pipelines/runs",
        json={**body, "idempotency_key": "validate-2", "parameters": {}},
        headers=engineer,
    )
    assert bad.status_code == 422
    assert bad.json()["detail"]["code"] == "invalid_parameter"

    listed = client.get("/api/v1/pipelines/runs").json()
    assert listed["total"] == 1
    item = listed["items"][0]
    assert item["flow_name"] == "p02-validation"
    assert item["request_status"] == "started"
    assert item["run_status"] is None  # the fake spawner started nothing


def test_the_run_list_reads_the_pipeline_store(tmp_path: Path) -> None:
    spawner = FakeSpawner()
    client = _client(tmp_path, orchestration=_launcher(tmp_path, spawner))
    engineer = _login(client, "mia", "engineer-pass-ok")
    client.post(
        "/api/v1/pipelines/runs",
        json={
            "flow_name": "p02-validation",
            "idempotency_key": "validate-1",
            "parameters": {"dataset_version": VERSION_ID},
        },
        headers=engineer,
    )
    store = PipelineStore(tmp_path / "runs.sqlite")
    try:
        row, _ = store.begin("p02-validation", "validate-1", 1, single_flight=False)
        store.complete(row.id, "prefect-1", "artifact", "{}")
    finally:
        store.close()
    item = client.get("/api/v1/pipelines/runs").json()["items"][0]
    assert item["run_status"] == "completed"
    assert item["pipeline_run_id"] == row.id


def test_recording_mode_still_records_without_starting(tmp_path: Path) -> None:
    client = _client(tmp_path, orchestration=RecordingOrchestration(configured=False))
    engineer = _login(client, "mia", "engineer-pass-ok")
    recorded = client.post(
        "/api/v1/pipelines/runs",
        json={"flow_name": "p08-retraining", "idempotency_key": "r", "parameters": {}},
        headers=engineer,
    )
    assert recorded.status_code == 202
    assert recorded.json()["status"] == "recorded"


def test_settings_choose_the_local_launcher(tmp_path: Path) -> None:
    client = _client(tmp_path, pipeline_runner="local")
    assert isinstance(client.app.state.orchestration, LocalProcessOrchestration)  # type: ignore[attr-defined]
    (tmp_path / "default").mkdir()
    default = _client(tmp_path / "default")
    assert isinstance(default.app.state.orchestration, RecordingOrchestration)  # type: ignore[attr-defined]


def test_a_launched_validation_flow_completes(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The real launcher starts `pipelines.cli` and the flow writes its run row."""
    # Keep the child process independent of local Prefect profiles and databases.
    monkeypatch.setenv("PREFECT_HOME", str(tmp_path / "prefect-home"))
    monkeypatch.setenv("PREFECT_SERVER_ANALYTICS_ENABLED", "false")
    for key in (
        "PREFECT_API_URL",
        "PREFECT_API_DATABASE_CONNECTION_URL",
        "PREFECT_SERVER_DATABASE_CONNECTION_URL",
    ):
        monkeypatch.delenv(key, raising=False)
    data_root = tmp_path / "data"
    fixture = write_synthetic_fixture(data_root / "raw")
    report = ingest(
        IngestRequest(
            data_root=data_root,
            profile="smoke",
            sales=fixture["sales"].relative_to(data_root),
            calendar=fixture["calendar"].relative_to(data_root),
            prices=fixture["prices"].relative_to(data_root),
            source=SYNTHETIC_SOURCE,
            license_note=SYNTHETIC_LICENSE,
        )
    )
    launcher = LocalProcessOrchestration(_settings(tmp_path), working_dir=ROOT)
    accepted = launcher.accept(
        "p02-validation", "validate-live", {"dataset_version": report.dataset_version}
    )
    assert accepted["status"] == "started"
    deadline = time.monotonic() + 180
    status = None
    while time.monotonic() < deadline:
        if (tmp_path / "runs.sqlite").exists():
            store = PipelineStore(tmp_path / "runs.sqlite")
            try:
                row = store.get_by_key("p02-validation", "validate-live")
            finally:
                store.close()
            status = None if row is None else row.status
            if status in {"completed", "failed"}:
                break
        time.sleep(1)
    log = Path(str(accepted["log_path"]))
    assert status == "completed", log.read_text(encoding="utf-8", errors="replace")[-2000:]


def test_the_migration_adds_the_rollback_column_to_an_existing_database(tmp_path: Path) -> None:
    from alembic.config import Config
    from sqlalchemy import create_engine, inspect, text

    from alembic import command

    url = "sqlite:///" + (tmp_path / "existing.sqlite").as_posix()
    config = Config(str(ROOT / "alembic.ini"))
    config.set_main_option("sqlalchemy.url", url)
    command.upgrade(config, "0002")
    # Revision 0001 builds from today's models. Remove what this change added so the
    # database looks like one created before it.
    engine = create_engine(url)
    with engine.begin() as connection:
        connection.execute(text("DROP INDEX IF EXISTS ix_pipeline_requests_flow_key"))
        connection.execute(text("ALTER TABLE deployments DROP COLUMN rollback_of"))
    engine.dispose()
    command.upgrade(config, "head")
    inspector = inspect(create_engine(url))
    assert "rollback_of" in {column["name"] for column in inspector.get_columns("deployments")}
    indexes = {index["name"] for index in inspector.get_indexes("pipeline_requests")}
    assert "ix_pipeline_requests_flow_key" in indexes
    command.downgrade(config, "0002")
    reverted = inspect(create_engine(url))
    assert "rollback_of" not in {column["name"] for column in reverted.get_columns("deployments")}


def test_a_new_database_upgrades_to_head(tmp_path: Path) -> None:
    from alembic.config import Config
    from sqlalchemy import create_engine, inspect

    from alembic import command

    url = "sqlite:///" + (tmp_path / "new.sqlite").as_posix()
    config = Config(str(ROOT / "alembic.ini"))
    config.set_main_option("sqlalchemy.url", url)
    command.upgrade(config, "head")
    columns = {column["name"] for column in inspect(create_engine(url)).get_columns("deployments")}
    assert "rollback_of" in columns
