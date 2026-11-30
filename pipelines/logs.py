"""Read flow logs from the Prefect API. The application table does not copy them."""

from __future__ import annotations

from uuid import UUID


def read_flow_logs(flow_run_id: str | None, *, limit: int = 200) -> list[dict[str, str]]:
    """Return Prefect log lines for one flow run. An empty id yields an empty list."""
    if not flow_run_id:
        return []
    from prefect.client.orchestration import get_client
    from prefect.client.schemas.filters import LogFilter, LogFilterFlowRunId

    with get_client(sync_client=True) as client:
        entries = client.read_logs(
            log_filter=LogFilter(flow_run_id=LogFilterFlowRunId(any_=[UUID(flow_run_id)])),
            limit=limit,
        )
    lines: list[dict[str, str]] = []
    for entry in entries:
        timestamp = getattr(entry, "timestamp", None)
        lines.append(
            {
                "timestamp": "" if timestamp is None else str(timestamp),
                "level": str(getattr(entry, "level", "")),
                "message": str(getattr(entry, "message", "")),
            }
        )
    return lines
