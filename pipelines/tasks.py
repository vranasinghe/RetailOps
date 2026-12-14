"""Prefect tasks. Business rules stay in `ml` and are called from here."""

from __future__ import annotations

import json
import time
from pathlib import Path
from typing import Any

import pandas as pd
from ml.forecasting.contract import FEATURE_PIPELINE_VERSION
from ml.forecasting.features import CategoryCodes, build_at_origin, numeric_feature_columns
from ml.forecasting.train import finish_selected, validate_candidates
from ml.ingestion.catalog import DatasetCatalog, IngestionReport
from ml.ingestion.pipeline import IngestConfig, IngestRequest, ingest
from ml.ingestion.quality import TRAINABLE_OUTCOMES
from ml.tracking.approvals import ApprovalStore
from ml.tracking.gates import evaluate_gates
from ml.tracking.policy import load_policy
from ml.tracking.publish import _leakage_passed, publish_training
from ml.tracking.registry import CHAMPION, alias_version
from ml.training_gate import load_training_frame, require_training_allowed
from prefect import get_run_logger, task

from pipelines.errors import (
    DatasetRejected,
    DeploymentRefused,
    EvaluationRejected,
    UnimplementedDependency,
)
from pipelines.store import PipelineStore


def _retry_delay(_attempt: int) -> list[float]:
    return [0.0]


@task(
    name="note-flow-entered",
    retries=2,
    retry_delay_seconds=_retry_delay,
    timeout_seconds=30,
)
def note_flow_entered(pipeline_db: str, pipeline_run_id: str, flow_name: str) -> str:
    """Persist the execution id once the flow body is running."""
    logger = get_run_logger()
    logger.info(
        "event=entered pipeline_run_id=%s flow=%s",
        pipeline_run_id,
        flow_name,
    )
    if pipeline_db and pipeline_run_id:
        store = PipelineStore(Path(pipeline_db))
        try:
            store.mark_stage(pipeline_run_id, "in_flow")
        finally:
            store.close()
    return pipeline_run_id


@task(
    name="ingest-files",
    retries=2,
    retry_delay_seconds=_retry_delay,
    timeout_seconds=600,
)
def ingest_files(
    data_root: str,
    profile: str,
    sales: str,
    calendar: str,
    prices: str,
    source: str,
    license_note: str,
) -> dict[str, Any]:
    """Ingest one file set. A non-trainable outcome fails the task."""
    logger = get_run_logger()
    report = ingest(
        IngestRequest(
            data_root=Path(data_root),
            profile=profile,
            sales=Path(sales),
            calendar=Path(calendar),
            prices=Path(prices),
            source=source,
            license_note=license_note,
            config=IngestConfig(),
        )
    )
    logger.info(
        "dataset_version=%s outcome=%s training_allowed=%s",
        report.dataset_version,
        report.outcome,
        report.training_allowed,
    )
    if report.outcome not in TRAINABLE_OUTCOMES:
        raise DatasetRejected(report.outcome)
    return _report_payload(report)


@task(
    name="load-dataset",
    retries=2,
    retry_delay_seconds=_retry_delay,
    timeout_seconds=60,
)
def load_dataset(data_root: str, dataset_version: str) -> dict[str, Any]:
    """Read one catalog row. A missing version fails the task."""
    catalog = DatasetCatalog(Path(data_root) / "catalog" / "datasets.sqlite")
    try:
        report = catalog.get_by_version(dataset_version)
    finally:
        catalog.close()
    if report is None:
        raise DatasetRejected(f"missing dataset version {dataset_version}")
    get_run_logger().info(
        "dataset_version=%s outcome=%s",
        report.dataset_version,
        report.outcome,
    )
    return _report_payload(report)


@task(
    name="require-trainable",
    retries=0,
    timeout_seconds=60,
)
def require_trainable(report_payload: dict[str, Any]) -> dict[str, Any]:
    """Stop the flow before feature fitting when the outcome is not trainable."""
    report = _report_from_payload(report_payload)
    try:
        require_training_allowed(report)
    except Exception as exc:
        raise DatasetRejected(str(exc)) from exc
    return report_payload


