"""Successful, failed, retried, and guarded Prefect executions."""

from __future__ import annotations

import json
import os
import subprocess
import sys
import threading
import time
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import mlflow
import pytest
import yaml
from fastapi.testclient import TestClient
from ml.ingestion.catalog import DatasetCatalog
from ml.ingestion.synthetic import SYNTHETIC_LICENSE, SYNTHETIC_SOURCE, write_synthetic_fixture
from ml.tracking.approvals import ApprovalStore
from ml.tracking.registry import load_checked
from mlflow.tracking import MlflowClient
from pipelines.flows import (
    deployment_flow,
    evaluation_flow,
    features_flow,
    forecast_flow,
    ingestion_flow,
    monitoring_flow,
    retraining_flow,
    training_flow,
    validation_flow,
)
from pipelines.runner import execute
from pipelines.store import PipelineRun, PipelineStore
from pipelines.tasks import transient_probe
from prefect.logging.configuration import setup_logging
from prefect.logging.handlers import APILogWorker
from prefect.settings import PREFECT_API_URL
from prefect.testing.utilities import prefect_test_harness
from tests.conftest import ChampionStore, build_champion_store

from app.core.config import Settings
from app.db.base import Base
from app.main import create_app
from app.services.identity import create_user

ROOT = Path(__file__).resolve().parents[1]
POLICY = ROOT / "configs" / "registry" / "acceptance.yaml"


@pytest.fixture(scope="module")
def prefect_server() -> Iterator[None]:
    with prefect_test_harness(server_startup_timeout=90):
        yield


def _tiny_config(path: Path) -> None:
    path.write_text(
        yaml.safe_dump(
            {
                "n_folds": 1,
                "horizons": [7],
                "min_history_days": 28,
                "seasonal_period": 7,
                "probe": {"n_folds": 1, "horizons": [7], "n_estimators": 2},
                "lightgbm": {
                    "n_estimators": 2,
                    "learning_rate": 0.08,
                    "num_leaves": 7,
                    "min_child_samples": 5,
                    "feature_fraction": 0.9,
                    "bagging_fraction": 0.9,
                    "bagging_freq": 1,
                    "n_jobs": 1,
                    "random_state": 42,
                    "verbosity": -1,
                    "force_col_wise": True,
                    "deterministic": True,
                },
                "xgboost": {
                    "n_estimators": 2,
                    "learning_rate": 0.08,
                    "max_depth": 2,
                    "subsample": 0.9,
                    "colsample_bytree": 0.9,
                    "min_child_weight": 1,
                    "n_jobs": 1,
                    "random_state": 42,
                    "tree_method": "hist",
                    "verbosity": 0,
                },
            }
        ),
        encoding="utf-8",
    )


def _ingest(tmp_path: Path, store: PipelineStore, prefect_server: object) -> str:
    del prefect_server
    root = tmp_path / "data"
    fixture = write_synthetic_fixture(root / "raw" / "synthetic")
    first = execute(
        ingestion_flow,
        store,
        "synthetic-smoke",
        data_root=str(root),
        profile="smoke",
        sales=str(fixture["sales"]),
        calendar=str(fixture["calendar"]),
        prices=str(fixture["prices"]),
        source=SYNTHETIC_SOURCE,
        license_note=SYNTHETIC_LICENSE,
    )
    assert first.status == "completed", first.failure_reason
    assert first.prefect_flow_run_id
    assert first.result_json is not None
    version = str(json.loads(first.result_json)["dataset_version"])
    second = execute(
        ingestion_flow,
        store,
        "synthetic-smoke",
        data_root=str(root),
        profile="smoke",
        sales=str(fixture["sales"]),
        calendar=str(fixture["calendar"]),
        prices=str(fixture["prices"]),
        source=SYNTHETIC_SOURCE,
        license_note=SYNTHETIC_LICENSE,
    )
    assert second.reused is True
    assert second.id == first.id
    catalog = DatasetCatalog(root / "catalog" / "datasets.sqlite")
    try:
        assert catalog.count() == 1
    finally:
        catalog.close()
    return version


