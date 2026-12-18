"""Pipeline run list and Prefect log lookup."""

import os
import re
from pathlib import Path
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Request
from pipelines.logs import read_flow_logs
from pipelines.store import PipelineRun, PipelineStore

from app.api.deps import require_roles
from app.core.config import Settings
from app.db.tables import UserRow

READ_ROLES = ("administrator", "ml_engineer", "business_analyst", "viewer")

router = APIRouter(prefix="/pipelines", dependencies=[Depends(require_roles(*READ_ROLES))])


def _store(settings: Settings) -> PipelineStore:
    return PipelineStore(Path(settings.pipeline_db))


def _public(row: PipelineRun) -> dict[str, object]:
    return {
        "id": row.id,
        "flow_name": row.flow_name,
        "idempotency_key": row.idempotency_key,
        "prefect_flow_run_id": row.prefect_flow_run_id,
        "status": row.status,
        "failure_reason": "pipeline failed" if row.failure_reason else None,
        "artifact_ref": row.artifact_ref,
        "stage": row.stage,
        "created_at": row.created_at,
        "updated_at": row.updated_at,
    }


@router.get("/runs")
def list_runs(request: Request) -> dict[str, object]:
    """List application pipeline runs. Task logs stay in Prefect."""
    settings = request.app.state.settings
    if not isinstance(settings, Settings):
        raise HTTPException(status_code=503, detail="misconfigured")
    store = _store(settings)
    try:
        rows = store.list_runs()
    finally:
        store.close()
    return {"runs": [_public(row) for row in rows]}


@router.get("/runs/{run_id}/logs")
def run_logs(
    run_id: str, request: Request, user: Annotated[UserRow, Depends(require_roles(*READ_ROLES))]
) -> dict[str, object]:
    """Fetch Prefect logs for a finished or failed run."""
    settings = request.app.state.settings
    if not isinstance(settings, Settings):
        raise HTTPException(status_code=503, detail="misconfigured")
    store = _store(settings)
    try:
        row = store.get(run_id)
    finally:
        store.close()
    if row is None:
        raise HTTPException(status_code=404, detail="pipeline run not found")
    previous = os.environ.get("PREFECT_API_URL")
    if settings.prefect_api_url:
        os.environ["PREFECT_API_URL"] = settings.prefect_api_url
    try:
        try:
            logs = read_flow_logs(row.prefect_flow_run_id)
            for line in logs:
                if user.role not in {"administrator", "ml_engineer"}:
                    line["message"] = f"{row.flow_name} / {row.id} / {row.status}"
                elif re.search(
                    r"(?i)(password|secret|token|authorization|://[^/ ]+@|api[_-]?key)",
                    line.get("message", ""),
                ):
                    line["message"] = "[sensitive log entry withheld]"
            source = "prefect"
            error = None
        except Exception:
            logs = []
            source = "unavailable"
            error = "log service unavailable"
    finally:
        if settings.prefect_api_url:
            if previous is None:
                os.environ.pop("PREFECT_API_URL", None)
            else:
                os.environ["PREFECT_API_URL"] = previous
    return {
        "run_id": row.id,
        "prefect_flow_run_id": row.prefect_flow_run_id,
        "status": row.status,
        "failure_reason": "pipeline failed" if row.failure_reason else None,
        "log_source": source,
        "log_error": error,
        "logs": logs,
    }
