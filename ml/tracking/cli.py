"""Log forecasts and manage champion and challenger aliases."""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import time
from pathlib import Path
from typing import Any

os.environ.setdefault("MLFLOW_DISABLE_AGENT_HINT", "1")

import pandas as pd
import yaml

from ml.forecasting.cli import load_config, resolve_report
from ml.forecasting.holdout import load_locked_holdout
from ml.forecasting.train import finish_selected, validate_candidates
from ml.forecasting.tuning import with_tuning_overrides
from ml.tracking.approvals import ApprovalStore
from ml.tracking.policy import load_policy
from ml.tracking.publish import publish_training
from ml.tracking.registry import alias_version, approve, reject
from ml.training_gate import load_training_frame


def load_yaml(path: Path) -> dict[str, Any]:
    loaded = yaml.safe_load(path.read_text(encoding="utf-8"))
    if not isinstance(loaded, dict):
        raise ValueError(f"{path} must be a mapping")
    return loaded


def server_command(tracking: dict[str, Any], root: Path) -> list[str]:
    """Local database-backed server. Artifact files stay on a local directory."""
    database = (root / str(tracking["tracking_uri"]).removeprefix("sqlite:///")).resolve()
    artifacts = (root / str(tracking["artifact_root"])).resolve()
    database.parent.mkdir(parents=True, exist_ok=True)
    artifacts.mkdir(parents=True, exist_ok=True)
    return [
        sys.executable,
        "-m",
        "mlflow",
        "server",
        "--backend-store-uri",
        f"sqlite:///{database.as_posix()}",
        "--default-artifact-root",
        artifacts.as_uri(),
        "--artifacts-destination",
        str(artifacts),
        "--serve-artifacts",
        "--host",
        str(tracking["host"]),
        "--port",
        str(tracking["port"]),
        "--workers",
        "1",
    ]


def _dataset(report: Any) -> dict[str, Any]:
    return {
        "dataset_version": report.dataset_version,
        "profile": report.profile,
        "source": report.source,
        "outcome": report.outcome,
        "license_note": report.license_note,
        "holdout_start": report.holdout_start,
        "file_checksums": report.file_checksums,
    }


def publish_main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description="Publish RetailOps runs to MLflow")
    parser.add_argument("--data-root", type=Path, default=Path("data"))
    parser.add_argument("--config", type=Path, default=Path("configs/models/phase03.yaml"))
    parser.add_argument("--policy", type=Path, default=Path("configs/registry/acceptance.yaml"))
    parser.add_argument("--tracking", type=Path, default=Path("configs/mlflow/local.yaml"))
    parser.add_argument("--figures", type=Path, default=Path("docs/eda/phase04"))
    parser.add_argument("--output", type=Path, default=Path("models/phase04"))
    parser.add_argument("--tracking-uri", default=None)
    parser.add_argument("--artifact-root", default=None)
    parser.add_argument("--approver", default=None)
    parser.add_argument("--reject-version", default=None)
    parser.add_argument("--reject-reason", default="rejected by operator")
    parser.add_argument("--tune", action="store_true", help="Run the Optuna study first.")
    parser.add_argument("--n-trials", type=int, default=None, help="Trial budget per family.")
    args = parser.parse_args(argv)
    tracking = load_yaml(args.tracking)
    tracking_uri = args.tracking_uri or str(tracking["tracking_uri"])
    artifact_root = (
        args.artifact_root if args.artifact_root is not None else tracking.get("artifact_root")
    )
    if args.tracking_uri and args.tracking_uri.startswith("http"):
        artifact_root = None
    if tracking_uri.startswith("sqlite:///"):
        database = Path(tracking_uri.removeprefix("sqlite:///"))
        if not database.is_absolute():
            database = Path.cwd() / database
        database.parent.mkdir(parents=True, exist_ok=True)
    policy = load_policy(args.policy)
    report = resolve_report(args.data_root, load_config(args.config).get("dataset_version"))
    history = load_training_frame(args.data_root, report)
    dataset = _dataset(report)
    config = with_tuning_overrides(
        load_config(args.config), enable=args.tune, n_trials=args.n_trials
    )
    started = time.perf_counter()
    prepared = validate_candidates(history, config=config, dataset=dataset, figure_dir=args.figures)
    holdout = load_locked_holdout(args.data_root, report)
    payload = finish_selected(
        history,
        holdout,
        prepared,
        config=config,
        dataset=dataset,
        output_dir=args.output,
        figure_dir=args.figures,
    )
    duration = time.perf_counter() - started
    holdout_start = pd.Timestamp(dataset["holdout_start"])
    folds_ok = all(
        pd.Timestamp(fold["validation_end"]) < holdout_start for fold in prepared["full"]["folds"]
    )
    store = ApprovalStore(args.data_root / "registry" / "approvals.sqlite")
    try:
        published = publish_training(
            history=history,
            config=prepared["config"],
            validation=prepared["full"],
            holdout=payload["holdout"],
            selected_model=str(payload["selected_model"]),
            dataset=dataset,
            chart_dir=args.figures,
            training_duration_seconds=duration,
            policy=policy,
            store=store,
            tracking_uri=tracking_uri,
            artifact_root=None if artifact_root is None else str(artifact_root),
            experiment_name=str(tracking["experiment_name"]),
            project_root=Path.cwd(),
            folds_exclude_holdout=folds_ok,
        )
        selected = published["models"][str(payload["selected_model"])]
        decision = selected["evaluation_status"]
        if args.approver and selected["evaluation_status"] == "pending_approval":
            approve(policy.registered_model_name, selected["version"], args.approver, store)
            decision = "approved"
        if args.reject_version:
            reject(
                policy.registered_model_name,
                args.reject_version,
                args.approver or "operator",
                args.reject_reason,
                store,
            )
        summary = {
            "selected_model": payload["selected_model"],
            "decision": decision,
            "champion": alias_version(policy.registered_model_name, "champion"),
            "challenger": alias_version(policy.registered_model_name, "challenger"),
            "training_duration_seconds": duration,
            "git_commit": published["git"]["git_commit"],
            "models": published["models"],
            "validation_wape": {
                name: prepared["full"]["models"][name]["wape"]
                for name in prepared["full"]["models"]
            },
        }
    finally:
        store.close()
    print(json.dumps(summary, indent=2))
    return 0


def main(argv: list[str] | None = None) -> int:
    options = list(sys.argv[1:] if argv is None else argv)
    if not options or options[0] not in {"publish", "serve"}:
        print("usage: python -m ml.tracking.cli publish|serve", file=sys.stderr)
        return 2
    if options[0] == "serve":
        tracking = load_yaml(Path("configs/mlflow/local.yaml"))
        command = server_command(tracking, Path.cwd())
        completed = subprocess.run(command, check=False)
        return int(completed.returncode)
    return publish_main(options[1:])


if __name__ == "__main__":
    sys.exit(main())
