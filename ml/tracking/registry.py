"""Model registry aliases, lineage, and approval decisions.

Stage transition methods are intentionally unused. Champion and challenger are aliases.
"""

from __future__ import annotations

import json
import os
import re
import time
from pathlib import Path
from typing import Any

os.environ.setdefault("MLFLOW_DISABLE_AGENT_HINT", "1")

import mlflow
import pandas as pd
from mlflow.exceptions import MlflowException

from ml.forecasting.contract import FEATURE_PIPELINE_VERSION, PREDICTION_COLUMN
from ml.forecasting.features import numeric_feature_columns
from ml.tracking.approvals import ApprovalStore
from ml.tracking.checksum import ArtifactChecksumError, directory_sha256
from ml.tracking.gates import GateReport, evaluate_gates
from ml.tracking.policy import AcceptancePolicy

CHAMPION = "champion"
CHALLENGER = "challenger"


class PromotionRefused(RuntimeError):
    """The version cannot move to challenger or champion."""


def _client() -> mlflow.MlflowClient:
    return mlflow.MlflowClient()


def _tags(version: Any) -> dict[str, str]:
    raw = getattr(version, "tags", {})
    if isinstance(raw, dict):
        return {str(key): str(value) for key, value in raw.items()}
    return {str(item.key): str(item.value) for item in raw}


def alias_version(model_name: str, alias: str) -> str | None:
    try:
        version = _client().get_model_version_by_alias(model_name, alias)
    except MlflowException:
        return None
    return str(version.version)


def ensure_registered_model(model_name: str) -> None:
    client = _client()
    try:
        client.create_registered_model(model_name)
    except MlflowException:
        return


def register_logged_model(
    *,
    model_name: str,
    model_uri: str,
    run_id: str,
    artifact_sha256: str,
    lineage: dict[str, str],
    validation_wape: float | None,
    category_wapes: dict[str, float | None],
) -> str:
    """Create a registry version and copy lineage onto it. Does not assign an alias."""
    ensure_registered_model(model_name)
    client = _client()
    created = client.create_model_version(model_name, source=model_uri, run_id=run_id)
    version = str(created.version)
    tags = dict(lineage)
    tags["artifact_sha256"] = artifact_sha256
    tags["run_id"] = run_id
    tags["evaluation_status"] = "logged"
    tags["feature_pipeline_version"] = lineage.get(
        "feature_pipeline_version", FEATURE_PIPELINE_VERSION
    )
    if validation_wape is not None:
        tags["validation_wape"] = str(validation_wape)
    tags["category_wapes"] = json.dumps(category_wapes, sort_keys=True)
    for key, value in tags.items():
        client.set_model_version_tag(model_name, version, key, value[:5000])
    return version


def champion_snapshot(model_name: str) -> dict[str, Any] | None:
    version = alias_version(model_name, CHAMPION)
    if version is None:
        return None
    current = _client().get_model_version(model_name, version)
    tags = _tags(current)
    wape = tags.get("validation_wape")
    categories = json.loads(tags.get("category_wapes", "{}"))
    return {
        "version": version,
        "wape": None if wape is None else float(wape),
        "category_wapes": {str(key): value for key, value in categories.items()},
    }


def _verified_load(uri: str, expected: str) -> Any:
    if not re.fullmatch(r"runs:/[a-f0-9]{32}/model", uri) or not re.fullmatch(
        r"[a-f0-9]{64}", expected
    ):
        raise ArtifactChecksumError("untrusted model source or digest")
    local = Path(mlflow.artifacts.download_artifacts(artifact_uri=uri))
    if local.is_symlink() or any(p.is_symlink() for p in local.rglob("*")):
        raise ArtifactChecksumError("linked model artifact refused")
    if directory_sha256(local) != expected:
        raise ArtifactChecksumError("model checksum mismatch")
    return mlflow.pyfunc.load_model(str(local))


def verified_version(version: Any) -> Any:
    run_id = str(version.run_id)
    tags = _tags(version)
    if str(version.source) != f"runs:/{run_id}/model" or tags.get("run_id") != run_id:
        raise ArtifactChecksumError("model source does not match its registered run")
    expected = tags.get("artifact_sha256", "")
    if not expected or _client().get_run(run_id).data.tags.get("artifact_sha256") != expected:
        raise ArtifactChecksumError("missing or inconsistent artifact checksum")
    return _verified_load(str(version.source), expected)


def smoke_check(
    model_uri: str, sample: pd.DataFrame, expected: str
) -> tuple[bool, bool, float | None]:
    """Load the pyfunc model, predict one row, and time a small batch."""
    try:
        loaded = _verified_load(model_uri, expected)
        samples: list[float] = []
        result = None
        for _ in range(20):
            started = time.perf_counter()
            result = loaded.predict(sample)
            samples.append((time.perf_counter() - started) * 1000.0)
        samples.sort()
        p95 = samples[round(0.95 * (len(samples) - 1))]
    except Exception:
        return False, False, None
    if not isinstance(result, pd.DataFrame) or PREDICTION_COLUMN not in result.columns:
        return True, False, p95
    values = result[PREDICTION_COLUMN]
    schema_ok = len(result.index) == 1 and str(values.dtype).startswith("float")
    return True, schema_ok, p95


def load_checked(model_name: str, alias: str) -> Any:
    """Load an alias only when the downloaded artifact matches the registered checksum."""
    client = _client()
    version = client.get_model_version_by_alias(model_name, alias)
    return verified_version(version)


