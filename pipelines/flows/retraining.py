"""P08 retraining. Trains a candidate and gates it against the champion.

One active run is returned to a second start. A passing candidate becomes the
challenger and waits for approval. Nothing is activated here.
"""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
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
    retrain_candidate,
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
    config_path: str = "configs/models/phase03.yaml",
    output_dir: str = "",
    policy_path: str = "configs/registry/acceptance.yaml",
    tracking_uri: str = "",
    artifact_root: str = "",
    approvals_path: str = "",
    hold_seconds: float = 0,
    pipeline_run_id: str = "",
    pipeline_db: str = "",
) -> dict[str, Any]:
    """Re-check the dataset, train, and submit the selected model. Deployment is not invoked."""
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
        if not tracking_uri.strip():
            raise RetrainingRefused(
                "retraining requires a tracking store to register the candidate"
            )
        loaded: dict[str, Any] = load_dataset(data_root, dataset_version)
        checked: dict[str, Any] = require_trainable(loaded)
        summary: dict[str, Any] = build_feature_summary(data_root, checked)
        root = Path(data_root)
        trained: dict[str, Any] = retrain_candidate(
            data_root,
            checked,
            config_path,
            output_dir or str(root / "models" / "retraining" / request_id),
            policy_path,
            tracking_uri,
            artifact_root,
            approvals_path or str(root / "registry" / "approvals.sqlite"),
        )
    approval = "requested" if trained["decision"] == "pending_approval" else "not_requested"
    logger.info(
        "request_id=%s candidate_version=%s decision=%s approval=%s deployment=not_invoked",
        request_id,
        trained["candidate_version"],
        trained["decision"],
        approval,
    )
    return {
        "request_id": request_id,
        "dataset_version": dataset_version,
        "feature_rows": summary["row_count"],
        **trained,
        "artifact_ref": trained["metrics_path"],
        "deployment": "not_invoked",
        "approval": approval,
    }
