"""P01 ingestion."""

from __future__ import annotations

from typing import Any

from prefect import flow, get_run_logger

from pipelines.policy import INGESTION, TIMEOUT_SECONDS
from pipelines.tasks import ingest_files, note_flow_entered


@flow(name=INGESTION, timeout_seconds=TIMEOUT_SECONDS[INGESTION], log_prints=True)
def ingestion_flow(
    data_root: str,
    profile: str,
    sales: str,
    calendar: str,
    prices: str,
    source: str,
    license_note: str,
    pipeline_run_id: str = "",
    pipeline_db: str = "",
) -> dict[str, Any]:
    """Ingest raw files and refuse a non-trainable dataset."""
    note_flow_entered(pipeline_db, pipeline_run_id, INGESTION)
    logger = get_run_logger()
    logger.info("pipeline_run_id=%s flow=%s profile=%s", pipeline_run_id, INGESTION, profile)
    report: dict[str, Any] = ingest_files(
        data_root, profile, sales, calendar, prices, source, license_note
    )
    report["artifact_ref"] = str(report["dataset_version"])
    return report