def submit_candidate(
    *,
    policy: AcceptancePolicy,
    store: ApprovalStore,
    model_name: str,
    version: str,
    run_id: str,
    dataset_version: str,
    dataset_checksum: str,
    dataset_outcome: str,
    feature_columns: list[str],
    leakage_passed: bool,
    contract_passed: bool,
    serialization_passed: bool,
    schema_passed: bool,
    candidate_wape: float | None,
    baseline_wape: float | None,
    folds_exclude_holdout: bool,
    category_wapes: dict[str, float | None],
    latency_p95_ms: float | None,
    lockfile_matches: bool,
    assign_challenger: bool,
) -> GateReport:
    """Reject a failed candidate. A passing selected candidate becomes the challenger."""
    incumbent = champion_snapshot(model_name)
    report = evaluate_gates(
        policy,
        dataset_outcome=dataset_outcome,
        feature_pipeline_version=FEATURE_PIPELINE_VERSION,
        feature_columns=feature_columns,
        leakage_passed=leakage_passed,
        contract_passed=contract_passed,
        serialization_passed=serialization_passed,
        schema_passed=schema_passed,
        candidate_wape=candidate_wape,
        baseline_wape=baseline_wape,
        folds_exclude_holdout=folds_exclude_holdout,
        champion_wape=None if incumbent is None else incumbent["wape"],
        category_wapes=category_wapes,
        champion_category_wapes={} if incumbent is None else incumbent["category_wapes"],
        latency_p95_ms=latency_p95_ms,
        lockfile_matches=lockfile_matches,
    )
    client = _client()
    snapshot = {"wape": candidate_wape, "baseline_wape": baseline_wape}
    if not report.passed or not assign_challenger:
        decision = "rejected" if not report.passed else "eligible"
        reason = (
            "gate failed"
            if not report.passed
            else "passed gates and was not the selected candidate"
        )
        client.set_model_version_tag(model_name, version, "evaluation_status", decision)
        store.record(
            registered_model=model_name,
            model_version=version,
            run_id=run_id,
            dataset_version=dataset_version,
            feature_pipeline_version=FEATURE_PIPELINE_VERSION,
            decision=decision,
            approver=None,
            reason=reason,
            metric_snapshot=snapshot,
            dataset_checksum=dataset_checksum,
            gate_report=report.as_dict(),
        )
        return report
    client.set_model_version_tag(
        model_name, version, "evaluated_against", str(incumbent["version"]) if incumbent else "none"
    )
    client.set_registered_model_alias(model_name, CHALLENGER, version)
    client.set_model_version_tag(model_name, version, "evaluation_status", "pending_approval")
    store.record(
        registered_model=model_name,
        model_version=version,
        run_id=run_id,
        dataset_version=dataset_version,
        feature_pipeline_version=FEATURE_PIPELINE_VERSION,
        decision="pending_approval",
        approver=None,
        reason="gates passed",
        metric_snapshot=snapshot,
        dataset_checksum=dataset_checksum,
        gate_report=report.as_dict(),
    )
    return report


def approve(model_name: str, version: str, approver: str, store: ApprovalStore) -> str:
    """Record approval, then move the champion alias. A failed move stays pending."""
    if not approver.strip():
        raise PromotionRefused("approver is required")
    current = store.latest_for_version(model_name, version)
    if current is None or current.decision != "pending_approval":
        raise PromotionRefused("only a pending challenger can be approved")
    if not bool(current.gate_report.get("passed")):
        raise PromotionRefused("stored gate report did not pass")
    if alias_version(model_name, CHALLENGER) != version:
        raise PromotionRefused("version is not the current challenger")
    previous = alias_version(model_name, CHAMPION)
    store.update_decision(current.decision_id, "approval_recorded_alias_pending", current.reason)
    try:
        _client().set_registered_model_alias(model_name, CHAMPION, version)
    except MlflowException as exc:
        store.update_decision(
            current.decision_id,
            "approval_recorded_alias_pending",
            f"alias update failed: {exc}",
        )
        if alias_version(model_name, CHAMPION) != previous:
            raise PromotionRefused("champion alias changed during a failed update") from exc
        raise PromotionRefused("champion alias was not moved") from exc
    store.update_decision(current.decision_id, "approved", f"approved by {approver}")
    _client().set_model_version_tag(model_name, version, "evaluation_status", "approved")
    _client().set_model_version_tag(model_name, version, "approver", approver[:500])
    return version


def reject(model_name: str, version: str, approver: str, reason: str, store: ApprovalStore) -> None:
    """Record rejection. The champion alias is left where it is."""
    if not approver.strip():
        raise PromotionRefused("approver is required")
    before = alias_version(model_name, CHAMPION)
    if alias_version(model_name, CHALLENGER) == version:
        _client().delete_registered_model_alias(model_name, CHALLENGER)
    current = store.latest_for_version(model_name, version)
    snapshot: dict[str, Any] = {} if current is None else current.metric_snapshot
    gates: dict[str, Any] = {} if current is None else current.gate_report
    store.record(
        registered_model=model_name,
        model_version=version,
        run_id="" if current is None else current.run_id,
        dataset_version="" if current is None else current.dataset_version,
        feature_pipeline_version=FEATURE_PIPELINE_VERSION,
        decision="rejected",
        approver=approver,
        reason=reason,
        metric_snapshot=snapshot,
        dataset_checksum="" if current is None else current.dataset_checksum,
        gate_report=gates,
    )
    _client().set_model_version_tag(model_name, version, "evaluation_status", "rejected")
    if alias_version(model_name, CHAMPION) != before:
        raise PromotionRefused("rejection changed the champion alias")


def feature_columns_match(columns: list[str]) -> bool:
    return columns == numeric_feature_columns()