def test_successful_ingestion_features_training_and_evaluation(
    tmp_path: Path, prefect_server: object
) -> None:
    store = PipelineStore(tmp_path / "runs.sqlite")
    try:
        version = _ingest(tmp_path, store, prefect_server)
        root = tmp_path / "data"
        validated = execute(
            validation_flow,
            store,
            f"validate-{version}",
            data_root=str(root),
            dataset_version=version,
        )
        featured = execute(
            features_flow,
            store,
            f"features-{version}",
            data_root=str(root),
            dataset_version=version,
        )
        config = tmp_path / "model.yaml"
        _tiny_config(config)
        trained = execute(
            training_flow,
            store,
            f"train-{version}",
            data_root=str(root),
            dataset_version=version,
            config_path=str(config),
            output_dir=str(tmp_path / "model"),
        )
        assert validated.status == "completed", validated.failure_reason
        assert featured.status == "completed", featured.failure_reason
        assert featured.result_json is not None
        assert json.loads(featured.result_json)["row_count"] > 0
        assert trained.status == "completed", trained.failure_reason
        assert trained.result_json is not None
        trained_body = json.loads(trained.result_json)
        assert trained_body["approval"] == "not_requested"
        repeated = execute(
            training_flow,
            store,
            f"train-{version}",
            data_root=str(root),
            dataset_version=version,
            config_path=str(config),
            output_dir=str(tmp_path / "model-repeat"),
        )
        assert repeated.reused is True
        assert repeated.id == trained.id
        assert not (tmp_path / "model-repeat").exists()
        evaluated = execute(
            evaluation_flow,
            store,
            f"evaluate-{version}",
            data_root=str(root),
            metrics_path=str(tmp_path / "model" / "metrics.json"),
            policy_path=str(POLICY),
        )
        assert evaluated.status == "completed", evaluated.failure_reason
        assert evaluated.result_json is not None
        assert json.loads(evaluated.result_json)["champion_moved"] is False
    finally:
        store.close()


def test_invalid_dataset_does_not_train(tmp_path: Path, prefect_server: object) -> None:
    del prefect_server
    store = PipelineStore(tmp_path / "runs.sqlite")
    try:
        version = _ingest(tmp_path, store, None)
        catalog = DatasetCatalog(tmp_path / "data" / "catalog" / "datasets.sqlite")
        try:
            report = catalog.get_by_version(version)
            assert report is not None
            report.dataset_version = "rejected-version"
            report.idempotency_key = "rejected-key"
            report.outcome = "FAIL"
            report.training_allowed = False
            catalog.insert(report)
        finally:
            catalog.close()
        failed = execute(
            training_flow,
            store,
            "train-rejected",
            data_root=str(tmp_path / "data"),
            dataset_version="rejected-version",
            config_path=str(POLICY),
            output_dir=str(tmp_path / "should-not-exist"),
        )
        assert failed.status == "failed"
        assert failed.failure_reason
        assert "DatasetRejected" in failed.failure_reason or "FAIL" in failed.failure_reason
        assert failed.prefect_flow_run_id
        assert not (tmp_path / "should-not-exist").exists()
        again = execute(
            training_flow,
            store,
            "train-rejected",
            data_root=str(tmp_path / "data"),
            dataset_version="rejected-version",
            config_path=str(POLICY),
            output_dir=str(tmp_path / "should-not-exist"),
        )
        assert again.reused is True
        assert again.id == failed.id
    finally:
        store.close()


def test_task_retries_then_succeeds(tmp_path: Path, prefect_server: object) -> None:
    del prefect_server
    path = tmp_path / "attempts.txt"
    assert transient_probe(str(path)) == 2
    assert path.read_text(encoding="utf-8") == "2"


