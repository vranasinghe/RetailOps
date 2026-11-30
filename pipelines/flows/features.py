"""P03 feature engineering."""

from __future__ import annotations

from typing import Any

from prefect import flow, get_run_logger

from pipelines.policy import FEATURES, TIMEOUT_SECONDS
from pipelines.tasks import (
    build_feature_summary,
    load_dataset,
    note_flow_entered,
    require_trainable,
)


@flow(name=FEATURES, timeout_seconds=TIMEOUT_SECONDS[FEATURES], log_prints=True)
def features_flow(
    data_root: str,
    dataset_version: str,
    pipeline_run_id: str = "",
    pipeline_db: str = "",
) -> dict[str, Any]:
    """Build direct-forecast features from the trainable frame only."""
    note_flow_entered(pipeline_db, pipeline_run_id, FEATURES)
    get_run_logger().info(
        "pipeline_run_id=%s flow=%s dataset_version=%s",
        pipeline_run_id,
        FEATURES,
        dataset_version,
    )
    loaded: dict[str, Any] = load_dataset(data_root, dataset_version)
    checked: dict[str, Any] = require_trainable(loaded)
    summary: dict[str, Any] = build_feature_summary(data_root, checked)
    summary["artifact_ref"] = str(summary["dataset_version"])
    return summary
