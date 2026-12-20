"""Assemble one monitoring report and the alerts it opens."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

from ml.monitoring.drift import column_drift
from ml.monitoring.policy import MonitoringPolicy, load_policy
from ml.monitoring.quality import data_quality
from ml.monitoring.store import MonitoringStore
from ml.monitoring.windows import select_windows

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_POLICY = ROOT / "configs" / "monitoring" / "policy.yaml"


def stability(reference: pd.Series, current: pd.Series) -> float | None:
    """PSI with reference bins, missing bucket, smoothing and a small-sample guard."""
    a, b = (pd.to_numeric(x, errors="coerce").to_numpy(dtype=float) for x in (reference, current))
    if min(np.isfinite(x).sum() for x in (a, b)) < 30:
        return None
    edges = np.unique(np.quantile(a[np.isfinite(a)], np.linspace(0, 1, 11)))

    def shares(x: np.ndarray) -> np.ndarray:
        valid = x[np.isfinite(x)]
        hist = np.bincount(np.searchsorted(edges, valid), minlength=len(edges) + 1)
        counts = np.append(hist, len(x) - len(valid)) + 0.5
        return counts / counts.sum()

    left, right = shares(a), shares(b)
    return float(((right - left) * np.log(right / left)).sum())


def _with_prediction(frame: pd.DataFrame) -> pd.DataFrame:
    ordered = frame.sort_values(["item_id", "store_id", "date"]).copy()
    ordered["prediction"] = ordered.groupby(["item_id", "store_id"])["unit_sales"].shift(7)
    return ordered


def build_report(
    frame: pd.DataFrame,
    *,
    as_of: str,
    policy: MonitoringPolicy | None = None,
    scenario: str = "unspecified",
    synthetic: bool = True,
) -> dict[str, object]:
    """Compare the current window with the previous window and keep the method and threshold."""
    chosen = policy if policy is not None else load_policy(DEFAULT_POLICY)
    scored = frame.copy() if "prediction" in frame else _with_prediction(frame)
    pair = select_windows(scored, as_of, chosen)
    quality = data_quality(pair.current.rows, as_of=as_of)
    data = column_drift(
        pair.reference.rows,
        pair.current.rows,
        ["unit_sales", "sell_price"],
        chosen,
    )
    prediction = column_drift(
        pair.reference.rows.dropna(subset=["prediction"]),
        pair.current.rows.dropna(subset=["prediction"]),
        ["prediction"],
        chosen,
    )
    return {
        "prediction_source": "supplied" if "prediction" in frame else "seasonal_naive_proxy",
        "psi": {
            key: stability(pair.reference.rows[col], pair.current.rows[col])
            for key, col in (
                ("demand", "unit_sales"),
                ("price", "sell_price"),
                ("prediction", "prediction"),
            )
            if col in scored
        },
        "latest_timestamp": pd.to_datetime(pair.current.rows["date"], utc=True).max().timestamp()
        if not pair.current.rows.empty
        else None,
        "scenario": scenario,
        "synthetic": synthetic,
        "label": f"synthetic scenario {scenario}" if synthetic else scenario,
        "reference_window": {
            "start": pair.reference.start,
            "end": pair.reference.end,
            "weekday_counts": pair.reference.weekday_counts,
        },
        "current_window": {
            "start": pair.current.start,
            "end": pair.current.end,
            "weekday_counts": pair.current.weekday_counts,
        },
        "weekday_alignment": pair.weekday_alignment,
        "sample_size": data["sample_size"],
        "method": data["method"],
        "threshold": data["threshold"],
        "data_drift_detected": bool(data["detected"]),
        "prediction_drift_detected": bool(prediction["detected"]),
        "concept_drift_claimed": False,
        "data_quality": quality,
        "data_drift": data,
        "prediction_drift": prediction,
        "performance_status": "pending",
    }


def persist_report(store: MonitoringStore, report: dict[str, object]) -> str:
    """Save the report and open one alert per failed check."""
    report_id = store.save_report("drift", report)
    quality = report.get("data_quality")
    if isinstance(quality, dict) and quality.get("passed") is False:
        store.add_alert(report_id, "data_quality", "data-quality check failed")
    if report.get("data_drift_detected") is True:
        store.add_alert(
            report_id,
            "data_drift",
            "feature distribution changed versus the reference window",
        )
    if report.get("prediction_drift_detected") is True:
        store.add_alert(report_id, "prediction_drift", "prediction distribution changed")
    return report_id
