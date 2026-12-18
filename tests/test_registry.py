"""MLflow logging, registry aliases, and promotion gates."""

from pathlib import Path

import mlflow
import numpy as np
import pandas as pd
import pytest
from ml.forecasting.features import numeric_feature_columns
from ml.forecasting.train import CANDIDATES, validate_candidates
from ml.ingestion.pipeline import IngestRequest, ingest
from ml.ingestion.synthetic import SYNTHETIC_LICENSE, SYNTHETIC_SOURCE, write_synthetic_fixture
from ml.tracking.approvals import ApprovalStore
from ml.tracking.checksum import ArtifactChecksumError
from ml.tracking.cli import server_command
from ml.tracking.experiments import ensure_experiment, log_family_run
from ml.tracking.gates import evaluate_gates
from ml.tracking.policy import AcceptancePolicy, load_policy
from ml.tracking.publish import publish_training
from ml.tracking.publish import smoke_sample as publish_sample
from ml.tracking.registry import (
    PromotionRefused,
    alias_version,
    approve,
    load_checked,
    register_logged_model,
    reject,
    submit_candidate,
)
from ml.training_gate import load_training_frame
from mlflow.exceptions import MlflowException
from mlflow.tracking import MlflowClient


def _policy(**overrides: object) -> AcceptancePolicy:
    payload: dict[str, object] = {
        "registered_model_name": "retailops-demand",
        "feature_pipeline_version": "phase03.1",
        "allowed_dataset_outcomes": ["PASS", "PASS_WITH_WARNINGS"],
        "min_wape_improvement": 0.01,
        "critical_categories": ["FOODS", "HOBBIES", "HOUSEHOLD"],
        "max_category_wape_regression": 0.05,
        "max_latency_p95_ms": 5000.0,
    }
    payload.update(overrides)
    return AcceptancePolicy.from_mapping(payload)


def _passing_kwargs() -> dict[str, object]:
    return {
        "dataset_outcome": "PASS",
        "feature_pipeline_version": "phase03.1",
        "feature_columns": numeric_feature_columns(),
        "leakage_passed": True,
        "contract_passed": True,
        "serialization_passed": True,
        "schema_passed": True,
        "candidate_wape": 0.2,
        "baseline_wape": 0.5,
        "folds_exclude_holdout": True,
        "champion_wape": None,
        "category_wapes": {"FOODS": 0.2},
        "champion_category_wapes": {},
        "latency_p95_ms": 10.0,
        "lockfile_matches": True,
    }


def _history() -> pd.DataFrame:
    dates = pd.date_range("2011-01-29", periods=10, freq="D")
    return pd.DataFrame(
        {
            "item_id": ["FOODS_001"] * len(dates),
            "store_id": ["CA_1"] * len(dates),
            "date": dates,
            "unit_sales": [float(index % 3) for index in range(len(dates))],
        }
    )


def _use_store(tmp_path: Path) -> None:
    mlflow.set_tracking_uri(f"sqlite:///{(tmp_path / 'tracking.sqlite').as_posix()}")
    ensure_experiment("retailops-demand", str(tmp_path / "artifacts"))


def _log_naive(tmp_path: Path) -> dict[str, str]:
    _use_store(tmp_path)
    return log_family_run(
        family="naive",
        params={"n_folds": 2, "horizons": [7], "min_history_days": 28, "seasonal_period": 7},
        validation={"mae": 1.0, "rmse": 1.2, "wape": 0.4, "rmsse": 0.8, "forecast_bias": 0.1},
        holdout=None,
        tags={
            "dataset_version": "fixture",
            "dataset_checksum": "abc",
            "git_commit": "unknown",
            "git_dirty": "true",
            "feature_pipeline_version": "phase03.1",
        },
        chart_dir=None,
        history=_history(),
        fitted=None,
        training_duration_seconds=0.2,
        code_paths=[str(Path("ml").resolve())],
    )


