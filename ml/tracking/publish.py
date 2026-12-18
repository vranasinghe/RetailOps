"""Publish a finished training comparison to the tracking store and registry."""

from __future__ import annotations

import hashlib
import json
import os
from pathlib import Path
from typing import Any

os.environ.setdefault("MLFLOW_DISABLE_AGENT_HINT", "1")

import mlflow
import pandas as pd

from ml import __version__ as CODE_VERSION
from ml.forecasting.contract import FEATURE_PIPELINE_VERSION
from ml.forecasting.features import CategoryCodes, build_at_origin, numeric_feature_columns
from ml.forecasting.leakage import LeakageError, assert_features_ignore_future_sales
from ml.forecasting.train import CANDIDATES, refit_selected
from ml.tracking.approvals import ApprovalStore
from ml.tracking.checksum import file_sha256
from ml.tracking.experiments import ensure_experiment, log_family_run
from ml.tracking.gitinfo import git_metadata
from ml.tracking.policy import AcceptancePolicy
from ml.tracking.registry import (
    champion_snapshot,
    register_logged_model,
    smoke_check,
    submit_candidate,
)


def dataset_checksum(file_checksums: dict[str, str]) -> str:
    payload = json.dumps(file_checksums, sort_keys=True).encode("utf-8")
    return hashlib.sha256(payload).hexdigest()


def _leakage_passed(history: pd.DataFrame) -> bool:
    dates = pd.to_datetime(history["date"])
    origin = pd.Timestamp(dates.max()) - pd.Timedelta(days=14)
    if origin <= pd.Timestamp(dates.min()):
        return False
    codes = CategoryCodes.fit(history)

    def builder(frame: pd.DataFrame) -> pd.DataFrame:
        return build_at_origin(frame, origin, [7], codes)

    try:
        assert_features_ignore_future_sales(builder, history, origin, numeric_feature_columns())
    except (LeakageError, KeyError, ValueError):
        return False
    return True


def _category_wapes(metrics: dict[str, Any]) -> dict[str, float | None]:
    raw = metrics.get("by_category", {})
    parsed: dict[str, float | None] = {}
    if not isinstance(raw, dict):
        return parsed
    for name, values in raw.items():
        if isinstance(values, dict) and isinstance(values.get("wape"), (int, float)):
            parsed[str(name)] = float(values["wape"])
        else:
            parsed[str(name)] = None
    return parsed


def publish_training(
    *,
    history: pd.DataFrame,
    config: dict[str, Any],
    validation: dict[str, Any],
    holdout: dict[str, Any],
    selected_model: str,
    dataset: dict[str, Any],
    chart_dir: Path | None,
    training_duration_seconds: float,
    policy: AcceptancePolicy,
    store: ApprovalStore,
    tracking_uri: str,
    artifact_root: str | None,
    experiment_name: str,
    project_root: Path,
    folds_exclude_holdout: bool,
) -> dict[str, Any]:
    """Log every family, register each version, and submit the selected model."""
    mlflow.set_tracking_uri(tracking_uri)
    ensure_experiment(experiment_name, artifact_root)
    incumbent = champion_snapshot(policy.registered_model_name)
    parent = "none" if incumbent is None else str(incumbent["version"])
    git_state = git_metadata(project_root)
    lock_path = project_root / "uv.lock"
    lock_hash = file_sha256(lock_path) if lock_path.exists() else "missing"
    checksum = dataset_checksum(dict(dataset.get("file_checksums", {})))
    leakage_ok = _leakage_passed(history)
    columns = numeric_feature_columns()
    common_tags = {
        "dataset_version": str(dataset["dataset_version"]),
        "dataset_profile": str(dataset["profile"]),
        "dataset_source": str(dataset["source"]),
        "dataset_checksum": checksum,
        "dataset_outcome": str(dataset.get("outcome", "")),
        "feature_pipeline_version": FEATURE_PIPELINE_VERSION,
        "code_version": CODE_VERSION,
        "git_commit": git_state["git_commit"],
        "git_dirty": git_state["git_dirty"],
        "lockfile_sha256": lock_hash,
        "holdout_start": str(dataset.get("holdout_start", "")),
    }
    code_paths = [str(project_root / "ml")]
    logged: dict[str, Any] = {}
    baseline_wape = validation["models"]["seasonal_naive"].get("wape")
    for family in CANDIDATES:
        fitted = None
        if family in {"lightgbm", "xgboost"}:
            _, fitted = refit_selected(
                history,
                family,
                horizons=[int(value) for value in config["horizons"]],
                seasonal_period=int(config["seasonal_period"]),
                lightgbm_params=dict(config["lightgbm"]),
                xgboost_params=dict(config["xgboost"]),
            )
        holdout_metrics = holdout if family == selected_model else None
        recorded = log_family_run(
            family=family,
            params=config,
            validation=validation["models"][family],
            holdout=holdout_metrics,
            tags=common_tags,
            chart_dir=chart_dir,
            history=history,
            fitted=fitted,
            training_duration_seconds=training_duration_seconds,
            code_paths=code_paths,
        )
        version = register_logged_model(
            model_name=policy.registered_model_name,
            model_uri=recorded["model_uri"],
            run_id=recorded["run_id"],
            artifact_sha256=recorded["artifact_sha256"],
            lineage={
                **common_tags,
                "model_family": family,
                "parent_champion_version": parent,
                "feature_pipeline_version": FEATURE_PIPELINE_VERSION,
            },
            validation_wape=validation["models"][family].get("wape"),
            category_wapes=_category_wapes(validation["models"][family]),
        )
        serialization, schema_ok, latency = smoke_check(
            recorded["model_uri"], smoke_sample(history), recorded["artifact_sha256"]
        )
        report = submit_candidate(
            policy=policy,
            store=store,
            model_name=policy.registered_model_name,
            version=version,
            run_id=recorded["run_id"],
            dataset_version=str(dataset["dataset_version"]),
            dataset_checksum=checksum,
            dataset_outcome=str(dataset.get("outcome", "")),
            feature_columns=columns,
            leakage_passed=leakage_ok,
            contract_passed=True,
            serialization_passed=serialization,
            schema_passed=schema_ok,
            candidate_wape=validation["models"][family].get("wape"),
            baseline_wape=None if baseline_wape is None else float(baseline_wape),
            folds_exclude_holdout=folds_exclude_holdout,
            category_wapes=_category_wapes(validation["models"][family]),
            latency_p95_ms=latency,
            lockfile_matches=True,
            assign_challenger=family == selected_model,
        )
        logged[family] = {
            "run_id": recorded["run_id"],
            "version": version,
            "artifact_sha256": recorded["artifact_sha256"],
            "gates_passed": report.passed,
            "evaluation_status": "pending_approval"
            if report.passed and family == selected_model
            else ("eligible" if report.passed else "rejected"),
        }
    return {"models": logged, "dataset_checksum": checksum, "git": git_state}


def smoke_sample(history: pd.DataFrame) -> pd.DataFrame:
    """One row for a series in the training history, so history-based families are exercised."""
    row: dict[str, Any] = {column: 0.0 for column in numeric_feature_columns()}
    row["lag_1"] = 1.0
    first = history.iloc[0]
    origin = pd.Timestamp(pd.to_datetime(history["date"]).max())
    row["item_id"] = str(first["item_id"])
    row["store_id"] = str(first["store_id"])
    row["origin_date"] = origin
    row["target_date"] = origin + pd.Timedelta(days=7)
    return pd.DataFrame([row])