def test_second_retraining_start_returns_the_active_run(
    tmp_path: Path, prefect_server: object
) -> None:
    store = PipelineStore(tmp_path / "runs.sqlite")
    try:
        version = _ingest(tmp_path, store, prefect_server)
        champion_tracking = build_champion_store(tmp_path / "tracking")
        found: list[PipelineRun] = []

        def _first() -> None:
            found.append(
                execute(
                    retraining_flow,
                    store,
                    "retrain-a",
                    single_flight=True,
                    data_root=str(tmp_path / "data"),
                    dataset_version=version,
                    request_id="request-a",
                    hold_seconds=2,
                    **_retrain_inputs(tmp_path, champion_tracking.uri),
                )
            )

        thread = threading.Thread(target=_first)
        thread.start()
        deadline = time.time() + 60
        active = None
        while time.time() < deadline:
            active = next(
                (
                    row
                    for row in store.list_runs()
                    if row.flow_name == "p08-retraining" and row.stage == "in_flow"
                ),
                None,
            )
            if active is not None:
                break
            time.sleep(0.05)
        assert active is not None
        second = execute(
            retraining_flow,
            store,
            "retrain-b",
            single_flight=True,
            data_root=str(tmp_path / "data"),
            dataset_version=version,
            request_id="request-b",
            hold_seconds=0,
            **_retrain_inputs(tmp_path, champion_tracking.uri),
        )
        thread.join(timeout=60)
        assert second.reused is True
        assert second.id == active.id
        assert found[0].id == active.id
        assert found[0].result_json is not None
        assert json.loads(found[0].result_json)["deployment"] == "not_invoked"
    finally:
        store.close()


def _retrain_inputs(tmp_path: Path, tracking_uri: str) -> dict[str, Any]:
    config = tmp_path / "retrain.yaml"
    _tiny_config(config)
    return {
        "config_path": str(config),
        "output_dir": str(tmp_path / "retrained"),
        "policy_path": str(POLICY),
        "tracking_uri": tracking_uri,
        "artifact_root": str(tmp_path / "artifacts"),
        "approvals_path": str(tmp_path / "approvals.sqlite"),
    }


def test_retraining_trains_and_gates_against_the_champion(
    tmp_path: Path, prefect_server: object
) -> None:
    # A champion this good cannot be beaten, so the retrained candidate is rejected.
    tracking = build_champion_store(tmp_path / "tracking", wape=0.0)
    store = PipelineStore(tmp_path / "runs.sqlite")
    try:
        version = _ingest(tmp_path, store, prefect_server)
        inputs = _retrain_inputs(tmp_path, tracking.uri)
        run = execute(
            retraining_flow,
            store,
            "retrain-gated",
            data_root=str(tmp_path / "data"),
            dataset_version=version,
            request_id="request-gated",
            **inputs,
        )
        assert run.status == "completed", run.failure_reason
        assert run.result_json is not None
        body = json.loads(run.result_json)
    finally:
        store.close()
    assert body["selected_model"]
    assert body["candidate_version"] != tracking.version
    assert body["decision"] == "rejected"
    assert body["champion_version_before"] == tracking.version
    assert body["champion_version_after"] == tracking.version
    assert body["deployment"] == "not_invoked"
    failed = [check["name"] for check in body["checks"] if not check["passed"]]
    assert "improvement" in failed
    client = MlflowClient(tracking_uri=tracking.uri)
    champion = client.get_model_version_by_alias("retailops-demand", "champion")
    assert str(champion.version) == tracking.version
    candidate = client.get_model_version("retailops-demand", body["candidate_version"])
    assert candidate.tags["dataset_version"] == version
    assert candidate.tags["parent_champion_version"] == tracking.version
    approvals = ApprovalStore(Path(inputs["approvals_path"]))
    try:
        row = approvals.latest_for_version("retailops-demand", body["candidate_version"])
    finally:
        approvals.close()
    assert row is not None
    assert row.decision == "rejected"


