"""P05 evaluation. Gate results are recorded. Aliases stay where they are."""

from __future__ import annotations

from typing import Any

from prefect import flow, get_run_logger

from pipelines.policy import EVALUATION, TIMEOUT_SECONDS
from pipelines.tasks import evaluate_acceptance, note_flow_entered


@flow(name=EVALUATION, timeout_seconds=TIMEOUT_SECONDS[EVALUATION], log_prints=True)
def evaluation_flow(
    data_root: str,
    metrics_path: str,
    policy_path: str,
    pipeline_run_id: str = "",
    pipeline_db: str = "",
) -> dict[str, Any]:
    """Apply acceptance gates to a finished training artifact."""
    note_flow_entered(pipeline_db, pipeline_run_id, EVALUATION)
    get_run_logger().info(
        "pipeline_run_id=%s flow=%s metrics_path=%s",
        pipeline_run_id,
        EVALUATION,
        metrics_path,
    )
    result: dict[str, Any] = evaluate_acceptance(metrics_path, policy_path, data_root)
    return result
