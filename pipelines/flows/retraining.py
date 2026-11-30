"""P08 retraining. One active run is returned to a second start. Nothing is activated."""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from typing import Any

from prefect import flow, get_run_logger
from prefect.concurrency.sync import concurrency

from pipelines.errors import RetrainingRefused
from pipelines.policy import (
    RETRAINING,
    RETRAINING_LIMIT,
    RETRAINING_LIMIT_SLOTS,
    TIMEOUT_SECONDS,
)
from pipelines.tasks import (
    build_feature_summary,
    hold_worker,
    load_dataset,
    note_flow_entered,
    require_trainable,
)


@contextmanager
def _retraining_slot() -> Iterator[None]:
    """Occupy the Prefect retraining limit while the request is checked.

    The application row lock is what stops a second start. If this server cannot
    grant the slot, the failure is logged and the row lock still applies.
    """
    logger = get_run_logger()
    try:
        from prefect.client.orchestration import get_client

        with get_client(sync_client=True) as client:
            client.upsert_global_concurrency_limit_by_name(
                RETRAINING_LIMIT,
                RETRAINING_LIMIT_SLOTS,
            )
    except Exception as exc:
        logger.info("event=concurrency_limit_unavailable reason=%s", exc)
    entered = False
    try:
        with concurrency(RETRAINING_LIMIT, occupy=1, timeout_seconds=15, strict=False):
            entered = True
            logger.info("event=concurrency_acquired name=%s", RETRAINING_LIMIT)
            yield
    except Exception as exc:
        if entered:
            raise
        logger.info("event=concurrency_not_acquired reason=%s", exc)
        yield


@flow(name=RETRAINING, timeout_seconds=TIMEOUT_SECONDS[RETRAINING], log_prints=True)
def retraining_flow(
    data_root: str,
    dataset_version: str,
    request_id: str,
    hold_seconds: float = 0,
    pipeline_run_id: str = "",
    pipeline_db: str = "",
) -> dict[str, Any]:
    """Accept one explicit request, re-check the dataset, and leave deployment uninvoked."""
    note_flow_entered(pipeline_db, pipeline_run_id, RETRAINING)
    logger = get_run_logger()
    logger.info(
        "pipeline_run_id=%s request_id=%s dataset_version=%s",
        pipeline_run_id,
        request_id,
        dataset_version,
    )
    if hold_seconds > 0:
        hold_worker(hold_seconds)
    with _retraining_slot():
        if not request_id.strip():
            raise RetrainingRefused("retraining requires an explicit request id")
        loaded: dict[str, Any] = load_dataset(data_root, dataset_version)
        checked: dict[str, Any] = require_trainable(loaded)
        summary: dict[str, Any] = build_feature_summary(data_root, checked)
    logger.info(
        "request_id=%s deployment=not_invoked approval=not_requested feature_rows=%s",
        request_id,
        summary["row_count"],
    )
    return {
        "request_id": request_id,
        "dataset_version": dataset_version,
        "feature_rows": summary["row_count"],
        "artifact_ref": dataset_version,
        "deployment": "not_invoked",
        "approval": "not_requested",
    }
