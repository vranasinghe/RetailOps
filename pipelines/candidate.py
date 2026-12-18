"""Run from a trusted scheduler after an ingestion or monitoring window."""

import argparse
import os
from pathlib import Path

from ml.monitoring.policy import load_policy
from ml.monitoring.store import MonitoringStore
from ml.monitoring.triggers import consider_retrain

from pipelines.cli import main as launch
from pipelines.policy import RETRAINING
from pipelines.store import RUNNING, PipelineStore


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "reason",
        choices=["manual", "scheduled", "new_data", "sustained_drift", "performance_degradation"],
    )
    parser.add_argument("version")
    parser.add_argument("new_rows", type=int)
    parser.add_argument("window")
    args = parser.parse_args()
    uri = os.environ["RETAILOPS_MLFLOW_TRACKING_URI"]
    if not uri:
        raise ValueError("tracking required")
    runs = PipelineStore(Path("data/pipelines/runs.sqlite"))
    try:
        busy = any(r.flow_name == RETRAINING and r.status == RUNNING for r in runs.list_runs())
    finally:
        runs.close()
    store = MonitoringStore(
        Path(os.getenv("RETAILOPS_MONITORING_DB", "data/monitoring/reports.sqlite"))
    )
    try:
        result = consider_retrain(
            store,
            load_policy(Path("configs/monitoring/policy.yaml")),
            reason=args.reason,
            new_rows=args.new_rows,
            already_running=busy,
            manual_override=args.reason == "manual",
        )
    finally:
        store.close()
    print(result["status"])
    if result["status"] != "requested":
        return 0
    return launch(
        [
            "retrain",
            "--data-root",
            "data",
            "--dataset-version",
            args.version,
            "--request-id",
            result["id"],
            "--tracking-uri",
            uri,
            "--key",
            f"candidate-{args.version}-{args.window}",
        ]
    )


if __name__ == "__main__":
    raise SystemExit(main())
