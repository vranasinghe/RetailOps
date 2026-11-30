"""P07 monitoring. Writes a drift report and does not deploy or retrain."""

from __future__ import annotations

from typing import Any

from prefect import flow, get_run_logger

from pipelines.policy import MONITORING, TIMEOUT_SECONDS
from pipelines.tasks import load_dataset, monitoring_report, note_flow_entered


@flow(name=MONITORING, timeout_seconds=TIMEOUT_SECONDS[MONITORING], log_prints=True)
def monitoring_flow(
    data_root: str,
    dataset_version: str,
    window_end: str,
    pipeline_run_id: str = "",
    pipeline_db: str = "",
) -> dict[str, Any]:
    """Score data quality and drift for rows released on or before the window end."""
    note_flow_entered(pipeline_db, pipeline_run_id, MONITORING)
    loaded: dict[str, Any] = load_dataset(data_root, dataset_version)
    get_run_logger().info(
        "pipeline_run_id=%s window_end=%s dataset_version=%s outcome=%s",
        pipeline_run_id,
        window_end,
        loaded["dataset_version"],
        loaded["outcome"],
    )
    report: dict[str, Any] = monitoring_report(data_root, dataset_version, window_end)
    report["deployment"] = "not_invoked"
    report["champion_alias_moved"] = False
    return report