def test_worse_than_seasonal_naive_fails_the_baseline_gate() -> None:
    kwargs = _passing_kwargs()
    kwargs["candidate_wape"] = 0.8
    kwargs["baseline_wape"] = 0.4
    report = evaluate_gates(_policy(), **kwargs)  # type: ignore[arg-type]
    baseline = next(check for check in report.checks if check.name == "baseline")
    assert baseline.passed is False
    assert report.passed is False


def test_missing_latency_fails_the_gate() -> None:
    kwargs = _passing_kwargs()
    kwargs["latency_p95_ms"] = None
    report = evaluate_gates(_policy(), **kwargs)  # type: ignore[arg-type]
    latency = next(check for check in report.checks if check.name == "latency")
    assert latency.passed is False


def test_checksum_helper_rejects_a_changed_directory(tmp_path: Path) -> None:
    from ml.tracking.checksum import directory_sha256, require_checksum

    target = tmp_path / "artifact"
    target.mkdir()
    (target / "model.txt").write_text("booster", encoding="utf-8")
    digest = directory_sha256(target)
    (target / "model.txt").write_text("changed", encoding="utf-8")
    with pytest.raises(ArtifactChecksumError):
        require_checksum(target, digest)


def test_stage_transition_api_is_not_used() -> None:
    source = "\n".join(path.read_text(encoding="utf-8") for path in Path("ml").rglob("*.py"))
    assert "transition_model_version_stage" not in source


def test_logged_run_has_metrics_and_aliases_follow_approval(tmp_path: Path) -> None:
    logged = _log_naive(tmp_path)
    client = MlflowClient()
    run = client.get_run(logged["run_id"])
    assert run.data.metrics["wape"] == pytest.approx(0.4)
    assert run.data.metrics["training_duration_seconds"] == pytest.approx(0.2)
    assert run.data.tags["dataset_version"] == "fixture"
    assert run.data.tags["git_commit"] == "unknown"
    assert run.data.tags["feature_pipeline_version"] == "phase03.1"
    version = register_logged_model(
        model_name="retailops-demand",
        model_uri=logged["model_uri"],
        run_id=logged["run_id"],
        artifact_sha256=logged["artifact_sha256"],
        lineage={"model_family": "naive", "dataset_version": "fixture", "git_commit": "unknown"},
        validation_wape=0.4,
        category_wapes={"FOODS": 0.4},
    )
    store = ApprovalStore(tmp_path / "approvals.sqlite")
    try:
        report = submit_candidate(
            policy=_policy(),
            store=store,
            model_name="retailops-demand",
            version=version,
            run_id=logged["run_id"],
            dataset_version="fixture",
            dataset_checksum="abc",
            dataset_outcome="PASS",
            feature_columns=numeric_feature_columns(),
            leakage_passed=True,
            contract_passed=True,
            serialization_passed=True,
            schema_passed=True,
            candidate_wape=0.4,
            baseline_wape=0.8,
            folds_exclude_holdout=True,
            category_wapes={"FOODS": 0.4},
            latency_p95_ms=5.0,
            lockfile_matches=True,
            assign_challenger=True,
        )
        assert report.passed is True
        assert alias_version("retailops-demand", "challenger") == version
        assert alias_version("retailops-demand", "champion") is None
        approve("retailops-demand", version, "tester", store)
        assert alias_version("retailops-demand", "champion") == version
        sample = {column: 0.0 for column in numeric_feature_columns()}
        sample["lag_1"] = 3.0
        loaded = load_checked("retailops-demand", "champion")
        predicted = loaded.predict(pd.DataFrame([sample]))
        assert float(predicted["prediction"].iloc[0]) == pytest.approx(3.0)
        client.set_model_version_tag("retailops-demand", version, "artifact_sha256", "0" * 64)
        with pytest.raises(ArtifactChecksumError):
            load_checked("retailops-demand", "champion")
    finally:
        store.close()


