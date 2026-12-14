"""Local Prefect server helper and flow runner.

The server process is started with an argument list. The workspace path contains
a space, so this module does not replace the current process image.
"""

from __future__ import annotations

import argparse
import json
import logging
import subprocess
import sys
from collections.abc import Callable
from pathlib import Path
from typing import Any

from pipelines.flows import (
    deployment_flow,
    evaluation_flow,
    features_flow,
    forecast_flow,
    ingestion_flow,
    monitoring_flow,
    retraining_flow,
    training_flow,
    validation_flow,
)
from pipelines.policy import RETRAINING_LIMIT, RETRAINING_LIMIT_SLOTS, WORK_POOL
from pipelines.runner import execute
from pipelines.store import PipelineStore

logger = logging.getLogger("retailops.pipelines")


def serve(host: str, port: int) -> int:
    """Run the self-hosted Prefect server in this process tree."""
    command = [
        sys.executable,
        "-m",
        "prefect",
        "server",
        "start",
        "--host",
        host,
        "--port",
        str(port),
    ]
    logger.info("event=server_start command=%s", " ".join(command))
    completed = subprocess.run(command, check=False)
    return int(completed.returncode)


def ensure_limit() -> None:
    """Create the retraining concurrency limit on the configured Prefect API."""
    from prefect.client.orchestration import get_client

    with get_client(sync_client=True) as client:
        client.upsert_global_concurrency_limit_by_name(RETRAINING_LIMIT, RETRAINING_LIMIT_SLOTS)
    logger.info(
        "event=concurrency_limit name=%s slots=%s",
        RETRAINING_LIMIT,
        RETRAINING_LIMIT_SLOTS,
    )


def ensure_work_pool() -> None:
    """Create the process work pool when it is missing."""
    from prefect.client.orchestration import get_client
    from prefect.client.schemas.actions import WorkPoolCreate

    with get_client(sync_client=True) as client:
        try:
            client.read_work_pool(WORK_POOL)
            logger.info("event=work_pool name=%s state=present", WORK_POOL)
            return
        except Exception:
            client.create_work_pool(WorkPoolCreate(name=WORK_POOL, type="process"))
    logger.info("event=work_pool name=%s state=created type=process", WORK_POOL)


def reconcile(database: Path) -> list[dict[str, str | None]]:
    store = PipelineStore(database)
    try:
        changed = store.reconcile()
    finally:
        store.close()
    return [
        {"id": row.id, "status": row.status, "failure_reason": row.failure_reason}
        for row in changed
    ]


def _run(
    flow: Callable[..., Any],
    database: Path,
    key: str,
    *,
    single_flight: bool,
    parameters: dict[str, Any],
) -> int:
    store = PipelineStore(database)
    try:
        row = execute(flow, store, key, single_flight=single_flight, **parameters)
    finally:
        store.close()
    print(
        json.dumps(
            {
                "id": row.id,
                "flow_name": row.flow_name,
                "status": row.status,
                "reused": row.reused,
                "prefect_flow_run_id": row.prefect_flow_run_id,
                "failure_reason": row.failure_reason,
                "artifact_ref": row.artifact_ref,
                "stage": row.stage,
            },
            indent=2,
        )
    )
    return 0 if row.status == "completed" or row.reused else 1


