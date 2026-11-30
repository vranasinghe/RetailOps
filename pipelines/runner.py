"""Start a flow once per idempotency key and persist the terminal state."""

from __future__ import annotations

import json
import logging
import os
from collections.abc import Callable
from typing import Any

from pipelines.store import PipelineRun, PipelineStore

logger = logging.getLogger("retailops.pipelines")


def execute(
    flow: Callable[..., Any],
    store: PipelineStore,
    idempotency_key: str,
    *,
    single_flight: bool = False,
    **parameters: Any,
) -> PipelineRun:
    """Run `flow` unless this key, or an active single-flight run, already exists."""
    flow_name = str(getattr(flow, "name", getattr(flow, "__name__", "flow")))
    row, created = store.begin(
        flow_name,
        idempotency_key,
        os.getpid(),
        single_flight=single_flight,
    )
    if not created:
        reused = store.get(row.id)
        if reused is None:
            raise RuntimeError("existing pipeline run disappeared")
        reused.reused = True
        logger.info(
            "event=reuse pipeline_run_id=%s flow=%s idempotency_key=%s status=%s",
            reused.id,
            reused.flow_name,
            reused.idempotency_key,
            reused.status,
        )
        return reused
    logger.info(
        "event=start pipeline_run_id=%s flow=%s idempotency_key=%s worker_pid=%s",
        row.id,
        flow_name,
        idempotency_key,
        os.getpid(),
    )
    call_parameters = dict(parameters)
    call_parameters["pipeline_run_id"] = row.id
    call_parameters["pipeline_db"] = str(store.path)
    try:
        state = flow(**call_parameters, return_state=True)
    except Exception as exc:
        reason = f"{type(exc).__name__}: {exc}"
        store.fail(row.id, reason, None)
        logger.info(
            "event=fail pipeline_run_id=%s flow=%s reason=%s",
            row.id,
            flow_name,
            reason,
        )
        failed = store.get(row.id)
        if failed is None:
            raise RuntimeError("failed pipeline run disappeared") from exc
        return failed
    prefect_id = _flow_run_id(state)
    if bool(state.is_completed()):
        result = state.result(raise_on_failure=False)
        artifact = _artifact(result)
        store.complete(row.id, prefect_id, artifact, _json(result))
        logger.info(
            "event=complete pipeline_run_id=%s prefect_flow_run_id=%s flow=%s artifact=%s",
            row.id,
            prefect_id,
            flow_name,
            artifact,
        )
    else:
        reason = _failure_message(state)
        store.fail(row.id, reason, prefect_id)
        logger.info(
            "event=fail pipeline_run_id=%s prefect_flow_run_id=%s flow=%s reason=%s",
            row.id,
            prefect_id,
            flow_name,
            reason,
        )
    stored = store.get(row.id)
    if stored is None:
        raise RuntimeError("pipeline run disappeared after execution")
    return stored


def _flow_run_id(state: Any) -> str | None:
    details = getattr(state, "state_details", None)
    if details is None:
        return None
    value = getattr(details, "flow_run_id", None)
    return None if value is None else str(value)


def _failure_message(state: Any) -> str:
    message = getattr(state, "message", None)
    name = getattr(state, "name", "failed")
    if message:
        return f"{name}: {message}"
    return str(name)


def _artifact(result: Any) -> str | None:
    if isinstance(result, dict):
        for key in ("artifact_ref", "metrics_path", "dataset_version"):
            value = result.get(key)
            if isinstance(value, str) and value:
                return value
    return None


def _json(result: Any) -> str:
    return json.dumps(result, sort_keys=True, default=str)
