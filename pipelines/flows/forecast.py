"""P06 forecast. Scoring uses the same feature builder as training."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from ml.ingestion.catalog import IngestionReport
from ml.serving.forecast import generate_forecast
from ml.training_gate import load_training_frame
from prefect import flow, get_run_logger, task

from pipelines.policy import FORECAST, TIMEOUT_SECONDS
from pipelines.tasks import load_dataset, lookup_champion, note_flow_entered, require_trainable


@task(name="score-champion", retries=0, timeout_seconds=600)
def score_champion(
    data_root: str,
    report_payload: dict[str, Any],
    origin: str,
    tracking_uri: str,
    model_name: str,
    champion_version: str,
) -> dict[str, Any]:
    """Load the checksum-checked champion and score one origin."""
    if not tracking_uri or not champion_version:
        raise RuntimeError("champion alias is not available for scoring")
    import mlflow
    from ml.tracking.registry import load_checked

    mlflow.set_tracking_uri(tracking_uri)
    model = load_checked(model_name, "champion")
    report = IngestionReport(**report_payload)
    history = load_training_frame(Path(data_root), report)
    rows = generate_forecast(history, origin, [7], model)
    get_run_logger().info(
        "origin=%s champion_version=%s prediction_rows=%s",
        origin,
        champion_version,
        len(rows),
    )
    return {
        "artifact_ref": str(report.dataset_version),
        "dataset_version": str(report.dataset_version),
        "origin": origin,
        "model_version": champion_version,
        "model_name": model_name,
        "row_count": len(rows),
    }


@flow(name=FORECAST, timeout_seconds=TIMEOUT_SECONDS[FORECAST], log_prints=True)
def forecast_flow(
    data_root: str,
    dataset_version: str,
    origin: str,
    tracking_uri: str = "",
    model_name: str = "retailops-demand",
    pipeline_run_id: str = "",
    pipeline_db: str = "",
) -> dict[str, Any]:
    """Score the champion at one origin. This flow does not change aliases."""
    note_flow_entered(pipeline_db, pipeline_run_id, FORECAST)
    loaded: dict[str, Any] = load_dataset(data_root, dataset_version)
    checked: dict[str, Any] = require_trainable(loaded)
    champion = lookup_champion(tracking_uri, model_name)
    get_run_logger().info(
        "pipeline_run_id=%s origin=%s champion_version=%s",
        pipeline_run_id,
        origin,
        champion or "unread",
    )
    scored: dict[str, Any] = score_champion(
        data_root,
        checked,
        origin,
        tracking_uri,
        model_name,
        champion,
    )
    return scored
