"""Experiment logging for the four forecast families."""

from __future__ import annotations

import json
import os
import tempfile
from pathlib import Path
from typing import Any

os.environ.setdefault("MLFLOW_DISABLE_AGENT_HINT", "1")
os.environ.setdefault("MLFLOW_UV_AUTO_DETECT", "false")

import mlflow
import pandas as pd
from mlflow.models import infer_signature

from ml.forecasting.contract import FEATURE_PIPELINE_VERSION, PREDICTION_COLUMN
from ml.forecasting.features import numeric_feature_columns
from ml.tracking.checksum import directory_sha256
from ml.tracking.pyfunc import DemandForecaster

METRIC_NAMES = ("mae", "rmse", "wape", "rmsse", "forecast_bias")


def ensure_experiment(name: str, artifact_root: str | None) -> None:
    client = mlflow.MlflowClient()
    existing = client.get_experiment_by_name(name)
    if existing is not None:
        mlflow.set_experiment(name)
        return
    location = None if artifact_root is None else Path(artifact_root).resolve().as_uri()
    client.create_experiment(name, artifact_location=location)
    mlflow.set_experiment(name)


def _finite(value: object) -> float | None:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        return None
    number = float(value)
    if number != number or number in (float("inf"), float("-inf")):
        return None
    return number


def _log_metrics(prefix: str, metrics: dict[str, Any]) -> None:
    payload: dict[str, float] = {}
    for name in METRIC_NAMES:
        number = _finite(metrics.get(name))
        if number is not None:
            payload[f"{prefix}{name}"] = number
    if payload:
        mlflow.log_metrics(payload)


def _sample_frame() -> pd.DataFrame:
    row = {column: 0.0 for column in numeric_feature_columns()}
    row["lag_1"] = 1.0
    return pd.DataFrame([row])


def _write_booster(model_type: str, model: Any, directory: Path) -> dict[str, str]:
    directory.mkdir(parents=True, exist_ok=True)
    if model_type == "lightgbm":
        path = directory / "model.txt"
        model.booster_.save_model(path)
        return {"booster": str(path)}
    if model_type == "xgboost":
        path = directory / "model.json"
        model.save_model(path)
        return {"booster": str(path)}
    raise ValueError(model_type)


def log_family_run(
    *,
    family: str,
    params: dict[str, Any],
    validation: dict[str, Any],
    holdout: dict[str, Any] | None,
    tags: dict[str, str],
    chart_dir: Path | None,
    history: pd.DataFrame,
    fitted: Any | None,
    training_duration_seconds: float,
    code_paths: list[str],
) -> dict[str, str]:
    """Log one family and return the run id, model URI, and artifact checksum."""
    sample = _sample_frame()
    preview = pd.DataFrame({PREDICTION_COLUMN: [float(sample["lag_1"].iloc[0])]})
    signature = infer_signature(sample, preview)
    with tempfile.TemporaryDirectory() as temporary:
        artifact_dir = Path(temporary)
        artifacts: dict[str, str] = {}
        if family in {"lightgbm", "xgboost"}:
            if fitted is None:
                raise ValueError(f"{family} requires a fitted booster")
            artifacts = _write_booster(family, fitted, artifact_dir)
        else:
            history_path = artifact_dir / "history.parquet"
            history.loc[:, ["item_id", "store_id", "date", "unit_sales"]].to_parquet(
                history_path, index=False
            )
            artifacts = {"history": str(history_path)}
        model = DemandForecaster(
            model_type=family,
            feature_columns=numeric_feature_columns(),
            feature_pipeline_version=FEATURE_PIPELINE_VERSION,
        )
        with mlflow.start_run(run_name=family) as run:
            mlflow.log_params(_flat_params(family, params))
            _log_metrics("", validation)
            if holdout is not None:
                _log_metrics("holdout_", holdout)
            mlflow.log_metric("training_duration_seconds", float(training_duration_seconds))
            mlflow.set_tags(tags)
            mlflow.set_tag("model_family", family)
            mlflow.set_tag("feature_pipeline_version", FEATURE_PIPELINE_VERSION)
            if chart_dir is not None and chart_dir.exists():
                for chart in sorted(chart_dir.glob("*.png")):
                    mlflow.log_artifact(str(chart), artifact_path="charts")
            config_path = artifact_dir / "params.json"
            config_path.write_text(
                json.dumps(params, sort_keys=True, default=str), encoding="utf-8"
            )
            mlflow.log_artifact(str(config_path), artifact_path="config")
            mlflow.pyfunc.log_model(
                name="model",
                python_model=model,
                artifacts=artifacts,
                signature=signature,
                input_example=sample,
                code_paths=code_paths,
            )
            model_uri = f"runs:/{run.info.run_id}/model"
            downloaded = Path(mlflow.artifacts.download_artifacts(artifact_uri=model_uri))
            digest = directory_sha256(downloaded)
            size = sum(path.stat().st_size for path in downloaded.rglob("*") if path.is_file())
            mlflow.log_metric("artifact_bytes", float(size))
            mlflow.set_tag("artifact_sha256", digest)
            return {"run_id": run.info.run_id, "model_uri": model_uri, "artifact_sha256": digest}


def _flat_params(family: str, params: dict[str, Any]) -> dict[str, str]:
    family_params = params.get(family, {})
    if not isinstance(family_params, dict):
        family_params = {}
    flat = {
        "model_family": family,
        "n_folds": str(params.get("n_folds", "")),
        "horizons": ",".join(str(item) for item in params.get("horizons", [])),
        "min_history_days": str(params.get("min_history_days", "")),
        "seasonal_period": str(params.get("seasonal_period", "")),
        "n_estimators": str(family_params.get("n_estimators", "")),
        "random_state": str(family_params.get("random_state", params.get("random_state", ""))),
        "learning_rate": str(family_params.get("learning_rate", "")),
    }
    return {key: value[:500] for key, value in flat.items()}