def test_candidate_worse_than_the_baseline_does_not_become_champion(tmp_path: Path) -> None:
    logged = _log_naive(tmp_path)
    version = register_logged_model(
        model_name="retailops-demand",
        model_uri=logged["model_uri"],
        run_id=logged["run_id"],
        artifact_sha256=logged["artifact_sha256"],
        lineage={"model_family": "naive"},
        validation_wape=0.9,
        category_wapes={},
    )
    store = ApprovalStore(tmp_path / "approvals.sqlite")
    try:
        submit_candidate(
            policy=_policy(),
            store=store,
            model_name="retailops-demand",
            version=version,
            run_id=logged["run_id"],
            dataset_version="fixture",
            dataset_checksum="abc",
            dataset_outcome="PASS",
            feature_columns=numeric_feature_columns(),
            leakage_passed=True,
            contract_passed=True,
            serialization_passed=True,
            schema_passed=True,
            candidate_wape=0.9,
            baseline_wape=0.4,
            folds_exclude_holdout=True,
            category_wapes={},
            latency_p95_ms=5.0,
            lockfile_matches=True,
            assign_challenger=True,
        )
        assert alias_version("retailops-demand", "champion") is None
        assert alias_version("retailops-demand", "challenger") is None
        row = store.latest_for_version("retailops-demand", version)
        assert row is not None
        assert row.decision == "rejected"
        with pytest.raises(PromotionRefused):
            approve("retailops-demand", version, "tester", store)
    finally:
        store.close()


def test_rejection_keeps_the_existing_champion(tmp_path: Path) -> None:
    first = _log_naive(tmp_path)
    champion = register_logged_model(
        model_name="retailops-demand",
        model_uri=first["model_uri"],
        run_id=first["run_id"],
        artifact_sha256=first["artifact_sha256"],
        lineage={"model_family": "naive"},
        validation_wape=0.2,
        category_wapes={"FOODS": 0.2},
    )
    store = ApprovalStore(tmp_path / "approvals.sqlite")
    try:
        submit_candidate(
            policy=_policy(),
            store=store,
            model_name="retailops-demand",
            version=champion,
            run_id=first["run_id"],
            dataset_version="fixture",
            dataset_checksum="abc",
            dataset_outcome="PASS",
            feature_columns=numeric_feature_columns(),
            leakage_passed=True,
            contract_passed=True,
            serialization_passed=True,
            schema_passed=True,
            candidate_wape=0.2,
            baseline_wape=0.5,
            folds_exclude_holdout=True,
            category_wapes={"FOODS": 0.2},
            latency_p95_ms=5.0,
            lockfile_matches=True,
            assign_challenger=True,
        )
        approve("retailops-demand", champion, "tester", store)
        second = log_family_run(
            family="naive",
            params={"n_folds": 2, "horizons": [7], "min_history_days": 28, "seasonal_period": 7},
            validation={"mae": 2.0, "rmse": 2.0, "wape": 0.95, "rmsse": 1.0, "forecast_bias": 0.2},
            holdout=None,
            tags={"dataset_version": "fixture", "feature_pipeline_version": "phase03.1"},
            chart_dir=None,
            history=_history(),
            fitted=None,
            training_duration_seconds=0.1,
            code_paths=[str(Path("ml").resolve())],
        )
        challenger = register_logged_model(
            model_name="retailops-demand",
            model_uri=second["model_uri"],
            run_id=second["run_id"],
            artifact_sha256=second["artifact_sha256"],
            lineage={"model_family": "naive"},
            validation_wape=0.95,
            category_wapes={"FOODS": 0.95},
        )
        submit_candidate(
            policy=_policy(),
            store=store,
            model_name="retailops-demand",
            version=challenger,
            run_id=second["run_id"],
            dataset_version="fixture",
            dataset_checksum="abc",
            dataset_outcome="PASS",
            feature_columns=["lag_1"],
            leakage_passed=True,
            contract_passed=False,
            serialization_passed=True,
            schema_passed=True,
            candidate_wape=0.95,
            baseline_wape=0.4,
            folds_exclude_holdout=True,
            category_wapes={"FOODS": 0.95},
            latency_p95_ms=5.0,
            lockfile_matches=True,
            assign_challenger=True,
        )
        reject("retailops-demand", challenger, "tester", "failed feature contract", store)
        assert alias_version("retailops-demand", "champion") == champion
    finally:
        store.close()