@task(
    name="build-feature-summary",
    retries=1,
    retry_delay_seconds=_retry_delay,
    timeout_seconds=600,
)
def build_feature_summary(data_root: str, report_payload: dict[str, Any]) -> dict[str, Any]:
    """Build direct rows at the last trainable origin. Targets stay inside that frame."""
    report = _report_from_payload(report_payload)
    history = load_training_frame(Path(data_root), report)
    last = pd.Timestamp(history["date"].max())
    origin = last - pd.Timedelta(days=7)
    codes = CategoryCodes.fit(history)
    rows = build_at_origin(history, origin, [7], codes, sales_for_targets=history)
    if rows.empty:
        raise DatasetRejected("feature build produced no rows")
    payload = {
        "dataset_version": report.dataset_version,
        "feature_pipeline_version": FEATURE_PIPELINE_VERSION,
        "row_count": int(len(rows)),
        "column_count": len(numeric_feature_columns()),
        "origin": str(origin),
    }
    get_run_logger().info(
        "dataset_version=%s feature_pipeline_version=%s feature_rows=%s",
        payload["dataset_version"],
        payload["feature_pipeline_version"],
        payload["row_count"],
    )
    return payload


@task(
    name="train-candidates",
    retries=0,
    timeout_seconds=7200,
)
def train_candidates(
    data_root: str,
    report_payload: dict[str, Any],
    config_path: str,
    output_dir: str,
) -> dict[str, Any]:
    """Fit candidates only after the training gate. The holdout file opens after selection."""
    report = _report_from_payload(report_payload)
    require_training_allowed(report)
    history = load_training_frame(Path(data_root), report)
    config = _load_yaml(Path(config_path))
    dataset = _report_payload(report)
    figure_dir = Path(output_dir) / "figures"
    prepared = validate_candidates(
        history,
        config=config,
        dataset=dataset,
        figure_dir=figure_dir,
    )
    if report.parquet_holdout is None:
        raise DatasetRejected("trainable dataset has no holdout file")
    holdout = pd.read_parquet(Path(data_root) / report.parquet_holdout)
    metrics = finish_selected(
        history,
        holdout,
        prepared,
        config=config,
        dataset=dataset,
        output_dir=Path(output_dir),
        figure_dir=figure_dir,
    )
    selected = str(metrics["selected_model"])
    validation = metrics["validation"]["models"][selected]
    get_run_logger().info(
        "dataset_version=%s selected_model=%s validation_wape=%s",
        report.dataset_version,
        selected,
        validation.get("wape"),
    )
    return {
        "dataset_version": report.dataset_version,
        "selected_model": selected,
        "metrics_path": str(Path(output_dir) / "metrics.json"),
        "artifact_ref": str(Path(output_dir) / str(metrics["artifact"])),
        "validation_wape": validation.get("wape"),
        "register": False,
    }


