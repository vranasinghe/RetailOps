"""Evidently drift reports. A distribution change is not concept drift."""

from __future__ import annotations

from typing import Any

import pandas as pd

from ml.monitoring.compat import install_evidently_pandas_shim
from ml.monitoring.policy import MonitoringPolicy


def _varying(frame: pd.DataFrame, columns: list[str]) -> list[str]:
    kept: list[str] = []
    for column in columns:
        if column not in frame.columns:
            continue
        values = pd.to_numeric(frame[column], errors="coerce").dropna()
        if len(values) >= 2 and float(values.std()) > 0:
            kept.append(column)
    return kept


def _share(payload: dict[str, Any]) -> tuple[float, float, str]:
    share = 0.0
    count = 0.0
    method = ""
    metrics = payload.get("metrics")
    if not isinstance(metrics, list):
        return share, count, method
    for metric in metrics:
        if not isinstance(metric, dict):
            continue
        name = str(metric.get("metric_name", ""))
        value = metric.get("value")
        if name.startswith("DriftedColumnsCount") and isinstance(value, dict):
            share = float(value.get("share", 0.0))
            count = float(value.get("count", 0.0))
        if name.startswith("ValueDrift") and "method=" in name and not method:
            method = name.split("method=", 1)[1].split(",", 1)[0].rstrip(")")
    return share, count, method


def column_drift(
    reference: pd.DataFrame,
    current: pd.DataFrame,
    columns: list[str],
    policy: MonitoringPolicy,
) -> dict[str, object]:
    """Run DataDriftPreset. Constant columns are omitted so the distance is defined."""
    install_evidently_pandas_shim()
    from evidently import DataDefinition, Dataset, Report
    from evidently.presets import DataDriftPreset

    usable = [
        column
        for column in columns
        if column in _varying(reference, [column]) and column in _varying(current, [column])
    ]
    sample_size = int(len(current))
    if not usable:
        return {
            "sample_size": sample_size,
            "method": policy.numeric_method,
            "threshold": policy.drift_threshold,
            "drift_share_threshold": policy.drift_share,
            "drifted_share": 0.0,
            "drifted_columns": 0.0,
            "detected": False,
            "detail": "no varying numeric column",
        }
    schema = DataDefinition(numerical_columns=usable)
    preset = DataDriftPreset(
        drift_share=policy.drift_share,
        num_method=policy.numeric_method,
        num_threshold=policy.drift_threshold,
    )
    snapshot = Report([preset], include_tests=True).run(
        Dataset.from_pandas(current.loc[:, usable], data_definition=schema),
        Dataset.from_pandas(reference.loc[:, usable], data_definition=schema),
    )
    payload = snapshot.dict()
    if not isinstance(payload, dict):
        payload = {}
    share, count, method = _share(payload)
    return {
        "sample_size": sample_size,
        "method": method or policy.numeric_method,
        "threshold": policy.drift_threshold,
        "drift_share_threshold": policy.drift_share,
        "drifted_share": share,
        "drifted_columns": count,
        "detected": share >= policy.drift_share and count > 0,
        "detail": "feature distribution compared with the reference window",
    }
