"""P04 training. This flow does not approve or activate a model."""

from __future__ import annotations

from typing import Any

from prefect import flow, get_run_logger

from pipelines.policy import TIMEOUT_SECONDS, TRAINING
from pipelines.tasks import load_dataset, note_flow_entered, require_trainable, train_candidates


@flow(name=TRAINING, timeout_seconds=TIMEOUT_SECONDS[TRAINING], log_prints=True)
def training_flow(
    data_root: str,
    dataset_version: str,
    config_path: str,
    output_dir: str,
    pipeline_run_id: str = "",
    pipeline_db: str = "",
) -> dict[str, Any]:
    """Train on a trainable version. Invalid outcomes fail before any fit."""
    note_flow_entered(pipeline_db, pipeline_run_id, TRAINING)
    get_run_logger().info(
        "pipeline_run_id=%s flow=%s dataset_version=%s",
        pipeline_run_id,
        TRAINING,
        dataset_version,
    )
    loaded: dict[str, Any] = load_dataset(data_root, dataset_version)
    checked: dict[str, Any] = require_trainable(loaded)
    trained: dict[str, Any] = train_candidates(data_root, checked, config_path, output_dir)
    trained["approval"] = "not_requested"
    return trained
