"""Pipeline start boundary.

A missing Prefect URL is stored as a recorded request. It is not a running flow.
"""

from __future__ import annotations

from typing import Protocol


class OrchestrationGateway(Protocol):
    def accept(
        self, flow_name: str, idempotency_key: str, parameters: dict[str, str]
    ) -> dict[str, str | None]: ...

    def list_runs(self) -> list[dict[str, str | None]]: ...


class RecordingOrchestration:
    """Records a pipeline request.

    `configured` is true when `RETAILOPS_PREFECT_API_URL` is set. This class still
    does not submit a flow. Start flows with `python -m pipelines.cli`.
    """

    def __init__(self, *, configured: bool) -> None:
        self.configured = configured
        self.accepted: list[str] = []

    def accept(
        self, flow_name: str, idempotency_key: str, parameters: dict[str, str]
    ) -> dict[str, str | None]:
        del parameters
        self.accepted.append(flow_name)
        return {
            "status": "recorded",
            "prefect_flow_run_id": None,
            "idempotency_key": idempotency_key,
        }

    def list_runs(self) -> list[dict[str, str | None]]:
        return [
            {"flow_name": name, "status": "recorded", "prefect_flow_run_id": None}
            for name in self.accepted
        ]