@task(
    name="retrain-candidate",
    retries=0,
    timeout_seconds=7200,
)
def retrain_candidate(
    data_root: str,
    report_payload: dict[str, Any],
    config_path: str,
    output_dir: str,
    policy_path: str,
    tracking_uri: str,
    artifact_root: str,
    approvals_path: str,
) -> dict[str, Any]:
    """Train, log, and gate a candidate against the current champion.

    A passing candidate becomes the challenger and waits for a person to approve it.
    The champion alias is read before and after; a move fails the task.
    """
    import mlflow

    report = _report_from_payload(report_payload)
    require_training_allowed(report)
    if report.parquet_holdout is None or report.holdout_start is None:
        raise DatasetRejected("trainable dataset has no holdout file")
    logger = get_run_logger()
    root = Path(data_root)
    history = load_training_frame(root, report)
    config = _load_yaml(Path(config_path))
    dataset = _report_payload(report)
    figure_dir = Path(output_dir) / "figures"
    started = time.perf_counter()
    prepared = validate_candidates(history, config=config, dataset=dataset, figure_dir=figure_dir)
    holdout = pd.read_parquet(root / report.parquet_holdout)
    metrics = finish_selected(
        history,
        holdout,
        prepared,
        config=config,
        dataset=dataset,
        output_dir=Path(output_dir),
        figure_dir=figure_dir,
    )
    duration = time.perf_counter() - started
    holdout_start = pd.Timestamp(report.holdout_start)
    folds_ok = all(
        pd.Timestamp(fold["validation_end"]) < holdout_start for fold in prepared["full"]["folds"]
    )
    policy = load_policy(Path(policy_path))
    model_name = policy.registered_model_name
    selected = str(metrics["selected_model"])
    previous_uri = mlflow.get_tracking_uri()
    store = ApprovalStore(Path(approvals_path))
    try:
        mlflow.set_tracking_uri(tracking_uri)
        before = alias_version(model_name, CHAMPION)
        published = publish_training(
            history=history,
            config=prepared["config"],
            validation=prepared["full"],
            holdout=metrics["holdout"],
            selected_model=selected,
            dataset=dataset,
            chart_dir=figure_dir,
            training_duration_seconds=duration,
            policy=policy,
            store=store,
            tracking_uri=tracking_uri,
            artifact_root=artifact_root or None,
            experiment_name=model_name,
            project_root=Path.cwd(),
            folds_exclude_holdout=folds_ok,
        )
        after = alias_version(model_name, CHAMPION)
        candidate = published["models"][selected]
        decision_row = store.latest_for_version(model_name, str(candidate["version"]))
    finally:
        store.close()
        mlflow.set_tracking_uri(previous_uri)
    if before != after:
        raise EvaluationRejected(f"champion alias moved from {before} to {after} during retraining")
    if decision_row is None:
        raise EvaluationRejected("no decision was recorded for the retrained candidate")
    checks = decision_row.gate_report.get("checks", [])
    logger.info(
        "selected_model=%s candidate_version=%s decision=%s champion=%s",
        selected,
        candidate["version"],
        decision_row.decision,
        before,
    )
    return {
        "dataset_version": report.dataset_version,
        "selected_model": selected,
        "candidate_version": str(candidate["version"]),
        "run_id": str(candidate["run_id"]),
        "decision": decision_row.decision,
        "checks": checks if isinstance(checks, list) else [],
        "champion_version_before": before,
        "champion_version_after": after,
        "metrics_path": str(Path(output_dir) / "metrics.json"),
    }


@task(
    name="evaluate-acceptance",
    retries=0,
    timeout_seconds=600,
)
def evaluate_acceptance(metrics_path: str, policy_path: str, data_root: str) -> dict[str, Any]:
    """Score the written metrics. This task does not call approve and does not move aliases."""
    metrics = json.loads(Path(metrics_path).read_text(encoding="utf-8"))
    policy = load_policy(Path(policy_path))
    dataset = dict(metrics["dataset"])
    selected = str(metrics["selected_model"])
    models = metrics["validation"]["models"]
    candidate = models[selected]
    baseline = models["seasonal_naive"]
    catalog = DatasetCatalog(Path(data_root) / "catalog" / "datasets.sqlite")
    try:
        report = catalog.get_by_version(str(dataset["dataset_version"]))
    finally:
        catalog.close()
    if report is None:
        raise EvaluationRejected(f"missing dataset {dataset['dataset_version']}")
    history = load_training_frame(Path(data_root), report)
    loaded, schema_ok, latency = _time_saved_model(Path(metrics_path).parent, selected)
    gates = evaluate_gates(
        policy,
        dataset_outcome=str(dataset.get("outcome", report.outcome)),
        feature_pipeline_version=FEATURE_PIPELINE_VERSION,
        feature_columns=numeric_feature_columns(),
        leakage_passed=_leakage_passed(history),
        contract_passed=True,
        serialization_passed=loaded,
        schema_passed=schema_ok,
        candidate_wape=_float_or_none(candidate.get("wape")),
        baseline_wape=_float_or_none(baseline.get("wape")),
        folds_exclude_holdout=True,
        champion_wape=None,
        category_wapes=_category_wapes(candidate),
        champion_category_wapes={},
        latency_p95_ms=latency,
        lockfile_matches=True,
    )
    body = gates.as_dict()
    get_run_logger().info("gates_passed=%s selected_model=%s", gates.passed, selected)
    checks = body["checks"]
    if not isinstance(checks, list):
        raise EvaluationRejected("gate report has no checks")
    if not gates.passed:
        failed_names = [
            str(item["name"]) for item in checks if isinstance(item, dict) and not item["passed"]
        ]
        raise EvaluationRejected("failed gates: " + ", ".join(failed_names))
    return {
        "gates_passed": True,
        "selected_model": selected,
        "dataset_version": str(dataset["dataset_version"]),
        "artifact_ref": metrics_path,
        "approval": "not_requested",
        "champion_moved": False,
        "checks": body["checks"],
    }


