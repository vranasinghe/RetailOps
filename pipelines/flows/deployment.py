"""P09 deployment. Approval is checked. The champion alias is not moved."""

from __future__ import annotations

from typing import Any

from prefect import flow, get_run_logger

from pipelines.policy import DEPLOYMENT, TIMEOUT_SECONDS
from pipelines.tasks import note_flow_entered, read_approval, refuse_unimplemented


@flow(name=DEPLOYMENT, timeout_seconds=TIMEOUT_SECONDS[DEPLOYMENT], log_prints=True)
def deployment_flow(
    model_name: str,
    version: str,
    approvals_path: str,
    pipeline_run_id: str = "",
    pipeline_db: str = "",
) -> dict[str, Any]:
    """Refuse activation. An approval record still does not switch the champion alias."""
    note_flow_entered(pipeline_db, pipeline_run_id, DEPLOYMENT)
    decision = read_approval(approvals_path, model_name, version)
    get_run_logger().info(
        "pipeline_run_id=%s model=%s version=%s decision=%s champion_moved=false",
        pipeline_run_id,
        model_name,
        version,
        decision,
    )
    refuse_unimplemented(
        "model activation",
        "Phase 06",
        (
            f"{model_name} version {version} has decision {decision}. "
            "The activation runtime is not implemented, so the champion alias was not moved."
        ),
    )
    return {"artifact_ref": version, "champion_moved": False}
