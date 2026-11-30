"""P02 validation."""

from __future__ import annotations

from typing import Any

from prefect import flow, get_run_logger

from pipelines.policy import TIMEOUT_SECONDS, VALIDATION
from pipelines.tasks import load_dataset, note_flow_entered, require_trainable


@flow(name=VALIDATION, timeout_seconds=TIMEOUT_SECONDS[VALIDATION], log_prints=True)
def validation_flow(
    data_root: str,
    dataset_version: str,
    pipeline_run_id: str = "",
    pipeline_db: str = "",
) -> dict[str, Any]:
    """Re-check a catalogued version before any later flow uses it."""
    note_flow_entered(pipeline_db, pipeline_run_id, VALIDATION)
    get_run_logger().info(
        "pipeline_run_id=%s flow=%s dataset_version=%s",
        pipeline_run_id,
        VALIDATION,
        dataset_version,
    )
    loaded: dict[str, Any] = load_dataset(data_root, dataset_version)
    checked: dict[str, Any] = require_trainable(loaded)
    checked["artifact_ref"] = dataset_version
    return checked