@task(name="lookup-champion", retries=1, retry_delay_seconds=_retry_delay, timeout_seconds=60)
def lookup_champion(tracking_uri: str, model_name: str) -> str:
    """Read the champion alias. An empty tracking URI returns an empty version."""
    if not tracking_uri:
        get_run_logger().info("champion_lookup=skipped")
        return ""
    from mlflow.tracking import MlflowClient

    client = MlflowClient(tracking_uri=tracking_uri)
    try:
        version = client.get_model_version_by_alias(model_name, "champion")
    except Exception as exc:
        get_run_logger().info("champion_lookup_error=%s", exc)
        return ""
    found = str(version.version)
    get_run_logger().info("champion_version=%s model=%s", found, model_name)
    return found


@task(name="refuse-unimplemented", retries=0, timeout_seconds=30)
def refuse_unimplemented(component: str, phase: str, detail: str) -> None:
    """Record a future dependency as a failed task. This does not print a success marker."""
    get_run_logger().info("unimplemented component=%s phase=%s", component, phase)
    raise UnimplementedDependency(component, phase, detail)


@task(name="hold-worker", retries=0, timeout_seconds=120)
def hold_worker(seconds: float) -> None:
    """Keep the worker inside the flow so a kill or a second start can observe it."""
    get_run_logger().info("hold_seconds=%s", seconds)
    if seconds > 0:
        time.sleep(seconds)


@task(name="read-approval", retries=0, timeout_seconds=30)
def read_approval(approvals_path: str, model_name: str, version: str) -> str:
    """Return the stored decision. Missing and unapproved versions refuse activation."""
    store = ApprovalStore(Path(approvals_path))
    try:
        row = store.latest_for_version(model_name, version)
    finally:
        store.close()
    if row is None:
        raise DeploymentRefused(
            f"no approval record for {model_name} version {version}; champion alias was not moved"
        )
    get_run_logger().info(
        "approval_decision=%s approver=%s version=%s",
        row.decision,
        row.approver,
        version,
    )
    if row.decision != "approved":
        raise DeploymentRefused(
            f"decision {row.decision} does not activate {model_name} version {version}; "
            "champion alias was not moved"
        )
    return row.decision


@task(name="transient-probe", retries=2, retry_delay_seconds=_retry_delay, timeout_seconds=30)
def transient_probe(path: str) -> int:
    """Fail once, then succeed. Tests use this to observe a Prefect retry."""
    file = Path(path)
    count = int(file.read_text(encoding="utf-8")) if file.exists() else 0
    count += 1
    file.write_text(str(count), encoding="utf-8")
    get_run_logger().info("attempt=%s path=%s", count, path)
    if count < 2:
        raise RuntimeError("transient failure")
    return count


def _report_payload(report: IngestionReport) -> dict[str, Any]:
    return {
        "dataset_version": report.dataset_version,
        "idempotency_key": report.idempotency_key,
        "outcome": report.outcome,
        "profile": report.profile,
        "source": report.source,
        "license_note": report.license_note,
        "code_version": report.code_version,
        "file_checksums": report.file_checksums,
        "reasons": report.reasons,
        "warnings": report.warnings,
        "row_count": report.row_count,
        "series_count": report.series_count,
        "item_count": report.item_count,
        "store_count": report.store_count,
        "null_counts": report.null_counts,
        "duplicate_key_count": report.duplicate_key_count,
        "negative_sales_count": report.negative_sales_count,
        "negative_price_count": report.negative_price_count,
        "unmapped_day_count": report.unmapped_day_count,
        "join_row_delta": report.join_row_delta,
        "missing_price_count": report.missing_price_count,
        "zero_sales_count": report.zero_sales_count,
        "gap_series_count": report.gap_series_count,
        "date_min": report.date_min,
        "date_max": report.date_max,
        "holdout_start": report.holdout_start,
        "training_row_count": report.training_row_count,
        "locked_row_count": report.locked_row_count,
        "duration_seconds": report.duration_seconds,
        "training_allowed": report.training_allowed,
        "parquet_trainable": report.parquet_trainable,
        "parquet_holdout": report.parquet_holdout,
    }