def main(argv: list[str] | None = None) -> int:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s %(message)s",
    )
    parser = argparse.ArgumentParser(description="RetailOps Prefect workflows")
    parser.add_argument("--database", default="data/pipelines/runs.sqlite")
    sub = parser.add_subparsers(dest="command", required=True)

    server = sub.add_parser("serve")
    server.add_argument("--host", default="127.0.0.1")
    server.add_argument("--port", type=int, default=4200)

    sub.add_parser("ensure-infrastructure")
    sub.add_parser("reconcile")

    ingest = sub.add_parser("ingest")
    ingest.add_argument("--data-root", required=True)
    ingest.add_argument("--profile", required=True)
    ingest.add_argument("--sales", required=True)
    ingest.add_argument("--calendar", required=True)
    ingest.add_argument("--prices", required=True)
    ingest.add_argument("--source", required=True)
    ingest.add_argument("--license-note", required=True)
    ingest.add_argument("--key", required=True)

    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--data-root", required=True)
    common.add_argument("--dataset-version", required=True)
    common.add_argument("--key", required=True)

    sub.add_parser("validate", parents=[common])
    sub.add_parser("features", parents=[common])

    train = sub.add_parser("train", parents=[common])
    train.add_argument("--config", required=True)
    train.add_argument("--output-dir", required=True)

    evaluate = sub.add_parser("evaluate")
    evaluate.add_argument("--data-root", required=True)
    evaluate.add_argument("--metrics", required=True)
    evaluate.add_argument("--policy", required=True)
    evaluate.add_argument("--key", required=True)

    forecast = sub.add_parser("forecast", parents=[common])
    forecast.add_argument("--origin", required=True)
    forecast.add_argument("--tracking-uri", default="")
    forecast.add_argument("--model-name", default="retailops-demand")

    monitor = sub.add_parser("monitor", parents=[common])
    monitor.add_argument("--window-end", required=True)

    retrain = sub.add_parser("retrain", parents=[common])
    retrain.add_argument("--request-id", required=True)
    retrain.add_argument("--hold-seconds", type=float, default=0)
    retrain.add_argument("--config", default="configs/models/phase03.yaml")
    retrain.add_argument("--output-dir", default="")
    retrain.add_argument("--policy", default="configs/registry/acceptance.yaml")
    retrain.add_argument("--tracking-uri", default="")
    retrain.add_argument("--artifact-root", default="")
    retrain.add_argument("--approvals", default="")

    deploy = sub.add_parser("deploy")
    deploy.add_argument("--model-name", default="retailops-demand")
    deploy.add_argument("--version", required=True)
    deploy.add_argument("--approvals", required=True)
    deploy.add_argument("--key", required=True)

    args = parser.parse_args(argv)
    database = Path(args.database)
    if args.command == "serve":
        return serve(args.host, args.port)
    if args.command == "ensure-infrastructure":
        ensure_limit()
        ensure_work_pool()
        return 0
    if args.command == "reconcile":
        print(json.dumps(reconcile(database), indent=2))
        return 0
    if args.command == "ingest":
        return _run(
            ingestion_flow,
            database,
            args.key,
            single_flight=False,
            parameters={
                "data_root": args.data_root,
                "profile": args.profile,
                "sales": args.sales,
                "calendar": args.calendar,
                "prices": args.prices,
                "source": args.source,
                "license_note": args.license_note,
            },
        )
    if args.command == "validate":
        return _run(
            validation_flow,
            database,
            args.key,
            single_flight=False,
            parameters={"data_root": args.data_root, "dataset_version": args.dataset_version},
        )
    if args.command == "features":
        return _run(
            features_flow,
            database,
            args.key,
            single_flight=False,
            parameters={"data_root": args.data_root, "dataset_version": args.dataset_version},
        )
    if args.command == "train":
        return _run(
            training_flow,
            database,
            args.key,
            single_flight=False,
            parameters={
                "data_root": args.data_root,
                "dataset_version": args.dataset_version,
                "config_path": args.config,
                "output_dir": args.output_dir,
            },
        )
    if args.command == "evaluate":
        return _run(
            evaluation_flow,
            database,
            args.key,
            single_flight=False,
            parameters={
                "data_root": args.data_root,
                "metrics_path": args.metrics,
                "policy_path": args.policy,
            },
        )
    if args.command == "forecast":
        return _run(
            forecast_flow,
            database,
            args.key,
            single_flight=False,
            parameters={
                "data_root": args.data_root,
                "dataset_version": args.dataset_version,
                "origin": args.origin,
                "tracking_uri": args.tracking_uri,
                "model_name": args.model_name,
            },
        )
    if args.command == "monitor":
        return _run(
            monitoring_flow,
            database,
            args.key,
            single_flight=False,
            parameters={
                "data_root": args.data_root,
                "dataset_version": args.dataset_version,
                "window_end": args.window_end,
            },
        )
    if args.command == "retrain":
        return _run(
            retraining_flow,
            database,
            args.key,
            single_flight=True,
            parameters={
                "data_root": args.data_root,
                "dataset_version": args.dataset_version,
                "request_id": args.request_id,
                "config_path": args.config,
                "output_dir": args.output_dir,
                "policy_path": args.policy,
                "tracking_uri": args.tracking_uri,
                "artifact_root": args.artifact_root,
                "approvals_path": args.approvals,
                "hold_seconds": args.hold_seconds,
            },
        )
    if args.command == "deploy":
        return _run(
            deployment_flow,
            database,
            args.key,
            single_flight=False,
            parameters={
                "model_name": args.model_name,
                "version": args.version,
                "approvals_path": args.approvals,
            },
        )
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