def test_server_command_uses_sqlite_and_a_local_artifact_directory(tmp_path: Path) -> None:
    command = server_command(
        {
            "tracking_uri": "sqlite:///data/mlflow/tracking.sqlite",
            "artifact_root": "data/mlflow/artifacts",
            "host": "127.0.0.1",
            "port": 5001,
        },
        tmp_path,
    )
    rendered = " ".join(command)
    assert "sqlite:///" in rendered
    assert "minio" not in rendered.lower()
    assert "--serve-artifacts" in command


def test_profile_a_publish_logs_every_family(tmp_path: Path) -> None:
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
    config = {
        "n_folds": 6,
        "horizons": [7, 14, 28],
        "min_history_days": 28,
        "seasonal_period": 7,
        "probe": {"n_folds": 1, "horizons": [7], "n_estimators": 3},
        "lightgbm": {
            "n_estimators": 4,
            "learning_rate": 0.1,
            "num_leaves": 7,
            "min_child_samples": 1,
            "n_jobs": 1,
            "random_state": 42,
            "verbosity": -1,
            "force_col_wise": True,
        },
        "xgboost": {
            "n_estimators": 4,
            "learning_rate": 0.1,
            "max_depth": 3,
            "n_jobs": 1,
            "random_state": 42,
            "tree_method": "hist",
            "verbosity": 0,
        },
    }
    dataset = {
        "dataset_version": report.dataset_version,
        "profile": report.profile,
        "source": report.source,
        "outcome": report.outcome,
        "holdout_start": report.holdout_start,
        "file_checksums": report.file_checksums,
    }
    prepared = validate_candidates(
        history, config=config, dataset=dataset, figure_dir=tmp_path / "figures"
    )
    store = ApprovalStore(tmp_path / "approvals.sqlite")
    try:
        published = publish_training(
            history=history,
            config=config,
            validation=prepared["full"],
            holdout={"mae": 1.0, "rmse": 1.0, "wape": 0.3, "rmsse": 0.5, "forecast_bias": 0.0},
            selected_model=str(prepared["winner"]),
            dataset=dataset,
            chart_dir=tmp_path / "figures",
            training_duration_seconds=1.5,
            policy=load_policy(Path("configs/registry/acceptance.yaml")),
            store=store,
            tracking_uri=f"sqlite:///{(tmp_path / 'tracking.sqlite').as_posix()}",
            artifact_root=str(tmp_path / "artifacts"),
            experiment_name="retailops-demand",
            project_root=Path.cwd(),
            folds_exclude_holdout=True,
        )
    finally:
        store.close()
    assert set(published["models"]) == set(CANDIDATES)
    client = MlflowClient()
    experiment = client.get_experiment_by_name("retailops-demand")
    assert experiment is not None
    runs = client.search_runs([experiment.experiment_id])
    assert len(runs) == len(CANDIDATES)
    sample = publish_sample(history)
    for family, logged in published["models"].items():
        served = mlflow.pyfunc.load_model(f"runs:/{logged['run_id']}/model").predict(sample)
        assert np.isfinite(served["prediction"].to_numpy()).all(), family
    for run in runs:
        assert run.data.tags["dataset_version"] == report.dataset_version
        assert run.data.tags["feature_pipeline_version"] == "phase03.1"
        assert "git_commit" in run.data.tags
        assert "wape" in run.data.metrics
        assert "training_duration_seconds" in run.data.metrics
    naive = published["models"]["naive"]
    assert naive["evaluation_status"] == "rejected"
    assert alias_version("retailops-demand", "champion") is None
    winner = published["models"][str(prepared["winner"])]
    if winner["evaluation_status"] == "pending_approval":
        assert alias_version("retailops-demand", "challenger") == winner["version"]


def test_unknown_alias_raises(tmp_path: Path) -> None:
    _use_store(tmp_path)
    with pytest.raises(MlflowException):
        load_checked("retailops-demand", "champion")