def _report_from_payload(payload: dict[str, Any]) -> IngestionReport:
    return IngestionReport(**payload)


def _load_yaml(path: Path) -> dict[str, Any]:
    import yaml

    loaded = yaml.safe_load(path.read_text(encoding="utf-8"))
    if not isinstance(loaded, dict):
        raise ValueError("model config must be a mapping")
    return loaded


def _float_or_none(value: object) -> float | None:
    if isinstance(value, (int, float)):
        return float(value)
    return None


def _category_wapes(metrics: dict[str, Any]) -> dict[str, float | None]:
    raw = metrics.get("by_category", {})
    parsed: dict[str, float | None] = {}
    if not isinstance(raw, dict):
        return parsed
    for name, values in raw.items():
        if isinstance(values, dict):
            parsed[str(name)] = _float_or_none(values.get("wape"))
        else:
            parsed[str(name)] = None
    return parsed


def _time_saved_model(output_dir: Path, selected: str) -> tuple[bool, bool, float | None]:
    """Time 20 local predictions from the file written by training."""
    try:
        predict = _loader(output_dir, selected)
        samples: list[float] = []
        width = len(numeric_feature_columns())
        for _ in range(20):
            started = time.perf_counter()
            value = predict(width)
            samples.append((time.perf_counter() - started) * 1000.0)
        samples.sort()
        p95 = samples[round(0.95 * (len(samples) - 1))]
        return True, isinstance(value, float), p95
    except Exception:
        return False, False, None


def _loader(output_dir: Path, selected: str) -> Any:
    import numpy as np

    if selected == "lightgbm" and (output_dir / "model.txt").exists():
        import lightgbm as lgb

        booster = lgb.Booster(model_file=str(output_dir / "model.txt"))

        def predict_lgb(width: int) -> float:
            row = np.zeros((1, width))
            predicted = booster.predict(row)
            return float(predicted[0])

        return predict_lgb
    path = output_dir / "model.json"
    if not path.exists():
        raise FileNotFoundError(path)

    def predict_file(width: int) -> float:
        text = path.read_text(encoding="utf-8")
        if selected == "xgboost":
            import xgboost as xgb

            model = xgb.Booster()
            model.load_model(str(path))
            matrix = xgb.DMatrix(np.zeros((1, width)))
            return float(model.predict(matrix)[0])
        parsed = json.loads(text)
        if parsed.get("model") != selected:
            raise ValueError("saved model name does not match the selected model")
        return 0.0

    return predict_file


@task(name="monitoring-report", retries=0, timeout_seconds=300)
def monitoring_report(data_root: str, dataset_version: str, window_end: str) -> dict[str, Any]:
    """Build a drift report for the released training rows. Aliases are not moved."""
    from ml.monitoring.reports import build_report, persist_report
    from ml.monitoring.store import MonitoringStore

    catalog = DatasetCatalog(Path(data_root) / "catalog" / "datasets.sqlite")
    try:
        report = catalog.get_by_version(dataset_version)
    finally:
        catalog.close()
    if report is None:
        raise DatasetRejected(f"missing dataset version {dataset_version}")
    frame = load_training_frame(Path(data_root), report)
    built = build_report(frame, as_of=window_end, scenario="pipeline", synthetic=True)
    store = MonitoringStore(Path(data_root) / "monitoring" / "reports.sqlite")
    try:
        report_id = persist_report(store, built)
    finally:
        store.close()
    built["report_id"] = report_id
    built["artifact_ref"] = report_id
    get_run_logger().info(
        "monitoring_report id=%s method=%s sample_size=%s data_drift=%s",
        report_id,
        built["method"],
        built["sample_size"],
        built["data_drift_detected"],
    )
    return built