def test_retraining_without_a_tracking_store_trains_nothing(
    tmp_path: Path, prefect_server: object
) -> None:
    store = PipelineStore(tmp_path / "runs.sqlite")
    try:
        version = _ingest(tmp_path, store, prefect_server)
        inputs = _retrain_inputs(tmp_path, "")
        run = execute(
            retraining_flow,
            store,
            "retrain-untracked",
            data_root=str(tmp_path / "data"),
            dataset_version=version,
            request_id="request-untracked",
            **inputs,
        )
    finally:
        store.close()
    assert run.status == "failed"
    assert run.failure_reason is not None
    assert "retraining requires a tracking store" in run.failure_reason
    assert not (tmp_path / "retrained").exists()


def test_forecast_monitoring_and_deployment_fail_without_moving_champion(
    tmp_path: Path, prefect_server: object, champion_store: ChampionStore
) -> None:
    store = PipelineStore(tmp_path / "runs.sqlite")
    uri = champion_store.uri
    previous = mlflow.get_tracking_uri()
    mlflow.set_tracking_uri(uri)
    try:
        version = _ingest(tmp_path, store, prefect_server)
        before = MlflowClient(tracking_uri=uri).get_model_version_by_alias(
            "retailops-demand", "champion"
        )
        forecast = execute(
            forecast_flow,
            store,
            "forecast-1",
            data_root=str(tmp_path / "data"),
            dataset_version=version,
            origin="2011-04-23",
            tracking_uri=uri,
        )
        monitored = execute(
            monitoring_flow,
            store,
            "monitor-1",
            data_root=str(tmp_path / "data"),
            dataset_version=version,
            window_end="2011-04-30",
        )
        deployed = execute(
            deployment_flow,
            store,
            "deploy-1",
            model_name="retailops-demand",
            version=str(before.version),
            approvals_path=str(tmp_path / "approvals.sqlite"),
        )
        assert forecast.status == "completed", forecast.failure_reason
        assert forecast.result_json is not None
        forecast_body = json.loads(forecast.result_json)
        assert forecast_body["model_version"] == champion_store.version
        assert forecast_body["origin"] == "2011-04-23"
        assert int(forecast_body["row_count"]) > 0
        assert monitored.status == "completed", monitored.failure_reason
        assert monitored.result_json is not None
        monitored_body = json.loads(monitored.result_json)
        assert monitored_body["method"]
        assert monitored_body["threshold"] is not None
        assert int(monitored_body["sample_size"]) > 0
        assert "reference_window" in monitored_body
        assert "current_window" in monitored_body
        assert monitored_body["champion_alias_moved"] is False
        assert deployed.status == "failed"
        assert deployed.failure_reason is not None
        assert "champion alias was not moved" in deployed.failure_reason
        after = MlflowClient(tracking_uri=uri).get_model_version_by_alias(
            "retailops-demand", "champion"
        )
        assert str(before.version) == str(after.version) == champion_store.version
        loaded = load_checked("retailops-demand", "champion")
        assert loaded is not None
        deployment_source = (ROOT / "pipelines" / "flows" / "deployment.py").read_text(
            encoding="utf-8"
        )
        training_source = (ROOT / "pipelines" / "flows" / "training.py").read_text(encoding="utf-8")
        assert "approve(" not in deployment_source
        assert "approve(" not in training_source
    finally:
        mlflow.set_tracking_uri(previous)
        store.close()


def test_api_lists_runs_and_fetches_logs(tmp_path: Path, prefect_server: object) -> None:
    database = tmp_path / "runs.sqlite"
    store = PipelineStore(database)
    setup_logging(incremental=False)
    try:
        version = _ingest(tmp_path, store, prefect_server)
        validated = execute(
            validation_flow,
            store,
            "validate-api",
            data_root=str(tmp_path / "data"),
            dataset_version=version,
        )
        assert validated.status == "completed", validated.failure_reason
        APILogWorker.instance().drain()
        application = create_app(
            Settings(
                app_database_url="sqlite:///" + (tmp_path / "app.sqlite").as_posix(),
                pipeline_db=str(database),
                prefect_api_url=str(PREFECT_API_URL.value()),
            )
        )
        Base.metadata.create_all(application.state.engine)
        accounts = application.state.sessions()
        try:
            create_user(accounts, "vic", "viewer-pass-ok", "viewer")
        finally:
            accounts.close()
        client = TestClient(application)
        signed_in = client.post(
            "/api/v1/auth/login", json={"username": "vic", "password": "viewer-pass-ok"}
        )
        assert signed_in.status_code == 200, signed_in.text
        listed = client.get("/pipelines/runs")
        assert listed.status_code == 200
        ids = [row["id"] for row in listed.json()["runs"]]
        assert validated.id in ids
        payload: dict[str, object] = {}
        for _ in range(40):
            response = client.get(f"/pipelines/runs/{validated.id}/logs")
            assert response.status_code == 200
            payload = response.json()
            logs = payload["logs"]
            if isinstance(logs, list) and logs:
                break
            time.sleep(0.25)
        assert payload["log_source"] == "prefect"
        assert payload["failure_reason"] is None
        logs = payload["logs"]
        assert isinstance(logs, list)
        messages = " ".join(str(line["message"]) for line in logs)
        assert validated.id in messages or "p02-validation" in messages
    finally:
        store.close()


def test_killed_worker_is_reconciled_and_champion_still_loads(
    tmp_path: Path, prefect_server: object, champion_store: ChampionStore
) -> None:
    del prefect_server
    database = tmp_path / "runs.sqlite"
    store = PipelineStore(database)
    root = tmp_path / "data"
    fixture = write_synthetic_fixture(root / "raw" / "synthetic")
    try:
        ingested = execute(
            ingestion_flow,
            store,
            "kill-ingest",
            data_root=str(root),
            profile="smoke",
            sales=str(fixture["sales"]),
            calendar=str(fixture["calendar"]),
            prices=str(fixture["prices"]),
            source=SYNTHETIC_SOURCE,
            license_note=SYNTHETIC_LICENSE,
        )
        assert ingested.result_json is not None
        version = str(json.loads(ingested.result_json)["dataset_version"])
        env = os.environ.copy()
        env["PREFECT_HOME"] = str(tmp_path / "prefect-home")
        env["PREFECT_API_URL"] = str(PREFECT_API_URL.value())
        command = [
            sys.executable,
            "-m",
            "pipelines.cli",
            "--database",
            str(database),
            "retrain",
            "--data-root",
            str(root),
            "--dataset-version",
            version,
            "--key",
            "kill-retrain",
            "--request-id",
            "kill-request",
            "--hold-seconds",
            "30",
        ]
        process = subprocess.Popen(command, cwd=ROOT, env=env)
        deadline = time.time() + 90
        entered = False
        while time.time() < deadline:
            current = store.get_by_key("p08-retraining", "kill-retrain")
            if current is not None and current.stage == "in_flow":
                entered = True
                break
            time.sleep(0.1)
        assert entered
        process.kill()
        process.wait(timeout=20)
        changed = store.reconcile()
        assert changed
        assert changed[0].status == "failed"
        assert changed[0].failure_reason is not None
        assert "exited before the flow finished" in changed[0].failure_reason
        uri = champion_store.uri
        previous = mlflow.get_tracking_uri()
        mlflow.set_tracking_uri(uri)
        try:
            loaded = load_checked("retailops-demand", "champion")
            version_after = MlflowClient(tracking_uri=uri).get_model_version_by_alias(
                "retailops-demand", "champion"
            )
        finally:
            mlflow.set_tracking_uri(previous)
        assert loaded is not None
        assert str(version_after.version) == champion_store.version
    finally:
        store.close()
